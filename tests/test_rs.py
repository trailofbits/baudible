from itertools import pairwise, product

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from baudible.errors import FormatError, UncorrectableFrame
from baudible.rs import SIZES, decode_frame, encode_frame
from baudible.vocabulary import PARITY, PRIME


def reference(data: list[int], r: int) -> list[int]:
    """Extrapolate a polynomial by holding its highest finite difference constant."""
    row = data.copy()
    edge = []
    while row:
        edge.append(row[-1])
        row = [(b - a) % PRIME for a, b in pairwise(row)]
    parity = []
    for _ in range(r):
        for i in reversed(range(len(edge) - 1)):
            edge[i] = (edge[i] + edge[i + 1]) % PRIME
        parity.append(edge[0])
    return data + parity


@pytest.mark.parametrize("r", PARITY)
def test_known_parity(r: int) -> None:
    data = [0, 0, 0, 1, 0]
    assert encode_frame(data, r) == data + [2467, 2437, 2372, 2253, 2057, 1757, 1322, 717][:r]


@pytest.mark.parametrize(("k", "r"), list(product(SIZES, PARITY)))
def test_positions(k: int, r: int) -> None:
    data = [i * 561 % PRIME for i in range(k)]
    full = reference(data, r)
    assert encode_frame(data, r) == decode_frame(full, r) == full
    if r:
        for pos in range(k + r):
            for replacement in (None, (full[pos] + 1) % PRIME):
                damaged: list[int | None] = list(full)
                damaged[pos] = replacement
                assert decode_frame(damaged, r) == full
    with pytest.raises(UncorrectableFrame):
        decode_frame([None] * (r + 1) + full[r + 1 :], r)


@settings(max_examples=150, deadline=None)
@given(st.data(), st.sampled_from(SIZES), st.sampled_from(PARITY))
def test_mixed_errors(draw: st.DataObject, k: int, r: int) -> None:
    data = draw.draw(st.lists(st.integers(0, PRIME - 1), min_size=k, max_size=k))
    expected = reference(data, r)
    assert encode_frame(data, r) == expected
    damaged: list[int | None] = list(expected)
    errors = draw.draw(st.integers(0, r // 2))
    positions = draw.draw(st.permutations(range(k + r)))
    for i in positions[:errors]:
        damaged[i] = (expected[i] + draw.draw(st.integers(1, PRIME - 1))) % PRIME
    for i in positions[errors : r - errors]:
        damaged[i] = None
    assert decode_frame(damaged, r) == expected


def test_swap_and_beyond_bound() -> None:
    full = encode_frame(list(range(20)), 4)
    swapped = [1, 0, *full[2:]]
    assert decode_frame(swapped, 4) == full
    with pytest.raises(UncorrectableFrame):
        decode_frame(swapped[:-2], 2)


def test_bad_sizes_and_symbols() -> None:
    for size, r in [(0, 0), (5, 3), (12, 2), (25, 4)]:
        with pytest.raises(FormatError):
            encode_frame([0] * size, r)
    for value in (-1, PRIME):
        with pytest.raises(FormatError):
            decode_frame([value] * 5, 0)
