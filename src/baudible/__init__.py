"""Dictate bytes with the frozen Baudible v1 vocabulary."""

from baudible.blocks import decode_block, encode_block
from baudible.codec import Correction, decode, decode_stream, encode, encode_stream
from baudible.errors import (
    BaudibleError,
    ChecksumError,
    FormatError,
    InvalidToken,
    UncorrectableFrame,
)
from baudible.rs import decode_frame, encode_frame
from baudible.vocabulary import WORDS

__all__ = [
    "WORDS",
    "BaudibleError",
    "ChecksumError",
    "Correction",
    "FormatError",
    "InvalidToken",
    "UncorrectableFrame",
    "decode",
    "decode_block",
    "decode_frame",
    "decode_stream",
    "encode",
    "encode_block",
    "encode_frame",
    "encode_stream",
]
