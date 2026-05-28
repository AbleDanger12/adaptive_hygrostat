"""Constants for the Adaptive Hygrostat integration."""

DOMAIN = "adaptive_hygrostat"

# Configuration options
CONF_SENSOR = "sensor"
CONF_ATTRIBUTE = "attribute"
CONF_DELTA_TRIGGER = "delta_trigger"
CONF_TARGET_OFFSET = "target_offset"
CONF_MIN_ON_TIME = "min_on_time"
CONF_MAX_ON_TIME = "max_on_time"
CONF_SAMPLE_INTERVAL = "sample_interval"
CONF_SAMPLE_DURATION = "sample_duration"
CONF_MIN_HUMIDITY = "min_humidity"
CONF_REFERENCE_SENSOR = "reference_sensor"

# Default values
DEFAULT_DELTA_TRIGGER = 3.0
DEFAULT_TARGET_OFFSET = 3.0
DEFAULT_MIN_HUMIDITY = 0.0
