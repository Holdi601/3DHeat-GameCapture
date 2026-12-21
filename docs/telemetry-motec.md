---
title: MoTeC logs and the AssettoCorsaGym dataset
parent: Telemetry recorders
nav_order: 7
---

# MoTeC logs (`.ld`) and the AssettoCorsaGym dataset

```bash
python -m heat3d_capture motec <log.ld or folder> -o laps [--track <track> --layout <layout>] [--steer-lock 320]
python -m heat3d_capture acgym <dataset folder> -o laps [--only <part of a path>] [--force]
```

Code: [`telemetry/motec.py`](https://github.com/Holdi601/3DHeat-GameCapture/blob/main/heat3d_capture/telemetry/motec.py),
[`telemetry/acgym.py`](https://github.com/Holdi601/3DHeat-GameCapture/blob/main/heat3d_capture/telemetry/acgym.py),
[`telemetry/safepickle.py`](https://github.com/Holdi601/3DHeat-GameCapture/blob/main/heat3d_capture/telemetry/safepickle.py).
Tests: `tests/test_motec.py`, `tests/test_acgym.py`, `tests/test_safepickle.py`, all on files the tests write themselves.

## MoTeC logs

Many sim racers already have their laps as MoTeC i2 logs: an `.ld` file with the samples and,
beside it, an `.ldx` file with the lap markers. Assetto Corsa writes them through the ACTI app, and
other sims and apps write the same format. `motec` turns each log into one `heat3d-session` file
holding all of its laps, for the viewer's **Race analysis** tab. In the standalone window it is the
task **Convert MoTeC logs (.ld)**: pick a folder and every log in it is converted.

What is read:

- **every channel**, with its unit and rate. Channels the viewer has a name for get that name and
  its unit (`Ground Speed` km/h becomes `speed` in m/s, `Tire Temp Core FL` becomes `tireTemp.FL`);
  every other channel keeps its own name and unit. Channels sampled slower than the log's fastest
  are put on its clock.
- **what never changed** in the log (air and road temperature, fuel, the aids, tyre radius) is
  written once under `constants`, not as a column. Weather, grip and aids are also gathered
  under `conditions` where the names are known.
- **the laps**: from the beacons of the `.ldx` (to the millisecond), otherwise from the log's own
  `Lap Time` and `Last Lap Time`. A lap is `complete` when it starts and ends at the line; `valid`
  comes from `Lap Invalidated`, `tyresOut` from `Num Tires Off Track` where the log has them.
- **the position**: from `Car Coord X/Y/Z` (Assetto Corsa through ACTI, metres in the game's
  world) or `GPS Latitude/Longitude/Altitude`. A log with neither (Assetto Corsa Competizione's own
  logs, for example) is refused with that reason: a lap without a place cannot lie on a track,
  and nothing here invents one.

The game's world: x = -`Car Coord X`, y (up) = `Car Coord Z`, z = `Car Coord Y`. Steering is
positive to the right, sideways acceleration and velocity and the yaw rate positive to the left,
the same as the [Assetto Corsa recorder](telemetry-assetto-corsa.md), so a converted log and a
recorded lap lie on each other in the graphs. `--steer-lock` (degrees of steering-wheel angle at
full lock) gives the `steer` channel; without it the largest angle in the log is taken.

## The AssettoCorsaGym dataset

"AssettoCorsaGym Dataset" by Adrian Remonda et al.,
[huggingface.co/datasets/dasgringuen/assettoCorsaGym](https://huggingface.co/datasets/dasgringuen/assettoCorsaGym),
licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). It holds laps of human
drivers, of a model-predictive controller (MPC) and of learning agents (SAC and others) on
Barcelona, Monza, the Red Bull Ring and an Indianapolis oval, in the BMW Z4 GT3, the Dallara F317
and the Mazda MX-5 NA. `acgym` converts what of it lies in a folder: download the part you want
from the dataset's page first, keeping its folder layout (`data_sets/<track>/<car>/<recording>/laps`).

Every file written carries the dataset's credit and says that it was converted (`credits` in the
file and in `index.json`). Use of the converted files is under the same licence.

- **Who drove** comes from the recording's folder: the part after the date (`20240313_OP` is
  driver `OP`) and its kind, `human`, `mpc` or `ai` (folders named after the learning method:
  `SAC`, `ACAI`, `ensemble`). Names inside the logs are not used.
- **Human and MPC laps** are MoTeC logs and go through the reader above. The `.pkl` beside a log
  is the same drive at half the rate and is left alone.
- **Agents' episodes** (`*_raw_data.pkl`, `*_raw_data.csv`, 25 samples a second) are cut into laps
  at the lap counter. The dataset's own judgement whether the car left the track is kept as
  `lap.outOfTrack`. Most of these files have **no height**: then `y` is 0 and `meta.height` says
  `not recorded`.
- **Short episodes** that end before the car covered 300 m have no lap and are counted, not
  written.
- The same log found twice (the dataset has a few under two folder names) is converted once.
- `index.json` lists every recording with its driver, kind, conditions and each lap's time and
  flags; a second run skips what is already there (`--force` writes it again).

### Pickles are read without running them

The dataset's `.pkl` files are Python pickles. Loading a pickle the usual way can run any code
in it, so they are never loaded that way here. `safepickle.py` walks the file's instructions one
by one and builds only plain values (numbers, text, lists, dicts) and numpy arrays from a short
list of allowed constructors. Anything else (a call to any other function, an import of another
module, a size past the limit) stops the read with `Refused` before anything happens. The tests
feed it pickles that would run commands and check that nothing runs.
