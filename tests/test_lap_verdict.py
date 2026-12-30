"""Every recorded lap carries its verdict (`heat3d_check.check_lap`) in the file."""

import json
import math

from heat3d_capture.telemetry.lapfile import Run, write


def test_a_written_lap_says_whether_it_is_whole(tmp_path):
    turn = [2 * math.pi * i / 600 for i in range(601)]
    frames = [{"time": i / 10, "x": 400 + 380 * math.cos(a), "y": 0.0, "z": 380 * math.sin(a), "speed": 39.8} for i, a in enumerate(turn)]
    for part, verdict in ((frames, "good"), (frames[:200] + frames[260:], "incomplete")):
        path = write(Run(1, part, 60.0, True), tmp_path / verdict, game="made-up", meta={})
        check = json.loads(path.read_text(encoding="utf-8"))["selfCheck"]["check"]
        assert check["verdict"] == verdict, check["reasons"]
