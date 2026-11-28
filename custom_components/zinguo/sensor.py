"""Zinguo platform for sensors."""
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.sensor import (
    SensorEntity,
    SensorDeviceClass,
    SensorStateClass,
    PLATFORM_SCHEMA,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.config_entries import ConfigEntry # 【新增】

from .const import (
    CONF_TEMPERATURE,
    CONF_EVENT_ZINGUO_SENSOR,
)

_LOGGER = logging.getLogger(__name__)

DEVICE_TYPES = [CONF_TEMPERATURE]

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Optional(CONF_TEMPERATURE): cv.string,
    }
)

# 【新增】UI 入口
async def async_setup_entry(
    hass: HomeAssistant, 
    config_entry: ConfigEntry, 
    async_add_entities: AddEntitiesCallback
) -> None:
    await async_setup_platform(hass, config_entry.data, async_add_entities)

async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up the Zinguo sensors asynchronously."""
    entities = []
    for dev_type in DEVICE_TYPES:
        name = config.get(dev_type) or "洗手间温度"
        entities.append(ZinguoSensor(hass, name, dev_type))

    async_add_entities(entities)


class ZinguoSensor(SensorEntity):
    """Representation of a Zinguo temperature sensor."""

    _attr_should_poll = False
    _attr_device_class = SensorDeviceClass.TEMPERATURE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_native_unit_of_measurement = UnitOfTemperature.CELSIUS

    def __init__(self, hass: HomeAssistant, name: str, dev_type: str) -> None:
        self._hass = hass
        self._attr_name = name
        self._type = dev_type
        self._attr_native_value = None
        self._attr_unique_id = f"zinguo_{dev_type}"
        
        # 新增：将所有开关归入同一个设备
        self._attr_device_info = DeviceInfo(
        	identifiers={("zinguo", "bath_heater")},
        	name="峥果浴霸",
        	manufacturer="峥果",
        	model="智能浴霸开关",
        )

        self.async_on_remove(
            async_dispatcher_connect(
                hass,
                CONF_EVENT_ZINGUO_SENSOR,
                self._handle_event,
            )
        )

    @callback
    def _handle_event(self, event_data: dict[str, Any]) -> None:
        if self._type not in event_data:
            return

        value = event_data[self._type]
        try:
            self._attr_native_value = float(value)
        except (TypeError, ValueError):
            self._attr_native_value = value

        self.async_write_ha_state()