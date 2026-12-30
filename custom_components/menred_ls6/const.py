"""Constants for Menred LS6.2."""
DOMAIN = "menred_ls6"

CONF_FRAMING = "framing"
CONF_CONTROLLERS = "controllers"
CONF_SLAVE = "slave"
CONF_NAME = "name"
CONF_ROOMS = "rooms"  # {"<loop 1..6>": "<room name>"}

DEFAULT_PORT = 502
CONF_SCAN_INTERVAL = "scan_interval"
DEFAULT_SCAN_INTERVAL = 60  # seconds
CLOCK_CHECK_HOUR = 3
CLOCK_RETRIES = 6  # extra attempts after a failed daily check
CLOCK_RETRY_DELAY = 600  # seconds between attempts
