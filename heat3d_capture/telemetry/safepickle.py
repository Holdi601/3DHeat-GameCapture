"""
Python pickles from outside, read without running anything in them.

A pickle is a small program: `pickle.load` calls whatever it names, so a pickle
from the internet can do anything the user can. This reader never loads one. It
walks the program's steps (`pickletools.genops`, which only splits the bytes),
builds plain values itself - numbers, text, lists, dicts, tuples - and knows
a few names, for numpy's arrays, numbers and kinds of number, which it makes from
their bytes with code of its own. Nothing is imported or called on the pickle's
word: any other name, any step not listed here, a kind of number that holds
Python objects, or more data than `limit` ends the reading with `Refused`.
"""

from __future__ import annotations

import math
import pickletools
from pathlib import Path

import numpy as np


class Refused(ValueError):
    """The pickle wants more than plain data, or is damaged."""


#: What may be named, and what it stands for here. Never looked up, only compared.
_NAMES = {
    ("numpy", "dtype"): "dtype",
    ("numpy", "ndarray"): "ndarray",
    ("numpy.core.multiarray", "scalar"): "scalar",
    ("numpy._core.multiarray", "scalar"): "scalar",
    ("numpy.core.multiarray", "_reconstruct"): "reconstruct",
    ("numpy._core.multiarray", "_reconstruct"): "reconstruct",
    ("numpy.core.numeric", "_frombuffer"): "frombuffer",
    ("numpy._core.numeric", "_frombuffer"): "frombuffer",
}
#: Kinds of number an array may hold: signed, unsigned, floating, yes/no, text. No objects, no records.
_KINDS = frozenset("iufbSU")

_MARK = object()
_LEAVES = frozenset((int, float, str, bytes, bytearray, bool, type(None)))


class _Name:
    __slots__ = ("what",)

    def __init__(self, what: str):
        self.what = what


class _Dtype:
    __slots__ = ("dtype",)

    def __init__(self, dtype: np.dtype):
        self.dtype = dtype


class _Array:
    """An array being filled in: numpy pickles an empty one first, then its state."""

    __slots__ = ("array",)

    def __init__(self) -> None:
        self.array: np.ndarray | None = None


_PLAIN = {"NONE": None, "NEWTRUE": True, "NEWFALSE": False}
_VALUES = frozenset((
    "BININT", "BININT1", "BININT2", "INT", "LONG", "LONG1", "LONG4", "FLOAT", "BINFLOAT", "SHORT_BINUNICODE", "BINUNICODE",
    "BINUNICODE8", "UNICODE", "BINBYTES", "SHORT_BINBYTES", "BINBYTES8", "BYTEARRAY8", "BINSTRING", "SHORT_BINSTRING", "STRING",
))
_EMPTY = {"EMPTY_LIST": list, "EMPTY_DICT": dict}


def load(path: str | Path, *, limit: int = 2 << 30):
    path = Path(path)
    if path.stat().st_size > limit:
        raise Refused(f"larger than {limit >> 20} MB")
    with path.open("rb") as f:
        return _run(f, limit)


def loads(data: bytes, *, limit: int = 2 << 30):
    return _run(data, limit)


def _dtype(args) -> _Dtype:
    if not isinstance(args, tuple) or not 1 <= len(args) <= 3 or not isinstance(args[0], str):
        raise Refused("a kind of number in a form not known here")
    if any(not isinstance(a, (bool, int)) for a in args[1:]):
        raise Refused("a kind of number in a form not known here")
    code = args[0]
    # `f8`, `<i4`, `S12`: a letter for the kind and a size, nothing longer.
    bare = code.lstrip("<>|=")
    if not bare or bare[0] not in _KINDS or not bare[1:].isdigit() or len(code) > 12:
        raise Refused(f"arrays of {code[:40]!r}")
    try:
        return _Dtype(np.dtype(code))
    except (TypeError, ValueError):
        raise Refused(f"arrays of {code[:40]!r}") from None


def _shape(value) -> tuple[int, ...]:
    if isinstance(value, int) and not isinstance(value, bool):
        value = (value,)
    if not isinstance(value, tuple) or len(value) > 32 or any(not isinstance(n, int) or isinstance(n, bool) or n < 0 for n in value):
        raise Refused("an array without a proper shape")
    return value


def _filled(raw, dtype, shape, order, hold) -> np.ndarray:
    if not isinstance(dtype, _Dtype) or not isinstance(raw, (bytes, bytearray)):
        raise Refused("an array that is not made of bytes")
    shape = _shape(shape)
    if dtype.dtype.itemsize * math.prod(shape) != len(raw):
        raise Refused("an array whose bytes do not fit its shape")
    hold(len(raw))
    return np.frombuffer(bytes(raw), dtype.dtype).reshape(shape, order="F" if order == "F" else "C").copy()


def _call(fn, args, hold):
    if not isinstance(fn, _Name) or not isinstance(args, tuple):
        raise Refused("a call of something that is not in the list")
    if fn.what == "dtype":
        return _dtype(args)
    if fn.what == "scalar":
        if len(args) != 2:
            raise Refused("a number in a form not known here")
        return _filled(args[1], args[0], (), "C", hold).item()
    if fn.what == "reconstruct":
        if len(args) != 3 or not isinstance(args[0], _Name) or args[0].what != "ndarray":
            raise Refused("an array of a class of its own")
        return _Array()
    if fn.what == "frombuffer":
        if len(args) != 4:
            raise Refused("an array in a form not known here")
        return _filled(args[0], args[1], args[2], args[3], hold)
    raise Refused(f"a call of {fn.what}")


def _build(thing, state, hold):
    if isinstance(thing, _Dtype):
        # (version, byte order, base, names, fields, size, alignment, flags): anything but the byte order must be empty.
        if not isinstance(state, tuple) or len(state) < 8 or state[1] not in ("<", ">", "|", "=") or any(v is not None for v in state[2:5]):
            raise Refused("a kind of number with parts of its own")
        if state[1] in "<>":
            thing.dtype = thing.dtype.newbyteorder(state[1])
        return
    if isinstance(thing, _Array):
        if not isinstance(state, tuple) or len(state) != 5:
            raise Refused("an array in a form not known here")
        _version, shape, dtype, fortran, raw = state
        thing.array = _filled(raw, dtype, shape, "F" if fortran else "C", hold)
        return
    raise Refused("an object with a state of its own")


def _finished(value, done: dict[int, object], depth: int = 0):
    """
    The value with the arrays in place of what stood for them; names on their own are no data. `done` holds what was
    seen: a pickle can point at one list many times over, and following every pointer would never end.
    """
    kind = type(value)
    if kind in _LEAVES:
        return value
    if id(value) in done:
        return done[id(value)]
    if depth > 100:
        raise Refused("nested too deep")
    if kind is _Array:
        if value.array is None:
            raise Refused("an array that was never filled")
        return value.array
    if kind is _Dtype:
        return str(value.dtype)
    if kind is np.ndarray:
        return value
    if kind is tuple:
        done[id(value)] = out = tuple(_finished(v, done, depth + 1) for v in value)
        return out
    if kind is list or kind is dict:
        done[id(value)] = value
        for i, v in enumerate(value) if kind is list else list(value.items()):
            if type(v) not in _LEAVES:
                value[i] = _finished(v, done, depth + 1)
        return value
    raise Refused("a name where data should be")


def _run(source, limit: int):
    stack: list = []
    memo: dict[int, object] = {}
    held = [0]

    def count(size: int) -> None:
        held[0] += size
        if held[0] > limit:
            raise Refused("more data than is allowed")

    def since_mark() -> list:
        for i in range(len(stack) - 1, -1, -1):
            if stack[i] is _MARK:
                items = stack[i + 1:]
                del stack[i:]
                return items
        raise Refused("damaged: an end without a beginning")

    def named(module, name):
        what = _NAMES.get((module, name)) if isinstance(module, str) and isinstance(name, str) else None
        if what is None:
            raise Refused(f"it names {str(module)[:60]}.{str(name)[:60]}, which is not plain data")
        return _Name(what)

    try:
        for op, arg, _at in pickletools.genops(source):
            n = op.name
            if n in _VALUES:
                if isinstance(arg, (str, bytes, bytearray)):
                    count(len(arg))
                stack.append(arg)
            elif n in ("BINGET", "LONG_BINGET", "GET"):
                stack.append(memo[int(arg)])
            elif n == "MEMOIZE":
                memo[len(memo)] = stack[-1]
            elif n in ("BINPUT", "LONG_BINPUT", "PUT"):
                memo[int(arg)] = stack[-1]
            elif n in _PLAIN:
                stack.append(_PLAIN[n])
            elif n in _EMPTY:
                stack.append(_EMPTY[n]())
            elif n == "EMPTY_TUPLE":
                stack.append(())
            elif n == "MARK":
                stack.append(_MARK)
            elif n in ("TUPLE1", "TUPLE2", "TUPLE3"):
                k = int(n[-1])
                if len(stack) < k:
                    raise Refused("damaged")
                stack[-k:] = [tuple(stack[-k:])]
            elif n == "TUPLE":
                stack.append(tuple(since_mark()))
            elif n == "LIST":
                stack.append(since_mark())
            elif n in ("DICT", "SETITEMS", "SETITEM"):
                if n == "SETITEM":
                    items = [stack.pop(-2), stack.pop()]
                else:
                    items = since_mark()
                if n == "DICT":
                    stack.append({})
                target = stack[-1]
                if type(target) is not dict or len(items) % 2:
                    raise Refused("damaged: entries for something that is no dict")
                for i in range(0, len(items), 2):
                    if type(items[i]) not in (str, int, float, bool, bytes, type(None)):
                        raise Refused("a dict with keys that are not plain")
                    target[items[i]] = items[i + 1]
            elif n in ("APPENDS", "APPEND"):
                items = since_mark() if n == "APPENDS" else [stack.pop()]
                if type(stack[-1]) is not list:
                    raise Refused("damaged: entries for something that is no list")
                stack[-1].extend(items)
            elif n == "GLOBAL":
                module, _, name = str(arg).partition(" ")
                stack.append(named(module, name))
            elif n == "STACK_GLOBAL":
                name = stack.pop()
                stack.append(named(stack.pop(), name))
            elif n == "REDUCE":
                args = stack.pop()
                stack.append(_call(stack.pop(), args, count))
            elif n == "BUILD":
                state = stack.pop()
                _build(stack[-1], state, count)
            elif n == "POP":
                stack.pop()
            elif n in ("PROTO", "FRAME"):
                pass
            elif n == "STOP":
                if len(stack) != 1:
                    raise Refused("damaged: something is left over")
                return _finished(stack[0], {})
            else:
                raise Refused(f"it uses {n}, which plain data does not need")
    except Refused:
        raise
    except (KeyError, IndexError, ValueError, TypeError, OverflowError, UnicodeError, MemoryError, RecursionError) as e:
        raise Refused(f"damaged: {type(e).__name__}") from None
    raise Refused("damaged: it has no end")
