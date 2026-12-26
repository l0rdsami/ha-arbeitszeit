from datetime import timedelta

DOMAIN = "arbeitszeit"
SIGNAL_UPDATED = "arbeitszeit_updated"
UPDATE_INTERVAL_SECONDS = 60
HOLIDAY_API_URL = "https://feiertage-api.de/api/"
HOLIDAY_STATE = "BY"
HOLIDAY_REFRESH_DAYS = 7
HOLIDAY_CHECK_INTERVAL_HOURS = 24

SIGNAL_DETECTION = "arbeitszeit_detection_updated"
DETECTION_TICK_SECONDS = 60
LEARNER_SAVE_MINUTES = 30
DETECTION_LOG_MAX = 5000

OPT_AWAY_DELAY = "away_delay"
OPT_AUTO_STOP = "auto_stop"
OPT_NOTIFY_SCRIPT = "notify_script"
OPT_NOTIFY_PERSONS = "notify_persons"
OPT_NOTIFY = "notifications"
DEFAULT_AWAY_DELAY = 5
DEFAULT_AUTO_STOP = 60

DEFAULT_NOTIFY_SCRIPT = "script.notify_people"

OPT_DAILY_REPORT_TIME = "daily_report_time"
OPT_REMINDER_TIME = "reminder_time"
DEFAULT_DAILY_REPORT_TIME = "16:00:00"
DEFAULT_REMINDER_TIME = "10:00:00"
UNDO_KEPT = timedelta(hours=24)
