"""
MoTeC logs (`.ld`, with the `.ldx` beside them) as laps for the Race tab.

Many racing games and their add-ons write MoTeC's log format, so that a lap can
be opened in MoTeC i2: Assetto Corsa with the ACTI app, ACC by itself, rFactor 2
and others with plugins. `heat3d-capture motec <file or folder> -o <out>` turns
such a log into one `heat3d-session` file with every lap in it.

The file, as the logs themselves show it (little-endian):

- a header: at 8 where the first channel's description is, at 12 where the
  samples begin; then text fields of fixed length - date (94), time (126),
  driver (158), vehicle (222), venue (350), a short comment (1572, ACTI's
  tyres) - and, where 36 points, the event, the session and a comment;
- a chain of channel descriptions of 124 bytes: the one before, the one after,
  where the samples are, how many, a counter, the kind of number, its size in
  bytes, samples a second, then shift, multiplier, scale and decimals (int16
  each), and name (32), short name (8) and unit (12);
- the samples of each channel in one piece. A value is
  `(raw / scale * 10^-decimals + shift) * multiplier`.

The `.ldx` is XML with the lap beacons (microseconds from the log's start).

Where the car was: MoTeC has no channel every game writes. Read here are ACTI's
`Car Coord X/Y/Z` (the game's own world, turned back into it), and
`GPS Latitude` / `GPS Longitude`. A log with neither - ACC's own - has no
position, and is refused with that reason: a path added up from speed and yaw
rate drifts off the road within a lap, so none is made up.

Everything in the log is kept: channels the viewer knows under its names and
units (docs/lap-format.md), the others under their own, and a channel that never
changes as one value under `constants`.
"""

from __future__ import annotations

import json
import math
import re
import struct
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path

from .. import heat3d_check
from .lapfile import UNITS, WHEELS, named

MARKER = 0x40
_HEAD = struct.Struct("<IIII4H4h32s8s12s40x")
#: More than any log has; a chain that goes on longer is damaged.
MOST_CHANNELS = 4096
MOST_LDX_BYTES = 16 << 20
G = 9.80665
EARTH = 6371008.8


class Unreadable(ValueError):
    pass


def _text(raw: bytes) -> str:
    return raw.split(b"\0", 1)[0].decode("cp1252", "replace").strip()


@dataclass
class Channel:
    name: str
    short: str
    unit: str
    rate: int
    values: object  # numpy float64
    #: The smallest step the log can hold.
    step: float


@dataclass
class Log:
    date: str
    time: str
    driver: str
    vehicle: str
    venue: str
    note: str
    event: str
    session: str
    comment: str
    channels: dict[str, Channel]
    #: Channels with a kind of number this reader does not know, by name.
    skipped: list[str] = field(default_factory=list)

    def __getitem__(self, name: str) -> Channel:
        return self.channels[name]

    def __contains__(self, name: str) -> bool:
        return name in self.channels

    @property
    def day(self) -> str | None:
        """The date as year-month-day; MoTeC writes day/month/year."""
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", self.date)
        if not m or not (1 <= int(m[2]) <= 12 and 1 <= int(m[1]) <= 31):
            return None
        return f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}"


def read(path: str | Path) -> Log:
    return parse(Path(path).read_bytes())


def parse(data: bytes) -> Log:
    import numpy as np

    if len(data) < 1762 or struct.unpack_from("<I", data, 0)[0] != MARKER:
        raise Unreadable("not a MoTeC log")
    at = struct.unpack_from("<I", data, 8)[0]
    channels: dict[str, Channel] = {}
    skipped: list[str] = []
    seen: set[int] = set()
    while at:
        if at in seen or len(seen) >= MOST_CHANNELS:
            raise Unreadable("its channel list runs in a circle")
        if at + _HEAD.size > len(data):
            raise Unreadable("its channel list points past the file's end")
        seen.add(at)
        _prev, following, start, count, _counter, kind, size, rate, shift, mul, scale, decimals, name, short, unit = _HEAD.unpack_from(data, at)
        at = following
        label = _text(name) or _text(short)
        dtype = {(7, 2): "<f2", (7, 4): "<f4"}.get((kind, size)) or ({2: "<i2", 4: "<i4"}.get(size) if kind in (0, 3, 5) else None)
        if not label or dtype is None or not rate or not scale:
            skipped.append(label or "?")
            continue
        if start + count * size > len(data):
            raise Unreadable(f"the samples of {label!r} go past the file's end: the log is cut short")
        raw = np.frombuffer(data, dtype, count, start).astype(np.float64)
        factor = 10.0 ** -decimals / scale
        key, n = label, 2
        while key in channels:
            key, n = f"{label} {n}", n + 1
        channels[key] = Channel(label, _text(short), _text(unit), rate, (raw * factor + shift) * mul, abs(factor * mul) if dtype[1] == "i" else 0.0)
    if not channels:
        raise Unreadable("a MoTeC log without channels")
    e = struct.unpack_from("<I", data, 36)[0]
    event = [_text(data[a:b]) for a, b in ((e, e + 64), (e + 64, e + 128), (e + 128, e + 1152))] if 0 < e <= len(data) - 1152 else ["", "", ""]
    return Log(_text(data[94:110]), _text(data[126:142]), _text(data[158:222]), _text(data[222:286]), _text(data[350:414]),
               _text(data[1572:1636]), *event, channels, skipped)


def read_ldx(path: str | Path) -> tuple[list[float], dict[str, str]]:
    """The lap beacons in seconds from the log's start, and the file's details (`Fastest Time` ...)."""
    path = Path(path)
    if path.stat().st_size > MOST_LDX_BYTES:
        raise Unreadable("an .ldx of more than 16 MB")
    raw = path.read_bytes()
    # An .ldx declares no document type; one that does could blow up in the XML reader.
    if re.search(rb"<!\s*(DOCTYPE|ENTITY)", raw.replace(b"\0", b""), re.I):
        raise Unreadable("an .ldx with a document type of its own")
    try:
        root = ET.fromstring(raw)
    except (ET.ParseError, LookupError, ValueError) as e:
        raise Unreadable(f"an .ldx that is not XML: {e}") from None
    beacons = []
    for m in root.iter("Marker"):
        if m.get("ClassName", "BCN") != "BCN":
            continue
        try:
            t = float(m.get("Time", "")) / 1e6
        except ValueError:
            continue
        if math.isfinite(t):
            beacons.append(t)
    details = {e.get("Id", ""): e.get("Value", "") for e in root.iter() if e.tag in ("String", "Numeric") and e.get("Id")}
    return sorted(set(beacons)), details


# ------------------------------------------------------------------ channels

#: MoTeC units to the viewer's: factor and the unit's name there.
_CONVERT = {
    "km/h": (1 / 3.6, "m/s"), "kmh": (1 / 3.6, "m/s"), "mph": (0.44704, "m/s"), "m/s": (1.0, "m/s"),
    "deg": (math.pi / 180, "rad"), "deg/s": (math.pi / 180, "rad/s"), "rad": (1.0, "rad"), "rad/s": (1.0, "rad/s"),
    "g": (G, "m/s2"), "m/s/s": (1.0, "m/s2"), "m/s2": (1.0, "m/s2"), "m/s^2": (1.0, "m/s2"),
    "%": (0.01, "0..1"), "ratio": (1.0, "0..1"), "mm": (0.001, "m"), "m": (1.0, "m"),
    "psi": (1.0, "psi"), "kpa": (0.1450377, "psi"), "bar": (14.50377, "psi"), "c": (1.0, "degC"), "n": (1.0, "N"),
}

#: MoTeC channel (lower case) -> the viewer's channel and its sign. The steering is positive to the right. Sideways
#: acceleration and velocity and the yaw rate are positive to the left, as Assetto Corsa itself and our recorder of it
#: (kunos.py) have them, so that a lap from a log and a recorded one lie on each other in the graphs.
_NAMES: dict[str, tuple[str, float]] = {
    "ground speed": ("speed", 1), "throttle pos": ("throttle", 1), "brake pos": ("brake", 1),
    "steering angle": ("steerAngle", 1), "gear": ("gear", 1), "engine rpm": ("rpm", 1),
    "cg accel lateral": ("latAcc", 1), "cg accel longitudinal": ("longAcc", 1), "cg accel vertical": ("vertAcc", 1),
    "chassis velocity x": ("longVel", 1), "chassis velocity y": ("latVel", -1), "chassis velocity z": ("vertVel", 1),
    "chassis yaw rate": ("yawRate", -1), "chassis pitch angle": ("pitch", 1), "chassis roll angle": ("roll", 1),
    "fuel level": ("fuel", 1), "turbo boost": ("boost", 1), "abs active": ("absActive", 1), "tc active": ("tcActive", 1),
    "drs active": ("drs", 1), "brake bias": ("brakeBias", 1), "car pos norm": ("lapFraction", 1),
    "num tires off track": ("tyresOut", 1), "surface grip": ("surfaceGrip", 1),
}
_WHEEL_NAMES = {
    "tire slip ratio": "slipRatio", "tire slip angle": "slipAngle", "tire load": "wheelLoad", "tire pressure": "tirePressure",
    "tire temp core": "tireTemp", "tire temp inner": "tireTempInner", "tire temp middle": "tireTempMiddle",
    "tire temp outer": "tireTempOuter", "brake temp": "brakeTemp", "suspension travel": "suspensionM",
    "wheel angular speed": "wheelSpeed", "camber": "camber", "toe in": "toe", "tire loaded radius": "tireLoadedRadius",
    "tire radius": "tireRadius", "ride height": "rideHeight", "self align torque": "selfAlignTorque",
}
#: Drawn in every lap, so a channel even where the driver never moved them.
_INPUTS = {"speed", "throttle", "brake", "clutch", "steerAngle", "gear", "rpm"}
#: Only for the log's own bookkeeping, or read by name below.
_USED = {"lap time", "lap time2", "car coord x", "car coord y", "car coord z", "gps latitude", "gps longitude", "gps altitude"}


def canonical(name: str, unit: str) -> tuple[str, float, str]:
    """A MoTeC channel's name, factor and unit in a lap file; what the viewer has no name for keeps its own."""
    low = name.lower()
    known = _NAMES.get(low)
    wheel = re.fullmatch(r"(.+) (fl|fr|rl|rr)", low)
    if known:
        out, sign = known
    elif wheel:
        out, sign = f"{_WHEEL_NAMES.get(wheel[1]) or name[:-3]}.{wheel[2].upper()}", 1.0
        known = wheel[1] in _WHEEL_NAMES
    else:
        out, sign = name, 1.0
    if not known:
        return out.replace("\n", " "), 1.0, unit
    factor, new = _CONVERT.get(unit.lower(), (1.0, unit))
    return out, sign * factor, new


@dataclass
class Placed:
    x: object
    y: object
    z: object
    source: str


def positions(log: Log) -> Placed:
    """The car's place at the log's sample rate, metres, Y up; `Unreadable` when the log does not say."""
    import numpy as np

    low = {k.lower(): c for k, c in log.channels.items()}
    if "car coord x" in low and "car coord y" in low:
        # ACTI turns the game's world (x, up, z) into (-x, z, up); here it is turned back, so
        # the lap lies on the extracted track as it is.
        x, y, z = (low.get(f"car coord {a}") for a in "xyz")
        up = z.values if z is not None else np.zeros(len(x.values))
        return Placed(-x.values, up, y.values, "Car Coord")
    if "gps latitude" in low and "gps longitude" in low:
        lat, lon = np.radians(low["gps latitude"].values), np.radians(low["gps longitude"].values)
        n = min(len(lat), len(lon))
        lat, lon = lat[:n], lon[:n]
        fix = np.flatnonzero((lat != 0) | (lon != 0))
        if len(fix):
            k = fix[0]
            alt = low["gps altitude"].values if "gps altitude" in low else np.zeros(n)
            if len(alt) != n:
                alt = np.zeros(n)
            # As the viewer lays iRacing's fixes out: x east, z south.
            return Placed((lon - lon[k]) * math.cos(lat[k]) * EARTH, alt, -(lat - lat[k]) * EARTH, "GPS")
    raise Unreadable(
        "it does not say where the car was (no Car Coord X/Y and no GPS Latitude/Longitude channels), so it cannot be laid on "
        "a track. ACC's own MoTeC logs are like this: record ACC with `telemetry --game acc` instead"
    )


# ---------------------------------------------------------------------- laps


@dataclass
class Lap:
    number: int
    first: int
    last: int  # one past
    seconds: float
    complete: bool
    valid: bool | None
    tyres_out: int | None


def laps(log: Log, rate: int, count: int, beacons: list[float] | None = None) -> list[Lap]:
    """
    The log's laps. Cut where the game's own lap clock starts again (ACTI's `Lap Time`), else at the beacons, else
    where the lap counter moves. The time is the game's (`Last Lap Time`, to the millisecond from the beacons where
    they agree), else the time between two beacons.
    """
    import numpy as np

    low = {k.lower(): c for k, c in log.channels.items() if len(c.values) == count}
    clock, counter, last_time = low.get("lap time"), low.get("session lap count"), low.get("last lap time")
    fraction = low.get("car pos norm")
    if clock is not None and np.ptp(clock.values) > 0:
        cuts = [int(i) + 1 for i in np.flatnonzero(np.diff(clock.values) < -1.0)]
    elif beacons:
        cuts = [i for i in (int(math.ceil(b * rate - 1e-6)) for b in beacons) if 0 < i < count]
    elif counter is not None:
        cuts = [int(i) + 1 for i in np.flatnonzero(np.diff(np.round(counter.values)) > 0)]
    else:
        cuts = []
    edges = [0, *dict.fromkeys(cuts), count]
    invalid, out = low.get("lap invalidated"), low.get("num tires off track")
    result = []
    for k, (a, b) in enumerate(zip(edges, edges[1:])):
        if b - a < 2:
            continue
        began = float(clock.values[a]) if clock is not None else 0.0
        seconds = (b - a) / rate
        closed = k + 2 < len(edges)
        if clock is not None:
            seconds = float(clock.values[b - 1])
        near = [t for t in beacons or [] if abs(t - b / rate) < 0.1]
        before = [t for t in beacons or [] if abs(t - a / rate) < 0.1]
        between = near[0] - before[0] + (began if a == 0 else 0.0) if near and before else None
        game = float(last_time.values[min(b + 5, count - 1)]) if closed and last_time is not None else 0.0
        if closed and game > 0 and abs(game - seconds) < 0.5:
            seconds = between if between is not None and abs(between - game) <= last_time.step + 0.0015 else game
        elif closed and between is not None:
            seconds = between
        whole = closed and began < 0.5
        if fraction is not None:
            # From the line to the line: a lap joined on its way, or cut off by a return to the pits, is none.
            # (The place along the lap starts again a few samples before the clock does.)
            near = max(2, rate // 2)
            whole = whole and float(np.min(fraction.values[a:min(b, a + near)])) < 0.05 and float(np.max(fraction.values[max(a, b - near):b])) > 0.95
        elif k == 0 and clock is None:
            whole = False
        result.append(Lap(
            len(result) + 1, a, b, round(seconds, 3), bool(whole),
            None if invalid is None else not bool(np.any(invalid.values[a:b] > 0.5)),
            None if out is None else int(round(float(np.max(out.values[a:b])))),
        ))
    return result


def _digits(step: float) -> int:
    return min(8, max(0, math.ceil(-math.log10(step) - 1e-9))) if step > 0 else 5


def session(log: Log, *, beacons: list[float] | None = None, details: dict | None = None, track: str | None = None, layout: str | None = None,
            car: dict | None = None, steer_lock: float | None = None, minimum_metres: float = 300.0, keep_partial: bool = True) -> dict:
    """
    A log as a `heat3d-session` document. `steer_lock`: the steering wheel's angle at full lock, degrees; without it
    `steer` is scaled by the most the log holds, and `meta.steerLock` says which.
    """
    import numpy as np

    place = positions(log)
    count = len(place.x)
    rate = next(c.rate for c in log.channels.values() if len(c.values) == count)
    low = {k.lower(): c for k, c in log.channels.items()}
    assetto = place.source == "Car Coord"

    columns: dict[str, tuple[object, int]] = {}
    constants: dict[str, float] = {}
    units: dict[str, str] = {"time": "s", "distance": "m", "x": "m", "y": "m", "z": "m"}
    grid = np.arange(count) / rate
    for key, c in log.channels.items():
        if key.lower() in _USED or not len(c.values):
            continue
        name, factor, unit = canonical(key, c.unit)
        values = c.values * factor
        if key.lower() == "clutch pos":
            # MoTeC counts how far the clutch is closed, the viewer how far the pedal is down.
            name, values, unit = "clutch", 1.0 - c.values * (0.01 if c.unit == "%" else 1.0), "0..1"
        if unit:
            units[name.rsplit(".", 1)[0] if name[-3:-2] == "." else name] = unit
        if np.ptp(values) <= 1e-6 * np.abs(values).max():
            constants[name] = round(float(values[0]), 6)
            if name not in _INPUTS:
                continue
        if len(values) != count:  # another rate: the value of the moment before
            at = np.clip((grid * c.rate + 1e-6).astype(int), 0, len(values) - 1)
            values = values[at]
        columns[name] = (values, _digits(c.step * abs(factor)))
    angle = columns.get("steerAngle")
    lock = None
    if angle is not None:
        lock = steer_lock or math.degrees(float(np.max(np.abs(angle[0]))))
        columns["steer"] = (np.clip(angle[0] / math.radians(lock), -1, 1) if steer_lock else angle[0] / math.radians(lock), 4)
        units["steer"] = "-1..1, positive right"
    for name in ("latAcc", "latVel", "yawRate"):
        if name in units:
            units[name] += ", positive left"

    clock = low.get("lap time")
    if clock is not None and len(clock.values) != count:
        clock = None
    out = []
    for lap in laps(log, rate, count, beacons):
        i = np.arange(lap.first, lap.last)
        time = clock.values[i] if clock is not None else (i - lap.first) / rate
        # A moment the game had not moved on from is the same sample again.
        keep = np.r_[True, np.diff(np.maximum.accumulate(time)) > 1e-6]
        i, time = i[keep], time[keep]
        if len(i) < 2:
            continue
        x, y, z = place.x[i], place.y[i], place.z[i]
        distance = np.r_[0.0, np.cumsum(np.sqrt(np.diff(x) ** 2 + np.diff(y) ** 2 + np.diff(z) ** 2))]
        if distance[-1] < minimum_metres or (not lap.complete and not keep_partial):
            continue
        ch = {"time": _list(time - time[0], 4), "distance": _list(distance, 3), "x": _list(x, 3), "y": _list(y, 4), "z": _list(z, 3)}
        for name, (values, digits) in columns.items():
            ch[name] = _list(values[i], digits)
        for w in WHEELS:
            travel = columns.get(f"suspensionM.{w}")
            if travel is not None:
                v = travel[0][i]
                span = float(np.ptp(v)) or 1.0
                ch[f"suspension.{w}"] = _list((v - v.min()) / span, 3)
        head: dict = {"number": lap.number, "seconds": lap.seconds, "complete": lap.complete, "metres": round(float(distance[-1]), 1)}
        if lap.valid is not None:
            head["valid"] = lap.valid
        if lap.tyres_out is not None:
            head["tyresOut"] = lap.tyres_out
        out.append({"format": "heat3d-lap", "version": 1, "lap": head, "channels": ch})
    if not out:
        raise Unreadable(f"no lap of at least {minimum_metres:.0f} m in it")
    meta: dict = {"discipline": "circuit"}
    if any(k.startswith(("slipRatio.", "slipAngle.")) for k in columns):
        meta["slip"] = "physical"
    if lock is not None:
        meta["steerLock"] = round(lock, 1)
    for lap in out:
        lap["meta"] = meta
        lap["units"] = units
    doc = {
        "format": "heat3d-session", "version": 1,
        "game": "assetto-corsa" if assetto else "motec",
        "track": track or log.venue or None,
        "layout": layout,
        "car": car or {k: v for k, v in (("name", log.vehicle), ("driver", log.driver)) if v},
        "session": log.session.title() or None,
        "tyres": re.sub(r"^Tires:\s*", "", log.note) or None,
        "recordedAt": f"{log.day}T{log.time[:5]}:00" if log.day and re.match(r"\d\d:\d\d", log.time) else log.day,
        "source": {"kind": "motec-ld", "comment": log.comment, "position": place.source, "rate": rate, "details": details or {}, "skipped": log.skipped},
        "constants": constants,
        "laps": out,
    }
    return {k: v for k, v in doc.items() if v is not None}


def _list(values, digits: int) -> list:
    import numpy as np

    v = np.round(np.asarray(values, dtype=np.float64), digits)
    if not np.all(np.isfinite(v)):
        return [float(a) if math.isfinite(a) else None for a in v]
    if digits == 0 or np.array_equal(v, np.round(v)):
        return np.round(v).astype(np.int64).tolist()
    return (v + 0.0).tolist()  # -0.0 is 0


def convert(path: str | Path, out: str | Path, *, track: str | None = None, layout: str | None = None, steer_lock: float | None = None,
            keep_partial: bool = True, log=print) -> Path:
    """One `.ld` (and the `.ldx` of the same name) into one session file; returns it."""
    path, out = Path(path), Path(out)
    data = read(path)
    beacons, details = [], {}
    beside = next((p for p in (path.with_suffix(".ldx"), path.with_suffix(".LDX")) if p.is_file()), None)
    if beside:
        try:
            beacons, details = read_ldx(beside)
        except Unreadable as e:
            log(f"{beside.name}: {e}; the laps come from the log alone")
    doc = session(data, beacons=beacons, details=details, track=track, layout=layout, steer_lock=steer_lock, keep_partial=keep_partial)
    source = "-".join(x for x in (doc.get("recordedAt", "").replace("T", "-").replace(":", "-"), path.stem) if x)
    target = named(out, source, ".session.json", doc["game"], doc)
    write(doc, target)
    whole = [l["lap"] for l in doc["laps"] if l["lap"]["complete"]]
    best = min(whole, key=lambda l: l["seconds"], default=None)
    log(f"wrote {target}: {len(whole)} complete laps" + (f", the fastest {clock_text(best['seconds'])}" if best else ""))
    return target


def write(doc: dict, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(target.name + ".tmp")
    tmp.write_text(json.dumps(heat3d_check.stamp_lap(doc), separators=(",", ":"), allow_nan=False), encoding="utf-8")
    tmp.replace(target)
    return target


def clock_text(seconds: float) -> str:
    ms = round(seconds * 1000)
    return f"{ms // 60000}:{ms % 60000 // 1000:02d}.{ms % 1000:03d}"


def find(source: str | Path) -> list[Path]:
    source = Path(source)
    if source.is_dir():
        return [p for p in sorted(source.rglob("*")) if p.suffix.lower() == ".ld" and p.is_file()]
    return [source]


# --------------------------------------------------------------- for the tests


def write_test_log(path: str | Path, channels: list[tuple], *, rate: int = 50, driver: str = "Test Driver", vehicle: str = "test_car",
                   venue: str = "test_track", date: str = "21/12/2026", time: str = "10:20", note: str = "", session: str = "") -> Path:
    """A log laid out as MoTeC's are. `channels`: (name, unit, values) or (name, unit, values, decimals)."""
    import numpy as np

    first, size = 0x3448, _HEAD.size
    at = first + size * len(channels)
    heads, body = bytearray(), bytearray()
    for k, (name, unit, values, *rest) in enumerate(channels):
        v = np.asarray(values, dtype=np.float64)
        decimals = rest[0] if rest else 2
        shift = int(round((v.max() + v.min()) / 2))
        raw = np.round((v - shift) * 10.0**decimals)
        if np.abs(raw).max() > 32767:
            raise ValueError(f"{name}: {decimals} decimals do not fit 16 bits")
        heads += _HEAD.pack(first + (k - 1) * size if k else 0, first + (k + 1) * size if k + 1 < len(channels) else 0, at + len(body), len(v), k,
                            3, 2, rate, shift, 1, 1, decimals, name.encode(), name[:8].encode(), unit.encode())
        body += raw.astype("<i2").tobytes()
    head = bytearray(first)
    struct.pack_into("<I", head, 0, MARKER)
    struct.pack_into("<II", head, 8, first, at)
    struct.pack_into("<I", head, 36, 1762)
    for offset, text in ((94, date), (126, time), (158, driver), (222, vehicle), (350, venue), (1572, note), (1762, "TEST"), (1826, session)):
        head[offset:offset + len(text)] = text.encode("cp1252")
    path = Path(path)
    path.write_bytes(bytes(head + heads + body))
    return path
