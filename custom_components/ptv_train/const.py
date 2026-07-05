"""Constants for the PTV Train Departures integration."""

DOMAIN = "ptv_train"

CONF_DEVID = "devid"
CONF_API_KEY = "api_key"
CONF_STOP_ID = "stop_id"
CONF_STOP_NAME = "stop_name"
CONF_TRACKED_ENTITY = "tracked_entity_id"

CONF_MAX_RESULTS = "max_results"
CONF_SCAN_INTERVAL = "scan_interval"
CONF_MAX_DISTANCE = "max_distance"

DEFAULT_MAX_RESULTS = 5
DEFAULT_SCAN_INTERVAL = 60  # seconds
DEFAULT_MAX_DISTANCE = 3000  # metres

# PTV route_type values
ROUTE_TYPE_TRAIN = 0

BASE_URL = "https://timetableapi.ptv.vic.gov.au"

ATTR_UPCOMING = "upcoming_departures"
ATTR_DISRUPTIONS = "disruptions"
ATTR_STOP_NAME = "stop_name"
ATTR_STOP_ID = "stop_id"
ATTR_DISTANCE = "distance_m"
ATTR_PLATFORM = "platform_number"
ATTR_DIRECTION = "direction_name"
ATTR_ROUTE = "route_name"
ATTR_AT_PLATFORM = "at_platform"
