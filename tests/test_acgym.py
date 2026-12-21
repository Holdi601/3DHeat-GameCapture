"""The AssettoCorsaGym dataset's files as laps, on a made-up tree of made-up files."""

import csv
import json
import math
import pickle

import numpy as np

from heat3d_capture.telemetry import acgym, motec
from tests.test_motec import LAP, RADIUS, SPEED, channels

RATE = 25


def samples(laps: float = 2.5, *, scale: float = 1.0, names: str = "gym"):
    """An agent's episode at 25 samples a second, clockwise round the circle; the clock counts `scale` seconds a unit."""
    t = np.arange(int(round(laps * LAP * RATE))) / RATE
    a = 2 * math.pi * t / LAP
    x, z = RADIUS * np.cos(a), RADIUS * np.sin(a)
    lap = np.floor(t / LAP)
    rows = []
    for i in range(len(t)):
        row = {
            "currentTime": (t[i] % LAP) / scale, "LapCount": float(lap[i]), "world_position_x": z[i], "world_position_y": x[i],
            "speed": SPEED, "accStatus": 0.5, "brakeStatus": 0.0, "steerAngle": 5.0, "actualGear": 5.0, "RPM": 6000.0 + i % 7,
            "NormalizedSplinePosition": (t[i] % LAP) / LAP, "out_of_track": 1.0 if LAP < t[i] < LAP + 1 else 0.0,
        }
        if names == "gym":
            row["iLastTime"] = LAP * 1000.0 if lap[i] > 0 else 0.0
        else:
            row.update({"lastLapTime": LAP if lap[i] > 0 else 0.0, "lap invalidated": 1.0 if 2 * LAP < t[i] else 0.0, "car coord z": 5.0,
                        "tire temp core fl": 80.0 + math.sin(a[i]), "ride height fl": 40.0 + math.sin(a[i]), "air temp": 26.0, "abs enabled": 1.0})
        rows.append(row)
    return rows


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    return path


def test_an_episode_is_cut_into_its_laps_in_the_game_frame():
    doc = acgym.episode(samples(), {}, steer_lock=320)
    laps = doc["laps"]
    assert [l["lap"]["complete"] for l in laps] == [True, True, False]
    assert all(abs(l["lap"]["seconds"] - LAP) < 0.001 for l in laps[:2])
    first = laps[0]["channels"]
    # The dataset's world_position_y is the game's x, its world_position_x the game's z.
    assert abs(first["x"][0] - RADIUS) < 0.01 and abs(first["z"][0]) < 0.01
    assert abs(first["steer"][0] - 5 / 320) < 1e-3 and first["gear"][0] == 4
    assert laps[0]["meta"]["height"] == "not recorded"
    assert laps[1]["lap"]["outOfTrack"] and not laps[0]["lap"]["outOfTrack"]
    # What never changed is said once, the pedals stay channels.
    assert "accStatus" not in first and "throttle" in first and doc["constants"].get("speed") is None


def test_a_clock_of_thousands_of_seconds_and_the_logs_own_names():
    doc = acgym.episode(samples(scale=1000.0, names="acti"), {}, steer_lock=320)
    laps = doc["laps"]
    assert abs(laps[0]["lap"]["seconds"] - LAP) < 0.001
    assert [l["lap"].get("valid") for l in laps[:2]] == [True, True] and laps[2]["lap"]["valid"] is False
    ch = laps[0]["channels"]
    assert ch["y"][0] == 5.0 and "height" not in laps[0]["meta"]
    assert "tireTemp.FL" in ch and abs(ch["rideHeight.FL"][0] - 0.040) < 1e-4
    assert acgym.conditions(doc) == {"airTempC": 26.0, "abs": True}


def test_mech_damage_is_no_condition():
    doc = {"constants": {"AID Mech Damage": 0.3, "Air Temp": 20.0, "ABS Enabled": 0.0}}
    assert acgym.conditions(doc) == {"airTempC": 20.0, "abs": False}


def test_the_pickle_beside_is_read_without_running_it(tmp_path):
    p = tmp_path / "20240101_101010.000_raw_data.pkl"
    p.write_bytes(pickle.dumps({"states": samples(1.2, names="acti"), "static_info": {"track": "test"}}, protocol=4))
    rows, info = acgym._rows(p)
    assert len(rows) == len(samples(1.2)) and info == {"track": "test"}


def tree(tmp_path):
    root = tmp_path / "data_sets"
    ld = channels()
    for folder in ("ks_test-layout_a", "test_alias"):
        laps = root / folder / "bmw_z4_gt3" / "20240101_AB" / "laps"
        laps.mkdir(parents=True)
        motec.write_test_log(laps / "ks_test_&_bmw_z4_gt3_&_Some Name_&_stint_1.ld", ld, driver="Some Name", vehicle="bmw_z4_gt3", venue="ks_test")
    (root / "MPC").mkdir()
    motec.write_test_log(root / "MPC" / "ks_test-layout_a_&_dallara_f317_&_MPC_&_stint_2.ld", ld, vehicle="dallara_f317", venue="ks_test")
    run = root / "ks_test-layout_a" / "ks_mazda_miata" / "20240102_SAC"
    write_csv(run / "laps" / "20240102_101010.000_raw_data.csv", samples())
    write_csv(run / "eval" / "best" / "other_track" / "ks_mazda_miata" / "laps" / "20240103_101010.000_raw_data.csv", samples())
    # A csv beside its pickle is the same episode.
    write_csv(run / "laps" / "20240102_111111.000_raw_data.csv", samples(1.2))
    (run / "laps" / "20240102_111111.000_raw_data.pkl").write_bytes(pickle.dumps({"states": samples(1.2), "static_info": ""}, protocol=4))
    return tmp_path


def test_recordings_are_found_once_with_their_driver_from_the_folder(tmp_path):
    found = acgym.recordings(tree(tmp_path))
    seen = sorted((r.track, r.layout, r.car, r.driver, r.kind, r.path.suffix) for r in found)
    assert seen == [
        ("ks_test", "layout_a", "bmw_z4_gt3", "AB", "human", ".ld"),
        ("ks_test", "layout_a", "dallara_f317", "MPC", "mpc", ".ld"),
        ("ks_test", "layout_a", "ks_mazda_miata", "SAC", "ai", ".csv"),
        ("ks_test", "layout_a", "ks_mazda_miata", "SAC", "ai", ".pkl"),
        ("other_track", None, "ks_mazda_miata", "SAC", "ai", ".csv"),
    ]


def test_a_run_writes_credited_laps_and_an_index(tmp_path):
    out = tmp_path / "out"
    assert acgym.run(tree(tmp_path / "in"), out) == 0
    index = json.loads((out / "index.json").read_text(encoding="utf-8"))
    assert index["credits"]["license"] == "CC BY 4.0" and len(index["recordings"]) == 5
    for e in index["recordings"]:
        text = (out / e["file"]).read_text(encoding="utf-8")
        doc = json.loads(text)
        assert doc["credits"] == acgym.CREDIT and doc["driver"]["type"] == e["type"]
        # The name in the logs never leaves them.
        assert "Some Name" not in text and "Some" not in e["file"]
    files = sorted(e["file"] for e in index["recordings"] if e["type"] == "ai")
    assert any(f.endswith("-AI-SAC-eval-best.session.json") for f in files) and files[0].startswith("Ks-Test-Layout-A/")
    human = next(e for e in index["recordings"] if e["type"] == "human")
    assert human["file"].endswith("-AB-stint1.session.json") and human["conditions"]["airTempC"] == 26
    # An episode's conditions, where its samples carry them.
    assert next(e for e in index["recordings"] if e["file"].endswith("-AI-SAC.session.json"))["conditions"] is None
    # A second run leaves what is there.
    assert acgym.run(tmp_path / "in", out) == 0
