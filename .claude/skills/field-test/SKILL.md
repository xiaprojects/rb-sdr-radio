---
name: field-test
description: Analyse rb-sdr-radio field data from flights or the hangar: radio_*.wav recordings, the Pi's journal, flightlog sqlite and the config that flew, all under ../roastbeef/test-data/<date>/ or a recording URL on the RB-01. Use when Stefano reports how the radio sounded, shares a test-data folder or a WAV link, asks whether a receiver, antenna or DSP change would help, or asks why voice is missing or hissy.
---

# Field-test analysis

The question is always whether the problem is **RF** (weak signal, overload, antenna) or
**software** (DSP, squelch, recorder). Answer that from evidence, then say what data would
settle what remains open.

## 1. Inventory the folder

`../roastbeef/test-data/<YYYYMMDD>/` usually holds:

| File | What it is |
|---|---|
| `<YYYYMMDD>.txt` | **The Pi's systemd journal.** Easy to miss: it is the daemon log. Timestamps can be months off (Jun 14, Apr 13) until GPS sets the clock. |
| `playback/radio_<date>_<time>_<hz>.wav` | Recordings, 16 kHz mono, named by frequency in Hz. |
| `rb/rb-sdr-radio.json` | The config that flew. It overrides the shipped one. |
| `flightlog-*.sqlite` | Table `bridgefloat` (Clock, SensorName, SensorValue). Clock is **UTC**. The `sdrradio*` rows give S/N, signal, squelch and the frequency heard. |

## 2. Read the journal first

```bash
grep -i 'rbsdrradio\|rb-sdr-radio' <date>.txt | grep -i -E 'tuner|gain|warn|error|drop|underrun|hop|fault|alert'
```

It names the tuner (`FC0012 tuner, gain 19.2 dB` or `R820T tuner, gain 32.8 dB`), the
profile applied, pops (dropped blocks, aplay underruns), `tuner failed to hop`, and faults.
Never write "the tuner is unknown" before grepping it. That mistake was made on 2026-11-14.

## 3. Correlate

Match each WAV to its `bridgefloat` rows by UTC time: the S/N on the meter when the squelch
opened, the frequency heard, and dual watch hops. Note the squelch and the detector from
the config that flew.

## 4. Sample-level analysis goes to a cheaper subagent

Stefano asked for spectrum and low-level signal work to go to Sonnet, to save tokens.
Spawn one `general-purpose` agent with `model: "sonnet"`, scripts in the scratchpad, run
with `python3 -I`. Ask for these per file: peak and RMS dBFS, clipping and flat tops, speech
over pause S/N, the noise spectrum (white, or tones, comb, whine, clicks), and artefacts
at the start and end. Ask for a table across all files, grouped by frequency.

Rules of thumb found so far:

- The pause floor is set against the carrier (audio = (detected − carrier)/carrier × 0.8), so
  pause noise gives a lower bound on carrier-to-noise.
- Flat white hiss with voice under it means a weak signal. A strong carrier with no voice and
  audio near -60 dBFS means ADC overload by a nearby transmitter.
- At about 5 dB CNR, DSP changes buy 1 to 2 dB at most. Do not promise more.
- Only IQ captures (`rtl_sdr -s 1024000`, tuned 256 kHz below the channel, then
  `test-am --replay`) separate weak signal from front-end overload.

## 5. Report

Give the verdict first, then the evidence by frequency, then "what the data cannot say",
then the concrete next captures. Offer software fixes separately from the hardware question.
Compare with the site notes in memory (bench PC, hangar). Afterwards, update the project
memory with what this session found and which folders are now analysed.
