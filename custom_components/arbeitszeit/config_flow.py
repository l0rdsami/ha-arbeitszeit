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
)
from .core.detection import RelearnPart
from .core.model import BalanceBase, DetectionMode, Schedule
from .core.schedule import drop_version, holiday_default, put_version, week_start
from .core.validation import ValidationError, parse_hours
from .store import (
    StoreNewerError,
    StoreUnreadableError,
    async_archive,
    async_has_data,
    async_has_schedules,
)
from .texts import translations

if TYPE_CHECKING:
    from collections.abc import Awaitable

    from .runtime import Runtime

DAYS = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
DEFAULT_MINUTES = (420, 420, 420, 420, 420, 0, 0)
MINUTES_PER_DAY = 24 * 60
SENSORS = {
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
PIN_OPTIONS = ("base_w", "sleep_delta_w")
NOTIFY_OPTIONS = (OPT_NOTIFY_SCRIPT, OPT_NOTIFY_PERSONS, OPT_NOTIFY, OPT_FORM)
MAIN_MENU = [
    "schedule",
    "sensors",
    "detection",
    "notifications",
    "behaviour",
    "holidays",
    "balance",
]
MENUS = {
    "schedule": ["schedule_add", "schedule_edit", "schedule_delete"],
    "detection": ["detection_settings", "relearn", "learn_inputs"],
    "balance": ["balance_start", "balance_reset"],
}
HOLIDAY_LABELS = {
    "Augsburger Friedensfest": "holiday_note_friedensfest",
    "Mariä Himmelfahrt": "holiday_note_mariae_himmelfahrt",
    "Buß- und Bettag": "holiday_note_buss_und_bettag",
}
ABBREVIATIONS = frozenset(
    {"art", "abs", "nr", "nrn", "bzw", "ca", "vgl", "ggf", "usw", "evtl", "inkl"}
)
SENTENCE_END = re.compile(r"(\w+)([)\"“]*)\.\s+(?=[A-ZÄÖÜ])")


def _suggested(key: str, value: Any, marker: type = vol.Optional) -> vol.Marker:
    return marker(key, description={"suggested_value": value} if value else None)


def _entity(domain: str, **extra: Any) -> EntitySelector:
    return EntitySelector(EntitySelectorConfig(domain=domain, **extra))


def _number(low: int, high: int, step: float, unit: str) -> NumberSelector:
    return NumberSelector(
        NumberSelectorConfig(
            min=low,
            max=high,
            step=step,
            unit_of_measurement=unit,
            mode=NumberSelectorMode.BOX,
        )
    )


def _select(options: list[str], key: str | None = None) -> SelectSelector:
    return SelectSelector(SelectSelectorConfig(options=options, translation_key=key))


def _week_fields(minutes: tuple[int, ...]) -> dict:
    return {
        vol.Optional(
            day, default={"hours": m // 60, "minutes": m % 60, "seconds": 0}
        ): DurationSelector(DurationSelectorConfig())
        for day, m in zip(DAYS, minutes, strict=True)
    }


def _read_week(user_input: dict[str, Any]) -> tuple[tuple[int, ...] | None, dict]:
    minutes = tuple(
        int(d.get("days", 0)) * MINUTES_PER_DAY
        + int(d.get("hours", 0)) * 60
        + int(d.get("minutes", 0))
        for d in (user_input.get(day, {}) for day in DAYS)
    )
    errors = {
        day: "day_too_long"
        for day, m in zip(DAYS, minutes, strict=True)
        if m > MINUTES_PER_DAY
    }
    return (None if errors else minutes), errors


def _sensor_fields(current: dict[str, Any]) -> dict:
    return {_suggested(k, current.get(k)): _entity(d) for k, d in SENSORS.items()}


def _chosen_sensors(user_input: dict[str, Any]) -> dict[str, str]:
    return {key: user_input[key] for key in SENSORS if user_input.get(key)}


def _clock(minutes: int) -> str:
    sign = "-" if minutes < 0 else ""
    return f"{sign}{abs(minutes) // 60}:{abs(minutes) % 60:02d}"


def _first_sentence(note: str) -> str:
    text = note.strip()
    for match in SENTENCE_END.finditer(text):
        word = match.group(1).lower()
        if len(word) > 1 and word not in ABBREVIATIONS:
            return text[: match.end(2)]
    return text.rstrip(".")


def _holiday_label(name: str, note: str, texts: dict[str, str]) -> str:
    return texts.get(HOLIDAY_LABELS.get(name, "")) or _first_sentence(note)


class ArbeitszeitConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 2

    def __init__(self) -> None:
        self._fresh = False
        self._schedule: tuple[int, ...] | None = None

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ArbeitszeitOptionsFlow:
        return ArbeitszeitOptionsFlow()

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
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
        return self.async_show_menu(step_id="reinstall", menu_options=["keep", "fresh"])

    async def async_step_keep(self, user_input=None) -> ConfigFlowResult:
        if await async_has_schedules(self.hass):
            return await self.async_step_sensors()
        return await self.async_step_schedule()

    async def async_step_fresh(self, user_input=None) -> ConfigFlowResult:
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
    def __init__(self) -> None:
        self._editing: date | None = None
        self._inputs_before: dict[str, str] = {}

    @property
    def runtime(self) -> Runtime:
        return self.config_entry.runtime_data

    @property
    def _current(self) -> dict[str, Any]:
        return dict(self.config_entry.options)

    def _done(self, **changes: Any) -> ConfigFlowResult:
        return self.async_create_entry(data={**self._current, **changes})

    def _replace(self, dropped, **changes: Any) -> ConfigFlowResult:
        kept = {k: v for k, v in self._current.items() if k not in dropped}
        return self.async_create_entry(data={**kept, **changes})

    def _form(self, step_id: str, fields: dict, errors=None, **kw) -> ConfigFlowResult:
        return self.async_show_form(
            step_id=step_id, data_schema=vol.Schema(fields), errors=errors, **kw
        )

    @staticmethod
    async def _saved(errors: dict[str, str], action: Awaitable[Any]) -> bool:
        try:
            await action
        except HomeAssistantError:
            errors["base"] = "save_failed"
            return False
        return True

    async def async_step_init(self, user_input=None) -> ConfigFlowResult:
        if self.config_entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        return self.async_show_menu(step_id="init", menu_options=MAIN_MENU)

    def _version_form(
        self, step_id: str, valid_from: date, minutes: tuple[int, ...], errors: dict
    ) -> ConfigFlowResult:
        start = _suggested("valid_from", valid_from.isoformat(), vol.Required)
        return self._form(
            step_id, {start: DateSelector(), **_week_fields(minutes)}, errors
        )

    async def _save_version(
        self, step_id: str, user_input: dict, replacing: date | None, fallback: tuple
    ) -> ConfigFlowResult:
        valid_from = date.fromisoformat(user_input["valid_from"])
        minutes, errors = _read_week(user_input)
        if valid_from < week_start(self.runtime.today):
            errors["valid_from"] = "valid_from_too_early"
        if not errors:
            version = Schedule(valid_from, minutes)  # type: ignore[arg-type]
            schedules = put_version(self.runtime.data.schedules, version, replacing)
            if await self._saved(errors, self.runtime.set_schedules(schedules)):
                return self._done()
        return self._version_form(step_id, valid_from, minutes or fallback, errors)

    async def async_step_schedule_add(self, user_input=None) -> ConfigFlowResult:
        minutes = tuple(self.runtime.current_minutes())
        if user_input is None:
            monday = week_start(self.runtime.today)
            return self._version_form("schedule_add", monday, minutes, {})
        return await self._save_version("schedule_add", user_input, None, minutes)

    def _version_picker(self, step_id: str) -> ConfigFlowResult:
        options = [
            SelectOptionDict(
                value=s.valid_from.isoformat(),
                label=s.valid_from.strftime("ab %d.%m.%Y"),
            )
            for s in self.runtime.editable_schedules()
        ]
        picker = SelectSelector(SelectSelectorConfig(options=options))
        return self._form(step_id, {vol.Required("version"): picker})

    def _picked(self, step_id: str, user_input) -> date | ConfigFlowResult:
        if not self.runtime.editable_schedules():
            return self.async_abort(reason="no_editable_versions")
        if user_input is None:
            return self._version_picker(step_id)
        return date.fromisoformat(user_input["version"])

    async def async_step_schedule_edit(self, user_input=None) -> ConfigFlowResult:
        picked = self._picked("schedule_edit", user_input)
        if isinstance(picked, dict):
            return picked
        self._editing = picked
        return await self.async_step_schedule_edit_values()

    async def async_step_schedule_edit_values(
        self, user_input=None
    ) -> ConfigFlowResult:
        chosen = next(
            s for s in self.runtime.data.schedules if s.valid_from == self._editing
        )
        step, minutes = "schedule_edit_values", tuple(chosen.minutes)
        if user_input is None:
            return self._version_form(step, chosen.valid_from, minutes, {})
        return await self._save_version(step, user_input, self._editing, minutes)

    async def async_step_schedule_delete(self, user_input=None) -> ConfigFlowResult:
        picked = self._picked("schedule_delete", user_input)
        if isinstance(picked, dict):
            return picked
        remaining = drop_version(self.runtime.data.schedules, picked)
        if not await self._saved({}, self.runtime.set_schedules(remaining)):
            return self._version_picker("schedule_delete")
        return self._done()

    async def async_step_detection_settings(self, user_input=None) -> ConfigFlowResult:
        if user_input is not None:
            pins = {k: float(user_input[k]) for k in PIN_OPTIONS if k in user_input}
            return self._replace(
                PIN_OPTIONS, **{OPT_MODE: user_input[OPT_MODE]}, **pins
            )
        watts = _number(1, 2000, 0.1, "W")
        fields = {
            vol.Required(OPT_MODE, default=DetectionMode.SHADOW.value): _select(
                [m.value for m in DetectionMode], "detection_mode"
            ),
            **{_suggested(k, self._current.get(k)): watts for k in PIN_OPTIONS},
        }
        return self._form("detection_settings", fields)

    async def async_step_relearn(self, user_input=None) -> ConfigFlowResult:
        engine = self.runtime.engine
        if engine is None:
            return self.async_abort(reason="no_detection")
        if user_input is not None:
            await engine.relearn(RelearnPart(user_input["part"]))
            return self._done()
        fields = {
            vol.Required("part", default=RelearnPart.PC_HARDWARE.value): _select(
                [p.value for p in RelearnPart], "relearn_part"
            )
        }
        return self._form("relearn", fields)

    async def async_step_learn_inputs(self, user_input=None) -> ConfigFlowResult:
        engine = self.runtime.engine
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
        return self._form("learn_inputs", {}, errors)

    async def async_step_sensors(self, user_input=None) -> ConfigFlowResult:
        if user_input is None:
            return self._form("sensors", _sensor_fields(self._current))
        return self._replace(SENSORS, **_chosen_sensors(user_input))

    async def async_step_notifications(self, user_input=None) -> ConfigFlowResult:
        options = self._current
        person = [options["person"]] if options.get("person") else None
        if user_input is not None:
            chosen = {
                k: user_input[k]
                for k in NOTIFY_OPTIONS
                if user_input.get(k) not in (None, "", [])
            }
            if chosen.get(OPT_NOTIFY_PERSONS) == person:
                del chosen[OPT_NOTIFY_PERSONS]
            return self._replace(NOTIFY_OPTIONS, **chosen)
        found = self.hass.states.get(DEFAULT_NOTIFY_SCRIPT) is not None
        script = options.get(
            OPT_NOTIFY_SCRIPT, DEFAULT_NOTIFY_SCRIPT if found else None
        )
        persons = options.get(OPT_NOTIFY_PERSONS, person)
        fields = {
            _suggested(OPT_NOTIFY_SCRIPT, script): _entity("script"),
            _suggested(OPT_NOTIFY_PERSONS, persons): _entity("person", multiple=True),
            vol.Required(OPT_NOTIFY, default=options.get(OPT_NOTIFY, True)): (
                BooleanSelector()
            ),
            _suggested(OPT_FORM, options.get(OPT_FORM)): _entity("script"),
        }
        return self._form("notifications", fields)

    async def async_step_behaviour(self, user_input=None) -> ConfigFlowResult:
        if user_input is not None:
            return self._done(
                crediting=user_input["crediting"],
                calendar_view=user_input["calendar_view"],
                away_delay=int(user_input[OPT_AWAY_DELAY]),
                auto_stop=int(user_input[OPT_AUTO_STOP]),
            )
        fields = {
            vol.Required(key, default=self._current.get(key, default)): selector
            for key, default, selector in (
                ("crediting", True, BooleanSelector()),
                ("calendar_view", True, BooleanSelector()),
                (OPT_AWAY_DELAY, DEFAULT_AWAY_DELAY, _number(1, 120, 1, "min")),
                (OPT_AUTO_STOP, DEFAULT_AUTO_STOP, _number(1, 480, 1, "min")),
            )
        }
        return self._form("behaviour", fields)

    async def async_step_holidays(self, user_input=None) -> ConfigFlowResult:
        holidays = self.runtime.data.holidays
        regional = {
            name: entry["hinweis"]
            for year in sorted(holidays)
            for name, entry in holidays[year].items()
            if entry.get("hinweis")
        }
        if not regional:
            return self.async_abort(reason="no_holidays_yet")
        if user_input is not None:
            return self._done(holidays={name: user_input[name] for name in regional})
        saved = self._current.get("holidays", {})
        texts = await translations(self.hass, "common")
        notes = "\n".join(
            f"{name}: {_holiday_label(name, note, texts)}"
            for name, note in regional.items()
        )
        fields = {
            vol.Required(name, default=saved.get(name, holiday_default(name))): (
                BooleanSelector()
            )
            for name in regional
        }
        return self._form("holidays", fields, description_placeholders={"notes": notes})

    async def async_step_balance_start(self, user_input=None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                minutes = parse_hours(user_input["start_balance"], allow_negative=True)
            except ValidationError as err:
                errors["start_balance"] = err.key
            else:
                new = BalanceBase(date.fromisoformat(user_input["start_date"]), minutes)
                if await self._saved(errors, self.runtime.set_balance_base(new)):
                    return self._done()
        base = self.runtime.data.balance_base or BalanceBase(self.runtime.today)
        shown = user_input or {
            "start_date": base.start_date.isoformat(),
            "start_balance": _clock(base.start_minutes),
        }
        fields = {
            _suggested(key, shown[key], vol.Required): selector
            for key, selector in (
                ("start_date", DateSelector()),
                ("start_balance", TextSelector()),
            )
        }
        return self._form("balance_start", fields, errors)

    async def async_step_balance_reset(self, user_input=None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input["confirm"]:
                errors["confirm"] = "confirm_required"
            elif await self._saved(errors, self.runtime.reset_balance()):
                return self._done()
        fields = {vol.Required("confirm", default=False): BooleanSelector()}
        return self._form("balance_reset", fields, errors)


def _menu(step_id: str, options: list[str]):
    async def show(self, user_input=None) -> ConfigFlowResult:
        return self.async_show_menu(step_id=step_id, menu_options=options)

    return show


for _step_id, _options in MENUS.items():
    setattr(ArbeitszeitOptionsFlow, f"async_step_{_step_id}", _menu(_step_id, _options))
