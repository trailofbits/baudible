"""The order of the vocabulary is part of the wire protocol."""

from hashlib import sha256
from importlib.resources import files

from baudible.errors import FormatError, InvalidToken

DIGEST = "f17e8c6559fe77b98150e71fa9fa8486d93de22cc30245407608cc7de540a6db"
PRIME = 2477
START = PRIME
MODE = 2478
SEQUENCE = 2482
ERASURE = 2498
END = 2499
MODES = ("none", "light", "medium", "strong")
PARITY = (0, 2, 4, 8)


def load_words(raw: bytes) -> tuple[str, ...]:
    if sha256(raw).hexdigest() != DIGEST:
        raise FormatError("Wrong v1 vocabulary SHA-256. Reinstall Baudible.")
    return tuple(raw.decode("ascii").splitlines())


WORDS = load_words(files("baudible").joinpath("words.txt").read_bytes())
INDEX = {word: i for i, word in enumerate(WORDS)}
MAX_LENGTH = max(map(len, WORDS))


def index(word: str) -> int:
    if word.isascii() and word.lower() in INDEX:
        return INDEX[word.lower()]
    raise InvalidToken(f"unknown word {word[:32]!r}")


def mode_id(ecc: str) -> int:
    if ecc not in MODES:
        raise ValueError(f"Unknown mode {ecc!r}. Choose one of {', '.join(MODES)}.")
    return MODES.index(ecc)
