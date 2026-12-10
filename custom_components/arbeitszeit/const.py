"""Constants for the Arbeitszeit integration."""

DOMAIN = "arbeitszeit"
SIGNAL_UPDATED = "arbeitszeit_updated"
UPDATE_INTERVAL_SECONDS = 60
HOLIDAY_API_URL = "https://feiertage-api.de/api/"
HOLIDAY_STATE = "BY"  # Bavaria; the regional days can be switched in the options
HOLIDAY_REFRESH_DAYS = 7
HOLIDAY_CHECK_INTERVAL_HOURS = 24

SIGNAL_DETECTION = "arbeitszeit_detection_updated"
DETECTION_TICK_SECONDS = 60  # evaluation without a new reading; one learner sample
LEARNER_SAVE_MINUTES = 30  # the learner file is written at most this often
DETECTION_LOG_MAX = 5000  # entries kept in memory (the store keeps 30 days)

# options (all optional): the sensors are listed in `config_flow.SENSORS`
OPT_MODE = "detection_mode"  # "shadow" (default, permanent) | "live"
OPT_AWAY_DELAY = "away_delay"  # minutes until „weg“ turns into the question
OPT_AUTO_STOP = "auto_stop"  # minutes until an unanswered question stops
OPT_NOTIFY_TARGETS = "notify_targets"  # until 0.11: notify service names (migrated)
OPT_NOTIFY_SCRIPT = "notify_script"  # script entity every notification goes through
OPT_NOTIFY_PERSONS = "notify_persons"  # person entities handed to that script
OPT_NOTIFY = "notifications"  # on by default once a script is set
OPT_FORM = "correction_form"  # script entity behind „Korrigieren“ (optional)
DEFAULT_AWAY_DELAY = 5
DEFAULT_AUTO_STOP = 60

DEFAULT_NOTIFY_SCRIPT = "script.notify_people"
