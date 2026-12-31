"""
Every car of an Assetto Corsa Competizione session, from the game's
broadcasting interface.

ACC publishes a UDP interface for broadcasting and race-control apps (the
"Broadcasting SDK", since game version 1.5.7 shipped with the "Assetto Corsa
Competizione Dedicated Server" tool on Steam). An app registers with the game,
and the game then sends, a few times a second, one update per car: where it
is on the track (world X and Y, metres), its heading, speed, gear, place and
laps, with each car's model, race number, team and drivers listed once. It
does this in a live session and while a replay plays in the game, so a saved
replay played back in ACC gives every car of it.

The recorder only listens. It sends what an app must send to be told anything
- register, ask for the entry list and the track - and nothing that changes
the game (no camera, HUD or replay commands). The game listens only when
`Documents/Assetto Corsa Competizione/Config/broadcasting.json` names a port
(`updListenerPort`); `configure()` writes that file when asked to.

Positions come as world X and Y only. Which way round they lie against the
shared memory's world (the frame the track exports use) is found from the
data: with a course card of the track (the ACC tool's `.course.json`, found in
the 3DHeat levels folder), each of the eight ways to lay X and Y on the
ground is tried and the one that puts the cars on the racing line is taken;
the height then comes from the racing line under the car. Without a card the
file says so (`"frame": "broadcast"`) and heights are 0.

Protocol: version 4 of the BroadcastingNetworkProtocol (little-endian; strings
are a u16 byte count and UTF-8 bytes).
"""

from __future__ import annotations

import json
import math
import os
import socket
import struct
import time
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from .. import heat3d_check
from .lapfile import RawLog, named

PROTOCOL_VERSION = 4
DEFAULT_PORT = 9000
DEFAULT_PASSWORD = "asd"
GAME = "assetto-corsa-competizione"

# Outbound (app -> game)
REGISTER_COMMAND_APPLICATION = 1
UNREGISTER_COMMAND_APPLICATION = 9
REQUEST_ENTRY_LIST = 10
REQUEST_TRACK_DATA = 11

# Inbound (game -> app)
REGISTRATION_RESULT = 1
REALTIME_UPDATE = 2
REALTIME_CAR_UPDATE = 3
ENTRY_LIST = 4
TRACK_DATA = 5
ENTRY_LIST_CAR = 6
BROADCASTING_EVENT = 7

INBOUND_NAMES = {
    REGISTRATION_RESULT: "registration_result",
    REALTIME_UPDATE: "realtime_update",
    REALTIME_CAR_UPDATE: "realtime_car_update",
    ENTRY_LIST: "entry_list",
    TRACK_DATA: "track_data",
    ENTRY_LIST_CAR: "entry_list_car",
    BROADCASTING_EVENT: "broadcasting_event",
}

SESSION_TYPES = {0: "practice", 4: "qualify", 9: "superpole", 10: "race", 11: "hotlap", 12: "hotstint",
                 13: "hotlap-superpole", 14: "replay"}
CAR_LOCATIONS = {0: "none", 1: "track", 2: "pitlane", 3: "pit-entry", 4: "pit-exit"}
EVENT_TYPES = {0: "none", 1: "green-flag", 2: "session-over", 3: "penalty", 4: "accident", 5: "lap-completed",
               6: "best-session-lap", 7: "best-personal-lap"}
CUP_CATEGORIES = {0: "overall", 1: "pro-am", 2: "am", 3: "silver", 4: "national"}
DRIVER_CATEGORIES = {0: "bronze", 1: "silver", 2: "gold", 3: "platinum", 255: "error"}

#: The interface's car model numbers and the names the shared memory gives the same cars (`carModel`), which is
#: what the ACC tool's car file and catalogue key them by. Public facts of the game's content.
CAR_MODELS = {
    0: "porsche_991_gt3_r", 1: "mercedes_amg_gt3", 2: "ferrari_488_gt3", 3: "audi_r8_lms", 4: "lamborghini_huracan_gt3",
    5: "mclaren_650s_gt3", 6: "nissan_gt_r_gt3_2018", 7: "bmw_m6_gt3", 8: "bentley_continental_gt3_2018",
    9: "porsche_991ii_gt3_cup", 10: "nissan_gt_r_gt3_2017", 11: "bentley_continental_gt3_2016", 12: "amr_v12_vantage_gt3",
    13: "lamborghini_gallardo_rex", 14: "jaguar_g3", 15: "lexus_rc_f_gt3", 16: "lamborghini_huracan_gt3_evo",
    17: "honda_nsx_gt3", 18: "lamborghini_huracan_st", 19: "audi_r8_lms_evo", 20: "amr_v8_vantage_gt3",
    21: "honda_nsx_gt3_evo", 22: "mclaren_720s_gt3", 23: "porsche_991ii_gt3_r", 24: "ferrari_488_gt3_evo",
    25: "mercedes_amg_gt3_evo", 26: "ferrari_488_challenge_evo", 27: "bmw_m2_cs_racing", 28: "porsche_992_gt3_cup",
    29: "lamborghini_huracan_st_evo2", 30: "bmw_m4_gt3", 31: "audi_r8_lms_evo_ii", 32: "ferrari_296_gt3",
    33: "lamborghini_huracan_gt3_evo2", 34: "porsche_992_gt3_r", 35: "mclaren_720s_gt3_evo", 36: "ford_mustang_gt3",
    50: "alpine_a110_gt4", 51: "amr_v8_vantage_gt4", 52: "audi_r8_gt4", 53: "bmw_m4_gt4", 55: "chevrolet_camaro_gt4r",
    56: "ginetta_g55_gt4", 57: "ktm_xbow_gt4", 58: "maserati_mc_gt4", 59: "mclaren_570s_gt4", 60: "mercedes_amg_gt4",
    61: "porsche_718_cayman_gt4_mr", 80: "audi_r8_lms_gt2", 82: "ktm_xbow_gt2", 83: "maserati_mc20_gt2",
    84: "mercedes_amg_gt2", 85: "porsche_991_gt2_rs_mr", 86: "porsche_935",
}

NO_TIME = 2**31 - 1  # int.MaxValue: "no lap time" / "no split"


# ------------------------------------------------------------------ the wire format


class Reader:
    def __init__(self, data: bytes, at: int = 0):
        self.data = data
        self.at = at

    def _take(self, fmt: str):
        v = struct.unpack_from("<" + fmt, self.data, self.at)
        self.at += struct.calcsize("<" + fmt)
        return v[0]

    def u8(self) -> int:
        return self._take("B")

    def i8(self) -> int:
        return self._take("b")

    def u16(self) -> int:
        return self._take("H")

    def i32(self) -> int:
        return self._take("i")

    def f32(self) -> float:
        return self._take("f")

    def string(self) -> str:
        n = self.u16()
        raw = self.data[self.at : self.at + n]
        if len(raw) < n:
            raise struct.error("string past the end")
        self.at += n
        return raw.decode("utf-8", errors="replace")

    def lap(self) -> dict:
        ms = self.i32()
        car = self.u16()
        driver = self.u16()
        splits = [self.i32() for _ in range(self.u8())]
        invalid = self.u8() > 0
        valid_for_best = self.u8() > 0
        outlap = self.u8() > 0
        inlap = self.u8() > 0
        return {
            "ms": None if ms == NO_TIME else ms,
            "car": car,
            "driver": driver,
            "splits": [None if s == NO_TIME else s for s in splits],
            "invalid": invalid,
            "validForBest": valid_for_best,
            "outlap": outlap,
            "inlap": inlap,
        }


def _string(text: str) -> bytes:
    raw = text.encode("utf-8")
    return struct.pack("<H", len(raw)) + raw


def encode_register(name: str, password: str, interval_ms: int, command_password: str = "") -> bytes:
    return (struct.pack("<BB", REGISTER_COMMAND_APPLICATION, PROTOCOL_VERSION) + _string(name) + _string(password)
            + struct.pack("<i", interval_ms) + _string(command_password))


def encode_request(kind: int, connection_id: int) -> bytes:
    if kind not in (REQUEST_ENTRY_LIST, REQUEST_TRACK_DATA, UNREGISTER_COMMAND_APPLICATION):
        raise ValueError(f"the recorder only registers and asks; {kind} is not one of its requests")
    return struct.pack("<Bi", kind, connection_id)


def decode(message: bytes) -> tuple[int, dict]:
    """One message from the game: (its type, its fields). Raises struct.error on a short message."""
    r = Reader(message)
    kind = r.u8()
    if kind == REGISTRATION_RESULT:
        cid = r.i32()
        ok = r.u8() > 0
        readonly = r.u8() == 0
        return kind, {"connectionId": cid, "ok": ok, "readonly": readonly, "error": r.string()}
    if kind == REALTIME_UPDATE:
        d = {"eventIndex": r.u16(), "sessionIndex": r.u16(), "sessionType": r.u8(), "phase": r.u8(),
             "sessionTimeMs": r.f32(), "sessionEndTimeMs": r.f32(), "focusedCar": r.i32(),
             "cameraSet": r.string(), "camera": r.string(), "hudPage": r.string()}
        d["replay"] = r.u8() > 0
        if d["replay"]:
            d["replaySessionTimeMs"] = r.f32()
            d["replayRemainingMs"] = r.f32()
        d["timeOfDayMs"] = r.f32()
        d["ambientTemp"] = r.u8()
        d["trackTemp"] = r.u8()
        d["clouds"] = r.u8() / 10
        d["rain"] = r.u8() / 10
        d["wetness"] = r.u8() / 10
        d["bestSessionLap"] = r.lap()
        return kind, d
    if kind == REALTIME_CAR_UPDATE:
        d = {"car": r.u16(), "driver": r.u16(), "driverCount": r.u8(), "gear": r.u8() - 2, "worldX": r.f32(),
             "worldY": r.f32(), "yaw": r.f32(), "location": r.u8(), "kmh": r.u16(), "position": r.u16(),
             "cupPosition": r.u16(), "trackPosition": r.u16(), "spline": r.f32(), "laps": r.u16(), "deltaMs": r.i32(),
             "bestSessionLap": r.lap(), "lastLap": r.lap(), "currentLap": r.lap()}
        return kind, d
    if kind == ENTRY_LIST:
        cid = r.i32()
        return kind, {"connectionId": cid, "cars": [r.u16() for _ in range(r.u16())]}
    if kind == TRACK_DATA:
        d = {"connectionId": r.i32(), "track": r.string(), "trackId": r.i32(), "meters": r.i32()}
        sets = {}
        for _ in range(r.u8()):
            name = r.string()
            sets[name] = [r.string() for _ in range(r.u8())]
        d["cameraSets"] = sets
        d["hudPages"] = [r.string() for _ in range(r.u8())]
        return kind, d
    if kind == ENTRY_LIST_CAR:
        d = {"car": r.u16(), "model": r.u8(), "team": r.string(), "raceNumber": r.i32(), "cup": r.u8(),
             "currentDriver": r.u8(), "nationality": r.u16()}
        drivers = []
        for _ in range(r.u8()):
            drivers.append({"first": r.string(), "last": r.string(), "short": r.string(), "category": r.u8(),
                            "nationality": r.u16()})
        d["drivers"] = drivers
        return kind, d
    if kind == BROADCASTING_EVENT:
        return kind, {"type": r.u8(), "message": r.string(), "timeMs": r.i32(), "car": r.i32()}
    return kind, {}


# ------------------------------------------------------------------ the frame


#: The eight ways to lay the interface's (X, Y) on the ground plane (x, z): swap or not, and each sign.
FRAMES = [(swap, sx, sz) for swap in (False, True) for sx in (1, -1) for sz in (1, -1)]


def place(frame: tuple[bool, int, int], wx: float, wy: float) -> tuple[float, float]:
    swap, sx, sz = frame
    a, b = (wy, wx) if swap else (wx, wy)
    return sx * a, sz * b


class Line:
    """A track's racing line from its course card, for the frame and the heights."""

    def __init__(self, x: list[float], y: list[float], z: list[float], cell: float = 25.0):
        self.x, self.y, self.z = x, y, z
        self.cell = cell
        self.grid: dict[tuple[int, int], list[int]] = {}
        for i, (px, pz) in enumerate(zip(x, z)):
            self.grid.setdefault((int(px // cell), int(pz // cell)), []).append(i)

    @classmethod
    def from_card(cls, path: Path) -> "Line | None":
        try:
            doc = json.loads(Path(path).read_text(encoding="utf-8"))
            line = doc["racingLine"]
            return cls(line["x"], line["y"], line["z"]) if len(line["x"]) > 1 else None
        except (OSError, ValueError, KeyError, TypeError):
            return None

    def nearest(self, x: float, z: float) -> tuple[float, int] | None:
        """(distance on the ground, index) of the line point nearest (x, z) within two cells, else None."""
        cx, cz = int(x // self.cell), int(z // self.cell)
        best = None
        for gx in range(cx - 2, cx + 3):
            for gz in range(cz - 2, cz + 3):
                for i in self.grid.get((gx, gz), ()):
                    d = math.hypot(self.x[i] - x, self.z[i] - z)
                    if best is None or d < best[0]:
                        best = (d, i)
        return best

    def height(self, x: float, z: float) -> float | None:
        hit = self.nearest(x, z)
        return None if hit is None else self.y[hit[1]]


def find_frame(points: list[tuple[float, float]], line: Line, *, tolerance: float = 20.0) -> tuple[bool, int, int] | None:
    """The way of laying (X, Y) that puts most points within `tolerance` metres of the line (at least 80 %)."""
    if len(points) < 10:
        return None
    best, best_share = None, 0.0
    for frame in FRAMES:
        near = 0
        for wx, wy in points:
            x, z = place(frame, wx, wy)
            hit = line.nearest(x, z)
            if hit is not None and hit[0] <= tolerance:
                near += 1
        share = near / len(points)
        if share > best_share:
            best, best_share = frame, share
    return best if best_share >= 0.8 else None


def find_card(track: str, levels: str | Path | None = None) -> Path | None:
    """The ACC tool's course card of `track` in the 3DHeat levels folder (`HEAT3D_LEVELS`), if there is one."""
    root = Path(levels or os.environ.get("HEAT3D_LEVELS") or "")
    if not str(root) or not track:
        return None
    folder = root / GAME / "courses"
    want = track.lower()
    for name in (f"{want}.course.json", f"{want.replace(' ', '_')}.course.json"):
        if (folder / name).is_file():
            return folder / name
    return None


# ------------------------------------------------------------------ the recording


@dataclass
class CarTrack:
    index: int
    samples: list[tuple] = field(default_factory=list)  # (t, wx, wy, yaw, kmh, gear, spline, laps, position, location, driver)
    laps: dict[int, dict] = field(default_factory=dict)  # lap count reached -> the lap the game reported for it
    last_count: int | None = None
    _reached: tuple[int, float] | None = None

    def feed(self, t: float, u: dict) -> None:
        if self.samples and t <= self.samples[-1][0]:
            return  # the same moment again (several car updates per realtime update)
        self.samples.append((t, u["worldX"], u["worldY"], u["yaw"], u["kmh"], u["gear"], u["spline"], u["laps"],
                             u["position"], u["location"], u.get("driver", 0)))
        if self.last_count is not None and u["laps"] == self.last_count + 1:
            self._reached = (u["laps"], t)
        # The finished lap's time may come an update after the count: the last one within 3 s of it counts.
        if self._reached and t - self._reached[1] <= 3.0 and u["laps"] == self._reached[0] and u["lastLap"]["ms"]:
            self.laps[self._reached[0]] = dict(u["lastLap"])
        self.last_count = u["laps"]


class Recording:
    """One session (or one pass through a replay) of every car, as a `heat3d-session` document."""

    def __init__(self, folder: Path, *, started: str, levels: str | Path | None = None):
        self.folder = Path(folder)
        self.levels = levels
        self.started = started
        self.path: Path | None = None  # named when first written: by then the track and session are known
        self.cars: dict[int, CarTrack] = {}
        self.entries: dict[int, dict] = {}
        self.track: dict = {}
        self.session: dict = {}
        self.replay = False

    def feed_car(self, t: float, u: dict) -> None:
        self.cars.setdefault(u["car"], CarTrack(u["car"])).feed(t, u)

    def _frame(self) -> tuple[tuple[bool, int, int] | None, Line | None, Path | None]:
        card = find_card(self.track.get("track", ""), self.levels)
        line = Line.from_card(card) if card else None
        if line is None:
            return None, None, card
        pts = [(s[1], s[2]) for c in self.cars.values() for s in c.samples[:: max(1, len(c.samples) // 50)]
               if s[9] == 1]
        return find_frame(pts, line), line, card

    def car_info(self, index: int, driver: int | None = None) -> dict:
        """The car, named after who drove: `driver` of its team, else who is in it now."""
        e = self.entries.get(index, {})
        model = CAR_MODELS.get(e.get("model")) if e else None
        drivers = e.get("drivers") or []
        at = e.get("currentDriver", 0) if driver is None else driver
        cur = drivers[at] if drivers and at < len(drivers) else (drivers[0] if drivers else None)
        name = f"{cur['first']} {cur['last']}".strip() if cur else f"car {index}"
        info = {"name": name, "carIndex": index}
        if model:
            info["id"] = model
        if e:
            info.update({"raceNumber": e.get("raceNumber"), "team": e.get("team") or None,
                         "cup": CUP_CATEGORIES.get(e.get("cup")), "drivers": [f"{d['first']} {d['last']}".strip() for d in drivers]})
        return {k: v for k, v in info.items() if v not in (None, [], "")}

    def document(self) -> dict | None:
        frame, line, card = self._frame()
        laps = []
        for index in sorted(self.cars):
            c = self.cars[index]
            if len(c.samples) < 2:
                continue
            cut = [0] + [i for i in range(1, len(c.samples)) if c.samples[i][7] != c.samples[i - 1][7]] + [len(c.samples)]
            for a, b in zip(cut, cut[1:]):
                if b - a < 2:
                    continue
                rows = c.samples[a:b]
                reached = c.samples[b][7] if b < len(c.samples) else None
                game_lap = c.laps.get(reached) if reached is not None else None
                complete = bool(game_lap) and a > 0 and rows[0][6] < 0.05
                ch = {"time": [], "x": [], "y": [], "z": [], "yaw": [], "speed": [], "gear": [], "lapFraction": [],
                      "racePosition": [], "inPitLane": []}
                t0 = rows[0][0]
                for t, wx, wy, yaw, kmh, gear, spline, _lapn, pos, loc, _driver in rows:
                    if frame is not None:
                        x, z = place(frame, wx, wy)
                        h = line.height(x, z)
                        y = h if h is not None else 0.0
                    else:
                        x, z, y = wx, wy, 0.0
                    ch["time"].append(round(t - t0, 3))
                    ch["x"].append(round(x, 3))
                    ch["y"].append(round(y, 3))
                    ch["z"].append(round(z, 3))
                    ch["yaw"].append(round(yaw, 4))
                    ch["speed"].append(round(kmh / 3.6, 3))
                    ch["gear"].append(gear)
                    ch["lapFraction"].append(round(spline, 5))
                    ch["racePosition"].append(pos)
                    ch["inPitLane"].append(1 if loc in (2, 3, 4) else 0)
                lap = {"number": rows[0][7] + 1, "complete": complete}
                if complete:
                    lap["seconds"] = game_lap["ms"] / 1000
                    lap["valid"] = not game_lap["invalid"]
                    if any(s is not None for s in game_lap["splits"]):
                        lap["sectorsMs"] = game_lap["splits"]
                # Who drove most of the lap: a team's drivers take turns in one car.
                car = self.car_info(index, Counter(row[10] for row in rows).most_common(1)[0][0])
                laps.append({"format": "heat3d-lap", "version": 1, "game": GAME, "car": car, "lap": lap,
                             "meta": {"source": "acc-broadcasting", "discipline": "circuit"}, "channels": ch})
        if not laps:
            return None
        doc = {
            "format": "heat3d-session",
            "version": 1,
            "game": GAME,
            "track": self.track.get("track"),
            "layout": "",
            "car": {},
            "recordedAt": datetime.now().astimezone().isoformat(timespec="seconds"),
            "source": "acc-broadcasting",
            "frame": "course" if frame is not None else "broadcast",
            "laps": laps,
        }
        if self.track.get("meters"):
            doc["trackLength"] = self.track["meters"]
        if self.session:
            doc["session"] = self.session.get("sessionIndex")
            doc["sessionType"] = SESSION_TYPES.get(self.session.get("sessionType"), str(self.session.get("sessionType")))
        if self.replay:
            doc["fromReplay"] = True
        if card is not None:
            doc["course"] = card.name
        return doc

    def write(self) -> Path | None:
        doc = self.document()
        if doc is None:
            return None
        if self.path is None:
            self.path = named(self.folder, f"{self.started}_acc_all-cars_session", ".json", "acc", {**doc, "car": None})
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(heat3d_check.stamp_lap(doc), separators=(",", ":")), encoding="utf-8")
        tmp.replace(self.path)
        return self.path


class Listener:
    """The recording loop's state, fed one message at a time (the socket stays outside, so tests feed bytes)."""

    def __init__(self, out: Path, *, levels: str | Path | None = None, log=print):
        self.out = Path(out)
        self.levels = levels
        self.log = log
        self.connection: int | None = None
        self.recording: Recording | None = None
        self.written: list[Path] = []
        self.clock: float | None = None
        self.session_key: tuple | None = None
        self.entries: dict[int, dict] = {}
        self.track: dict = {}
        self.want_entries = False
        self._last_write = 0.0
        self._stamp = 0

    def _new_recording(self) -> None:
        self.close()
        self._stamp += 1
        stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S") + (f"_{self._stamp}" if self._stamp > 1 else "")
        self.recording = Recording(self.out, started=stamp, levels=self.levels)
        self.recording.entries = dict(self.entries)  # its own: who has left the race is still who drove
        self.recording.track = self.track

    def close(self) -> None:
        if self.recording is not None and sum(len(c.samples) for c in self.recording.cars.values()) >= 20:
            path = self.recording.write()
            if path is not None and path not in self.written:
                self.written.append(path)
                self.log(f"  {path.name}: {len(self.recording.cars)} cars")
        self.recording = None

    def feed(self, kind: int, d: dict, now: float) -> None:
        if kind == REGISTRATION_RESULT:
            if d["ok"]:
                self.connection = d["connectionId"]
                self.log(f"registered with the game (connection {self.connection})")
            else:
                self.log(f"the game refused the registration: {d['error'] or 'no reason given'}")
        elif kind == REALTIME_UPDATE:
            replay = d["replay"]
            t = (d["replaySessionTimeMs"] if replay else d["sessionTimeMs"]) / 1000.0
            key = (d["sessionIndex"], d["sessionType"], replay, self.track.get("track"))
            if key != self.session_key or (self.clock is not None and t < self.clock - 2.0):
                # Another session, or a replay wound back: a new file.
                self.session_key = key
                self._new_recording()
                self.recording.replay = replay
                self.recording.session = d
            self.clock = t
            if self.recording is not None and now - self._last_write > 30:
                self._last_write = now
                self.recording.write()
        elif kind == REALTIME_CAR_UPDATE:
            if self.recording is not None and self.clock is not None:
                self.recording.feed_car(self.clock, d)
            if d["car"] not in self.entries:
                self.want_entries = True
        elif kind == ENTRY_LIST:
            for i in list(self.entries):
                if i not in d["cars"]:
                    del self.entries[i]
        elif kind == ENTRY_LIST_CAR:
            self.entries[d["car"]] = d
            if self.recording is not None:
                self.recording.entries[d["car"]] = d
        elif kind == TRACK_DATA:
            if self.track.get("track") != d["track"]:
                self.close()  # what was driven belongs to the old track
                self.track = dict(d)
                self.session_key = None


def documents_folder() -> Path:
    """The user's Documents folder (where ACC keeps its Config)."""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes

            buf = ctypes.create_unicode_buffer(wintypes.MAX_PATH)
            if ctypes.windll.shell32.SHGetFolderPathW(None, 5, None, 0, buf) == 0:  # CSIDL_PERSONAL
                return Path(buf.value)
        except Exception:  # noqa: BLE001
            pass
    return Path.home() / "Documents"


def config_path() -> Path:
    return documents_folder() / "Assetto Corsa Competizione" / "Config" / "broadcasting.json"


def read_config(path: Path) -> tuple[dict, str]:
    """broadcasting.json's settings and the text encoding it is in (the game writes UTF-16 LE)."""
    raw = Path(path).read_bytes()
    if raw.startswith(b"\xff\xfe"):
        enc, text = "utf-16", raw.decode("utf-16")
    elif len(raw) > 1 and raw[1:2] == b"\x00":
        enc, text = "utf-16-le", raw.decode("utf-16-le")
    else:
        enc, text = "utf-8", raw.decode("utf-8-sig")
    return json.loads(text), enc


def configure(path: Path | None = None, *, port: int = DEFAULT_PORT, password: str = DEFAULT_PASSWORD) -> str:
    """Switch the interface on: `updListenerPort` (sic, the game's spelling) and the connection password, the
    file backed up first and its other settings and encoding kept. Takes effect when ACC next starts."""
    path = Path(path or config_path())
    settings, enc = ({}, "utf-16-le")
    if path.is_file():
        settings, enc = read_config(path)
        backup = path.with_suffix(".json.heat3d-backup")
        if not backup.exists():
            backup.write_bytes(path.read_bytes())
    if settings.get("updListenerPort") == port and settings.get("connectionPassword") == password:
        return "already set"
    settings["updListenerPort"] = port
    settings["connectionPassword"] = password
    settings.setdefault("commandPassword", "")
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(settings, indent=4)
    path.write_bytes(text.encode("utf-16") if enc == "utf-16" else text.encode(enc))
    return f"port {port} set; restart ACC for it to listen"


def run(out: str | Path, *, host: str = "127.0.0.1", port: int = DEFAULT_PORT, password: str = DEFAULT_PASSWORD,
        interval_ms: int = 100, levels: str | Path | None = None) -> list[Path]:
    """Register with the game and record every car until Ctrl+C; returns the session files written."""
    out = Path(out)
    raw = RawLog(out, f"{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}_acc_broadcasting", game=GAME)
    listener = Listener(out, levels=levels)
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(0.5)
    target = (host, port)
    register = encode_register("3DHeat GameCapture", password, interval_ms)
    last_register = 0.0
    last_entries = 0.0
    last_seen = time.monotonic()
    hinted = False
    try:
        while True:
            now = time.monotonic()
            if listener.connection is None and now - last_register > 3.0:
                last_register = now
                sock.sendto(register, target)
                if now - last_seen > 10 and not hinted:
                    hinted = True
                    print(f"no answer from ACC on {host}:{port}: is the game running, and does {config_path()} "
                          f"set updListenerPort {port}? (`--setup-broadcasting` sets it; restart ACC after)")
            if listener.connection is not None and (listener.want_entries or now - last_entries > 60) and now - last_entries > 1.0:
                last_entries = now
                listener.want_entries = False
                sock.sendto(encode_request(REQUEST_ENTRY_LIST, listener.connection), target)
                sock.sendto(encode_request(REQUEST_TRACK_DATA, listener.connection), target)
            try:
                message, _ = sock.recvfrom(65536)
            except socket.timeout:
                if listener.connection is not None and now - last_seen > 15:
                    print("the game stopped sending; registering again")
                    listener.connection = None
                continue
            except ConnectionResetError:
                continue
            last_seen = now
            try:
                kind, d = decode(message)
            except struct.error:
                raw.keep("malformed", message)
                continue
            raw.keep(INBOUND_NAMES.get(kind, f"type_{kind}"), message, used=kind in (REALTIME_UPDATE, REALTIME_CAR_UPDATE))
            listener.feed(kind, d, now)
    except KeyboardInterrupt:
        pass
    finally:
        if listener.connection is not None:
            try:
                sock.sendto(encode_request(UNREGISTER_COMMAND_APPLICATION, listener.connection), target)
            except OSError:
                pass
        sock.close()
        listener.close()
        raw.close()
    return listener.written
