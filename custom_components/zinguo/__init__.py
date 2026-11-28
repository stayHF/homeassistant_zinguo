"""Support for ZINGUO (Modernized for Home Assistant 2024+)."""
import logging
import asyncio
import voluptuous as vol
from datetime import timedelta

from homeassistant.const import (
    EVENT_HOMEASSISTANT_START,
    EVENT_HOMEASSISTANT_STOP,
    CONF_USERNAME,
    CONF_PASSWORD,
    ATTR_NAME,
    Platform,
)

from homeassistant.core import HomeAssistant, callback
import homeassistant.helpers.config_validation as cv
from homeassistant.helpers.dispatcher import async_dispatcher_send, async_dispatcher_connect
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.typing import ConfigType
from homeassistant.config_entries import ConfigEntry

from .const import (
    DOMAIN,
    ZINGUO_UPDATE_MANAGER,
    SERVICE_TOGGLE_ZINGUO_SWITCH,
    CONF_EVENT_ZINGUO_STATE_CHANGE,
    CONF_EVENT_ZINGUO_SENSOR,
    CONF_TEMPERATURE,
    CONF_WARMING_SWITCH_1,
    CONF_WARMING_SWITCH_2,
    CONF_WIND_SWITCH,
    CONF_LIGHT_SWITCH,
    CONF_VENTILATION_SWITCH,
    CONF_EVENT_ZINGUO_FORCE_UPDATE,
)
from .pyzinguo import ZinguoSwitchB2

_LOGGER = logging.getLogger(__name__)

# 轮询间隔（秒）
SCAN_INTERVAL = timedelta(seconds=60)

CONFIG_SCHEMA = vol.Schema(
    {
        DOMAIN: vol.Schema(
            {
                vol.Required(CONF_USERNAME): cv.string,
                vol.Required(CONF_PASSWORD): cv.string,
            }
        )
    },
    extra=vol.ALLOW_EXTRA,
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Set up the ZINGUO integration via YAML (Legacy)."""
    hass.data.setdefault(DOMAIN, {})
    
    if DOMAIN not in config:
        return True

    _LOGGER.warning("ZINGUO: YAML配置已废弃，建议在UI中删除并重新添加集成。")
    await _async_setup_zinguo(hass, config[DOMAIN])
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up ZINGUO from a config entry (UI)."""
    hass.data.setdefault(DOMAIN, {})
    await _async_setup_zinguo(hass, entry.data)
    
    await hass.config_entries.async_forward_entry_setups(entry, [Platform.SWITCH, Platform.SENSOR])
    
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, [Platform.SWITCH, Platform.SENSOR])
    if unload_ok:
        manager = hass.data.get(ZINGUO_UPDATE_MANAGER)
        if manager:
            await manager.async_stop_keep_alive()
    return unload_ok


async def _async_setup_zinguo(hass: HomeAssistant, conf: dict) -> None:
    """共享的初始化逻辑。"""
    manager = ZinguoUpdateManager(hass, conf)
    hass.data[ZINGUO_UPDATE_MANAGER] = manager

    @callback
    def start_zinguo_update_keep_alive(event) -> None:
        hass.async_create_task(manager.async_start_keep_alive())

    @callback
    def stop_zinguo_update_keep_alive(event) -> None:
        hass.async_create_task(manager.async_stop_keep_alive())

    async def async_toggle_zinguo_switch(call) -> None:
        await manager.async_toggle_switch(call.data.get(ATTR_NAME))
        
    async def async_turn_off_all(call) -> None:
        await manager.async_turn_off_all()

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_START, start_zinguo_update_keep_alive)
    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stop_zinguo_update_keep_alive)
    hass.services.async_register(
        DOMAIN, SERVICE_TOGGLE_ZINGUO_SWITCH, async_toggle_zinguo_switch
    )
    hass.services.async_register(
        DOMAIN, "turn_off_all", async_turn_off_all
    )


class ZinguoUpdateManager:
    """Manage the polling of Zinguo device state."""

    def __init__(self, hass: HomeAssistant, config: dict) -> None:
        self._hass = hass
        username = config.get(CONF_USERNAME) or config.get('username')
        password = config.get(CONF_PASSWORD) or config.get('password')
        
        self._zinguo_switch = ZinguoSwitchB2(username, password)
        self._unsub_interval = None
        
        # 修复缩进：统一用 4 个空格
        self._unsub_force_update = async_dispatcher_connect(
            self._hass, 
            CONF_EVENT_ZINGUO_FORCE_UPDATE, 
            self._async_force_update_handler
        )

    async def async_start_keep_alive(self) -> None:
        if self._unsub_interval is not None:
            return
        self._unsub_interval = async_track_time_interval(
            self._hass, self._async_zinguo_update, SCAN_INTERVAL
        )
        _LOGGER.debug("ZINGUO: polling started")

    async def async_stop_keep_alive(self) -> None:
        if self._unsub_interval is not None:
            self._unsub_interval()
            self._unsub_interval = None

        # 修复缩进：统一用 4 个空格
        if self._unsub_force_update is not None:
            self._unsub_force_update()
            self._unsub_force_update = None
            
        _LOGGER.debug("ZINGUO: polling stopped")

    async def async_toggle_switch(self, switch_name: str) -> None:
        await self._hass.async_add_executor_job(
            self._zinguo_switch.toggle_zinguo_switch, switch_name
        )
    
    async def _async_force_update_handler(self) -> None:
        _LOGGER.debug("ZINGUO: 收到强制更新信号，等待 2 秒后同步")
        await asyncio.sleep(1)
        
        await self._async_zinguo_update(None)
        _LOGGER.debug("ZINGUO: 强制更新执行完毕")
        
    async def async_turn_off_all(self) -> None:
        """调用底层的智能全关逻辑。"""
        success = await self._hass.async_add_executor_job(self._zinguo_switch.turn_off_all)
        
        if success:
            # 等 1 秒让继电器稳定，再去云端拉取真实状态
            await asyncio.sleep(1)
            await self._async_zinguo_update(None)

    async def _async_zinguo_update(self, now) -> None:
        success = await self._hass.async_add_executor_job(self._async_fetch_status)
        if not success:
            _LOGGER.warning("ZINGUO: 异步_async_fetch_status未执行成功")
            return

        event_msg = {}
        event_sensor_msg = {}

        # 1. 发送温度
        event_sensor_msg[CONF_TEMPERATURE] = self._zinguo_switch.temperatureState
        async_dispatcher_send(
            self._hass, CONF_EVENT_ZINGUO_SENSOR, event_sensor_msg
        )

        # 2. 强制发送所有 5 个开关的当前绝对状态
        event_msg[CONF_WARMING_SWITCH_1] = self._zinguo_switch.warmingSwitch1StateNew
        event_msg[CONF_WARMING_SWITCH_2] = self._zinguo_switch.warmingSwitch2StateNew
        event_msg[CONF_WIND_SWITCH] = self._zinguo_switch.windSwitchStateNew
        event_msg[CONF_LIGHT_SWITCH] = self._zinguo_switch.lightSwitchStateNew
        event_msg[CONF_VENTILATION_SWITCH] = self._zinguo_switch.ventilationSwitchStateNew
        
        async_dispatcher_send(
            self._hass, CONF_EVENT_ZINGUO_STATE_CHANGE, event_msg
        )

    def _async_fetch_status(self) -> bool:
        success = self._zinguo_switch.get_status()
        if not success:
            _LOGGER.warning("ZINGUO: _async_fetch_status 执行失败")
            return False
        
        self._zinguo_switch.get_state_change() 
        return True