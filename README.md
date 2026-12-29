# RTI AD-8 for Home Assistant

Unofficial. Each zone becomes its own media player and device.

## 1. Set up the USR-TCP232-302
The factory address is 192.168.0.7 (login admin / admin). If your network isn't 192.168.0.x,
temporarily give your computer an address like 192.168.0.50 to reach it.

- IP: a fixed address on your network
- Work mode: **TCP Server** (factory default is TCP Client)
- Local port: **20108**
- Serial: **9600**, 8 data bits, no parity, 1 stop bit (factory default is 115200)

Save and restart the converter.

## 2. Test (optional)
`python3 tools/ad8_test.py <bridge ip> <port>` (original test script; some steps use
commands this AD-8 rejects).

## 3. Install
HACS > three dots > Custom repositories > your repo URL > type **Integration** > Download > restart.
Then Settings > Devices & services > Add integration > RTI AD-8. Setup walks through
sources, all 8 zones and volume limits.

## 4. Configure
Open the gear (Configure) on the integration: name sources, set up each zone, then
**Save and close**. Volume limits can be general or per source. Each range shows as 0-100%. Assign each zone device to an area.

## Sources
- **Sonos:** needs a Sonos with line out (Port or Connect). Set its line-out level to Fixed,
  wire it to an input, and link its media_player to that input.
- **Apple TV:** the Apple TV 4K has HDMI output only. You need an HDMI audio extractor
  (stereo analog out) between it and the AD-8. Add the Apple TV integration and link it.

Linking shows the source's track info and play/pause/skip on the zone. It does not change
which physical input is which.

## Music Assistant
Zones are amplifier outputs, not streamers, so don't add them as players. Music Assistant
plays to the Sonos (or other streamer). To have it control a zone's power/volume:
Settings > Providers > Home Assistant plugin > add the zone under power, mute and volume
controls, then pick it in that player's settings. Set the zone's turn-on source to the
streamer's input. This suits one zone per player. For several rooms, turn zones on in
Home Assistant and pick the same source.

## Limits
- The amp is checked every 30 seconds, so keypad changes take a moment to appear.
- The volume limit applies to changes made through Home Assistant.
- No loudness control: no working command is known.
