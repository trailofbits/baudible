import doctest
from hashlib import sha256

from scripts import compare


def test_readme() -> None:
    path = compare.ROOT / "README.md"
    result = doctest.testfile(str(path), module_relative=False, encoding="utf-8")
    assert result.failed == 0 and result.attempted == 6
    text = path.read_text(encoding="utf-8")
    assert compare.update(text) == text


def test_reference_counts() -> None:
    assert sha256(compare.SAMPLE).hexdigest() == (
        "5a62ce93a63407ee76adc216e18669984d830e0415144f44e7b4a9500e5891b0"
    )
    short = compare.sizes(compare.SAMPLE[:32])
    assert short["Bell capacity only"] == (23, 23)
    assert short["Q-words adaptation"] == (26, 26)
    assert short["Proquint bare / Go"] == (16, 32)
    assert short["Multiformats pro-"] == (17, 33)
    assert short["PGP"] == (32, 80)
    assert short["Sing-song direct"] == (22, 43)
    assert short["Mnemonicode"] == (24, 51)
    long = compare.sizes(compare.SAMPLE)
    assert long["BIP-39 English"] is None
    assert long["Mnemonicode"] == (768, 1573)
