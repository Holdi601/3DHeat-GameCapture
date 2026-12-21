"""
The AssettoCorsaGym dataset as laps for the Race tab.

"AssettoCorsaGym Dataset" by Adrian Remonda and others (UC San Diego, Graz
University of Technology), https://huggingface.co/datasets/dasgringuen/assettoCorsaGym,
CC BY 4.0: laps of human drivers, of a model-predictive controller and of
learning agents on four tracks in three cars of Assetto Corsa. Every file made
here carries that credit, and says that it was converted.

`heat3d-capture acgym <folder with data_sets> -o <out>` reads what is there of
it: `<track>/<car>/<recording>/laps/*` and `MPC/*`. A recording's folder is a
date and its driver's letters (`20240313_OP`); who drives is told by the folder,
never by the names inside the logs.

- MoTeC logs (`.ld`, `.ldx`): motec.py. The `.pkl` beside a log is the same
  drive at half the rate, so it is left alone.
- `*_raw_data.pkl` and `*_raw_data.csv`: an agent's episodes, 25 samples a
  second. The pickles are read with safepickle.py, which runs nothing in them.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from . import motec, safepickle
from .lapfile import named
from .motec import G, WHEELS, _list

CREDIT = {
    "name": "AssettoCorsaGym Dataset",
    "by": "Adrian Remonda et al.",
    "link": "https://huggingface.co/datasets/dasgringuen/assettoCorsaGym",
    "license": "CC BY 4.0",
    "licenseLink": "https://creativecommons.org/licenses/by/4.0/",
    "changes": "converted to heat3d-session files: units, channel names and axes",
}

CARS = {"bmw_z4_gt3": "BMW Z4 GT3", "dallara_f317": "Dallara F317", "ks_mazda_miata": "Mazda MX-5 NA"}
#: The steering wheel's angle at full lock, degrees (the dataset's steer_map.csv of each car).
STEER_LOCK = {"bmw_z4_gt3": 320.0, "dallara_f317": 240.0, "ks_mazda_miata": 302.4}
#: What the logs call the tracks, as the dataset's folders and the game do.
TRACKS = {"indi": ("indianapolis_sp", None), "ks_barcelona": ("ks_barcelona", "layout_gp"), "ks_red_bull_ring": ("ks_red_bull_ring", "layout_gp")}
KINDS = {"human": "Human", "ai": "AI", "mpc": "MPC"}


@dataclass
class Recording:
    path: Path
    track: str
    layout: str | None
    car: str
    #: The recording's folder: `20240313_OP`.
    id: str
    driver: str
    kind: str
    stint: str

    @property
    def name(self) -> str:
        return f"{KINDS[self.kind]} {self.driver}".replace("MPC MPC", "MPC").replace("_", " ")


def _kind(driver: str) -> str:
    if re.search(r"MPC|unimore", driver, re.I):
        return "mpc"
    return "ai" if re.search(r"SAC|ACAI|ensemble", driver) else "human"


def _driver(folder: str) -> str:
    return re.sub(r"^\d{8}_(\d{6}_)?", "", folder)


def _track(folder: str) -> tuple[str, str | None]:
    if folder in TRACKS:
        return TRACKS[folder]
    track, _, layout = folder.partition("-")
    return track, layout or None


def recordings(root: str | Path) -> list[Recording]:
    """What of the dataset is under `root` and can be read, every drive once."""
    root = Path(root)
    root = next((p for p in (root / "data_sets", root) if p.is_dir()), root)
    found: list[Recording] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        parts = p.relative_to(root).parts
        log, raw = p.suffix.lower() == ".ld", re.fullmatch(r"(.+)_raw_data\.(pkl|csv)", p.name)
        if not log and not raw or raw and raw[2] == "csv" and p.with_suffix(".pkl").is_file():
            continue
        # `<track>_&_<car>_&_<who recorded>_&_stint_<n>`
        words = p.stem.split("_&_")
        stint = words[3].replace("_", "") if log and len(words) == 4 else raw[1] if raw else p.stem
        if parts[0] == "MPC" and len(words) == 4:
            found.append(Recording(p, *_track(words[0]), words[1], "MPC", "MPC", "mpc", stint))
            continue
        car = next((x for x in parts if x in CARS), words[1] if len(words) == 4 else None)
        folder = next((x for x in parts[1:] if re.match(r"\d{8}_", x)), None)
        if len(parts) < 3 or not car or not folder:
            continue
        # An agent's test drives: `<run>/eval/best/<track>/<car>/laps`, on another track too.
        track = parts[parts.index("eval") + 2] if "eval" in parts and len(parts) > parts.index("eval") + 3 else parts[0]
        extra = re.sub(r"[^A-Za-z0-9]+", "-", "-".join(x for x in parts[parts.index(folder) + 1:-2] if x not in CARS and "-" not in x and x != track))
        driver = _driver(folder)
        found.append(Recording(p, *_track(track), car, folder, driver, _kind(driver), "-".join(x for x in (extra, stint) if x)))
    # The same log lies in two folders (`indi` and `indianapolis_sp`).
    seen: dict[tuple, Recording] = {}
    for r in found:
        size = r.path.stat().st_size
        twin = seen.get((size, r.path.name))
        if twin is not None and _hash(twin.path) == _hash(r.path):
            continue
        seen.setdefault((size, r.path.name), r)
        seen.setdefault((size, r.path.name, str(r.path)), r)
    keep = {str(r.path) for r in seen.values()}
    return [r for r in found if str(r.path) in keep]


def _hash(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(1 << 20):
            h.update(block)
    return h.hexdigest()


# ------------------------------------------------------- an agent's episodes

#: The dataset's columns -> ours: name, factor, digits. World: its x is the game's z, its y the game's x.
_COLUMNS = {
    "world_position_y": ("x", 1.0, 3), "world_position_z": ("y", 1.0, 3), "world_position_x": ("z", 1.0, 3),
    "car coord z": ("y", 1.0, 3),
    "speed": ("speed", 1.0, 3), "accStatus": ("throttle", 1.0, 4), "brakeStatus": ("brake", 1.0, 4),
    "RPM": ("rpm", 1.0, 0), "steerAngle": ("steerAngle", math.pi / 180, 5),
    "accelX": ("latAcc", G, 3), "accelY": ("longAcc", G, 3), "yaw": ("yaw", 1.0, 5), "pitch": ("pitch", 1.0, 5), "roll": ("roll", 1.0, 5),
    "local_velocity_x": ("longVel", 1.0, 3), "local_velocity_y": ("latVel", 1.0, 3), "local_velocity_z": ("vertVel", 1.0, 3),
    "angular_velocity_y": ("yawRate", 1.0, 4), "NormalizedSplinePosition": ("lapFraction", 1.0, 6), "numberOfTyresOut": ("tyresOut", 1.0, 0),
    "LastFF": ("forceFeedback", 1.0, 4),
}
_WHEEL_COLUMNS = {
    "SlipAngle_{w}": ("slipAngle", math.pi / 180, 5), "tyre_slip_ratio_{w}": ("slipRatio", 1.0, 5), "wheel_speed_{w}": ("wheelSpeed", 1.0, 2),
    "{w}_wheel_load": ("wheelLoad", 1.0, 0), "{w}_tire_pressure": ("tirePressure", 1.0, 2), "{w}_tire_temperature_core": ("tireTemp", 1.0, 2),
    "{w}_damper_linear_potentiometer": ("suspensionM", 1.0, 5), "Dy_{w}": ("gripLateral", 1.0, 4),
}
#: Four numbers in one column, a wheel each.
_WHEEL_LISTS = {"CamberRad": ("camber", 1.0, 5), "NdSlip": ("combinedSlipNd", 1.0, 4), "tyre_loaded_radius": ("tireLoadedRadius", 1.0, 5), "Mz": ("selfAlignTorque", 1.0, 2)}
#: Said elsewhere in the file, or twice.
#: Channels even where they never moved.
_KEEP = {*motec._INPUTS, "steer", "lapFraction", "tyresOut"}
#: The units of Assetto Corsa's telemetry channels as MoTeC logs of it give them (wheel channels without their wheel).
_ACTI_UNITS = {
    **dict.fromkeys(("air temp", "road temp", "brake temp", "tire temp core", "tire temp inner", "tire temp middle", "tire temp outer"), "C"),
    **dict.fromkeys(("cg height", "ride height", "suspension travel", "max sus travel", "tire loaded radius", "tire radius"), "mm"),
    **dict.fromkeys(("camber", "caster", "toe in", "chassis pitch angle", "chassis roll angle", "wind direction"), "deg"),
    **dict.fromkeys(("aid mech damage", "aid stability", "brake bias", "clutch pos", "kers charge", "kers input", "surface grip", "tire rubber grip"), "%"),
    **dict.fromkeys(("chassis pitch rate", "chassis roll rate"), "deg/s"), "wheel angular speed": "rad/s", "drive train speed": "rad/s",
    "self align torque": "Nm", "max torque": "Nm", "tire load": "N", "tire pressure": "psi", "cg accel vertical": "G", "chassis velocity z": "m/s",
    "wind speed": "km/h", "fuel level": "l", "max fuel": "l", "air density": "kg/m3", "ballast": "kg", "max power": "hp", "max rpm": "rpm",
}
_LEAVE = {"currentTime", "actualGear", "SuspensionTravel", "tyres_load", "dynamic_pressure"}
UNITS = {
    "time": "s", "distance": "m", "x": "m", "y": "m", "z": "m", "speed": "m/s", "throttle": "0..1", "brake": "0..1", "steer": "-1..1, positive right",
    "steerAngle": "rad", "latAcc": "m/s2, positive left", "longAcc": "m/s2", "yaw": "rad", "pitch": "rad", "roll": "rad", "longVel": "m/s",
    "latVel": "m/s, positive left", "vertVel": "m/s", "yawRate": "rad/s, positive left", "slipAngle": "rad", "slipRatio": "fraction", "wheelSpeed": "rad/s",
    "wheelLoad": "N", "tirePressure": "psi", "tireTemp": "degC", "suspensionM": "m", "camber": "rad", "tireLoadedRadius": "m",
}


def _rows(path: Path) -> tuple[list[dict], dict]:
    """An episode's samples, each a dict, and what the file says once."""
    if path.suffix.lower() == ".csv":
        with path.open(encoding="utf-8", newline="") as f:
            rows = []
            for row in csv.DictReader(f):
                out = {}
                for k, v in row.items():
                    try:
                        out[k] = float(v)
                    except (TypeError, ValueError):
                        pass
                rows.append(out)
        return rows, {}
    doc = safepickle.load(path)
    states = doc.get("states") if isinstance(doc, dict) else doc
    if not isinstance(states, list) or not states or not all(isinstance(s, dict) for s in states):
        raise motec.Unreadable("a pickle without a list of states")
    info = doc.get("static_info") if isinstance(doc, dict) else None
    return states, info if isinstance(info, dict) else {}


def _column(rows: list[dict], name: str):
    import numpy as np

    try:
        return np.array([r.get(name, math.nan) for r in rows], dtype=np.float64)
    except (TypeError, ValueError):
        return None


class NoLap(motec.Unreadable):
    """An episode that ended before the car got anywhere: no fault of the file."""


def _seconds(clock):
    """The episode's clock in seconds: the files count seconds, milliseconds or thousands of seconds, at 25 samples a second."""
    import numpy as np

    step = np.diff(clock)
    step = float(np.median(step[step > 0])) if (step > 0).any() else 0.04
    return clock * 10.0 ** round(math.log10(0.04 / step))


def episode(rows: list[dict], info: dict, *, steer_lock: float | None = None, minimum_metres: float = 300.0) -> dict:
    """An episode's samples as the laps in it, the way motec.session writes a log's."""
    import numpy as np

    first = rows[0]
    clock, count = _column(rows, "currentTime"), _column(rows, "LapCount")
    if clock is None or count is None or not {"world_position_x", "world_position_y"} <= set(first):
        raise motec.Unreadable("samples without a clock, a lap count or a position")
    clock = _seconds(clock)
    n = len(rows)
    columns: dict[str, tuple[object, int]] = {}
    units: dict[str, str] = dict(UNITS)
    left: list[str] = []
    for name in first:
        value = first[name]
        if name in _LEAVE or name.lower() in motec._USED and name not in _COLUMNS:
            continue
        if isinstance(value, (list, tuple, np.ndarray)):
            known = _WHEEL_LISTS.get(name)
            table = None
            if known and len(value) == 4:
                try:
                    table = np.array([r[name] for r in rows], dtype=np.float64)
                except (KeyError, TypeError, ValueError):
                    table = None
            if table is None or table.shape != (n, 4):
                left.append(name)
                continue
            for k, w in enumerate(WHEELS):
                columns.setdefault(f"{known[0]}.{w}", (table[:, k] * known[1], known[2]))
            continue
        out = _COLUMNS.get(name)
        if out is None:
            for pattern, (ours, factor, digits) in _WHEEL_COLUMNS.items():
                w = next((w for w in WHEELS if pattern.format(w=w.lower()) == name), None)
                if w:
                    out = (f"{ours}.{w}", factor, digits)
                    break
        if out is None and " " in name:
            # The channels of Assetto Corsa's telemetry under the names MoTeC logs give them, in lower case.
            wheel = re.fullmatch(r"(.+) (fl|fr|rl|rr)", name)
            ours, factor, unit = motec.canonical(name, _ACTI_UNITS.get(wheel[1] if wheel else name, ""))
            out = (ours, factor, 5)
            if unit:
                units[ours.rsplit(".", 1)[0] if ours[-3:-2] == "." else ours] = unit
        values = _column(rows, name)
        if values is None:
            left.append(name)
            continue
        ours, factor, digits = out or (name, 1.0, 5)
        if ours not in columns:
            columns[ours] = (values * factor, digits)
    gear = _column(rows, "actualGear")
    if gear is not None:
        columns["gear"] = (gear - 1, 0)  # the game counts reverse 0, neutral 1
    if "clutch pos" in columns:
        # The game counts how far the clutch is closed, the viewer how far the pedal is down.
        columns["clutch"] = (1.0 - columns.pop("clutch pos")[0], 4)
    height = "y" in columns
    if not height:
        columns["y"] = (np.zeros(n), 0)
    angle = columns.get("steerAngle")
    lock = steer_lock or (math.degrees(float(np.nanmax(np.abs(angle[0])))) if angle is not None else None)
    if angle is not None and lock:
        columns["steer"] = (np.clip(angle[0] / math.radians(lock), -1, 1), 4)
    # What never changed in the whole episode is said once.
    constants: dict[str, object] = {k: v for k, v in info.items() if isinstance(v, (str, int, float, bool)) and v == v}
    for name in list(columns):
        v = columns[name][0]
        if name in "xyz" or name in _KEEP or not np.isfinite(v).all():
            continue
        if np.ptp(v) <= 1e-6 * max(1.0, float(np.abs(v).max())):
            constants[name] = round(float(v[0]), 6)
            del columns[name]

    x, y, z = (columns[k][0] for k in "xyz")
    speed = columns["speed"][0] if "speed" in columns else None
    last = _column(rows, "iLastTime") / 1000.0 if "iLastTime" in first else _column(rows, "lastLapTime") if "lastLapTime" in first else None
    bad = next((_column(rows, k) for k in ("LapInvalidated", "lap invalidated") if k in first), None)
    tyres_out = _column(rows, "numberOfTyresOut") if "numberOfTyresOut" in first else None
    off = _column(rows, "out_of_track") if "out_of_track" in first else None
    fraction = columns["lapFraction"][0] if "lapFraction" in columns else None
    # A new lap where the count moves on; a new start where the clock goes back without it.
    cuts = [int(i) + 1 for i in np.flatnonzero((np.diff(count) != 0) | (np.diff(clock) < -0.5))]
    edges = [0, *cuts, n]
    laps = []
    for k, (a, b) in enumerate(zip(edges, edges[1:])):
        keep = np.r_[True, np.diff(np.maximum.accumulate(clock[a:b])) > 1e-6] if b - a > 1 else np.array([True])
        i = np.arange(a, b)[keep]
        if len(i) < 2:
            continue
        distance = np.r_[0.0, np.cumsum(np.sqrt(np.diff(x[i]) ** 2 + np.diff(y[i]) ** 2 + np.diff(z[i]) ** 2))]
        if distance[-1] < minimum_metres:
            continue
        closed = b < n and count[b] == count[b - 1] + 1 and clock[b] < 1.0
        seconds = float(clock[b - 1])
        if closed:
            # From the last sample to the line, at the car's speed there.
            gap = math.dist((x[b - 1], y[b - 1], z[b - 1]), (x[b], y[b], z[b]))
            pace = float(speed[b - 1]) if speed is not None and speed[b - 1] > 1 else gap / 0.04 or 1.0
            seconds += max(0.0, gap / pace - float(clock[b]))
            if last is not None:
                # The game's own time of the lap, once it has said it (within a second of the line).
                after = last[b:min(b + 25, n)]
                changed = after[np.isfinite(after) & (after != last[b - 1])]
                game = float(changed[0]) if len(changed) else math.nan
                if abs(game - seconds) < 0.5:
                    seconds = game
        begun = clock[a] < 0.5 and (fraction is None or float(np.nanmin(fraction[a:min(b, a + 13)])) < 0.05)
        head = {"number": len(laps) + 1, "seconds": round(seconds, 3), "complete": bool(closed and begun), "metres": round(float(distance[-1]), 1)}
        if bad is not None and np.isfinite(bad[a:b]).all():
            head["valid"] = not bool(np.any(bad[a:b] > 0.5))
        if tyres_out is not None and np.isfinite(tyres_out[a:b]).all():
            head["tyresOut"] = int(np.max(tyres_out[a:b]))
        if off is not None and np.isfinite(off[a:b]).all():
            # The dataset's own judgement, from its borders of the track, not the game's.
            head["outOfTrack"] = bool(np.any(off[a:b] > 0.5))
        ch = {"time": _list(clock[i] - clock[i[0]], 3), "distance": _list(distance, 3)}
        for name in ("x", "y", "z", *(c for c in columns if c not in "xyz")):
            ch[name] = _list(columns[name][0][i], columns[name][1])
        for w in WHEELS:
            travel = columns.get(f"suspensionM.{w}")
            if travel is not None:
                v = travel[0][i]
                ch[f"suspension.{w}"] = _list((v - v.min()) / (float(np.ptp(v)) or 1.0), 3)
        laps.append({"format": "heat3d-lap", "version": 1, "lap": head, "channels": ch})
    if not laps:
        raise NoLap(f"no lap of at least {minimum_metres:.0f} m in it")
    meta: dict = {"discipline": "circuit"}
    if any(c.startswith(("slipRatio.", "slipAngle.")) for c in columns):
        meta["slip"] = "physical"
    if lock:
        meta["steerLock"] = round(lock, 1)
    if not height:
        meta["height"] = "not recorded"
    units = {k: v for k, v in units.items() if k in laps[0]["channels"] or any(c.startswith(k + ".") for c in laps[0]["channels"])}
    for lap in laps:
        lap["meta"], lap["units"] = meta, units
    return {"format": "heat3d-session", "version": 1, "game": "assetto-corsa", "session": "Hotlap",
            "source": {"kind": "acgym-raw", "rate": 25, "skipped": left}, "constants": constants, "laps": laps}


# -------------------------------------------------------------------- all of it


def document(r: Recording) -> dict:
    """One recording as a `heat3d-session` document with its driver, its conditions and the dataset's credit."""
    car = {"id": r.car, "name": CARS.get(r.car, r.car), "driver": r.name}
    lock = STEER_LOCK.get(r.car)
    if r.path.suffix.lower() == ".ld":
        log = motec.read(r.path)
        beside = r.path.with_suffix(".ldx")
        beacons, details = motec.read_ldx(beside) if beside.is_file() else ([], {})
        doc = motec.session(log, beacons=beacons, details=details, track=r.track, layout=r.layout, car=car, steer_lock=lock)
        doc["conditions"] = conditions(doc)
    else:
        doc = episode(*_rows(r.path), steer_lock=lock)
        doc["conditions"] = conditions(doc) or None
        stamp = re.match(r"(\d{4})(\d\d)(\d\d)_(\d\d)(\d\d)(\d\d)", r.path.name)
        if stamp:
            doc["recordedAt"] = f"{stamp[1]}-{stamp[2]}-{stamp[3]}T{stamp[4]}:{stamp[5]}:{stamp[6]}"
    head = {"format": doc.pop("format"), "version": doc.pop("version"), "game": doc.pop("game"), "track": r.track, "layout": r.layout, "car": car,
            "driver": {"id": r.driver, "type": r.kind, "recording": r.id, "stint": r.stint}, "credits": CREDIT}
    for key in ("track", "layout", "car"):
        doc.pop(key, None)
    return {k: v for k, v in {**head, **doc}.items() if v is not None}


#: The log's own word -> ours, for what never changed during a stint.
_CONDITIONS = {
    "Air Temp": "airTempC", "Road Temp": "roadTempC", "Air Density": "airDensity", "surfaceGrip": "surfaceGrip", "Wind Speed": "windKmh", "fuel": "fuelLitres",
    "AID Fuel Rate": "fuelRate", "AID Tire Wear Rate": "tyreWearRate", "ABS Enabled": "abs", "TC Enabled": "tractionControl",
    "AID Stability": "stabilityControl", "AID Auto Clutch": "autoClutch", "AID Auto Shift": "autoShift", "AID Auto Blip": "autoBlip", "AID Ideal Line": "idealLine",
    "AID Allow Tire Blankets": "tyreBlankets", "Penalties Enabled": "penalties", "Ballast": "ballastKg", "brakeBias": "brakeBias",
}
_SWITCHES = {"abs", "tractionControl", "autoClutch", "autoShift", "autoBlip", "idealLine", "tyreBlankets", "penalties"}


def _plain(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def conditions(doc: dict) -> dict:
    """The stint's weather, grip and aids. `AID Mech Damage` is left out: in these logs it carries another signal."""
    known = {_plain(k): v for k, v in doc.get("constants", {}).items()}
    out = {}
    for theirs, ours in _CONDITIONS.items():
        value = known.get(_plain(theirs), known.get(_plain(ours)))
        if value is not None:
            out[ours] = bool(value) if ours in _SWITCHES else value
    if doc.get("tyres"):
        out["tyres"] = doc["tyres"]
    return out


def source_name(r: Recording, doc: dict) -> str:
    """The id in a file's name: day and time, the recording's driver, the stint."""
    at = (doc.get("recordedAt") or r.id[:8]).replace("T", "-").replace(":", "-")
    # A log's stint; an episode's place in its run (`eval-best`), its time being in `at` already.
    part = r.stint if r.path.suffix.lower() == ".ld" else r.stint.rpartition("-")[0]
    return "-".join(x for x in (at, KINDS[r.kind] if r.kind != "mpc" else "", r.driver, part) if x)


def index_entry(r: Recording, target: Path, out: Path, doc: dict) -> dict:
    return {
        "file": target.relative_to(out).as_posix(), "track": r.track, "layout": r.layout, "car": r.car, "driver": r.driver, "type": r.kind,
        "recording": r.id, "stint": r.stint, "recordedAt": doc.get("recordedAt"), "conditions": doc.get("conditions"),
        "laps": [l["lap"] for l in doc["laps"]],
    }


def run(root: str | Path, out: str | Path, *, only: str | None = None, force: bool = False) -> int:
    """Everything of the dataset under `root`; `index.json` in `out` lists every lap with its time and driver."""
    out = Path(out)
    todo = [r for r in recordings(root) if not only or only.replace("\\", "/") in r.path.as_posix()]
    if not todo:
        print(f"nothing of the AssettoCorsaGym dataset in {root}", file=sys.stderr)
        return 2
    index_path = out / "index.json"
    entries: dict[str, dict] = {}
    if index_path.is_file():
        for e in json.loads(index_path.read_text(encoding="utf-8"))["recordings"]:
            entries[f"{e['recording']}/{e['car']}/{e['track']}/{e['stint']}"] = e
    failed = short = 0
    for r in todo:
        key = f"{r.id}/{r.car}/{r.track}/{r.stint}"
        if not force and key in entries and (out / entries[key]["file"]).is_file():
            continue
        try:
            doc = document(r)
        except NoLap:
            short += 1
            continue
        except (motec.Unreadable, safepickle.Refused, OSError) as e:
            failed += 1
            print(f"{r.path.name}: {e}", file=sys.stderr)
            continue
        target = named(out, source_name(r, doc), ".session.json", doc["game"], doc)
        motec.write(doc, target)
        entries[key] = index_entry(r, target, out, doc)
        whole = [l["lap"]["seconds"] for l in doc["laps"] if l["lap"]["complete"]]
        print(f"{r.track} {r.car} {r.name} {r.stint}: {len(whole)} laps" + (f", the fastest {motec.clock_text(min(whole))}" if whole else ""), flush=True)
        motec.write({"format": "heat3d-acgym-index", "version": 1, "credits": CREDIT, "recordings": sorted(entries.values(), key=lambda e: e["file"])}, index_path)
    print(f"{len(entries)} recordings in {out}" + (f", {short} episodes too short for a lap" if short else "") + (f", {failed} could not be read" if failed else ""))
    return 1 if failed else 0
