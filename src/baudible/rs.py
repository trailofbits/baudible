"""Systematic evaluation codes over the prime field GF(2477)."""

from collections.abc import Sequence
from functools import lru_cache
from math import prod

from baudible.errors import FormatError, UncorrectableFrame
from baudible.vocabulary import PARITY, PRIME

SIZES = (5, 10, 15, 20)
Point = tuple[int, int]


def _validate(k: int, r: int, values: Sequence[int]) -> None:
    if k not in SIZES or r not in PARITY:
        raise FormatError(f"Invalid frame size k={k}, r={r}")
    if any(type(y) is not int or not 0 <= y < PRIME for y in values):
        raise FormatError(f"Field symbols must be integers from 0 through {PRIME - 1}")


@lru_cache(maxsize=256)
def _weights(xs: tuple[int, ...], x: int) -> tuple[int, ...]:
    weights = []
    for i in xs:
        numerator = prod(x - j for j in xs if j != i)
        denominator = prod(i - j for j in xs if j != i)
        weights.append(numerator * pow(denominator, -1, PRIME) % PRIME)
    return tuple(weights)


def _evaluate(xs: tuple[int, ...], ys: Sequence[int], x: int) -> int:
    return sum(a * b for a, b in zip(_weights(xs, x), ys, strict=True)) % PRIME


def _encode(data: list[int], r: int) -> list[int]:
    if not r:
        return data.copy()
    k = len(data)
    xs = tuple(range(k))
    return data + [_evaluate(xs, data, x) for x in range(k, k + r)]


def encode_frame(data: Sequence[int], r: int) -> list[int]:
    """Append r systematic parity symbols to 5, 10, 15, or 20 field symbols.

    Args:
        data: Values of the polynomial at consecutive points starting at zero.
        r: Parity count, one of 0, 2, 4, or 8.

    Returns:
        The complete frame without its sequence marker.
    """
    _validate(len(data), r, data)
    return _encode(list(data), r)


def _pivot(rows: list[list[int]], col: int) -> bool:
    for i in range(col, len(rows)):
        if rows[i][col]:
            rows[col], rows[i] = rows[i], rows[col]
            inverse = pow(rows[col][col], -1, PRIME)
            rows[col] = [v * inverse % PRIME for v in rows[col]]
            return True
    return False


def _solve(rows: list[list[int]]) -> list[int] | None:
    """Solve an augmented field matrix, rejecting singular or inconsistent systems."""
    width = len(rows[0]) - 1
    for col in range(width):
        if not _pivot(rows, col):
            return None
        for i, row in enumerate(rows):
            factor = row[col]
            if i != col and factor:
                rows[i] = [(v - factor * w) % PRIME for v, w in zip(row, rows[col], strict=True)]
    if any(row[-1] for row in rows[width:]):
        return None
    return [row[-1] for row in rows[:width]]


def _inliers(points: list[Point], k: int, errors: int) -> list[Point]:
    """Solve Q(x) = y E(x), with deg Q < k+errors and E monic of degree errors."""
    if errors == 0:
        return points
    rows = []
    for x, y in points:
        powers = [pow(x, j, PRIME) for j in range(k + errors)]
        row = powers + [-y * a % PRIME for a in powers[:errors]]
        rows.append([*row, y * powers[errors] % PRIME])
    solution = _solve(rows)
    if solution is None:
        return []
    locator = [*solution[-errors:], 1]
    return [(x, y) for x, y in points if sum(c * x**j for j, c in enumerate(locator)) % PRIME]


def _recover(points: list[Point], k: int, r: int) -> list[int]:
    known = dict(points[:k])
    xs = tuple(known)
    ys = tuple(known.values())
    data = [known[x] if x in known else _evaluate(xs, ys, x) for x in range(k)]
    return _encode(data, r)


def decode_frame(symbols: Sequence[int | None], r: int) -> list[int]:
    """Repair one frame using Berlekamp-Welch and verify its distance.

    Args:
        symbols: Data followed by parity. Use None for each marked erasure.
        r: Number of parity symbols, including any erased ones.

    Returns:
        The corrected full frame, including parity.

    Raises:
        FormatError: Invalid field symbols, length, or parity count.
        UncorrectableFrame: No candidate satisfies twice the errors plus erasures <= r.
    """
    k = len(symbols) - r
    points = [(i, y) for i, y in enumerate(symbols) if y is not None]
    values = [y for _, y in points]
    _validate(k, r, values)
    missing = len(symbols) - len(points)
    if not missing and (not r or _encode(values[:k], r) == values):
        return values
    minimum_errors = 0 if missing else 1
    for errors in range(minimum_errors, (r - missing) // 2 + 1):
        good = _inliers(points, k, errors)
        if len(good) >= k:
            candidate = _recover(good, k, r)
            wrong = sum(candidate[x] != y for x, y in points)
            if 2 * wrong + missing <= r:
                return candidate
    raise UncorrectableFrame(f"Cannot repair frame with {missing} erasures and {r} parity words")
