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
    TimeSelector,
)

from .const import (
    DEFAULT_AUTO_STOP,
    DEFAULT_AWAY_DELAY,
    DEFAULT_DAILY_REPORT_TIME,
    DEFAULT_NOTIFY_SCRIPT,
    DEFAULT_REMINDER_TIME,
    DOMAIN,
    OPT_AUTO_STOP,
    OPT_AWAY_DELAY,
    OPT_DAILY_REPORT_TIME,
    OPT_NOTIFY,
    OPT_NOTIFY_PERSONS,
    OPT_NOTIFY_SCRIPT,
    OPT_REMINDER_TIME,
)
from .core.detection import RelearnPart
from .core.model import BalanceBase, Schedule
from .core.schedule import drop_version, holiday_default, put_version, week_start
from .texts import translations

if TYPE_CHECKING:
    from collections.abc import Awaitable, Mapping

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
NOTIFY_OPTIONS = (OPT_NOTIFY_SCRIPT, OPT_NOTIFY_PERSONS, OPT_NOTIFY)
HOLIDAY_LABELS = {
    "Augsburger Friedensfest": "holiday_note_friedensfest",
    "Mariä Himmelfahrt": "holiday_note_mariae_himmelfahrt",
    "Buß- und Bettag": "holiday_note_buss_und_bettag",
}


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


def _sensor_fields() -> dict:
    return {vol.Optional(k): _entity(domain) for k, domain in SENSORS.items()}


def _chosen_sensors(user_input: dict[str, Any]) -> dict[str, str]:
    return {key: user_input[key] for key in SENSORS if user_input.get(key)}


def _menu(step_id: str, *options: str):
    async def show(self, user_input=None) -> ConfigFlowResult:
        return self.async_show_menu(step_id=step_id, menu_options=list(options))

    return show


class ArbeitszeitConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1
    MINOR_VERSION = 2

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> ArbeitszeitOptionsFlow:
        return ArbeitszeitOptionsFlow()

    async def async_step_user(self, user_input=None) -> ConfigFlowResult:
        return await self.async_step_schedule()

    async def async_step_schedule(self, user_input=None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._schedule, errors = _read_week(user_input)
            if not errors:
                return await self.async_step_sensors()
        return self.async_show_form(
            step_id="schedule",
            data_schema=vol.Schema(_week_fields(DEFAULT_MINUTES)),
            errors=errors,
        )

    async def async_step_sensors(self, user_input=None) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(
                step_id="sensors", data_schema=vol.Schema(_sensor_fields())
            )
        return self.async_create_entry(
            title="Arbeitszeit",
            data={"schedule": list(self._schedule)},
            options=_chosen_sensors(user_input),
        )


class ArbeitszeitOptionsFlow(OptionsFlow):
    _editing: date
    _inputs_before: dict[str, str]

    @property
    def runtime(self) -> Runtime:
        return self.config_entry.runtime_data

    @property
    def _current(self) -> Mapping[str, Any]:
        return self.config_entry.options

    def _done(self, dropped=(), /, **changes: Any) -> ConfigFlowResult:
        kept = {k: v for k, v in self._current.items() if k not in dropped}
        return self.async_create_entry(data={**kept, **changes})

    def _form(
        self, step_id: str, fields: dict, errors=None, suggested=None, **more: Any
    ) -> ConfigFlowResult:
        shown = {k: v for k, v in (suggested or {}).items() if v}
        schema = self.add_suggested_values_to_schema(vol.Schema(fields), shown)
        return self.async_show_form(
            step_id=step_id, data_schema=schema, errors=errors, **more
        )

    @staticmethod
    async def _saved(errors: dict[str, str], action: Awaitable[Any]) -> bool:
        try:
            await action
        except HomeAssistantError:
            errors["base"] = "save_failed"
        return not errors

    async def async_step_init(self, user_input=None) -> ConfigFlowResult:
        if self.config_entry.state is not ConfigEntryState.LOADED:
            return self.async_abort(reason="not_loaded")
        sections = [
            "schedule",
            "sensors",
            "detection",
            "notifications",
            "behaviour",
            "holidays",
            "start_date",
        ]
        return self.async_show_menu(step_id="init", menu_options=sections)

    async_step_schedule = _menu(
        "schedule", "schedule_add", "schedule_edit", "schedule_delete"
    )
    async_step_detection = _menu(
        "detection", "detection_settings", "relearn", "learn_inputs"
    )

    async def _version(
        self, step_id: str, user_input, shown: Schedule, replacing: date | None = None
    ) -> ConfigFlowResult:
        valid_from, minutes = shown.valid_from, shown.minutes
        errors: dict[str, str] = {}
        if user_input is not None:
            valid_from = date.fromisoformat(user_input["valid_from"])
            entered, errors = _read_week(user_input)
            minutes = entered or minutes
            if valid_from < week_start(self.runtime.today):
                errors["valid_from"] = "valid_from_too_early"
        if user_input is not None and not errors:
            version = Schedule(valid_from, minutes)
            schedules = put_version(self.runtime.data.schedules, version, replacing)
            if await self._saved(errors, self.runtime.set_schedules(schedules)):
                return self._done()
        fields = {vol.Required("valid_from"): DateSelector(), **_week_fields(minutes)}
        suggested = {"valid_from": valid_from.isoformat()}
        return self._form(step_id, fields, errors, suggested)

    async def async_step_schedule_add(self, user_input=None) -> ConfigFlowResult:
        monday, minutes = week_start(self.runtime.today), self.runtime.current_minutes()
        return await self._version(
            "schedule_add", user_input, Schedule(monday, minutes)
        )

    def _picker(self, step_id: str) -> ConfigFlowResult:
        options = [
            SelectOptionDict(
                value=s.valid_from.isoformat(), label=f"ab {s.valid_from:%d.%m.%Y}"
            )
            for s in self.runtime.editable_schedules()
        ]
        if not options:
            return self.async_abort(reason="no_editable_versions")
        picker = SelectSelector(SelectSelectorConfig(options=options))
        return self._form(step_id, {vol.Required("version"): picker})

    async def async_step_schedule_edit(self, user_input=None) -> ConfigFlowResult:
        if not (user_input and self.runtime.editable_schedules()):
            return self._picker("schedule_edit")
        self._editing = date.fromisoformat(user_input["version"])
        return await self.async_step_schedule_edit_values()

    async def async_step_schedule_edit_values(
        self, user_input=None
    ) -> ConfigFlowResult:
        schedules = self.runtime.data.schedules
        chosen = next(s for s in schedules if s.valid_from == self._editing)
        return await self._version(
            "schedule_edit_values", user_input, chosen, self._editing
        )

    async def async_step_schedule_delete(self, user_input=None) -> ConfigFlowResult:
        if not (user_input and self.runtime.editable_schedules()):
            return self._picker("schedule_delete")
        picked = date.fromisoformat(user_input["version"])
        remaining = drop_version(self.runtime.data.schedules, picked)
        if not await self._saved({}, self.runtime.set_schedules(remaining)):
            return self._picker("schedule_delete")
        return self._done()

    async def async_step_detection_settings(self, user_input=None) -> ConfigFlowResult:
        if user_input is not None:
            pins = {k: float(user_input[k]) for k in PIN_OPTIONS if k in user_input}
            return self._done(PIN_OPTIONS, **pins)
        watts = _number(1, 2000, 0.1, "W")
        fields = {vol.Optional(k): watts for k in PIN_OPTIONS}
        return self._form("detection_settings", fields, suggested=self._current)

    async def async_step_relearn(self, user_input=None) -> ConfigFlowResult:
        engine = self.runtime.engine
        if engine is None:
            return self.async_abort(reason="no_detection")
        if user_input is not None:
            await engine.relearn(RelearnPart(user_input["part"]))
            return self._done()
        fields = {
            vol.Required("part", default=RelearnPart.PC_HARDWARE.value): SelectSelector(
                SelectSelectorConfig(
                    options=[p.value for p in RelearnPart],
                    translation_key="relearn_part",
                )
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
            return self._form("sensors", _sensor_fields(), suggested=self._current)
        return self._done(SENSORS, **_chosen_sensors(user_input))

    async def async_step_notifications(self, user_input=None) -> ConfigFlowResult:
        options = self._current
        person = [options["person"]] if options.get("person") else None
        if user_input is not None:
            chosen = {k: v for k, v in user_input.items() if v not in ("", [])}
            if chosen.get(OPT_NOTIFY_PERSONS) == person:
                chosen.pop(OPT_NOTIFY_PERSONS, None)
            return self._done(NOTIFY_OPTIONS, **chosen)
        found = self.hass.states.get(DEFAULT_NOTIFY_SCRIPT)
        suggested = {
            OPT_NOTIFY_SCRIPT: options.get(
                OPT_NOTIFY_SCRIPT, found and DEFAULT_NOTIFY_SCRIPT
            ),
            OPT_NOTIFY_PERSONS: options.get(OPT_NOTIFY_PERSONS, person),
        }
        fields = {
            vol.Optional(OPT_NOTIFY_SCRIPT): _entity("script"),
            vol.Optional(OPT_NOTIFY_PERSONS): _entity("person", multiple=True),
            vol.Required(OPT_NOTIFY, default=options.get(OPT_NOTIFY, True)): (
                BooleanSelector()
            ),
        }
        return self._form("notifications", fields, suggested=suggested)

    async def async_step_behaviour(self, user_input=None) -> ConfigFlowResult:
        if user_input is not None:
            numbers = {k: int(user_input[k]) for k in (OPT_AWAY_DELAY, OPT_AUTO_STOP)}
            return self._done(**{**user_input, **numbers})
        fields = {
            vol.Required(key, default=self._current.get(key, default)): selector
            for key, default, selector in (
                ("crediting", True, BooleanSelector()),
                ("calendar_view", True, BooleanSelector()),
                (OPT_AWAY_DELAY, DEFAULT_AWAY_DELAY, _number(1, 120, 1, "min")),
                (OPT_AUTO_STOP, DEFAULT_AUTO_STOP, _number(1, 480, 1, "min")),
                (OPT_DAILY_REPORT_TIME, DEFAULT_DAILY_REPORT_TIME, TimeSelector()),
                (OPT_REMINDER_TIME, DEFAULT_REMINDER_TIME, TimeSelector()),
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
            f"{name}: {texts.get(HOLIDAY_LABELS.get(name, '')) or note.strip()}"
            for name, note in regional.items()
        )
        fields = {
            vol.Required(name, default=saved.get(name, holiday_default(name))): (
                BooleanSelector()
            )
            for name in regional
        }
        return self._form("holidays", fields, description_placeholders={"notes": notes})

    async def async_step_start_date(self, user_input=None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            day = date.fromisoformat(user_input["start_date"])
            if await self._saved(errors, self.runtime.set_start(day)):
                return self._done()
        base = self.runtime.data.balance_base or BalanceBase(self.runtime.today)
        suggested = user_input or {"start_date": base.start_date.isoformat()}
        fields = {vol.Required("start_date"): DateSelector()}
        return self._form("start_date", fields, errors, suggested)
