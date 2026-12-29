"""One media player per AD-8 zone."""

from datetime import timedelta
import math

from homeassistant.components.media_player import (
    MediaPlayerDeviceClass, MediaPlayerEntity, MediaPlayerEntityFeature as Feature, MediaPlayerState,
)
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.event import async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.restore_state import ExtraStoredData, RestoreEntity

from .client import CommandRejected
from .const import DEFAULT_LOUDEST, DEFAULT_QUIETEST, DOMAIN, NO_DEFAULT, default_options

TRANSPORT = Feature.PLAY | Feature.PAUSE | Feature.STOP | Feature.NEXT_TRACK | Feature.PREVIOUS_TRACK


async def async_setup_entry(hass, entry, async_add_entities):
    options = {**default_options(), **entry.options}
    async_add_entities(
        AD8Zone(entry, zone, options) for zone, config in options["zones"].items() if config["enabled"]
    )


class ZoneMemory(ExtraStoredData):
    """Remember settings even while the zone is off."""

    def __init__(self, data):
        self.data = data

    def as_dict(self):
        return self.data


class AD8Zone(MediaPlayerEntity, RestoreEntity):
    """State comes from the amp's replies, checked every 30 seconds."""

    _attr_has_entity_name = True
    _attr_name = None
    _attr_should_poll = False
    _attr_device_class = MediaPlayerDeviceClass.SPEAKER

    def __init__(self, entry, zone, options):
        config = options["zones"][zone]
        self._entry_id = entry.entry_id
        self._client = entry.runtime_data
        self._zone = int(zone)
        self._volume_config = options["volume"]
        self._sources = {
            s: v for s, v in options["sources"].items() if v["name"] and s in config["sources"]
        }
        self._default = config["default"]
        self._power = False
        self._source = None
        self._raw = None  # the amp's own volume number
        self._muted = False
        self._attr_unique_id = f"{entry.entry_id}_{zone}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, self._attr_unique_id)},
            name=config["name"], manufacturer="RTI", model="AD-8 zone",
        )

    async def async_added_to_hass(self):
        await super().async_added_to_hass()
        if stored := await self.async_get_last_extra_data():
            data = stored.as_dict()
            self._power = data.get("power", False)
            self._source = data.get("source") if data.get("source") in self._sources else None
            self._raw = data.get("raw")
            self._muted = data.get("muted", False)

        self.async_on_remove(async_dispatcher_connect(
            self.hass, f"{DOMAIN}_{self._entry_id}", self.async_write_ha_state))
        players = [v["player"] for v in self._sources.values() if v["player"]]
        if players:
            @callback
            def _changed(event):
                self.async_write_ha_state()
            self.async_on_remove(async_track_state_change_event(self.hass, players, _changed))

        self.async_on_remove(async_track_time_interval(self.hass, self._poll, timedelta(seconds=30)))
        await self._poll()

    async def _poll(self, _now=None):
        try:
            await self._command("STA00")
        except HomeAssistantError:
            pass

    @property
    def extra_restore_state_data(self):
        return ZoneMemory({"power": self._power, "source": self._source,
                           "raw": self._raw, "muted": self._muted})

    # ----- volume range, which can differ by source -----
    def _limit_for(self, key, default):
        own = self._volume_config.get("sources", {}).get(self._source, {})
        return own.get(key, self._volume_config.get(key, default))

    @property
    def _quiet(self):
        return self._limit_for("quietest", DEFAULT_QUIETEST)

    @property
    def _loud(self):
        return self._limit_for("loudest", DEFAULT_LOUDEST)

    @property
    def volume_step(self):
        return 1 / (self._quiet - self._loud)

    # ----- linked source player -----
    @property
    def _linked_id(self):
        if self._power and self._source in self._sources:
            return self._sources[self._source]["player"]
        return None

    @property
    def _linked(self):
        return self.hass.states.get(self._linked_id) if self._linked_id else None

    def _linked_attr(self, name):
        return self._linked.attributes.get(name) if self._linked else None

    # ----- state -----
    @property
    def available(self):
        return self._client.available

    @property
    def state(self):
        if not self._power:
            return MediaPlayerState.OFF
        if self._linked and self._linked.state in ("playing", "paused", "buffering"):
            return MediaPlayerState(self._linked.state)
        return MediaPlayerState.ON

    @property
    def supported_features(self):
        features = Feature.TURN_ON | Feature.TURN_OFF | Feature.VOLUME_MUTE | Feature.VOLUME_STEP
        features |= Feature.VOLUME_SET
        if self._sources:
            features |= Feature.SELECT_SOURCE
        if linked := self._linked_attr("supported_features"):
            features |= Feature(linked) & TRANSPORT
        return features

    @property
    def source_list(self):
        return [v["name"] for v in self._sources.values()]

    @property
    def source(self):
        return self._sources[self._source]["name"] if self._source in self._sources else None

    @property
    def volume_level(self):
        if self._raw is None:
            return None
        level = (self._quiet - self._raw) / (self._quiet - self._loud)
        return min(1.0, max(0.0, level))

    @property
    def is_volume_muted(self):
        return self._muted

    @property
    def media_title(self):
        return self._linked_attr("media_title")

    @property
    def media_artist(self):
        return self._linked_attr("media_artist")

    @property
    def media_album_name(self):
        return self._linked_attr("media_album_name")

    @property
    def media_duration(self):
        return self._linked_attr("media_duration")

    @property
    def media_position(self):
        return self._linked_attr("media_position")

    @property
    def media_position_updated_at(self):
        return self._linked_attr("media_position_updated_at")

    @property
    def entity_picture(self):
        return self._linked_attr("entity_picture")

    # ----- commands -----
    async def _command(self, command):
        try:
            reply = await self._client.send(f"*ZN{self._zone:02d}{command}")
        except CommandRejected as err:
            raise HomeAssistantError(f"The AD-8 rejected {command}") from err
        except (OSError, TimeoutError) as err:
            self.async_write_ha_state()
            raise HomeAssistantError(f"Could not reach the AD-8 bridge: {err}") from err
        if reply:
            self._power, self._muted, source, raw = reply
            self._source = source if source in self._sources else None
            self._raw = raw
        self.async_write_ha_state()
        return reply

    async def _limit(self, reply):
        """Pull the volume back inside the allowed range."""
        if reply and reply[3] < self._loud:
            await self._command(f"VOL{self._loud:02d}")
        elif reply and reply[3] > self._quiet:
            await self._command(f"VOL{self._quiet:02d}")

    async def _select(self, number):
        """Selecting a source also turns the zone on."""
        reply = await self._command(f"SRC{int(number):02d}")
        if not reply:
            self._power, self._source = True, number
            self.async_write_ha_state()
        await self._limit(reply)

    async def async_turn_on(self):
        source = self._source if self._default == NO_DEFAULT else self._default
        if source not in self._sources:
            source = next(iter(self._sources), None)
        if source is None:
            raise HomeAssistantError("This zone has no named, allowed sources")
        await self._select(source)

    async def async_turn_off(self):
        if not await self._command("PWR00"):
            self._power = False
            self.async_write_ha_state()

    async def async_select_source(self, source):
        number = next((s for s, v in self._sources.items() if v["name"] == source), None)
        if number is None:
            raise HomeAssistantError(f"{source} is not allowed in this zone")
        await self._select(number)

    async def async_set_volume_level(self, volume):
        # Round toward quieter; the tiny offset absorbs floating point error.
        raw = math.ceil(self._quiet - volume * (self._quiet - self._loud) - 1e-6)
        if not await self._command(f"VOL{raw:02d}"):
            self._raw = raw
            self.async_write_ha_state()

    async def async_volume_up(self):
        await self._limit(await self._command("VOLUP"))

    async def async_volume_down(self):
        await self._limit(await self._command("VOLDN"))

    async def async_mute_volume(self, mute):
        if not await self._command("MUT01" if mute else "MUT00"):
            self._muted = mute
            self.async_write_ha_state()

    async def _forward(self, service):
        if not self._linked_id:
            raise HomeAssistantError("The current source has no linked player")
        await self.hass.services.async_call(
            "media_player", service, {"entity_id": self._linked_id},
            blocking=True, context=self._context)

    async def async_media_play(self):
        await self._forward("media_play")

    async def async_media_pause(self):
        await self._forward("media_pause")

    async def async_media_stop(self):
        await self._forward("media_stop")

    async def async_media_next_track(self):
        await self._forward("media_next_track")

    async def async_media_previous_track(self):
        await self._forward("media_previous_track")
