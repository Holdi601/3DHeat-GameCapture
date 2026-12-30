---
title: The heat3d-lap file
parent: Telemetry recorders
nav_order: 9
---

# The `heat3d-lap` file

Every telemetry recorder in this repository writes one file per lap or rally
stage, in the same shape whatever the game. The course export in [3DHeat GameFiles](https://github.com/Holdi601/3DHeat-GameFiles)
reads it back to find the game, the level and the driven line. Anything that
reads JSON can read it.

![The fields and channels of a lap file written from a synthetic Forza feed](assets/img/lap-file.svg)

## The document

One JSON object. Channels are stored as columns: one array per channel, all
the same length, one entry per sample.

```json
{
  "format": "heat3d-lap",
  "version": 1,
  "game": "assetto-corsa-rally",
  "track": "stage name, when the game says",
  "recordedAt": "2026-09-21T12:48:59+02:00",
  "car": {},
  "lap": {"number": 3, "seconds": 52.103, "complete": true, "metres": 1908.9},
  "meta": {"slip": "scaled", "discipline": "rally", "surface": "loose"},
  "units": {"speed": "m/s", "tireTemp": "degC"},
  "channels": {
    "time": [0.0, 0.0167],
    "distance": [0.0, 0.41],
    "x": [], "y": [], "z": [],
    "speed": [],
    "tireTemp.FL": [], "tireTemp.FR": [], "tireTemp.RL": [], "tireTemp.RR": []
  }
}
```

| Field | Meaning |
|---|---|
| `format`, `version` | `heat3d-lap`, `1` |
| `game` | which game the lap is from; see the list below |
| `track` | the track, stage or map name, when the game sends one |
| `layout` | Forza only: which Data Out packet layout was decoded |
| `car` | whatever the game says about the car; free-form |
| `lap` | the lap's number, its time as the game counted it (or the samples' span), whether it was finished, its length |
| `meta` | how to read the numbers; see below |
| `units` | the unit of each channel present, for a reader that does not know the table below |
| `channels` | the samples |
| `unparsed` | Forza only, when the packet has bytes no field names: `ranges` (their `[start, end)` byte offsets in the packet) and `hex` (per sample, those bytes as hex), so the file alone holds the whole packet |

`game` is one of `forza-horizon`, `forza-motorsport`, `forza` (packet layout
not told apart), `assetto-corsa`, `assetto-corsa-competizione`,
`assetto-corsa-evo`, `assetto-corsa-rally`, `ea-sports-wrc`, `dirt-rally-2`,
`dirt-rally`, `dirt-4`, `richard-burns-rally`, `beamng`, `trackmania`.

`meta` says what the numbers mean where games differ:

- `slip`: what the slip channels hold, where the game sends any - `peak`
  (normalised, so past 1 the tyre lets go: Forza), `scaled` (a physical slip
  divided by a typical tarmac peak: the Assetto Corsa games), `physical` (a
  fraction and radians), `index` (a 0..1 sliding measure: Trackmania);
- `discipline`: `circuit`, `rally` or `arcade`;
- `surface`: `tarmac`, `loose`, `snow`, `ice` or `mixed`, when known (the rally
  recorders take it from `--surface`).

## Several laps in one file: `heat3d-session`

The Assetto Corsa recorders write a whole session into one file: `format` is
`heat3d-session`, `laps` is a list of `heat3d-lap` documents as above, and the
session's `game`, `track`, `layout`, `car`, `session` (and `sessionType` where
the game numbers them) sit beside it. `others` holds the other cars'
positions where the game publishes them, one entry per car: `id` and
`channels` with `time`, `x`, `y`, `z` on the same clock as the laps' first
sample. See [Assetto Corsa games](telemetry-assetto-corsa.md#sessions).

## Channels

A channel a game does not send is absent, never filled with zeros. Per-wheel
channels carry the wheel after a dot: `.FL`, `.FR`, `.RL`, `.RR`.

Positions are the game's world, in metres, with `y` up. A game whose world is
Z-up is turned to Y-up by its recorder; nothing else is changed, so a
left-handed world (Forza's) stays left-handed.

| Channel | Unit | Meaning |
|---|---|---|
| `time` | s | since the lap's first sample |
| `distance` | m | along the driven path since the first sample |
| `x`, `y`, `z` | m | position; `y` is height |
| `speed` | m/s | |
| `throttle`, `brake`, `clutch`, `handbrake` | 0..1 | pedals and lever |
| `steer` | -1..1 | positive right |
| `gear` | | as the game counts it |
| `latAcc`, `longAcc`, `vertAcc` | m/s² | car frame |
| `yaw`, `pitch`, `roll` | rad | heading and attitude |
| `yawRate` | rad/s | |
| `latVel`, `longVel`, `vertVel` | m/s | velocity in the car's frame: right, forwards, up |
| `bodySlip` | rad | drift angle, where the game sends it |
| `loose` | 0/1 | on loose ground (Trackmania) |
| `airborne` | 0/1 | no wheel on the ground |
| `rpm` | rpm | |
| `power`, `torque` | W, N m | |
| `boost`, `fuel` | | as the game sends them |
| `waterTemp`, `oilTemp` | °C | |
| `absActive`, `tcActive`, `drs`, `pitLimiter` | 0/1 | aids acting, systems on |
| `absLevel`, `tcLevel` | | aid settings |
| `brakeBias` | 0..1 | front share |
| `tireTemp`, `tireTempInner`, `tireTempMiddle`, `tireTempOuter` | °C | per wheel |
| `tirePressure` | psi | per wheel |
| `tireWear` | 0..1 | per wheel |
| `slipRatio`, `slipAngle`, `combinedSlip` | see `meta.slip` | per wheel |
| `slipIndex` | 0..1 | per wheel sliding measure (Trackmania) |
| `camber` | rad | per wheel |
| `brakeTemp` | °C | per wheel |
| `padLife`, `discLife` | | per wheel |
| `suspensionM` | m | per wheel travel |
| `suspension` | 0..1 | per wheel travel, of the range this lap used |
| `wheelLoad` | N | per wheel |
| `wheelSpeed` | rad/s | per wheel rotation |
| `wheelSurfaceSpeed` | m/s | per wheel contact patch speed |
| `groundContact` | 0/1 | per wheel |
| `rumble`, `surfaceRumble` | | per wheel: on a rumble strip; the surface's rumble |
| `puddle` | | per wheel standing water depth |

A recorder may add channels of its own under other names; a reader keeps what
it does not know.

None of the rally games sends tyre slip. A reader can work it out from each
wheel's contact patch or surface speed against the car's speed,
`(wheel - car) / car`, or from its rotation and a rolling radius measured on the
lap itself where only rotation is sent. The drift angle comes from the car's own
velocity (`latVel`, `longVel`) where it is sent, or from the world velocity
projected onto the car's axes.

## The CSV form

The Trackmania plugin writes `heat3d-lap-csv` instead: a first line of `# `
and a JSON object (`format`, `version`, `game`, `track`, `complete`, `seconds`,
`meta`), a line of channel names, then one line per sample. Channel names are
the same as above.

## What each recorder actually writes

The format above is the contract; the recorders fill it slightly differently, and a reader
should tolerate all of these (checked against the code):

| Recorder | `track` | `layout` | `meta` | `units` | Channels beyond the table |
|---|---|---|---|---|---|
| Forza (`fulllap.py`) | `null` (Forza Motorsport 2023's track number is `lap.trackOrdinal`) | the detected packet layout | `slip: peak`, `discipline: circuit` | only units of channels present | `distanceTravelled`, `currentLap`, `lapNumber`, `racePosition`, `accelX/Y/Z`, `angVelX/Y/Z`, `drivingLine`, `aiBrakeDifference`, the game's clock `timestampMs`, `raceTime`, `bestLap`, `lastLap`; the car-local velocity is under the canonical `latVel`, `vertVel`, `longVel`; `unparsed` beside the channels |
| Assetto Corsa games (`kunos.py`) | from the static page, or `null` | absent | `slip: scaled`, `discipline: circuit` or `rally` | a fixed list | `slipRatioRaw.*`, `slipAngleRaw.*`, `packetId`, `steerAngle` (as sent), `worldVelX/Y/Z`, `angVelX`, `angVelZ`, `tcActing`, `absActing`, `wheelSlip.*`, `contactX/Y/Z.*` |
| Rally games (`rally.py` via `lapfile.py`) | `null` | absent | `discipline: rally`, `slip: null`, `surface` only when `--surface` was given (otherwise the viewer infers it) | only units of channels present | `stageDistance`; WRC `gameTime`, `gameDelta`, `packetUid`, `gearIndex`, `transmissionSpeed`, `rpmMax`, `rpmIdle`, `stageLength`, `hubVel.*`, `worldVel/worldAcc/left/forward/up` `X/Y/Z`; DiRT `totalTime`, `lapNumber`, `lapsCompleted`, `totalLaps`, `stageLength`, `lastLapTime`, `suspensionVel.*`, `worldVel/side/forward` `X/Y/Z`, `float<i>` for the floats without a settled name; RBR `attitudeX/Y/Z`, `totalSteps`, `stageIndex`, `progress`, `raceTime`, `distanceToEnd`, `speedRaw`, `accelZ` |
| BeamNG (`beamng.py` via `lapfile.py`) | `null` | absent | `discipline: circuit` | only units of channels present | `wheelSurfaceSpeedRaw.*`, `wheelMaterial.*`, `forward/up/worldVel` `X/Y/Z` |
| Trackmania plugin (CSV) | the map name | - | `slip: index`, `discipline: arcade` | - | `respawns` |
| MoTeC logs (`motec.py`) and the AssettoCorsaGym dataset (`acgym.py`) | the log's venue, or `--track` | `--layout` | `slip: physical`, `discipline: circuit`, `steerLock`, `height: not recorded` for agents' episodes without a height | the log's own unit for channels without a viewer name | every channel of the log; `constants`, `conditions`, `tyres`, `source` (`motec-ld` or `acgym-raw`, the rate, the `.ldx` details) beside the laps; `lap.valid`, `lap.tyresOut`, `lap.outOfTrack` (the dataset's own judgement); the dataset's files add `driver` (`id`, `type`: `human`, `mpc` or `ai`) and `credits` |

`car` is the Forza car block (`carOrdinal`, `carClass`, `carPI`, `drivetrain`, `cylinders`,
`rpmMax`, `rpmIdle`), `{"name": ...}` for the Kunos games when the static page names one, and
`{}` otherwise. `lap.metres` is the game's distance-travelled difference for Forza and the
summed 3D distance between samples elsewhere. Values are rounded on writing: `time` to 4
decimals, `distance` to 3, other floats to 5. JSON is written compactly (no spaces).

Every packet or page the recorder received - not only the laps' - is kept whole beside the lap
files in `<stamp>_<game>.raw.parquet`, with a self-check in `<stamp>_<game>.summary.json` (the
README's "Completeness" section).

A sample a channel has no value for - missing from that frame, or not a finite number as the
game sent it - is written as `null` by every recorder (`lapfile.clean`), and the suspension
fraction derived from it is `null` too. `NaN` and `Infinity` are never written: they are not
JSON, and a browser's `JSON.parse` refuses the whole file over one of them. A reader should
expect `null` inside a channel's array.

The Forza files carry `"game": "forza-horizon"`, `"forza-motorsport"` or `"forza"` according
to the detected layout. The viewer's reader of FH Companion's `.tele.gz` files produces laps
with `"game": "forza-horizon"` and `meta.slip = "peak"`; that reader is in the viewer, not
here. iRacing laps (read from `.ibt` in the viewer) carry `"game": "iracing"`, which is not in
the list of recorder `game` values above because no recorder writes it.

`selfCheck.check` says whether the lap is whole: `{"verdict": "good" | "incomplete", "reasons": [...], "checks": [...]}`
([how it is read](https://github.com/Holdi601/3DHeat/blob/main/docs/converters.md#laps-and-arma-missions)).
A session file has it in each of its laps.

See [Lap and stage splitting](lap-splitting.md) for how `lap.number`, `lap.seconds` and
`lap.complete` are decided, and [Slip, drift and derived channels](slip-and-drift.md) for
what the viewer derives from these channels.
