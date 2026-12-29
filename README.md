# RTI AD-8 for Home Assistant

Unofficial integration for the RTI AD-8 (8 sources, 8 zones) over RS-232 through a
serial-to-Ethernet bridge. Not affiliated with RTI. Developed with one AD-8 and a
USR-TCP232-302; other firmware, bridges and the AD-8x are untested.

## Features
- One media player and device per zone, so each can go in its own area
- Setup wizard, plus a **Configure** menu for later changes
- Name inputs and zones, hide unused ones, choose allowed sources per zone
- Optional source to select when a zone turns on
- Power, source, volume and mute
- General volume limits, with optional limits per source, shown as 0-100%
- Status read from the amp every 30 seconds
- Optional link from an input to a media player (track info and play/pause/skip)

## What you need
- RTI AD-8 and Home Assistant with HACS
- Serial-to-Ethernet bridge, and possibly a null-modem adapter

## 1. Set up the bridge
On the USR-TCP232-302 (factory address 192.168.0.7, login admin / admin) set:

| Setting | Value |
|---|---|
| Work mode | TCP Server |
| Local port | any free port (20108 is the integration's default) |
| Baud rate | 9600 |
| Data / parity / stop | 8 / none / 1 |

Give the bridge a fixed IP address, save and restart it.

## 2. Test (recommended)
    python3 tools/ad8_tool.py

It asks for the bridge address, then offers a menu:

1. Guided test of one zone (you pick the zone and input)
2. Status of all zones
3. Find volume limits by ear
4. All zones off
5. Send your own commands

Start with the source volume low.

## 3. Install
HACS > three dots > Custom repositories > this repository's URL > type **Integration** >
Download, then restart Home Assistant.

## 4. Add the integration
Settings > Devices & services > Add integration > **RTI AD-8**.

1. Bridge IP and port
2. Name the inputs (leave unused ones blank) and link players
3. Each zone: name, in use, allowed sources, turn-on source
4. Volume limits (40 loudest and 60 quietest is a sensible starting point)

Then assign each zone device to an area.

## Volume
The amp's number is attenuation: **lower is louder**. Your loudest number shows as 100%
and your quietest as 0%. The amp accepts whole numbers, so values round toward quieter.
Selecting a source in Home Assistant pulls the volume inside that source's range.
Limits do not restrict keypads or remotes.

## Linking sources
Linking shows a player's track info and controls on any zone using that input. It does
not carry audio or turn zones on. Zones sharing an input share playback.

- **Sonos:** needs an analog line out (for example Port or Connect). Set it to Fixed.
- **Apple TV:** the 4K has HDMI only, so use an HDMI audio extractor with analog out.

## Music Assistant
Zones are amplifier outputs, so play to your streamer (such as Sonos), not to a zone.
In Settings > Providers > Home Assistant plugin, add a zone under power, mute and volume
controls, then select it in the streamer's player settings. Set that zone's turn-on
source to the streamer's input.

## Commands used
`ZN` is the zone (01-08). Each command ends with a carriage return.

| Command | Action |
|---|---|
| `*ZN01SRC01` | Select input (also turns on) |
| `*ZN01PWR00` / `PWR01` | Off / on |
| `*ZN01MUT00` / `MUT01` | Unmute / mute |
| `*ZN01VOLUP` / `VOLDN` | Step louder / quieter |
| `*ZN01VOL45` | Set volume number |
| `*ZN01STA00` | Status |

Reply `#01,1,0,07,-45` is zone, power, mute, input, volume. `#?` means rejected.

## Not supported
Loudness, bass and treble. No working loudness command is known.

## Troubleshooting
- **Cannot connect:** check IP, port and TCP Server mode.
- **No reply:** check 9600 baud, then try a null-modem adapter.
- **A zone did not appear:** check that it is marked in use.
- **Changes not saved:** finish with **Save and close** in the Configure menu.
