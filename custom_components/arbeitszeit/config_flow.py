"""Config and options flow for Arbeitszeit (IMPLEMENTATION §7.5).

Setup: old data (take over / start fresh), the work schedule, the sensors.
Options: schedule versions, sensors, behaviour, holidays and the balance.
"""

from __future__ import annotations

import re
from datetime import date
from typing import TYPE_CHECKING, Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigEntryState,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.selector import (
    BooleanSelector,
    DateSelector,
    DurationSelector,
    DurationSelectorConfig,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    TextSelector,
)
from homeassistant.helpers.translation import async_get_translations

from .const import (
    DEFAULT_AUTO_STOP,
    DEFAULT_AWAY_DELAY,
    DEFAULT_NOTIFY_SCRIPT,
    DOMAIN,
    OPT_AUTO_STOP,
    OPT_AWAY_DELAY,
    OPT_FORM,
    OPT_MODE,
    OPT_NOTIFY,
    OPT_NOTIFY_PERSONS,
    OPT_NOTIFY_SCRIPT,
    OPT_NOTIFY_TARGETS,
)
from .core.detection import RelearnPart
from .core.model import BalanceBase, DetectionMode, Schedule
from .core.schedule import (
    drop_version,
    holiday_default,
    put_version,
    week_start,
)
from .core.validation import ValidationError, parse_hours
from .store import (
    StoreNewerError,
    StoreUnreadableError,
    async_archive,
    async_has_data,
    async_has_schedules,
)

if TYPE_CHECKING:
    from .runtime import Runtime

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
DEFAULT_MINUTES = (420, 420, 420, 420, 420, 0, 0)
MINUTES_PER_DAY = 24 * 60

# option key -> entity domain; every one of them is optional
SENSORS: dict[str, str] = {
    "presence": "binary_sensor",
    "pc_online": "binary_sensor",
    "pc_agent": "binary_sensor",
    "power": "sensor",
    "laptop_tracker": "device_tracker",
    "monitors": "sensor",
    "amp": "media_player",
    "amp_music": "media_player",
    "einsatz_alarm": "binary_sensor",
    "einsatz_end": "binary_sensor",
    "person": "person",
    "office_zone": "zone",
}


# options that pin a learned base value (no pin = the learner decides)
PIN_OPTIONS = ("base_w", "sleep_delta_w")


def _minutes_selector(low: int, high: int) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=low,
            max=high,
            step=1,
            unit_of_measurement="min",
            mode=NumberSelectorMode.BOX,
        )
    )


def _duration(minutes: int) -> dict[str, int]:
    return {"hours": minutes // 60, "minutes": minutes % 60, "seconds": 0}


def _minutes(duration: dict[str, Any]) -> int:
    return (
        int(duration.get("days", 0)) * MINUTES_PER_DAY
        + int(duration.get("hours", 0)) * 60
        + int(duration.get("minutes", 0))
    )


def _week_fields(minutes: tuple[int, ...]) -> dict[Any, Any]:
    return {
        vol.Optional(day, default=_duration(value)): DurationSelector(
            DurationSelectorConfig()
        )
        for day, value in zip(DAYS, minutes, strict=True)
    }


def _read_week(user_input: dict[str, Any]) -> tuple[tuple[int, ...] | None, dict]:
    """(minutes Mo..So, errors); a day has at most 24 hours."""
    minutes = [_minutes(user_input.get(day, {})) for day in DAYS]
    errors = {
        day: "day_too_long"
        for day, value in zip(DAYS, minutes, strict=True)
        if value > MINUTES_PER_DAY
    }
    return (None if errors else tuple(minutes)), errors


def _sensor_fields(current: dict[str, Any]) -> dict[Any, Any]:
    fields: dict[Any, Any] = {}
    for key, domain in SENSORS.items():
        marker = vol.Optional(
            key,
            description={"suggested_value": current[key]} if key in current else None,
        )
        fields[marker] = EntitySelector(EntitySelectorConfig(domain=domain))
    return fields


def _chosen_sensors(user_input: dict[str, Any]) -> dict[str, str]:
    return {key: user_input[key] for key in SENSORS if user_input.get(key)}


class ArbeitszeitConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle the setup of Arbeitszeit (single instance, see manifest)."""

    VERSION = 1
    MINOR_VERSION = 2  # 2: notify_targets became notify_script + notify_persons

    def __init__(self) -> None:
        self._fresh = False
        self._schedule: tuple[int, ...] | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ArbeitszeitOptionsFlow:
        return ArbeitszeitOptionsFlow()

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        """Offer takeover if old data exists, otherwise go on with the schedule."""
        try:
            has_data = await async_has_data(self.hass)
        except StoreNewerError:
            return self.async_abort(reason="newer_data")
        except StoreUnreadableError:
            return self.async_abort(reason="unreadable_data")
        if has_data:
            return await self.async_step_reinstall()
        return await self.async_step_schedule()

    async def async_step_reinstall(self, user_input=None) -> ConfigFlowResult:
        """Old data found: take it over or start fresh (archiving it)."""
        return self.async_show_menu(step_id="reinstall", menu_options=["keep", "fresh"])

    async def async_step_keep(self, user_input=None) -> ConfigFlowResult:
        """Take over the old data; ask for a schedule only if it has none."""
        if await async_has_schedules(self.hass):
            return await self.async_step_sensors()
        return await self.async_step_schedule()

    async def async_step_fresh(self, user_input=None) -> ConfigFlowResult:
        """Begin empty; the old data is archived when the entry is created."""
        self._fresh = True
        return await self.async_step_schedule()

    async def async_step_schedule(self, user_input=None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._schedule, errors = _read_week(user_input)
            if not errors:
                return await self.async_step_sensors()
        return self.async_show_form(
            step_id="schedule",
            data_schema=vol.Schema(_week_fields(self._schedule or DEFAULT_MINUTES)),
            errors=errors,
        )

    async def async_step_sensors(self, user_input=None) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(
                step_id="sensors", data_schema=vol.Schema(_sensor_fields({}))
            )
        if self._fresh:
            await async_archive(self.hass)
        data = {} if self._schedule is None else {"schedule": list(self._schedule)}
        return self.async_create_entry(
            title="Arbeitszeit", data=data, options=_chosen_sensors(user_input)
        )


class ArbeitszeitOptionsFlow(OptionsFlow):
    """Settings after setup; changes to the data go through the runtime."""

    def __init__(self) -> None:
        self._editing: date | None = None
        self._inputs_before: dict[str, str] = {}

    @property
    def runtime(self) -> Runtime:
        return self.config_entry.runtime_data

    def _done(self, **changes: Any) -> ConfigFlowResult:
        return self.async_create_entry(data={**self.config_entry.options, **changes})

    async def async_step_init(self, user_input=None) -> ConfigFlowResult:
        if self.config_entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        return self.async_show_menu(
            step_id="init",
            menu_options=[
                "schedule",
                "sensors",
                "detection",
                "notifications",
                "behaviour",
                "holidays",
                "balance",
            ],
        )

    # -- schedule versions ----------------------------------------------

    async def async_step_schedule(self, user_input=None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="schedule",
            menu_options=["schedule_add", "schedule_edit", "schedule_delete"],
        )

    def _version_form(
        self, step_id: str, valid_from: date, minutes: tuple[int, ...], errors: dict
    ) -> ConfigFlowResult:
        schema = vol.Schema(
            {
                vol.Required(
                    "valid_from",
                    description={"suggested_value": valid_from.isoformat()},
                ): DateSelector(),
                **_week_fields(minutes),
            }
        )
        return self.async_show_form(step_id=step_id, data_schema=schema, errors=errors)

    async def _save_version(
        self,
        step_id: str,
        user_input: dict[str, Any],
        replacing: date | None,
        fallback: tuple[int, ...],
    ) -> ConfigFlowResult:
        valid_from = date.fromisoformat(user_input["valid_from"])
        minutes, errors = _read_week(user_input)
        if valid_from < week_start(self.runtime.today):
            errors["valid_from"] = "valid_from_too_early"
        if not errors and minutes is not None:
            version = Schedule(valid_from, minutes)  # type: ignore[arg-type]
            schedules = put_version(self.runtime.data.schedules, version, replacing)
            try:
                await self.runtime.set_schedules(schedules)
            except HomeAssistantError:
                errors["base"] = "save_failed"
            else:
                return self._done()
        return self._version_form(step_id, valid_from, minutes or fallback, errors)

    async def async_step_schedule_add(self, user_input=None) -> ConfigFlowResult:
        minutes = tuple(self.runtime.current_minutes())
        if user_input is None:
            return self._version_form(
                "schedule_add", week_start(self.runtime.today), minutes, {}
            )
        return await self._save_version("schedule_add", user_input, None, minutes)

    def _version_picker(self, step_id: str) -> ConfigFlowResult:
        options = [
            SelectOptionDict(
                value=s.valid_from.isoformat(),
                label=s.valid_from.strftime("ab %d.%m.%Y"),
            )
            for s in self.runtime.editable_schedules()
        ]
        schema = vol.Schema(
            {
                vol.Required("version"): SelectSelector(
                    SelectSelectorConfig(options=options)
                )
            }
        )
        return self.async_show_form(step_id=step_id, data_schema=schema)

    async def async_step_schedule_edit(self, user_input=None) -> ConfigFlowResult:
        if not self.runtime.editable_schedules():
            return self.async_abort(reason="no_editable_versions")
        if user_input is None:
            return self._version_picker("schedule_edit")
        self._editing = date.fromisoformat(user_input["version"])
        return await self.async_step_schedule_edit_values()

    async def async_step_schedule_edit_values(
        self, user_input=None
    ) -> ConfigFlowResult:
        editing = self._editing
        chosen = next(s for s in self.runtime.data.schedules if s.valid_from == editing)
        if user_input is None:
            return self._version_form(
                "schedule_edit_values", chosen.valid_from, tuple(chosen.minutes), {}
            )
        return await self._save_version(
            "schedule_edit_values", user_input, editing, tuple(chosen.minutes)
        )

    async def async_step_schedule_delete(self, user_input=None) -> ConfigFlowResult:
        if not self.runtime.editable_schedules():
            return self.async_abort(reason="no_editable_versions")
        if user_input is None:
            return self._version_picker("schedule_delete")
        remaining = drop_version(
            self.runtime.data.schedules, date.fromisoformat(user_input["version"])
        )
        try:
            await self.runtime.set_schedules(remaining)
        except HomeAssistantError:
            return self._version_picker("schedule_delete")
        return self._done()

    # -- detection ---------------------------------------------------------

    @property
    def _engine(self):
        return self.runtime.engine

    async def async_step_detection(self, user_input=None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="detection",
            menu_options=["detection_settings", "relearn", "learn_inputs"],
        )

    async def async_step_detection_settings(self, user_input=None) -> ConfigFlowResult:
        """Mode (live is not offered before PR 16) and the pinned base values."""
        options = self.config_entry.options
        if user_input is not None:
            kept = {k: v for k, v in options.items() if k not in PIN_OPTIONS}
            pins = {k: float(user_input[k]) for k in PIN_OPTIONS if k in user_input}
            return self.async_create_entry(
                data={**kept, OPT_MODE: user_input[OPT_MODE], **pins}
            )
        watts = NumberSelector(
            NumberSelectorConfig(
                min=1,
                max=2000,
                step=0.1,
                unit_of_measurement="W",
                mode=NumberSelectorMode.BOX,
            )
        )
        schema: dict[Any, Any] = {
            vol.Required(OPT_MODE, default=DetectionMode.SHADOW.value): SelectSelector(
                SelectSelectorConfig(
                    options=[DetectionMode.SHADOW.value],
                    translation_key="detection_mode",
                )
            )
        }
        for key in PIN_OPTIONS:
            suggestion = {"suggested_value": options[key]} if key in options else None
            schema[vol.Optional(key, description=suggestion)] = watts
        return self.async_show_form(
            step_id="detection_settings", data_schema=vol.Schema(schema)
        )

    async def async_step_relearn(self, user_input=None) -> ConfigFlowResult:
        """„Neu einlernen“: drop the samples of the PC hardware or the monitors."""
        engine = self._engine
        if engine is None:
            return self.async_abort(reason="no_detection")
        if user_input is not None:
            await engine.relearn(RelearnPart(user_input["part"]))
            return self._done()
        schema = vol.Schema(
            {
                vol.Required("part", default=RelearnPart.PC_HARDWARE.value): (
                    SelectSelector(
                        SelectSelectorConfig(
                            options=[p.value for p in RelearnPart],
                            translation_key="relearn_part",
                        )
                    )
                )
            }
        )
        return self.async_show_form(step_id="relearn", data_schema=schema)

    async def async_step_learn_inputs(self, user_input=None) -> ConfigFlowResult:
        """„Laptop-Eingang einlernen“: the inputs that changed since the form opened."""
        engine = self._engine
        if engine is None:
            return self.async_abort(reason="no_detection")
        errors: dict[str, str] = {}
        if user_input is None:
            before = engine.monitor_inputs()
            if before is None:
                return self.async_abort(reason="no_monitors")
            self._inputs_before = before
        elif engine.monitor_inputs() is None:
            errors["base"] = "no_monitors"
        elif await engine.learn_laptop_inputs(self._inputs_before):
            return self._done()
        else:
            errors["base"] = "nothing_changed"
        return self.async_show_form(
            step_id="learn_inputs", data_schema=vol.Schema({}), errors=errors
        )

    # -- sensors, behaviour, holidays -----------------------------------

    async def async_step_sensors(self, user_input=None) -> ConfigFlowResult:
        options = self.config_entry.options
        if user_input is None:
            return self.async_show_form(
                step_id="sensors",
                data_schema=vol.Schema(_sensor_fields(dict(options))),
            )
        kept = {k: v for k, v in options.items() if k not in SENSORS}
        return self.async_create_entry(data={**kept, **_chosen_sensors(user_input)})

    async def async_step_notifications(self, user_input=None) -> ConfigFlowResult:
        """Where the review question goes: the notify script and who it tells."""
        options = self.config_entry.options
        keys = (OPT_NOTIFY_SCRIPT, OPT_NOTIFY_PERSONS, OPT_NOTIFY, OPT_FORM)
        person = options.get("person")
        if user_input is not None:
            kept = {
                k: v for k, v in options.items() if k not in (*keys, OPT_NOTIFY_TARGETS)
            }
            chosen = {
                k: user_input[k]
                for k in keys
                if user_input.get(k) not in (None, "", [])
            }
            # the configured person is the default: leave it unset, so a change of
            # the person is followed
            if chosen.get(OPT_NOTIFY_PERSONS) == ([person] if person else None):
                del chosen[OPT_NOTIFY_PERSONS]
            return self.async_create_entry(data={**kept, **chosen})

        def field(key: str, suggestion: Any = None):
            """Stored or default values are only suggestions, so they can be cleared."""
            value = options.get(key, suggestion)
            if value:
                return vol.Optional(key, description={"suggested_value": value})
            return vol.Optional(key)

        fallback = (
            DEFAULT_NOTIFY_SCRIPT
            if self.hass.states.get(DEFAULT_NOTIFY_SCRIPT) is not None
            else None
        )
        schema = {
            field(OPT_NOTIFY_SCRIPT, fallback): EntitySelector(
                EntitySelectorConfig(domain="script")
            ),
            field(OPT_NOTIFY_PERSONS, [person] if person else None): EntitySelector(
                EntitySelectorConfig(domain="person", multiple=True)
            ),
            vol.Required(
                OPT_NOTIFY, default=options.get(OPT_NOTIFY, True)
            ): BooleanSelector(),
            field(OPT_FORM): EntitySelector(EntitySelectorConfig(domain="script")),
        }
        return self.async_show_form(
            step_id="notifications", data_schema=vol.Schema(schema)
        )

    async def async_step_behaviour(self, user_input=None) -> ConfigFlowResult:
        if user_input is None:
            options = self.config_entry.options
            return self.async_show_form(
                step_id="behaviour",
                data_schema=vol.Schema(
                    {
                        vol.Required(
                            "crediting", default=options.get("crediting", True)
                        ): BooleanSelector(),
                        vol.Required(
                            "calendar_view", default=options.get("calendar_view", True)
                        ): BooleanSelector(),
                        vol.Required(
                            OPT_AWAY_DELAY,
                            default=options.get(OPT_AWAY_DELAY, DEFAULT_AWAY_DELAY),
                        ): _minutes_selector(1, 120),
                        vol.Required(
                            OPT_AUTO_STOP,
                            default=options.get(OPT_AUTO_STOP, DEFAULT_AUTO_STOP),
                        ): _minutes_selector(1, 480),
                    }
                ),
            )
        return self._done(
            crediting=user_input["crediting"],
            calendar_view=user_input["calendar_view"],
            away_delay=int(user_input[OPT_AWAY_DELAY]),
            auto_stop=int(user_input[OPT_AUTO_STOP]),
        )

    def _regional_holidays(self) -> dict[str, str]:
        """{name: note} of the cached holidays that carry a note."""
        found: dict[str, str] = {}
        for year in sorted(self.runtime.data.holidays):
            for name, entry in self.runtime.data.holidays[year].items():
                if entry.get("hinweis"):
                    found[name] = entry["hinweis"]
        return found

    async def async_step_holidays(self, user_input=None) -> ConfigFlowResult:
        regional = self._regional_holidays()
        if not regional:
            return self.async_abort(reason="no_holidays_yet")
        if user_input is None:
            saved = self.config_entry.options.get("holidays", {})
            schema = vol.Schema(
                {
                    vol.Required(
                        name, default=saved.get(name, holiday_default(name))
                    ): BooleanSelector()
                    for name in regional
                }
            )
            texts = await async_get_translations(
                self.hass, self.hass.config.language, "common", [DOMAIN]
            )
            notes = "\n".join(
                f"{name}: {_holiday_label(name, note, texts)}"
                for name, note in regional.items()
            )
            return self.async_show_form(
                step_id="holidays",
                data_schema=schema,
                description_placeholders={"notes": notes},
            )
        return self._done(holidays={name: user_input[name] for name in regional})

    # -- balance --------------------------------------------------------

    async def async_step_balance(self, user_input=None) -> ConfigFlowResult:
        return self.async_show_menu(
            step_id="balance", menu_options=["balance_start", "balance_reset"]
        )

    async def async_step_balance_start(self, user_input=None) -> ConfigFlowResult:
        base = self.runtime.data.balance_base or BalanceBase(self.runtime.today, 0)
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                minutes = parse_hours(user_input["start_balance"], allow_negative=True)
            except ValidationError as err:
                errors["start_balance"] = err.key
            else:
                new = BalanceBase(date.fromisoformat(user_input["start_date"]), minutes)
                try:
                    await self.runtime.set_balance_base(new)
                except HomeAssistantError:
                    errors["base"] = "save_failed"
                else:
                    return self._done()
        shown = (
            user_input
            if user_input
            else {
                "start_date": base.start_date.isoformat(),
                "start_balance": _clock(base.start_minutes),
            }
        )
        schema = vol.Schema(
            {
                vol.Required(
                    "start_date", description={"suggested_value": shown["start_date"]}
                ): DateSelector(),
                vol.Required(
                    "start_balance",
                    description={"suggested_value": shown["start_balance"]},
                ): TextSelector(),
            }
        )
        return self.async_show_form(
            step_id="balance_start", data_schema=schema, errors=errors
        )

    async def async_step_balance_reset(self, user_input=None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input["confirm"]:
                errors["confirm"] = "confirm_required"
            else:
                try:
                    await self.runtime.reset_balance()
                except HomeAssistantError:
                    errors["base"] = "save_failed"
                else:
                    return self._done()
        return self.async_show_form(
            step_id="balance_reset",
            data_schema=vol.Schema(
                {vol.Required("confirm", default=False): BooleanSelector()}
            ),
            errors=errors,
        )


def _clock(minutes: int) -> str:
    sign = "-" if minutes < 0 else ""
    return f"{sign}{abs(minutes) // 60}:{abs(minutes) % 60:02d}"


# fixed short labels (translation keys) of the known Bavarian regional days
_HOLIDAY_LABELS = {
    "Augsburger Friedensfest": "holiday_note_friedensfest",
    "Mariä Himmelfahrt": "holiday_note_mariae_himmelfahrt",
    "Buß- und Bettag": "holiday_note_buss_und_bettag",
}
_ABBREVIATIONS = frozenset(
    {"art", "abs", "nr", "nrn", "bzw", "ca", "vgl", "ggf", "usw", "evtl", "inkl"}
)
_SENTENCE_END = re.compile(r"(\w+)([)\"“]*)\.\s+(?=[A-ZÄÖÜ])")


def _holiday_label(name: str, note: str, texts: dict[str, str]) -> str:
    """The fixed label of a known day; the API's note, shortened, for others."""
    key = _HOLIDAY_LABELS.get(name)
    if key and (label := texts.get(f"component.{DOMAIN}.common.{key}")):
        return label
    return _first_sentence(note)


def _first_sentence(note: str) -> str:
    """The note up to the end of its first sentence.

    A full stop after a known abbreviation ("Art.", "Abs.") or a single letter
    ("z. B.") does not end the sentence.
    """
    text = note.strip()
    for match in _SENTENCE_END.finditer(text):
        word = match.group(1).lower()
        if len(word) > 1 and word not in _ABBREVIATIONS:
            return text[: match.start() + len(match.group(1)) + len(match.group(2))]
    return text.rstrip(".")
