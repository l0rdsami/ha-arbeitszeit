"""Constants for the Arbeitszeit integration."""

DOMAIN = "arbeitszeit"
SIGNAL_UPDATED = "arbeitszeit_updated"
UPDATE_INTERVAL_SECONDS = 60
HOLIDAY_API_URL = "https://feiertage-api.de/api/"
HOLIDAY_STATE = "BY"  # Bavaria; the regional days can be switched in the options
HOLIDAY_REFRESH_DAYS = 7
HOLIDAY_CHECK_INTERVAL_HOURS = 24
