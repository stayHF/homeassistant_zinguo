#const for zinguo


CONF_EVENT_ZINGUO_STATE_CHANGE = 'zinguo_state_change'
CONF_EVENT_ZINGUO_SENSOR = 'zinguo_sensor'
CONF_ON = 1
CONF_OFF = 2
CONF_WARMING_SWITCH_1 = 'warmingSwitch1'
CONF_WARMING_SWITCH_2 = 'warmingSwitch2'
CONF_WIND_SWITCH = 'windSwitch'
CONF_LIGHT_SWITCH = 'lightSwitch'
CONF_VENTILATION_SWITCH = 'ventilationSwitch'
CONF_TEMPERATURE = 'temperature'
CONF_EVENT_ZINGUO_FORCE_UPDATE = 'zinguo_force_update'

SERVICE_TOGGLE_ZINGUO_SWITCH = 'toggleZinguoSwitch'

ZINGUO_UPDATE_MANAGER = 'ZINGUO_UPDATE_MNG'

DOMAIN = 'zinguo'

BASE_URL = "https://iot.zinguo.com/api/v1"
BASE_HEADERS = {
    "User-Agent": "%E5%B3%A5%E6%9E%9C%E6%99%BA%E8%83%BD/2 CFNetwork/3896.200.61 Darwin/27.2.0",
    "Content-Type": "application/json; charset=utf-8",
    "Connection": "keep-alive",
    "Accept": "*/*",
    "Accept-Language": "zh-cn",
    "Accept-Encoding": "gzip, deflate, br",
}
