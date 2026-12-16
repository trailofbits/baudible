from hashlib import sha256
from itertools import combinations
from pathlib import Path

import pytest

from baudible.errors import FormatError
from baudible.vocabulary import WORDS, load_words
from scripts import generate as gen


def test_wire_identity() -> None:
    raw = ("\n".join(WORDS) + "\n").encode()
    assert sha256(raw).hexdigest() == (
        "f17e8c6559fe77b98150e71fa9fa8486d93de22cc30245407608cc7de540a6db"
    )
    assert len(WORDS) == len(set(WORDS)) == 2500
    assert all(w.isascii() and w.isalpha() and w.islower() for w in WORDS)
    with pytest.raises(FormatError):
        load_words(raw[:-1])
    with pytest.raises(ValueError, match="SHA-256"):
        gen.checked(raw, "wrong")


def test_sounds() -> None:
    entries = gen.pronunciations()
    phones = set()
    for word in WORDS:
        for row in entries[word]:
            assert sum(p[-1].isdigit() for p in row) == 1
        forms = {tuple(p.rstrip("012") for p in row) for row in entries[word]}
        assert len(forms) == 1 and forms.isdisjoint(phones)
        phones.update(forms)
    controls = [gen.normalized(entries[w]) for w in WORDS[-23:]]
    assert min(gen.distance(a, b) for a, b in combinations(controls, 2)) == 3
    neighbors = gen.neighbors(phones)
    assert all(not neighbors[p] for p in controls)


def test_regenerate(tmp_path: Path) -> None:
    (tmp_path / "src/baudible").mkdir(parents=True)
    (tmp_path / "docs").mkdir()
    gen.generate(tmp_path)
    for name in ("src/baudible/words.txt", "docs/lexicon.tsv", "docs/closest.tsv"):
        assert (tmp_path / name).read_bytes() == (gen.ROOT / name).read_bytes()
