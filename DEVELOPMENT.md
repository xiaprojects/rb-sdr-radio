# rb-sdr-radio: airband receiver

Python 3.11 with numpy, on an RTL-SDR dongle. It only receives. Guides: `CLAUDE.md`, `docs/development-process.md`.

This repository owns this page: update it in the same pull request as the change that makes it wrong. The steps and rules
common to all projects are in the [RB-Avionics tutorial](https://github.com/xiaprojects/rb-platform/blob/main/docs/tutorial/README.md).

## Development box

**Needs:** Python 3.11 or later, a C compiler, `librtlsdr-dev`, `alsa-utils`. No dongle, no sound card.

```bash
sudo apt install librtlsdr-dev alsa-utils
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/ruff check .
.venv/bin/pytest
.venv/bin/python -m rbsdrradio self-test
```

**Try it against a fake RB-01:** `tools/mock_bridge.py --port 8099`, with `ws_url` and `rest_url` of a copy of the
configuration pointing at `localhost:8099`.

## Bench

**Needs:** a Raspberry Pi with RB-01, a dongle, an antenna, a loudspeaker or headset.

1. `sudo ./install.sh`, then set `device_serial` in `/boot/firmware/rb/rb-sdr-radio.json`.
2. The dongle and the antenna, with the service stopped:

   ```bash
   sudo systemctl stop rb-sdr-radio
   cd /opt/addons/rb-sdr-radio
   python3 -m rbsdrradio devices
   python3 -m rbsdrradio test-fm 101.5      # a strong local station: always on the air
   python3 -m rbsdrradio test-am <ATIS>     # exit code 0: a signal was heard
   ```

3. Start the service. Tune, change the volume and switch it off from the RB-01 page.
4. Listen to ATIS for ten minutes. The log shows no lost samples. Note the processor load: it has not been measured on a Pi
   (`python3 -m tools.cpu_cost`).
5. Pull the dongle: RB-01 shows the alert. Put it back: the alert ends and the frequency returns.
6. Pull the sound card: the bridge and the recorder go on.
7. If the aircraft has `rb-vor` on the same dongle, change between radio and VOR ten times.

## Flight

Needed for sensitivity, squelch and dual watch in a real cockpit, all still open.

1. The certified radio stays on and is the one used. This one is for listening only.
2. On the ground with the engine running, then in the circuit: note for each call heard on the aircraft radio whether this one
   opened, was understood, or missed it.
3. Repeat at a distance from the station. Report counts, dongle, gain, squelch and antenna.

Recordings are cockpit and radio audio: they stay with you.

## Watch out

- Nothing may block the sample path. A failing output never stops another one.
- `recorder.py` deletes only its own file names: `rbvoice` shares the folder.
- After a hardware check, update "What has been verified" in the README and the section in `CLAUDE.md`.
