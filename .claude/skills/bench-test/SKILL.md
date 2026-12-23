---
name: bench-test
description: Run rb-sdr-radio on a real RTL-SDR dongle on the dev PC, for an issue's hardware check, an antenna test, a dual watch soak or a live check of a DSP change. Covers devices, test-fm, test-am and test-dual, the PC-specific audio setup and the known traps, and records the result where the process wants it. Use when the user asks to try it on the dongle, run the hardware check, or test on air.
---

# Bench test on a real dongle

## Setup on this PC

- ALSA `default` is broken here (no pipewire-alsa). Pass a scratch config with
  `"audio": {"device": "pulse"}`, written to the scratchpad. Never change the shipped
  default for this. Use `--no-audio` when only the numbers matter.
- `python3 -m rbsdrradio devices` lists dongles. The Nooelec NESDR Nano 3 (R820T) is tagged
  `stx:1090:0`.
- `usb_claim_interface error -6` with no `Detached kernel driver` line: another program or
  another Claude session holds the dongle. Ask, do not kill it.

## Order

1. `python3 -m rbsdrradio test-fm 101.5 --config <scratch>`: proves the antenna and gives
   the spectral sense (`sense normal` or `swap_iq`). Always do this first.
2. `python3 -m rbsdrradio test-am 124.2 --seconds 60 --wav <scratchpad>/am.wav`: 124.200 is
   the live channel at this site, with weak, short calls. 124.4155 is a steady carrier for
   a reference. Exit code 0 means heard, 1 means nothing heard, 3 means hardware.
3. Dual watch: `python3 -m rbsdrradio test-dual 124.2 124.4155`.
4. DSP options: `--detector synchronous`, `--noise-reduction 12`, `--squelch 10`.

Indoors at this site the squelch may never open on real AM. That is the site (299.75 Hz
comb, weak traffic), not proof of a fault or a reason to lower the 10 dB default.

## Record the result

- On the issue: the device, the site, the command and what was observed. Tick
  "Hardware check" only when its stated test was actually done.
- Update the table at the end of `README.md` and "Not yet verified on hardware" in
  `CLAUDE.md` if they change. Commit both under the issue.
- A test that needs the aircraft (FC0012, cockpit squelch, Pi CPU) cannot be done here.
  Say so, and propose what Stefano should capture: the journal, an IQ capture on the
  channel, and the config that flew.
