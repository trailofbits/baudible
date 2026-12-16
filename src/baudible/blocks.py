"""Big-endian seven-byte blocks and the v1 integrity trailer."""

from collections.abc import Sequence
from zlib import crc32

from baudible.errors import ChecksumError, FormatError
from baudible.vocabulary import PRIME, WORDS, index


def digits(block: bytes) -> list[int]:
    if len(block) != 7:
        raise ValueError("A block must have exactly seven bytes")
    value = int.from_bytes(block, "big")
    result = [0] * 5
    for i in range(4, -1, -1):
        value, result[i] = divmod(value, PRIME)
    return result


def unpack(values: Sequence[int]) -> bytes:
    value = 0
    for symbol in values:
        value = value * PRIME + symbol
    if value >= 1 << 56:
        raise FormatError("noncanonical block exceeds 56 bits")
    return value.to_bytes(7, "big")


def encode_block(block: bytes) -> tuple[str, ...]:
    """Convert exactly seven bytes to five field words without framing."""
    return tuple(WORDS[i] for i in digits(block))


def decode_block(words: Sequence[str]) -> bytes:
    """Convert five field words to seven bytes without checking message integrity."""
    if len(words) != 5:
        raise FormatError("A block must have exactly five words")
    values = [index(word) for word in words]
    if max(values) >= PRIME:
        raise FormatError("Unexpected control in raw block")
    return unpack(values)


def trailer(mode: int, padding: int, checksum: int) -> bytes:
    return b"B1" + bytes([(mode << 3) | padding]) + checksum.to_bytes(4, "big")


def finish(tail: bytes, mode: int, checksum: int) -> bytes:
    last, footer = tail[:-7], tail[-7:]
    if footer[:2] != b"B1":
        raise FormatError("invalid trailer magic, expected B1")
    flags = footer[2]
    if flags & 0xE0 or (flags >> 3) != mode:
        raise FormatError("reserved bits set or trailer mode mismatch")
    pad = flags & 7
    if pad == 7 or pad > len(last) or (pad and any(last[-pad:])):
        raise FormatError("invalid padding count or nonzero padding")
    payload = last[: len(last) - pad]
    if crc32(payload, checksum) != int.from_bytes(footer[3:], "big"):
        raise ChecksumError("CRC-32 mismatch, request a repeat of the message")
    return payload
