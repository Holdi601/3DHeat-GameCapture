"""Pickles from outside: plain data comes out as it went in, and nothing else in one ever runs."""

import pickle
import pickletools
import struct

import numpy as np
import pytest

from heat3d_capture.telemetry import safepickle
from heat3d_capture.telemetry.safepickle import Refused, loads


def test_plain_data_and_arrays_come_out_as_they_went_in():
    data = {
        "states": [{"speed": 12.5, "gear": 3, "on": True, "none": None, "name": "x", "f": np.float64(0.25), "n": np.int64(7),
                    "sensors": np.arange(11, dtype=np.float64)} for _ in range(3)],
        "grid": np.arange(12, dtype=np.uint8).reshape(3, 4), "fortran": np.asfortranarray(np.arange(6.0).reshape(2, 3)),
        "big": np.arange(3, dtype=">i4"), "pair": (1, "two", [3.0]), "empty": np.zeros((0, 4), np.float32), "text": np.array(["a", "bc"]),
    }
    for protocol in range(2, pickle.HIGHEST_PROTOCOL + 1):
        if protocol == 2:  # numpy writes bytes as a call of its own before protocol 3
            with pytest.raises(Refused):
                loads(pickle.dumps(data, protocol))
            continue
        out = loads(pickle.dumps(data, protocol))
        assert out["states"][2]["f"] == 0.25 and out["states"][0]["n"] == 7 and out["states"][1]["none"] is None
        np.testing.assert_array_equal(out["states"][1]["sensors"], np.arange(11))
        for key in ("grid", "fortran", "big", "empty", "text"):
            np.testing.assert_array_equal(out[key], data[key])
        assert out["pair"] == (1, "two", [3.0])


class Call:
    """Pickles as a call of `fn`: what a hostile pickle is made of."""

    def __init__(self, fn, *args):
        self.fn, self.args = fn, args

    def __reduce__(self):
        return self.fn, self.args


def _touch(path):
    open(path, "w").close()


@pytest.mark.parametrize("protocol", range(0, pickle.HIGHEST_PROTOCOL + 1))
def test_a_hostile_pickle_does_nothing(tmp_path, protocol):
    import builtins
    import os

    flag = tmp_path / "ran"
    line = f"open({str(flag)!r}, 'w').close()"
    hostile = [Call(builtins.exec, line), Call(builtins.eval, line), Call(os.system, f'echo x> "{flag}"'), Call(_touch, str(flag)),
               Call(builtins.getattr, "x", "upper"), Call(pickle.loads, pickle.dumps(Call(builtins.exec, line)))]
    for thing in hostile:
        for wrapped in (thing, {"states": [thing]}, [1.0, (thing,)]):
            with pytest.raises(Refused):
                loads(pickle.dumps(wrapped, protocol))
            assert not flag.exists()
    # The same bytes do run where a pickle is loaded, so the test is one.
    pickle.loads(pickle.dumps(hostile[0], protocol))
    assert flag.exists()


def test_arrays_of_objects_and_numpys_other_calls_are_refused():
    with pytest.raises(Refused):
        loads(pickle.dumps(np.array([{}, []], dtype=object), 4))
    with pytest.raises(Refused):
        loads(pickle.dumps(np.zeros(2, dtype=[("a", "f8")]), 4))
    for module, name in (("numpy", "load"), ("numpy", "fromfile"), ("numpy.core.multiarray", "fromstring"), ("numpy.testing", "runstring"),
                         ("pandas.core.frame", "DataFrame"), ("copyreg", "_reconstructor"), ("builtins", "getattr")):
        with pytest.raises(Refused, match="names"):
            loads(b"c" + module.encode() + b"\n" + name.encode() + b"\n.")


def test_steps_that_load_or_build_objects_are_refused():
    # persistent ids, extension registry, INST and NEWOBJ: all ways to have something looked up or called.
    for program in (b"P1\n.", b"(Q.", b"\x82\x01.", b"(ios\nsystem\n.", b"\x80\x02)\x81."):
        with pytest.raises(Refused):
            loads(program)


def test_a_pickle_that_doubles_itself_or_holds_itself_ends_soon():
    steps = b"]\x940"
    for k in range(60):  # a list of the list before, twice
        steps += b"](h" + bytes([k]) + b"h" + bytes([k]) + b"e\x940"
    loads(b"\x80\x04" + steps + b"h\x3c.")
    a: list = []
    a.append(a)
    out = loads(pickle.dumps(a, 4))
    assert out[0] is out


def test_damaged_and_oversized_pickles_are_refused():
    whole = pickle.dumps({"a": np.arange(100.0), "b": [1, 2, 3]}, 4)
    for cut in range(0, len(whole) - 1, 7):
        with pytest.raises(Refused):
            loads(whole[:cut])
    with pytest.raises(Refused):
        loads(pickle.dumps(np.zeros(1000), 4), limit=4000)
    with pytest.raises(Refused):  # says it is far longer than it is
        loads(b"\x80\x04\x8e" + struct.pack("<Q", 1 << 60) + b"abc.")
    fake = pickle.dumps(np.zeros(4), 4).replace(b"K\x04\x85", b"K\x09\x85")
    assert any(op.name == "BININT1" and arg == 9 for op, arg, _ in pickletools.genops(fake))
    with pytest.raises(Refused, match="shape"):
        loads(fake)


def test_the_reader_has_no_way_to_load():
    source = open(safepickle.__file__, encoding="utf-8").read()
    code = source.split('"""', 2)[2]
    for word in ("pickle.load", "Unpickler", "__import__", "importlib", "eval(", "exec(", "find_class", "allow_pickle"):
        assert word not in code
