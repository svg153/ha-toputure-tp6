"""Config flow and options flow for Toputure TP6 treadmills."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components.bluetooth import (
    BluetoothServiceInfoBleak,
    async_ble_device_from_address,
    async_discovered_service_info,
)
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_ADDRESS
from homeassistant.core import callback
from homeassistant.helpers import selector

from ._vendor.fitshow_treadmill.const import FITSHOW_SERVICES, FTMS_SERVICE
from .const import (
    CONF_STRIDE_LENGTH,
    CONF_WEIGHT,
    DEFAULT_STRIDE_LENGTH,
    DEFAULT_WEIGHT,
    DOMAIN,
    FITSHOW_NAME_PREFIXES,
)

SCAN_AGAIN = "__scan_again__"


def is_supported(info: BluetoothServiceInfoBleak) -> bool:
    """Return True when the advertisement looks like FTMS or FitShow."""
    uuids = set(info.service_uuids or ())
    if FTMS_SERVICE in uuids or FTMS_SERVICE in (info.service_data or {}):
        return True
    if any(uuid in uuids for uuid in FITSHOW_SERVICES):
        return True
    name = (info.name or "").upper()
    return name.startswith(tuple(prefix.upper() for prefix in FITSHOW_NAME_PREFIXES))


def _display_name(info: BluetoothServiceInfoBleak) -> str:
    device = info.device
    return (
        info.name
        or getattr(device, "name", None)
        or getattr(device, "local_name", None)
        or info.address
    )


class ToputureTp6ConfigFlow(ConfigFlow, domain=DOMAIN):
    """Discover, pick and configure a Toputure TP6."""

    VERSION = 1

    def __init__(self) -> None:
        self._pending_info: BluetoothServiceInfoBleak | None = None
        self._visible: dict[str, BluetoothServiceInfoBleak] = {}

    async def async_step_bluetooth(
        self, discovery_info: BluetoothServiceInfoBleak
    ) -> ConfigFlowResult:
        await self.async_set_unique_id(discovery_info.address)
        self._abort_if_unique_id_configured()
        if not is_supported(discovery_info):
            return self.async_abort(reason="not_supported")
        self._pending_info = discovery_info
        self.context["title_placeholders"] = {"name": _display_name(discovery_info)}
        return await self.async_step_bluetooth_confirm()

    async def async_step_bluetooth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if self._pending_info is None:
            return self.async_abort(reason="not_supported")
        if user_input is not None:
            return self.async_create_entry(
                title=_display_name(self._pending_info),
                data={CONF_ADDRESS: self._pending_info.address},
            )
        self._set_confirm_only()
        return self.async_show_form(
            step_id="bluetooth_confirm",
            description_placeholders={"name": _display_name(self._pending_info)},
        )

    def _scan_candidates(self) -> tuple[dict[str, str], dict[str, str]]:
        already_added = set(self._async_current_ids(include_ignore=False))
        recognised: dict[str, str] = {}
        unknown: dict[str, str] = {}
        self._visible = {}
        for info in async_discovered_service_info(self.hass, connectable=False):
            if info.address in already_added:
                continue
            label = f"{_display_name(info)} ({info.address})"
            if (
                async_ble_device_from_address(self.hass, info.address, connectable=True)
                is None
            ):
                label += " — no connectable scanner"
            self._visible[info.address] = info
            if is_supported(info):
                recognised[info.address] = label
            elif info.name and info.name != info.address.replace(":", "-"):
                unknown[info.address] = f"{label} — unknown model"
        ordered_unknown = dict(
            sorted(unknown.items(), key=lambda item: item[1].lower())
        )
        return recognised, ordered_unknown

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            chosen = user_input[CONF_ADDRESS]
            if chosen != SCAN_AGAIN and chosen in self._visible:
                info = self._visible[chosen]
                await self.async_set_unique_id(chosen, raise_on_progress=False)
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=_display_name(info),
                    data={CONF_ADDRESS: chosen},
                )

        recognised, unknown = self._scan_candidates()
        choices: dict[str, str] = {SCAN_AGAIN: "↻ Scan again"}
        choices.update(recognised)
        choices.update(unknown)
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_ADDRESS,
                        default=next(iter(recognised), SCAN_AGAIN),
                    ): vol.In(choices)
                }
            ),
            errors={} if self._visible else {"base": "no_devices_found"},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: Any) -> OptionsFlow:
        return ToputureTp6OptionsFlow()


class ToputureTp6OptionsFlow(OptionsFlow):
    """Edit stride length and body weight."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        current = self.config_entry.options
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_STRIDE_LENGTH,
                        default=current.get(CONF_STRIDE_LENGTH, DEFAULT_STRIDE_LENGTH),
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=0.3,
                            max=1.5,
                            step=0.01,
                            unit_of_measurement="m",
                            mode=selector.NumberSelectorMode.BOX,
                        )
                    ),
                    vol.Required(
                        CONF_WEIGHT,
                        default=current.get(CONF_WEIGHT, DEFAULT_WEIGHT),
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=30,
                            max=200,
                            step=1,
                            unit_of_measurement="kg",
                            mode=selector.NumberSelectorMode.BOX,
                        )
                    ),
                }
            ),
        )
