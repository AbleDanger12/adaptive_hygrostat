"""Support for adaptive hygrostat units."""
import collections
from datetime import datetime, timedelta
import logging

import voluptuous as vol

from homeassistant.components.binary_sensor import (
    PLATFORM_SCHEMA,
    BinarySensorEntity,
)
from homeassistant.const import (
    CONF_NAME,
    CONF_UNIQUE_ID,
    STATE_ON,
    STATE_UNKNOWN,
)
from homeassistant.core import callback
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.event import async_track_time_interval

from .const import (
    CONF_ATTRIBUTE,
    CONF_DELTA_TRIGGER,
    CONF_MAX_ON_TIME,
    CONF_MIN_HUMIDITY,
    CONF_MIN_ON_TIME,
    CONF_REFERENCE_SENSOR,
    CONF_SAMPLE_DURATION,
    CONF_SAMPLE_INTERVAL,
    CONF_SENSOR,
    CONF_TARGET_OFFSET,
    DEFAULT_DELTA_TRIGGER,
    DEFAULT_MIN_HUMIDITY,
    DEFAULT_TARGET_OFFSET,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)

DEPENDENCIES = ["sensor"]

DEFAULT_NAME = "Adaptive Hygrostat"
DEFAULT_MIN_ON_TIME = timedelta(seconds=0)
DEFAULT_MAX_ON_TIME = timedelta(seconds=7200)
DEFAULT_SAMPLE_INTERVAL = timedelta(minutes=5)
DEFAULT_SAMPLE_DURATION = timedelta(minutes=15)

ATTR_NUMBER_OF_SAMPLES = "number_of_samples"
ATTR_LOWEST_SAMPLE = "lowest_sample"
ATTR_TARGET = "target"
ATTR_MIN_ON_TIMER = "min_on_timer"
ATTR_MAX_ON_TIMER = "max_on_timer"
ATTR_MIN_HUMIDITY = "min_humidity"
ATTR_REFERENCE_SENSOR = "reference_sensor"

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Required(CONF_NAME): cv.string,
        vol.Required(CONF_SENSOR): cv.entity_id,
        vol.Optional(CONF_ATTRIBUTE): cv.string,
        vol.Optional(CONF_REFERENCE_SENSOR): cv.entity_id,
        vol.Optional(CONF_DELTA_TRIGGER, default=DEFAULT_DELTA_TRIGGER): vol.Coerce(float),
        vol.Optional(CONF_TARGET_OFFSET, default=DEFAULT_TARGET_OFFSET): vol.Coerce(float),
        vol.Optional(CONF_MIN_ON_TIME, default=DEFAULT_MIN_ON_TIME): cv.time_period,
        vol.Optional(CONF_MAX_ON_TIME, default=DEFAULT_MAX_ON_TIME): cv.time_period,
        vol.Optional(CONF_SAMPLE_INTERVAL, default=DEFAULT_SAMPLE_INTERVAL): cv.time_period,
        vol.Optional(CONF_SAMPLE_DURATION, default=DEFAULT_SAMPLE_DURATION): cv.time_period,
        vol.Optional(CONF_MIN_HUMIDITY, default=DEFAULT_MIN_HUMIDITY): vol.Coerce(float),
        vol.Optional(CONF_UNIQUE_ID): cv.string,
    }
)


async def async_setup_platform(hass, config, async_add_entities, discovery_info=None):
    """Set up the Adaptive Hygrostat platform."""
    name = config.get(CONF_NAME)
    sensor_id = config.get(CONF_SENSOR)
    sensor_attribute = config.get(CONF_ATTRIBUTE)
    reference_sensor = config.get(CONF_REFERENCE_SENSOR)
    delta_trigger = config.get(CONF_DELTA_TRIGGER)
    target_offset = config.get(CONF_TARGET_OFFSET)
    min_on_time = config.get(CONF_MIN_ON_TIME)
    max_on_time = config.get(CONF_MAX_ON_TIME)
    sample_interval = config.get(CONF_SAMPLE_INTERVAL)
    sample_duration = config.get(CONF_SAMPLE_DURATION)
    min_humidity = config.get(CONF_MIN_HUMIDITY)
    unique_id = config.get(CONF_UNIQUE_ID)

    async_add_entities(
        [
            AdaptiveHygrostat(
                hass,
                name,
                sensor_id,
                sensor_attribute,
                reference_sensor,
                delta_trigger,
                target_offset,
                min_on_time,
                max_on_time,
                sample_interval,
                sample_duration,
                min_humidity,
                unique_id,
            )
        ]
    )


class AdaptiveHygrostat(BinarySensorEntity):
    """Representation of an Adaptive Hygrostat device."""

    def __init__(
        self,
        hass,
        name,
        sensor_id,
        sensor_attribute,
        reference_sensor,
        delta_trigger,
        target_offset,
        min_on_time,
        max_on_time,
        sample_interval,
        sample_duration,
        min_humidity,
        unique_id,
    ):
        """Initialize the hygrostat."""
        self.hass = hass
        self._name = name
        self.sensor_id = sensor_id
        self.sensor_attribute = sensor_attribute
        self.reference_sensor = reference_sensor
        self.delta_trigger = delta_trigger
        self.target_offset = target_offset
        self.min_on_time = min_on_time
        self.max_on_time = max_on_time
        self.min_humidity = min_humidity
        self._unique_id = unique_id

        self.sensor_humidity = None
        self.reference_humidity = None
        self.target = None
        
        sample_size = max(1, int(sample_duration / sample_interval))
        self.samples = collections.deque([], sample_size)
        self.min_on_timer = None
        self.max_on_timer = None

        self._state = False
        self._icon = "mdi:water-percent"

        self._async_update()
        async_track_time_interval(hass, self._async_update, sample_interval)

    @callback
    def _async_update(self, now=None):
        """Update the state of the hygrostat."""
        try:
            self.update_humidity()
        except ValueError as ex:
            _LOGGER.warning(ex)
            return

        if self.min_on_timer and self.min_on_timer > datetime.now():
            return

        if self.target is not None and self.get_comparison_value() <= self.target:
            self.set_off()
            return

        if self.max_on_timer and self.max_on_timer < datetime.now():
            self.set_off()
            return

        if self.sensor_humidity < self.min_humidity:
            return

        if self.calc_delta() >= self.delta_trigger:
            self.set_on()

    def update_humidity(self):
        """Update local humidity state from source sensors."""
        sensor = self.hass.states.get(self.sensor_id)
        if sensor is None:
            raise ValueError(f"Unknown humidity sensor '{self.sensor_id}'")
        if sensor.state == STATE_UNKNOWN:
            raise ValueError(f"Humidity sensor '{self.sensor_id}' has state '{STATE_UNKNOWN}'")

        try:
            if self.sensor_attribute:
                self.sensor_humidity = float(sensor.attributes[self.sensor_attribute])
            else:
                self.sensor_humidity = float(sensor.state)
        except (ValueError, KeyError, TypeError):
            raise ValueError(f"Unable to update humidity from sensor '{self.sensor_id}' with value '{sensor.state}'")

        self.reference_humidity = 0.0
        if self.reference_sensor:
            ref_sensor = self.hass.states.get(self.reference_sensor)
            if ref_sensor is not None and ref_sensor.state not in (STATE_UNKNOWN, "unavailable"):
                try:
                    self.reference_humidity = float(ref_sensor.state)
                except (ValueError, TypeError):
                    _LOGGER.warning("Unable to parse reference sensor state '%s'", ref_sensor.state)

        self.add_sample(self.get_comparison_value())

    def get_comparison_value(self):
        """Get the value used for history and baseline comparison."""
        return self.sensor_humidity - self.reference_humidity

    def add_sample(self, value):
        """Add given sample to sample shift register."""
        self.samples.append(value)

    def calc_delta(self):
        """Calculate the humidity delta."""
        lowest_sample = self.get_lowest_sample()
        if lowest_sample is None:
            return 0.0
        return self.get_comparison_value() - lowest_sample

    def get_lowest_sample(self):
        """Return the lowest humidity sample."""
        try:
            return min(self.samples)
        except ValueError:
            return None

    def set_dehumidification_target(self):
        """Setting dehumidification target to lowest sample + offset."""
        lowest_sample = self.get_lowest_sample()
        if lowest_sample is not None and self.target is None:
            self.target = lowest_sample + self.target_offset

    def reset_dehumidification_target(self):
        """Unsetting dehumidification target."""
        self.target = None

    def set_state(self, state):
        """Setting hygrostat sensor to given state."""
        if self._state is not state:
            self._state = state
            self.async_write_ha_state()

    def set_min_on_timer(self):
        """Setting min on timer."""
        if self.min_on_timer is None:
            self.min_on_timer = datetime.now() + self.min_on_time

    def reset_min_on_timer(self):
        """Unsetting min on timer."""
        self.min_on_timer = None

    def set_max_on_timer(self):
        """Setting max on timer."""
        if self.max_on_timer is None:
            self.max_on_timer = datetime.now() + self.max_on_time

    def reset_max_on_timer(self):
        """Unsetting max on timer."""
        self.max_on_timer = None

    def set_on(self):
        """Setting hygrostat to on."""
        self.set_state(True)
        self.set_dehumidification_target()
        self.set_min_on_timer()
        self.set_max_on_timer()

    def set_off(self):
        """Setting hygrostat to off."""
        self.set_state(False)
        self.reset_dehumidification_target()
        self.reset_min_on_timer()
        self.reset_max_on_timer()

    @property
    def name(self):
        """Return the name of the sensor."""
        return self._name

    @property
    def icon(self):
        """Icon to use in the frontend, if any."""
        return self._icon

    @property
    def is_on(self):
        """Return the state of the device."""
        return self._state

    @property
    def extra_state_attributes(self):
        """Return the attributes of the entity."""
        return {
            ATTR_NUMBER_OF_SAMPLES: len(self.samples),
            ATTR_LOWEST_SAMPLE: self.get_lowest_sample(),
            ATTR_TARGET: self.target,
            ATTR_MIN_ON_TIMER: self.min_on_timer.isoformat() if self.min_on_timer else None,
            ATTR_MAX_ON_TIMER: self.max_on_timer.isoformat() if self.max_on_timer else None,
            ATTR_MIN_HUMIDITY: self.min_humidity,
            ATTR_REFERENCE_SENSOR: self.reference_sensor,
        }

    @property
    def unique_id(self):
        """Return the unique id of this hygrostat."""
        return self._unique_id
