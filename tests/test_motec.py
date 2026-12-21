"""MoTeC logs as laps, on a made-up circuit in a log written the way MoTeC's are laid out."""

import json
import math
import struct

import numpy as np
import pytest

from heat3d_capture.telemetry import motec

RATE = 50
RADIUS = 100.0
SPEED = 40.0
LAP = 2 * math.pi * RADIUS / SPEED


def drive(laps: float, lead: float = 0.0):
    """Clockwise round a circle in the game's world (seen from above, a right-hander), `lead` seconds of it before the line."""
    t = np.arange(int(round((laps * LAP + lead) * RATE))) / RATE - lead
    a = 2 * math.pi * t / LAP
    x, z = RADIUS * np.cos(a), RADIUS * np.sin(a)
    return t, a, x, z


def channels(laps: float = 2.5, lead: float = 0.0, *, clock: bool = True):
    t, a, x, z = drive(laps, lead)
    one = np.ones(len(t))
    lap = np.floor(t / LAP)
    last = np.where(lap > 0, LAP, 0.0)
    out = [
        ("Car Coord X", "m", -x), ("Car Coord Y", "m", z), ("Car Coord Z", "m", 5 + np.sin(a), 3),
        ("Ground Speed", "km/h", SPEED * 3.6 * one), ("Throttle Pos", "%", 50 + 40 * np.sin(a)), ("Brake Pos", "%", 0 * one),
        ("Clutch Pos", "%", 100 * one), ("Steering Angle", "deg", 90 + 5 * np.sin(a)), ("CG Accel Lateral", "G", -1.6 * one + 0.1 * np.sin(a), 3),
        ("Chassis Yaw Rate", "deg/s", 20 + np.sin(a)), ("Gear", "", 4 * one, 0), ("Tire Slip Angle FL", "deg", -3 + np.sin(a), 3),
        ("Tire Slip Ratio RL", "%", 2 + np.sin(a), 3), ("Suspension Travel FL", "mm", 30 + 10 * np.sin(a)), ("Tire Pressure FL", "psi", 27 + np.sin(a)),
        ("Fuel Level", "l", 30 * one, 0), ("Air Temp", "C", 26 * one, 0), ("Something New", "widgets", 3 + np.sin(a)),
        ("Num Tires Off Track", "", np.where((t > LAP) & (t < LAP + 1), 3, 0), 0), ("Lap Invalidated", "", np.where((t > LAP) & (t < 2 * LAP), 1, 0), 0),
    ]
    if clock:
        out += [("Lap Time", "s", np.mod(t, LAP), 3), ("Last Lap Time", "s", last, 3), ("Session Lap Count", "", lap, 0), ("Car Pos Norm", "", np.mod(t, LAP) / LAP, 4)]
    return out


def beacons(path, times):
    marks = "".join(f'<Marker Version="100" ClassName="BCN" Name="Manual.{i}" Time="{t * 1e6:.6f}"/>' for i, t in enumerate(times))
    path.write_text(f'<?xml version="1.0"?><LDXFile><Layers><Layer><MarkerBlock><MarkerGroup Name="Beacons">{marks}</MarkerGroup></MarkerBlock></Layer>'
                    '<Details><String Id="Fastest Time" Value="0:15.708"/></Details></Layers></LDXFile>', encoding="utf-8")


def test_a_channel_is_read_with_its_unit_rate_and_scale(tmp_path):
    p = motec.write_test_log(tmp_path / "a.ld", channels(), driver="Someone", vehicle="gt_car", venue="ring", session="HOTLAP", note="Tires: Soft (S)")
    log = motec.read(p)
    assert (log.driver, log.vehicle, log.venue, log.session, log.note, log.day) == ("Someone", "gt_car", "ring", "HOTLAP", "Tires: Soft (S)", "2026-12-21")
    speed = log["Ground Speed"]
    assert speed.unit == "km/h" and speed.rate == RATE and np.allclose(speed.values, SPEED * 3.6)
    assert np.abs(log["Car Coord X"].values + drive(2.5)[2]).max() <= 0.0051


def test_shift_multiplier_scale_and_decimals():
    # (raw / scale * 10^-decimals + shift) * multiplier
    first = 0x3448
    head = bytearray(first)
    struct.pack_into("<I", head, 0, 0x40)
    struct.pack_into("<II", head, 8, first, first + 124)
    desc = motec._HEAD.pack(0, 0, first + 124, 2, 0, 3, 2, 10, 5, 3, 4, 1, b"Odd", b"odd", b"x")
    c = motec.parse(bytes(head) + desc + struct.pack("<2h", 80, -40))["Odd"]
    assert c.values.tolist() == pytest.approx([(80 / 4 * 0.1 + 5) * 3, (-40 / 4 * 0.1 + 5) * 3])
    assert c.step == pytest.approx(0.1 / 4 * 3)


def test_a_log_becomes_a_session_with_its_laps(tmp_path):
    p = motec.write_test_log(tmp_path / "stint.ld", channels(), venue="ring", vehicle="gt_car", session="HOTLAP", note="Tires: Soft (S)")
    beacons(tmp_path / "stint.ldx", [0, LAP, 2 * LAP])
    out = motec.convert(p, tmp_path / "out", log=lambda *_: None)
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert out.parent.name == "Ring" and out.name.startswith("Ring_Hotlap_gt-car_2026-12-21-10-20-00-stint")
    assert doc["format"] == "heat3d-session" and doc["game"] == "assetto-corsa" and doc["track"] == "ring" and doc["tyres"] == "Soft (S)"
    heads = [l["lap"] for l in doc["laps"]]
    assert [h["complete"] for h in heads] == [True, True, False]
    assert heads[0]["seconds"] == pytest.approx(LAP, abs=0.002) and heads[1]["seconds"] == pytest.approx(LAP, abs=0.002)
    assert [h["valid"] for h in heads] == [True, False, True] and heads[1]["tyresOut"] == 3
    assert heads[0]["metres"] == pytest.approx(2 * math.pi * RADIUS, rel=0.01)
    ch = doc["laps"][0]["channels"]
    assert len({len(v) for v in ch.values()}) == 1 and ch["time"][0] == 0 and all(b > a for a, b in zip(ch["time"], ch["time"][1:]))
    # In the game's own world, Y up.
    _, a, x, z = drive(1.1)
    assert np.abs(np.array(ch["x"]) - x[: len(ch["x"])]).max() < 0.02 and np.abs(np.array(ch["z"]) - z[: len(ch["z"])]).max() < 0.02
    assert ch["y"][0] == pytest.approx(5, abs=0.01)
    # Units: m/s, rad, m/s2, fractions, metres.
    assert ch["speed"][0] == pytest.approx(SPEED) and ch["slipAngle.FL"][0] == pytest.approx(math.radians(-3), abs=1e-3)
    assert ch["slipRatio.RL"][0] == pytest.approx(0.02, abs=1e-3) and ch["suspensionM.FL"][0] == pytest.approx(0.03, abs=1e-4)
    assert ch["latAcc"][0] == pytest.approx(-1.6 * 9.80665, abs=0.02) and ch["yawRate"][0] == pytest.approx(-math.radians(20), abs=1e-3)
    assert max(ch["throttle"]) <= 0.9001 and ch["clutch"][0] == 0 and ch["gear"][0] == 4
    # The wheel to the right is positive, and full of what the log used when no lock is named.
    assert max(ch["steer"]) == pytest.approx(1, abs=1e-3) and doc["laps"][0]["meta"]["steerLock"] == pytest.approx(95, abs=0.1)
    # What never changes is one value; what the viewer has no name for is kept under its own.
    assert doc["constants"]["fuel"] == 30 and doc["constants"]["Air Temp"] == 26 and "fuel" not in ch
    assert ch["Something New"][0] == pytest.approx(3, abs=0.01) and doc["laps"][0]["units"]["Something New"] == "widgets"


def test_a_named_steering_lock_scales_the_steering(tmp_path):
    log = motec.read(motec.write_test_log(tmp_path / "a.ld", channels()))
    ch = motec.session(log, steer_lock=360)["laps"][0]["channels"]
    assert ch["steer"][0] == pytest.approx(0.25, abs=1e-3)


def test_a_lap_joined_on_its_way_is_not_complete(tmp_path):
    t = [c for c in channels(2.5)]
    cut = int(3 * RATE)
    p = motec.write_test_log(tmp_path / "a.ld", [(n, u, np.asarray(v)[cut:], *d) for n, u, v, *d in t])
    assert [l["lap"]["complete"] for l in motec.session(motec.read(p))["laps"]] == [False, True, False]


def test_without_a_lap_clock_the_beacons_cut_the_laps(tmp_path):
    log = motec.read(motec.write_test_log(tmp_path / "a.ld", channels(3.2, clock=False)))
    marks = [LAP, 2 * LAP, 3 * LAP]
    heads = [l["lap"] for l in motec.session(log, beacons=marks, minimum_metres=50)["laps"]]
    # The first piece began anywhere; the two between beacons are laps.
    assert [h["complete"] for h in heads] == [False, True, True, False]
    assert heads[1]["seconds"] == pytest.approx(LAP, abs=1e-3)


def test_channels_at_other_rates_are_brought_to_the_positions_rate(tmp_path):
    p = motec.write_test_log(tmp_path / "a.ld", channels(1.5))
    log = motec.read(p)
    slow = log["Throttle Pos"]
    slow.values, slow.rate = slow.values[::5], RATE // 5
    ch = motec.session(log)["laps"][0]["channels"]
    assert len(ch["throttle"]) == len(ch["x"]) and ch["throttle"][0] == ch["throttle"][4] != ch["throttle"][5]


def test_a_log_that_does_not_say_where_the_car_was_is_refused_with_the_reason(tmp_path):
    p = motec.write_test_log(tmp_path / "acc.ld", [c for c in channels() if not c[0].startswith("Car Coord")])
    with pytest.raises(motec.Unreadable, match="does not say where the car was"):
        motec.session(motec.read(p))


def test_gps_fixes_are_laid_out_x_east_z_south(tmp_path):
    t, a, x, z = drive(1.5)
    log = motec.read(motec.write_test_log(tmp_path / "g.ld", [c for c in channels(1.5) if not c[0].startswith("Car Coord")]))
    lat0, lon0 = math.radians(45), math.radians(9)
    lat, lon = lat0 - (z - z[0]) / motec.EARTH, lon0 + (x - x[0]) / motec.EARTH / math.cos(lat0)
    log.channels["GPS Latitude"] = motec.Channel("GPS Latitude", "", "deg", RATE, np.degrees(lat), 0)
    log.channels["GPS Longitude"] = motec.Channel("GPS Longitude", "", "deg", RATE, np.degrees(lon), 0)
    doc = motec.session(log)
    ch = doc["laps"][0]["channels"]
    assert doc["game"] == "motec" and np.abs(np.array(ch["x"]) - (x - x[0])[: len(ch["x"])]).max() < 0.02
    assert np.abs(np.array(ch["z"]) - (z - z[0])[: len(ch["z"])]).max() < 0.02


def test_damaged_logs_are_refused(tmp_path):
    p = motec.write_test_log(tmp_path / "a.ld", channels())
    data = bytearray(p.read_bytes())
    with pytest.raises(motec.Unreadable, match="not a MoTeC"):
        motec.parse(b"RIFF" + bytes(4000))
    with pytest.raises(motec.Unreadable, match="cut short"):
        motec.parse(bytes(data[: len(data) // 2]))
    loop = bytearray(data)
    struct.pack_into("<I", loop, 0x3448 + 4, 0x3448)
    with pytest.raises(motec.Unreadable, match="circle"):
        motec.parse(bytes(loop))
    away = bytearray(data)
    struct.pack_into("<I", away, 0x3448 + 4, len(data) + 5)
    with pytest.raises(motec.Unreadable, match="past the file"):
        motec.parse(bytes(away))


def test_an_ldx_with_entities_is_refused(tmp_path):
    p = tmp_path / "a.ldx"
    p.write_text('<!DOCTYPE x [<!ENTITY a "aaaa">]><LDXFile>&a;</LDXFile>', encoding="utf-8")
    with pytest.raises(motec.Unreadable):
        motec.read_ldx(p)
    p.write_text("nothing", encoding="utf-8")
    with pytest.raises(motec.Unreadable):
        motec.read_ldx(p)


def test_the_command_converts_a_folder_and_says_what_it_could_not_read(tmp_path, capsys):
    from heat3d_capture.__main__ import main

    (tmp_path / "in").mkdir()
    motec.write_test_log(tmp_path / "in" / "one.ld", channels())
    motec.write_test_log(tmp_path / "in" / "acc.ld", [c for c in channels() if not c[0].startswith("Car Coord")])
    assert main(["motec", str(tmp_path / "in"), "-o", str(tmp_path / "out"), "--layout", "gp"]) == 1
    said = capsys.readouterr()
    assert "acc.ld" in said.err and "does not say where" in said.err and "2 complete laps" in said.out
    files = list((tmp_path / "out").rglob("*.session.json"))
    assert len(files) == 1 and json.loads(files[0].read_text(encoding="utf-8"))["layout"] == "gp"
    assert main(["motec", str(tmp_path / "nothing"), "-o", str(tmp_path / "out")]) == 2
