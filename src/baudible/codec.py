"""Bounded streaming framing, correction, and validation."""

from collections.abc import Callable, Iterator
from dataclasses import dataclass
from io import BytesIO, StringIO
from tempfile import TemporaryFile
from typing import BinaryIO, TextIO
from zlib import crc32

from baudible.blocks import digits, finish, trailer, unpack
from baudible.errors import BaudibleError, FormatError, InvalidToken
from baudible.rs import SIZES, decode_frame, encode_frame
from baudible.vocabulary import (
    END,
    ERASURE,
    MAX_LENGTH,
    MODE,
    PARITY,
    PRIME,
    SEQUENCE,
    START,
    WORDS,
    index,
    mode_id,
)

CHUNK = 65536


@dataclass(frozen=True)
class Correction:
    """A provisional repair at a zero-based frame and field position."""

    frame: int
    position: int
    original: str
    repaired: str


Report = Callable[[Correction], None]


def _blocks(source: BinaryIO, mode: int) -> Iterator[bytes]:
    checksum = 0
    tail = b""
    while chunk := source.read(CHUNK):
        checksum = crc32(chunk, checksum)
        data = tail + chunk
        end = len(data) // 7 * 7
        for i in range(0, end, 7):
            yield data[i : i + 7]
        tail = data[end:]
    pad = (-len(tail)) % 7
    if tail:
        yield tail.ljust(7, b"\x00")
    yield trailer(mode, pad, checksum)


def _indices(source: BinaryIO, mode: int) -> Iterator[int]:
    yield START
    yield MODE + mode
    data: list[int] = []
    number = 0
    for block in _blocks(source, mode):
        data.extend(digits(block))
        if len(data) == 20:
            yield SEQUENCE + number % 16
            yield from encode_frame(data, PARITY[mode])
            number += 1
            data.clear()
    if data:
        yield SEQUENCE + number % 16
        yield from encode_frame(data, PARITY[mode])
    yield END


def encode_stream(
    source: BinaryIO, destination: TextIO, *, ecc: str = "none", words_per_line: int = 5
) -> None:
    """Write a complete message to a text stream, including a final newline.

    Args:
        source: Blocking binary reader. Short reads are supported.
        destination: Text writer.
        ecc: none, light, medium, or strong.
        words_per_line: Positive wrap width. Whitespace is insignificant.
    """
    if words_per_line < 1:
        raise ValueError("words_per_line must be positive")
    for i, symbol in enumerate(_indices(source, mode_id(ecc))):
        prefix = "" if not i else (" " if i % words_per_line else "\n")
        text = prefix + WORDS[symbol]
        if destination.write(text) != len(text):
            raise OSError("Short write while encoding words")
    if destination.write("\n") != 1:
        raise OSError("Short write at end of message")


def encode(data: bytes, *, ecc: str = "none") -> str:
    """Encode bytes as a space-separated message in the selected mode."""
    return " ".join(WORDS[i] for i in _indices(BytesIO(data), mode_id(ecc)))


def _tokens(source: TextIO) -> Iterator[str]:
    partial = ""
    number = 0
    while chunk := source.read(CHUNK):
        text = partial + chunk
        words = text.split()
        if words and not text[-1].isspace():
            partial = words.pop()
            if len(partial) > MAX_LENGTH:
                raise InvalidToken(f"token {number + len(words)} exceeds {MAX_LENGTH} letters")
        else:
            partial = ""
        yield from words
        number += len(words)
    if partial:
        yield partial


def _next(tokens: Iterator[str], where: str) -> tuple[int, str]:
    word = next(tokens, None)
    if word is None:
        raise FormatError(f"{where} is missing, message truncated")
    try:
        return index(word), word
    except InvalidToken as error:
        raise InvalidToken(f"{where}, {error}") from error


def _header(tokens: Iterator[str]) -> int:
    if _next(tokens, "start")[0] != START:
        raise FormatError(f"Expected v1 start word {WORDS[START]!r}")
    mode = _next(tokens, "mode")[0] - MODE
    if not 0 <= mode < len(PARITY):
        raise FormatError("Expected v1 mode word")
    return mode


def _body(
    tokens: Iterator[str], frame: int, r: int
) -> tuple[list[int | None], list[str], int, str]:
    symbols: list[int | None] = []
    originals: list[str] = []
    while True:
        marker, word = _next(tokens, f"frame {frame} word {len(symbols)}")
        if marker >= PRIME and marker != ERASURE:
            break
        if len(symbols) >= 20 + r:
            raise FormatError(f"frame {frame} word {len(symbols)} expected a boundary")
        symbols.append(None if marker == ERASURE else marker)
        originals.append(word)
    return symbols, originals, marker, word


def _frames(tokens: Iterator[str], r: int) -> Iterator[tuple[list[int | None], list[str]]]:
    marker, word = _next(tokens, "frame 0 marker")
    frame = 0
    while True:
        expected = SEQUENCE + frame % 16
        if marker != expected:
            raise FormatError(f"frame {frame} expected marker {WORDS[expected]!r}, got {word!r}")
        symbols, originals, marker, word = _body(tokens, frame, r)
        sizes = SIZES if marker == END else (20,)
        if len(symbols) - r not in sizes:
            raise FormatError(f"frame {frame} invalid length {len(symbols)} before {word!r}")
        yield symbols, originals
        if marker == END:
            break
        frame += 1
    if next(tokens, None) is not None:
        raise FormatError(f"unexpected trailing token after frame {frame} and end word")


def _frame_bytes(
    frame: int, symbols: list[int | None], words: list[str], r: int, report: Report | None
) -> bytes:
    repaired = decode_frame(symbols, r)
    if report is not None:
        for pos, value in enumerate(repaired):
            if symbols[pos] != value:
                report(Correction(frame, pos, words[pos], WORDS[value]))
    data = bytearray()
    for i in range(0, len(symbols) - r, 5):
        try:
            data.extend(unpack(repaired[i : i + 5]))
        except FormatError as error:
            raise FormatError(f"words {i}-{i + 4}, {error}") from error
    return bytes(data)


def _write(destination: BinaryIO, data: bytes) -> None:
    if destination.write(data) != len(data):
        raise OSError("Short write while saving decoded bytes")


def _validate(source: TextIO, stage: BinaryIO, report: Report | None) -> None:
    tokens = _tokens(source)
    mode = _header(tokens)
    r = PARITY[mode]
    checksum = 0
    tail = b""
    frame = 0
    for frame, (symbols, words) in enumerate(_frames(tokens, r)):
        try:
            tail += _frame_bytes(frame, symbols, words, r, report)
        except BaudibleError as error:
            raise type(error)(f"frame {frame}, {error}") from error
        payload, tail = tail[:-14], tail[-14:]
        checksum = crc32(payload, checksum)
        _write(stage, payload)
    try:
        _write(stage, finish(tail, mode, checksum))
    except FormatError as error:
        raise FormatError(f"frame {frame} trailer, {error}") from error


def decode_stream(
    source: TextIO, destination: BinaryIO | None, *, report: Report | None = None
) -> None:
    """Verify a complete message before copying any bytes to the destination.

    Args:
        source: Blocking text reader.
        destination: Binary writer, or None for verification alone.
        report: Optional callback for provisional repairs, including parity.

    Raises:
        BaudibleError: Invalid message. Ignore provisional repairs on failure.
        OSError: A read, staging, or output operation failed.
    """
    with TemporaryFile("w+b") as stage:
        _validate(source, stage, report)
        if destination is not None:
            stage.seek(0)
            while data := stage.read(CHUNK):
                _write(destination, data)


def decode(spoken: str, *, report: Report | None = None) -> bytes:
    """Verify and decode a text message, inferring the mode from its header."""
    stage = BytesIO()
    _validate(StringIO(spoken), stage, report)
    return stage.getvalue()
