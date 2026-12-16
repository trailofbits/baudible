from io import BytesIO, StringIO
from random import Random
from zlib import crc32

import pytest
from hypothesis import given
from hypothesis import strategies as st

import baudible as b
from baudible.vocabulary import MODES, PARITY

BLOCKS = {
    "00000000000000": [0, 0, 0, 0, 0],
    "00000000000001": [0, 0, 0, 0, 1],
    "000000000009ac": [0, 0, 0, 0, 2476],
    "000000000009ad": [0, 0, 0, 1, 0],
    "000000000009c4": [0, 0, 0, 1, 23],
    "ffffffffffffff": [1914, 368, 2387, 1058, 1328],
}
EMPTY = [2477, 2478, 2482, 494, 2285, 1306, 1903, 2356, 2499]
LIGHT = [2477, 2479, 2482, 1665, 1, 2098, 799, 2181, 494, 2288, 1121, 869, 700, 1604, 803, 2499]
EXAMPLE = (
    "launch light stone scribe adds swarm funk thin dang troll leaps grabbed flare runs gag halt"
)
DATA = bytes.fromhex("deadbeef00")


def test_vectors() -> None:
    for raw, digits in BLOCKS.items():
        block = bytes.fromhex(raw)
        words = tuple(b.WORDS[i] for i in digits)
        assert b.encode_block(block) == words
        assert b.decode_block(words) == block
    assert b.encode(b"") == " ".join(b.WORDS[i] for i in EMPTY)
    assert b.encode(b"") == "launch plain stone dang trimmed nod speak volt halt"
    assert b.encode(DATA, ecc="light") == " ".join(b.WORDS[i] for i in LIGHT) == EXAMPLE
    assert b.decode(EXAMPLE.replace("gag", "bag")) == DATA
    assert b.decode(EXAMPLE.replace("runs", "blank")) == DATA


def test_invalid_blocks() -> None:
    with pytest.raises(ValueError):
        b.encode_block(b"")
    for words in (["act"] * 4, ["halt"] * 5, [b.WORDS[2476]] * 5):
        with pytest.raises(b.FormatError):
            b.decode_block(words)
    with pytest.raises(b.FormatError, match="words 0-4"):
        b.decode("launch plain stone " + (b.WORDS[2476] + " ") * 5 + "halt")
    with pytest.raises(ValueError):
        b.encode(DATA, ecc="heavy")
    with pytest.raises(ValueError):
        b.encode_stream(BytesIO(DATA), StringIO(), words_per_line=0)


def test_all_short_values() -> None:
    for size in (1, 2):
        for i in range(1 << (8 * size)):
            payload = i.to_bytes(size, "big")
            assert b.decode(b.encode(payload)) == payload


@pytest.mark.parametrize("mode", MODES)
def test_lengths_and_rollover(mode: str) -> None:
    rng = Random(2477)
    for size in range(1025):
        data = rng.randbytes(size)
        spoken = b.encode(data, ecc=mode)
        assert b.decode(spoken) == data
    for data in (bytes(range(256)), bytes(2049), b"\xff" * 2049, b"\0hello\0\0"):
        assert b.decode(b.encode(data, ecc=mode)) == data


@given(st.binary(), st.sampled_from(MODES))
def test_whitespace(data: bytes, mode: str) -> None:
    text = b.encode(data, ecc=mode)
    assert b.decode(" \r" + "\u2003\n\t".join(text.upper().split()) + "  ") == data


@pytest.mark.parametrize(("mode", "r"), list(zip(MODES[1:], PARITY[1:], strict=True)))
def test_repair_locations(mode: str, r: int) -> None:
    words = b.encode(bytes(range(28)), ecc=mode).split()
    for offset, count, frame in [(3, 20 + r, 0), (24 + r, 5 + r, 1)]:
        for pos in range(count):
            original = words[offset + pos]
            for error in ("BLANK", "ACT" if original != "act" else "ADDS"):
                damaged = words.copy()
                damaged[offset + pos] = error
                changes: list[b.Correction] = []
                assert b.decode(" ".join(damaged), report=changes.append) == bytes(range(28))
                assert changes == [b.Correction(frame, pos, error, original)]


def test_mixed_and_swapped() -> None:
    text = b.encode(DATA, ecc="medium").split()
    text[3], text[4] = text[4], text[3]
    assert b.decode(" ".join(text)) == DATA
    text[4] = "blank"
    text[5] = "blank"
    assert b.decode(" ".join(text)) == DATA
    with pytest.raises(b.UncorrectableFrame, match="frame 0"):
        b.decode(EXAMPLE.replace("scribe adds swarm", "blank blank blank"))


@pytest.mark.parametrize("word", ["garbage", "gäg", "\u212ait", "bag,", "a" * 200000])
def test_unknown(word: str) -> None:
    with pytest.raises(b.InvalidToken):
        b.decode(EXAMPLE.replace("scribe", word))


def test_control_failures() -> None:
    words = b.encode(bytes(90)).split()
    for broken in (
        [],
        words[:1],
        words[1:],
        words[:2] + words[3:],
        words[:-1],
        words[:-3],
        [*words, "act"],
        words[:3] + words[4:],
        words[:4] + words[3:],
        words[:23] + words[44:],
        words[:23] + words[2:],
        words[:23] + words[24:],
        [*words[:23], "halt"],
        [*words[:23], "launch", *words[24:]],
        [*words[:4], "light", *words[5:]],
        ["launch", "halt", "stone"],
    ):
        with pytest.raises(b.BaudibleError):
            b.decode(" ".join(broken))
    with pytest.raises(b.UncorrectableFrame):
        b.decode(b.encode(b"").replace("dang", "blank"))


@pytest.mark.parametrize(
    ("magic", "flags", "last"),
    [
        (b"B2", 0, b""),
        (b"B1", 32, b""),
        (b"B1", 8, b""),
        (b"B1", 7, bytes(7)),
        (b"B1", 1, b""),
        (b"B1", 2, b"1234567"),
    ],
)
def test_trailer(magic: bytes, flags: int, last: bytes) -> None:
    checksum = crc32(last).to_bytes(4, "big")
    trailer = b.encode_block(magic + bytes([flags]) + checksum)
    data = b.encode_block(last) if last else ()
    with pytest.raises(b.FormatError, match="trailer"):
        b.decode(" ".join(["launch", "plain", "stone", *data, *trailer, "halt"]))


class ShortBytes(BytesIO):
    def read(self, size: int | None = -1) -> bytes:
        assert size is not None and 0 < size <= 65536
        return super().read(3)


class ShortText(StringIO):
    def read(self, size: int | None = -1) -> str:
        assert size is not None and 0 < size <= 65536
        return super().read(2)


def test_partial_streams_and_late_failure() -> None:
    data = Random(2).randbytes(5000)
    output = StringIO()
    b.encode_stream(ShortBytes(data), output, words_per_line=9)
    spoken = output.getvalue()
    assert max(len(line.split()) for line in spoken.splitlines()) == 9
    decoded = BytesIO()
    b.decode_stream(ShortText(spoken), decoded)
    assert decoded.getvalue() == data
    words = spoken.split()
    words[4] = "act" if words[4] != "act" else "adds"
    sink = BytesIO()
    with pytest.raises(b.ChecksumError):
        b.decode_stream(ShortText(" ".join(words)), sink)
    assert sink.getvalue() == b""


@pytest.mark.parametrize(("mode", "r"), list(zip(MODES, PARITY, strict=True)))
def test_checksum_after_valid_codeword_replacement(mode: str, r: int) -> None:
    first = b.encode(bytes(80), ecc=mode).split()
    second = b.encode(bytes(range(80)), ecc=mode).split()
    altered = first[: 23 + r] + second[23 + r :]
    with pytest.raises(b.ChecksumError):
        b.decode(" ".join(altered))


def test_whole_cycle_loss_and_duplication() -> None:
    message = b.encode(bytes(range(256)) * 3, ecc="light").split()
    boundary = 2 + 16 * 23
    for altered in (message[:2] + message[boundary:], message[:boundary] + message[2:]):
        with pytest.raises(b.ChecksumError):
            b.decode(" ".join(altered))


def test_block_boundary_after_repair() -> None:
    too_large = [1914, 368, 2387, 1058, 1329]
    frame = b.encode_frame(too_large, 2)
    frame[-1] = (frame[-1] + 1) % 2477
    body = " ".join(b.WORDS[v] for v in frame)
    with pytest.raises(b.FormatError, match="56 bits"):
        b.decode(f"launch light stone {body} halt")
