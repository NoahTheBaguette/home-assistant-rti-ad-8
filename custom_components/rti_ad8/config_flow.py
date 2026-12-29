"""Setup and options screens."""

from copy import deepcopy

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import selector

from .client import AD8Client
from .const import (
    DEFAULT_PORT, DOMAIN, NO_DEFAULT, SOURCES,
    ZONES, default_options,
)


class AD8Steps:
    """Forms shared by first-time setup and the Configure menu."""

    _options = None
    _zone = "1"
    _show_volume = True

    async def async_step_sources(self, user_input=None):
        errors = {}
        sources = self._options["sources"]
        if user_input is not None:
            new = {
                s: {"name": user_input.get(f"source_{s}_name", "").strip(),
                    "player": user_input.get(f"source_{s}_player")}
                for s in SOURCES
            }
            names = [v["name"].casefold() for v in new.values() if v["name"]]
            registry = er.async_get(self.hass)
            if len(names) != len(set(names)):
                errors["base"] = "duplicate_names"
            elif any(
                (item := registry.async_get(v["player"])) and item.platform == DOMAIN
                for v in new.values() if v["player"]
            ):
                errors["base"] = "linked_zone"
            else:
                self._options["sources"] = new
                return await self._after_sources()
            sources = new

        fields = {}
        for s in SOURCES:
            fields[vol.Optional(f"source_{s}_name", description={"suggested_value": sources[s]["name"]})] = str
            fields[vol.Optional(f"source_{s}_player", description={"suggested_value": sources[s]["player"]})] = (
                selector.EntitySelector(selector.EntitySelectorConfig(domain="media_player"))
            )
        return self.async_show_form(step_id="sources", data_schema=vol.Schema(fields), errors=errors)

    async def async_step_zone(self, user_input=None):
        errors = {}
        zone = self._options["zones"][self._zone]
        named = {s: v["name"] for s, v in self._options["sources"].items() if v["name"]}
        if user_input is not None:
            if user_input["default"] != NO_DEFAULT and user_input["default"] not in user_input["sources"]:
                errors["base"] = "default_not_allowed"
            else:
                self._options["zones"][self._zone] = {**user_input, "name": user_input["name"].strip() or f"Zone {self._zone}"}
                return await self._after_zone()
            zone = user_input

        options = [{"value": s, "label": f"{s}: {n}"} for s, n in named.items()]
        default = zone["default"] if zone["default"] in named else NO_DEFAULT
        schema = vol.Schema({
            vol.Required("name", default=zone["name"]): str,
            vol.Required("enabled", default=zone["enabled"]): bool,
            vol.Required("sources", default=[s for s in zone["sources"] if s in named]):
                selector.SelectSelector(selector.SelectSelectorConfig(options=options, multiple=True, mode="list")),
            vol.Required("default", default=default):
                selector.SelectSelector(selector.SelectSelectorConfig(
                    options=[{"value": NO_DEFAULT, "label": "Keep last used"}, *options], mode="dropdown")),
        })
        return self.async_show_form(
            step_id="zone", data_schema=schema, errors=errors,
            description_placeholders={"zone": self._zone},
        )

    async def async_step_volume(self, user_input=None):
        """General limits, plus optional limits for each named source."""
        errors = {}
        saved = self._options["volume"]
        named = [k for k, v in self._options["sources"].items() if v["name"]]
        if user_input is not None:
            values = {k: int(v) for k, v in user_input.items() if v is not None}
            general = {k: values[k] for k in ("loudest", "quietest")}
            per_source = {}
            for n in named:
                own = {k: values[f"source_{n}_{k}"] for k in general if f"source_{n}_{k}" in values}
                if own:
                    per_source[n] = own
            ranges = [general, *({**general, **own} for own in per_source.values())]
            if all(r["loudest"] < r["quietest"] for r in ranges):
                self._options["volume"] = {**general, "sources": per_source}
                return await self._after_volume()
            errors["base"] = "volume_order"
            shown = values
        elif self._show_volume:
            shown = {k: saved.get(k) for k in ("loudest", "quietest")}
            for n, own in saved.get("sources", {}).items():
                shown.update({f"source_{n}_{k}": v for k, v in own.items()})
        else:
            shown = {}

        number = selector.NumberSelector(
            selector.NumberSelectorConfig(min=20, max=80, step=1, mode="box"))
        keys = [(k, vol.Required) for k in ("loudest", "quietest")]
        keys += [(f"source_{n}_{k}", vol.Optional) for n in named for k in ("loudest", "quietest")]
        schema = vol.Schema({
            marker(key, description={"suggested_value": shown.get(key)}): number for key, marker in keys
        })
        names = ", ".join(f"{n} = {self._options['sources'][n]['name']}" for n in named)
        return self.async_show_form(step_id="volume", data_schema=schema, errors=errors,
                                    description_placeholders={"inputs": names or "none"})


class AD8ConfigFlow(AD8Steps, config_entries.ConfigFlow, domain=DOMAIN):
    """Setup wizard: connection, sources, each zone, then volume limits."""

    VERSION = 1
    _show_volume = False  # start with empty volume boxes

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            host, port = user_input[CONF_HOST].strip(), int(user_input[CONF_PORT])
            await self.async_set_unique_id(f"{host}:{port}")
            self._abort_if_unique_id_configured()
            if await AD8Client(host, port).ping():
                self._data = {CONF_HOST: host, CONF_PORT: port}
                self._options = default_options()
                return await self.async_step_sources()
            errors["base"] = "cannot_connect"
        schema = vol.Schema({
            vol.Required(CONF_HOST): str,
            vol.Required(CONF_PORT, default=DEFAULT_PORT): vol.All(vol.Coerce(int), vol.Range(1, 65535)),
        })
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def _after_sources(self):
        return await self.async_step_zone()

    async def _after_zone(self):
        if self._zone != ZONES[-1]:
            self._zone = str(int(self._zone) + 1)
            return await self.async_step_zone()
        return await self.async_step_volume()

    async def _after_volume(self):
        return self.async_create_entry(title="RTI AD-8", data=self._data, options=self._options)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return AD8OptionsFlow()


class AD8OptionsFlow(AD8Steps, config_entries.OptionsFlow):
    """Menu based, so several things can be edited before saving."""

    async def async_step_init(self, user_input=None):
        if self._options is None:
            self._options = deepcopy({**default_options(), **self.config_entry.options})
        return self.async_show_menu(step_id="init", menu_options=["sources", "pick_zone", "volume", "save"])

    async def async_step_save(self, user_input=None):
        return self.async_create_entry(title="", data=self._options)

    async def async_step_pick_zone(self, user_input=None):
        if user_input is not None:
            self._zone = user_input["zone"]
            return await self.async_step_zone()
        choices = {z: f"{z}: {self._options['zones'][z]['name']}" for z in ZONES}
        return self.async_show_form(step_id="pick_zone", data_schema=vol.Schema({vol.Required("zone"): vol.In(choices)}))

    async def _after_sources(self):
        return await self.async_step_init()

    _after_zone = _after_volume = _after_sources
