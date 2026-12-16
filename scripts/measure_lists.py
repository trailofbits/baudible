"""Derive offline syllable counts from the comparison source snapshots."""

import argparse
import gzip
import json
import re
from hashlib import sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "scripts/inputs"
SOURCES = {
    "qqid/R/qMap.R": ("ced79337b52ae299a4cdb5e45ea1221cef25180715c6873f54c59ad0c0578f0b"),
    "python-mnemonicode/mnemonicode/_wordlist.py": (
        "7e0c3bd44a3d3f9da6da6ee9904f1d85c2dda5cb7d2590ed67e68de04e160fe1"
    ),
    "python-mnemonic/src/mnemonic/wordlist/english.txt": (
        "2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda"
    ),
    "Research/papers/bcr-2020-012-bytewords.md": (
        "4c5dcb4c0d1a2201819867fb50274e53eb10a4e354b94cb245b4eeb825929f68"
    ),
    "Humanoid/Humanoid/WordList.fs": (
        "d79097cb81db020a57fc8a5b992d2d11b33729f04897673e85e2d22db5a8474a"
    ),
    "voca/src/pronunciations.rs": (
        "59d80d00b956528067cb34abac5e617b79efb06e5c12d7a45788d68adcfd53da"
    ),
}


def load_sources(directory: Path) -> dict[str, str]:
    result = {}
    for path, checksum in SOURCES.items():
        raw = (directory / path).read_bytes()
        if sha256(raw).hexdigest() != checksum:
            raise ValueError(f"Unexpected revision of {path}")
        result[path.split("/")[0]] = raw.decode()
    return result


def check_qwords(source: str) -> None:
    words = re.findall(r'"([a-z]+)"', source.split("Q <- c(")[1])
    assert len(words) == 1024 and "fair" in words and "fare" in words
    value = int("deadbeef00", 16)
    indices = [(value >> shift) & 1023 for shift in (30, 20, 10, 0)]
    assert indices == [890, 731, 955, 768]
    assert " ".join(words[i] for i in indices) == "thin rule wade shed"


def syllables(words: list[str], cmu: dict[str, int]) -> str:
    counts = []
    for word in words:
        estimate = max(1, len(re.findall("[aeiouy]+", word)))
        counts.append(str(cmu.get(word, estimate)))
    return "".join(counts)


def measure(directory: Path) -> dict[str, str]:
    source = load_sources(directory)
    check_qwords(source["qqid"])
    cmu = {}
    with gzip.open(INPUT / "cmudict.dict.gz", "rt") as raw:
        for line in raw:
            word, *phones = line.partition("#")[0].split()
            cmu[word] = sum(p[-1].isdigit() for p in phones)
    bytewords = re.findall(r"^0x[0-9a-f]+: (.+)$", source["Research"], re.MULTILINE)[:32]
    lists = {
        "mnemonicode": re.findall(r'"([a-z]+)"', source["python-mnemonicode"]),
        "bip39": source["python-mnemonic"].split(),
        "bytewords": " ".join(bytewords).split(),
        "rfc": re.findall(r'"([a-z]+)"', source["Humanoid"].split("|]")[0]),
    }
    result = {}
    for name, words in lists.items():
        print(name, len(words), "fallbacks", len(set(words) - cmu.keys()))
        result[name] = syllables(words, cmu)
    phones = re.findall(r'b"([A-Z0-9 ]+)"', source["voca"])
    assert len({re.sub("[012]", "", row) for row in phones}) == 3177
    result["voca"] = "".join(str(sum(c.isdigit() for c in p)) for p in phones)
    assert [len(v) for v in result.values()] == [1633, 2048, 256, 2048, 3177]
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    data = measure(parser.parse_args().directory)
    (INPUT / "syllables.json").write_text(json.dumps(data, indent=2) + "\n", encoding="ascii")
