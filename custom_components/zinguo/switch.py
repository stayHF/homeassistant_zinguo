"""Zinguo platform for switches."""
import logging
from typing import Any

import voluptuous as vol

from homeassistant.components.switch import SwitchEntity, PLATFORM_SCHEMA
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_connect, async_dispatcher_send  # 【修复1】补全导入
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType
from homeassistant.config_entries import ConfigEntry

from .const import (
    DOMAIN,
    CONF_WARMING_SWITCH_1,
    CONF_WARMING_SWITCH_2,
    CONF_WIND_SWITCH,
    CONF_LIGHT_SWITCH,
    CONF_VENTILATION_SWITCH,
    CONF_EVENT_ZINGUO_STATE_CHANGE,
    CONF_EVENT_ZINGUO_FORCE_UPDATE,
    SERVICE_TOGGLE_ZINGUO_SWITCH,
    CONF_ON,
    CONF_OFF,
)

_LOGGER = logging.getLogger(__name__)

DEVICE_TYPES = [
    CONF_WARMING_SWITCH_1,
    CONF_WARMING_SWITCH_2,
    CONF_WIND_SWITCH,
    CONF_LIGHT_SWITCH,
    CONF_VENTILATION_SWITCH,
]

DEFAULT_NAMES = {
    CONF_WARMING_SWITCH_1: "制暖1",
    CONF_WARMING_SWITCH_2: "制暖2",
    CONF_WIND_SWITCH: "吹风",
    CONF_LIGHT_SWITCH: "照明",
    CONF_VENTILATION_SWITCH: "排气",
}

PLATFORM_SCHEMA = PLATFORM_SCHEMA.extend(
    {
        vol.Optional(CONF_WARMING_SWITCH_1): cv.string,
        vol.Optional(CONF_WARMING_SWITCH_2): cv.string,
        vol.Optional(CONF_WIND_SWITCH): cv.string,
        vol.Optional(CONF_LIGHT_SWITCH): cv.string,
        vol.Optional(CONF_VENTILATION_SWITCH): cv.string,
    }
)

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
    """Set up the Zinguo switches asynchronously."""
    entities = []
    for dev_type in DEVICE_TYPES:
        name = config.get(dev_type) or DEFAULT_NAMES.get(dev_type)
        entities.append(ZinguoSwitch(hass, name, dev_type))

    async_add_entities(entities)


class ZinguoSwitch(SwitchEntity):
    """Representation of a Zinguo switch."""

    _attr_should_poll = False

    def __init__(self, hass: HomeAssistant, name: str, dev_type: str) -> None:
        self._hass = hass
        self._attr_name = name
        self._type = dev_type
        self._attr_is_on = False
        self._attr_unique_id = f"zinguo_{dev_type}"
        
        # 修复缩进：统一改为 4 个空格
        self._attr_device_info = DeviceInfo(
            identifiers={("zinguo", "bath_heater")},
            name="峥果浴霸",
            manufacturer="峥果",
            model="智能浴霸开关",
        )

        self.async_on_remove(
            async_dispatcher_connect(
                hass,
                CONF_EVENT_ZINGUO_STATE_CHANGE,
                self._handle_event,
            )
        )

    @callback
    def _handle_event(self, event_data: dict[str, Any]) -> None:
        if self._type not in event_data:
            return

        new_state = event_data[self._type]
        if new_state == CONF_ON:
            self._attr_is_on = True
            self.async_write_ha_state()
        elif new_state == CONF_OFF:
            self._attr_is_on = False
            self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        if not self.is_on:
            await self._hass.services.async_call(
                DOMAIN, SERVICE_TOGGLE_ZINGUO_SWITCH, {"name": self._type}, blocking=True
            )
            self._attr_is_on = True
            self.async_write_ha_state()
            
            # 发出信号，触发强制更新
            async_dispatcher_send(self._hass, CONF_EVENT_ZINGUO_FORCE_UPDATE)

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self.is_on:
            await self._hass.services.async_call(
                DOMAIN, SERVICE_TOGGLE_ZINGUO_SWITCH, {"name": self._type}, blocking=True
            )
                
            self._attr_is_on = False
            self.async_write_ha_state()
            # 发出信号，触发强制更新
            async_dispatcher_send(self._hass, CONF_EVENT_ZINGUO_FORCE_UPDATE)