"""ACC's broadcasting interface, on messages built the way the game sends them (made-up data only)."""

from __future__ import annotations

import json
import math
import struct

import pytest

from heat3d_capture.telemetry import accbroadcast as ab


def s(text: str) -> bytes:
    raw = text.encode("utf-8")
    return struct.pack("<H", len(raw)) + raw


def lap(ms=None, car=0, splits=(), invalid=False) -> bytes:
    out = struct.pack("<iHHB", ab.NO_TIME if ms is None else ms, car, 0, len(splits))
    out += b"".join(struct.pack("<i", x) for x in splits)
    return out + bytes([int(invalid), int(not invalid), 0, 0])


def registration(cid=7, ok=True) -> bytes:
    return struct.pack("<BiBB", ab.REGISTRATION_RESULT, cid, int(ok), 1) + s("" if ok else "wrong password")


def realtime(t_ms: float, *, session=1, stype=10, replay=False, replay_ms=0.0) -> bytes:
    out = struct.pack("<BHHBBffi", ab.REALTIME_UPDATE, 3, session, stype, 5, t_ms, 3_600_000.0, 0)
    out += s("set1") + s("cam1") + s("Basic HUD") + bytes([int(replay)])
    if replay:
        out += struct.pack("<ff", replay_ms, 1000.0)
    out += struct.pack("<f", 50_000_000.0) + bytes([21, 30, 2, 0, 0]) + lap()
    return out


def car_update(car: int, wx: float, wy: float, *, laps: int, spline: float, last_ms=None, kmh=180, gear=4, loc=1) -> bytes:
    out = struct.pack("<BHHBBfffBHHHHfHi", ab.REALTIME_CAR_UPDATE, car, 0, 1, gear + 2, wx, wy, 0.5, loc, kmh, car + 1,
                      car + 1, car + 1, spline, laps, 0)
    return out + lap() + lap(last_ms, car, (30_000, 31_000, 32_000)) + lap()


def entry_car(car: int, model: int, first: str, last: str, number: int) -> bytes:
    out = struct.pack("<BHB", ab.ENTRY_LIST_CAR, car, model) + s("Team " + last) + struct.pack("<iBBH", number, 0, 0, 1)
    return out + bytes([1]) + s(first) + s(last) + s(last[:3].upper()) + struct.pack("<BH", 2, 1)


def track_data(name="testring", meters=1257) -> bytes:
    out = struct.pack("<Bi", ab.TRACK_DATA, 7) + s(name) + struct.pack("<ii", 3, meters)
    out += bytes([1]) + s("Drivable") + bytes([2]) + s("Chase") + s("Cockpit")
    return out + bytes([1]) + s("Basic HUD")


def test_register_and_requests_are_the_protocols_bytes():
    msg = ab.encode_register("app", "asd", 100, "")
    assert msg == bytes([1, 4]) + s("app") + s("asd") + struct.pack("<i", 100) + s("")
    assert ab.encode_request(ab.REQUEST_ENTRY_LIST, 7) == struct.pack("<Bi", 10, 7)
    with pytest.raises(ValueError):
        ab.encode_request(51, 7)  # a replay command: never sent


def test_every_inbound_message_decodes():
    kind, d = ab.decode(registration())
    assert kind == ab.REGISTRATION_RESULT and d["ok"] and d["connectionId"] == 7
    kind, d = ab.decode(realtime(12_345.0, replay=True, replay_ms=9_000.0))
    assert d["replay"] and d["replaySessionTimeMs"] == 9_000.0 and d["hudPage"] == "Basic HUD" and d["clouds"] == 0.2
    kind, d = ab.decode(car_update(3, 10.0, -20.0, laps=2, spline=0.25, last_ms=93_000, gear=3))
    assert (d["car"], d["gear"], d["laps"], d["kmh"]) == (3, 3, 2, 180)
    assert d["lastLap"]["ms"] == 93_000 and d["lastLap"]["splits"] == [30_000, 31_000, 32_000]
    assert d["bestSessionLap"]["ms"] is None
    kind, d = ab.decode(entry_car(3, 30, "Ann", "Example", 99))
    assert d["model"] == 30 and d["drivers"][0]["last"] == "Example" and d["raceNumber"] == 99
    kind, d = ab.decode(track_data())
    assert d["track"] == "testring" and d["meters"] == 1257 and d["cameraSets"]["Drivable"] == ["Chase", "Cockpit"]
    kind, d = ab.decode(struct.pack("<BB", 7, 5) + s("lap") + struct.pack("<ii", 1000, 3))
    assert kind == ab.BROADCASTING_EVENT and d["car"] == 3
    with pytest.raises(struct.error):
        ab.decode(car_update(3, 0, 0, laps=0, spline=0)[:20])


def _course(levels, radius=200.0, n=400):
    folder = levels / ab.GAME / "courses"
    folder.mkdir(parents=True)
    a = [2 * math.pi * i / n for i in range(n)]
    line = {"x": [radius * math.sin(t) for t in a], "y": [5.0 + math.sin(t) for t in a],
            "z": [radius * (1 - math.cos(t)) for t in a]}
    (folder / "testring.course.json").write_text(json.dumps({"format": "heat3d-ac-track", "racingLine": line}), encoding="utf-8")


def _drive(listener, *, laps=2.6, radius=200.0, dt=0.1, speed=40.0):
    """Two cars round the ring; the interface's X/Y lie swapped and mirrored against the course's x/z."""
    period = 2 * math.pi * radius / speed
    listener.feed(*ab.decode(registration()), 0.0)
    listener.feed(*ab.decode(track_data()), 0.0)
    for car, model, name in ((0, 30, ("Ann", "Example")), (1, 50, ("Bo", "Sample"))):
        listener.feed(*ab.decode(entry_car(car, model, name[0], name[1], 10 + car)), 0.0)
    steps = int(laps * period / dt)
    for k in range(steps):
        t = k * dt
        listener.feed(*ab.decode(realtime(t * 1000)), t)
        for car in (0, 1):
            frac = (t / period - 0.02 * car) % 1.0
            done = int(t / period - 0.02 * car) if t / period >= 0.02 * car else 0
            ang = 2 * math.pi * frac
            x, z = radius * math.sin(ang), radius * (1 - math.cos(ang))
            wx, wy = z, -x  # swap, and X mirrored
            last = int(period * 1000) if done else None
            listener.feed(*ab.decode(car_update(car, wx, wy, laps=done, spline=frac, last_ms=last)), t)


def test_every_car_on_the_course_frame(tmp_path):
    levels = tmp_path / "levels"
    _course(levels)
    listener = ab.Listener(tmp_path / "out", levels=levels, log=lambda *_: None)
    _drive(listener)
    listener.close()
    assert len(listener.written) == 1
    doc = json.loads(listener.written[0].read_text(encoding="utf-8"))
    assert doc["format"] == "heat3d-session" and doc["game"] == ab.GAME and doc["frame"] == "course"
    assert doc["track"] == "testring" and doc["sessionType"] == "race" and doc["trackLength"] == 1257
    cars = {l["car"]["id"] for l in doc["laps"]}
    assert cars == {"bmw_m4_gt3", "alpine_a110_gt4"}
    full = [l for l in doc["laps"] if l["lap"]["complete"]]
    assert len(full) == 2 and all(l["lap"]["seconds"] == pytest.approx(31.415, abs=0.01) for l in full)
    assert all(l["lap"]["sectorsMs"] == [30_000, 31_000, 32_000] for l in full)
    one = full[0]
    assert one["car"]["name"] in ("Ann Example", "Bo Sample") and one["car"]["raceNumber"] in (10, 11)
    ch = one["channels"]
    # On the course: back in its frame, at its height.
    for x, y, z in zip(ch["x"][::20], ch["y"][::20], ch["z"][::20]):
        assert math.hypot(x, z - 200.0) == pytest.approx(200.0, abs=0.5)
        assert 3.9 <= y <= 6.1
    assert ch["speed"][0] == pytest.approx(50.0) and ch["gear"][0] == 4


def test_each_lap_has_who_drove_it_also_after_they_changed_seats_or_left(tmp_path):
    listener = ab.Listener(tmp_path / "out", levels=tmp_path / "none", log=lambda *_: None)
    people = [{"first": n, "last": "Example", "short": n[:3], "category": 1, "nationality": 1} for n in ("Ann", "Bo")]
    listener.feed(ab.TRACK_DATA, {"track": "testring", "meters": 1000}, 0.0)
    listener.feed(*ab.decode(realtime(0.0)), 0.0)
    listener.feed(ab.ENTRY_LIST_CAR, {"car": 4, "model": 30, "team": "T", "raceNumber": 9, "cup": 0, "currentDriver": 0, "nationality": 1, "drivers": people}, 0.0)
    for k in range(1, 60):
        listener.feed(*ab.decode(realtime(k * 100.0)), k / 10)
        _, u = ab.decode(car_update(4, k, 0.0, laps=k // 30, spline=(k % 30) / 30))
        listener.feed(ab.REALTIME_CAR_UPDATE, {**u, "driver": k // 30}, k / 10)
    listener.feed(ab.ENTRY_LIST_CAR, {"car": 4, "model": 30, "team": "T", "raceNumber": 9, "cup": 0, "currentDriver": 1, "nationality": 1, "drivers": people}, 6.0)
    listener.feed(ab.ENTRY_LIST, {"connectionId": 7, "cars": []}, 6.0)
    listener.close()
    doc = json.loads(listener.written[0].read_text(encoding="utf-8"))
    assert [l["car"]["name"] for l in doc["laps"]] == ["Ann Example", "Bo Example"]


def test_without_a_course_the_file_says_so(tmp_path):
    listener = ab.Listener(tmp_path / "out", levels=tmp_path / "none", log=lambda *_: None)
    _drive(listener, laps=1.3)
    listener.close()
    doc = json.loads(listener.written[0].read_text(encoding="utf-8"))
    assert doc["frame"] == "broadcast" and all(y == 0 for l in doc["laps"] for y in l["channels"]["y"])


def test_a_replay_wound_back_starts_a_new_file(tmp_path):
    listener = ab.Listener(tmp_path / "out", log=lambda *_: None)
    listener.feed(*ab.decode(track_data()), 0.0)
    for t in [i * 0.1 for i in range(40)] + [i * 0.1 for i in range(40)]:
        listener.feed(*ab.decode(realtime(0, replay=True, replay_ms=t * 1000)), 0.0)
        listener.feed(*ab.decode(car_update(0, t, 0.0, laps=0, spline=t / 100)), 0.0)
    listener.close()
    assert len(listener.written) == 2
    assert json.loads(listener.written[0].read_text(encoding="utf-8"))["fromReplay"] is True


def test_configure_keeps_the_games_encoding_and_settings(tmp_path):
    cfg = tmp_path / "broadcasting.json"
    cfg.write_bytes(json.dumps({"updListenerPort": 0, "connectionPassword": "", "commandPassword": "x", "other": 1}).encode("utf-16-le"))
    assert "port 9000" in ab.configure(cfg)
    settings, enc = ab.read_config(cfg)
    assert enc == "utf-16-le" and settings == {"updListenerPort": 9000, "connectionPassword": "asd", "commandPassword": "x", "other": 1}
    assert (tmp_path / "broadcasting.json.heat3d-backup").is_file()
    assert ab.configure(cfg) == "already set"
