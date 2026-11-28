"""Config flow for Zinguo integration."""
import logging
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_USERNAME, CONF_PASSWORD
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_USERNAME): str,
        vol.Required(CONF_PASSWORD): str,
    }
)

class ZinguoConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Zinguo."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}
        
        if user_input is not None:
            # 可以在这里增加验证账号密码的逻辑，由于是云端接口且是同步的，
            # 为了UI流畅，我们可以先直接保存，在集成启动时再去登录。
            # 如果想严格验证，可使用 await self.hass.async_add_executor_job(...) 测试登录
            
            # 使用用户名作为唯一ID，避免重复添加
            await self.async_set_unique_id(user_input[CONF_USERNAME])
            self._abort_if_unique_id_configured()

            return self.async_create_entry(
                title="Zinguo", 
                data=user_input
            )

        return self.async_show_form(
            step_id="user", 
            data_schema=STEP_USER_DATA_SCHEMA, 
            errors=errors
        )