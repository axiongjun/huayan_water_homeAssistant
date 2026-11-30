"""配置流程。"""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .const import CONF_CUST_NO, DOMAIN, NAME
from .coordinator import HuayanApiError, _fetch_summary

_LOGGER = logging.getLogger(__name__)

STEP_USER_DATA_SCHEMA = vol.Schema({vol.Required(CONF_CUST_NO): str})


class HuayanWaterConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """处理用户配置。"""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            cust_no = str(user_input[CONF_CUST_NO]).strip()
            if not cust_no.isdigit() or not 6 <= len(cust_no) <= 12:
                errors[CONF_CUST_NO] = "invalid_cust_no"
            else:
                await self.async_set_unique_id(cust_no)
                self._abort_if_unique_id_configured()

                try:
                    await _fetch_summary(async_get_clientsession(self.hass), cust_no)
                except HuayanApiError:
                    errors["base"] = "cannot_connect"
                except Exception:  # noqa: BLE001
                    _LOGGER.exception("验证户号 %s 时发生未知错误", cust_no)
                    errors["base"] = "unknown"
                else:
                    return self.async_create_entry(
                        title=f"{NAME} {cust_no}",
                        data={CONF_CUST_NO: cust_no},
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=STEP_USER_DATA_SCHEMA,
            errors=errors,
        )
