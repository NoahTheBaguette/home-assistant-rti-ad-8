"""RTI AD-8 audio distribution system."""

from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_track_time_interval

from .client import AD8Client
from .const import DOMAIN, default_options

PLATFORMS = [Platform.MEDIA_PLAYER]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    client = AD8Client(entry.data[CONF_HOST], entry.data[CONF_PORT])
    if not await client.ping():
        raise ConfigEntryNotReady(f"Cannot reach {client.host}:{client.port}")
    entry.runtime_data = client

    # Remove devices for zones that have been turned off in the options.
    options = {**default_options(), **entry.options}
    registry = dr.async_get(hass)
    for zone, config in options["zones"].items():
        if not config["enabled"]:
            device = registry.async_get_device(identifiers={(DOMAIN, f"{entry.entry_id}_{zone}")})
            if device:
                registry.async_remove_device(device.id)

    async def _check(_now):
        await client.ping()
        async_dispatcher_send(hass, f"{DOMAIN}_{entry.entry_id}")

    entry.async_on_unload(async_track_time_interval(hass, _check, timedelta(seconds=60)))
    entry.async_on_unload(entry.add_update_listener(_reload))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _reload(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
