"""Constants for the RTI AD-8 integration."""

DOMAIN = "rti_ad8"
DEFAULT_PORT = 20108
ZONES = [str(i) for i in range(1, 9)]
SOURCES = [str(i) for i in range(1, 9)]

# The amp's volume number is attenuation: a lower number is louder.
DEFAULT_QUIETEST = 60
DEFAULT_LOUDEST = 40
NO_DEFAULT = "last_used"


def default_options() -> dict:
    """Return the options used before the user configures anything."""
    return {
        "sources": {s: {"name": f"Source {s}", "player": None} for s in SOURCES},
        "zones": {
            z: {"name": f"Zone {z}", "enabled": True, "sources": list(SOURCES), "default": NO_DEFAULT}
            for z in ZONES
        },
        "volume": {"quietest": DEFAULT_QUIETEST, "loudest": DEFAULT_LOUDEST},
    }
