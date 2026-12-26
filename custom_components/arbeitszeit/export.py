import csv
import io
import re
import uuid
from calendar import monthrange
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

from aiohttp import web
from homeassistant.components.http import KEY_HASS, HomeAssistantView
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .const import DOMAIN
from .core.schedule import week_start
from .core.validation import ValidationError
from .texts import ABSENCE_LABELS, WEEKDAYS

if TYPE_CHECKING:
    from zoneinfo import ZoneInfo

    from homeassistant.core import HomeAssistant

    from .core.ledger import ExportDay
    from .runtime import Runtime

FOLDER = "arbeitszeit"
URL = f"/api/{DOMAIN}/export"
SIGNED_FOR = timedelta(seconds=60)
FILE = re.compile(r"arbeitszeit_\d{4}-\d{2}-\d{2}_\d{4}-\d{2}-\d{2}\.csv")
PERIODS = (
    "this_week",
    "last_week",
    "this_month",
    "last_month",
    "this_year",
    "last_year",
    "custom",
)
HEADER = (
    "Datum",
    "Wochentag",
    "Art",
    "Beginn",
    "Ende",
    "Pausen",
    "Soll",
    "Gearbeitet",
    "Büro",
    "Einsatz angerechnet",
    "Ist",
    "Differenz",
    "Korrektur",
    "Saldo",
    "Gebucht",
    "Abweichung",
)


def period_range(period: str, today: date) -> tuple[date, date]:
    week = week_start(today)
    month = today.replace(day=1)
    last_month = month - timedelta(days=1)
    match period:
        case "this_week":
            return week, week + timedelta(days=6)
        case "last_week":
            return week - timedelta(days=7), week - timedelta(days=1)
        case "this_month":
            return month, month.replace(day=monthrange(month.year, month.month)[1])
        case "last_month":
            return last_month.replace(day=1), last_month
        case "this_year":
            return date(today.year, 1, 1), date(today.year, 12, 31)
    return date(today.year - 1, 1, 1), date(today.year - 1, 12, 31)


def _hours(value: timedelta | None) -> str:
    if value is None:
        return ""
    return f"{round(value.total_seconds() / 3600, 2) + 0.0:.2f}".replace(".", ",")


def _clock(moment: datetime | None, day: date, tz: ZoneInfo) -> str:
    if moment is None:
        return ""
    local = moment.astimezone(tz)
    return "24:00" if local.date() > day else f"{local:%H:%M}"


def _row(entry: ExportDay, tz: ZoneInfo) -> list[str]:
    f = entry.figures
    if entry.holiday:
        kind = "Feiertag"
    else:
        kind = ABSENCE_LABELS[entry.absence] if entry.absence else ""
    return [
        f"{f.day:%d.%m.%Y}",
        WEEKDAYS[f.day.weekday()],
        kind,
        _clock(entry.begin, f.day, tz),
        _clock(entry.end, f.day, tz),
        _hours(entry.breaks),
        _hours(f.target),
        _hours(f.worked),
        _hours(f.office),
        _hours(f.credit),
        _hours(f.credited),
        "" if f.excluded else _hours(f.delta),
        _hours(entry.correction),
        _hours(entry.balance),
        _hours(f.booked),
        _hours(f.diff),
    ]


def _csv(days: list[ExportDay], tz: ZoneInfo) -> bytes:
    out = io.StringIO()
    writer = csv.writer(out, delimiter=";", lineterminator="\r\n")
    writer.writerow(HEADER)
    writer.writerows(_row(entry, tz) for entry in days)
    return out.getvalue().encode("utf-8-sig")


def media_folder(hass: HomeAssistant) -> Path | None:
    root = hass.config.media_dirs.get("local")
    return Path(root) / FOLDER if root else None


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.stem}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_bytes(data)
        temporary.replace(path)
    except OSError:
        temporary.unlink(missing_ok=True)
        raise


async def async_export(
    runtime: Runtime, period: str, first: date | None, last: date | None
) -> Path:
    if period == "custom":
        if first is None or last is None:
            raise ValidationError("export_range_missing")
        if first > last:
            raise ValidationError("export_from_after_to")
    else:
        first, last = period_range(period, runtime.today)
    ledger = runtime.ledger(dt_util.now())
    first, last = max(first, ledger.start_date), min(last, runtime.today)
    if first > last:
        raise ValidationError("export_no_days")
    folder = media_folder(runtime.hass)
    if folder is None:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="export_no_media_folder"
        )
    path = folder / f"arbeitszeit_{first}_{last}.csv"
    data = _csv(ledger.export_days(first, last), runtime.tz)
    try:
        await runtime.hass.async_add_executor_job(_write, path, data)
    except OSError as err:
        raise HomeAssistantError(
            translation_domain=DOMAIN, translation_key="export_write_failed"
        ) from err
    return path


class ExportView(HomeAssistantView):
    url = f"{URL}/{{name}}"
    name = f"api:{DOMAIN}:export"

    async def get(self, request: web.Request, name: str) -> web.Response:
        hass = request.app[KEY_HASS]
        folder = media_folder(hass)
        if folder is None or not FILE.fullmatch(name):
            raise web.HTTPNotFound
        try:
            data = await hass.async_add_executor_job((folder / name).read_bytes)
        except OSError as err:
            raise web.HTTPNotFound from err
        return web.Response(
            body=data,
            content_type="text/csv",
            headers={
                "Content-Disposition": f'attachment; filename="{name}"',
                "Cache-Control": "no-store",
            },
        )


def async_register_view(hass: HomeAssistant) -> None:
    if getattr(hass, "http", None) is not None:
        hass.http.register_view(ExportView)
