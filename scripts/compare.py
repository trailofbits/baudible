"""Reproduce the README tables without network or third-party encoders."""

import argparse
import json
from hashlib import sha256
from math import comb
from pathlib import Path
from random import Random
from zlib import crc32

import baudible

ROOT = Path(__file__).resolve().parents[1]
COUNTS: dict[str, str] = json.loads((ROOT / "scripts/inputs/syllables.json").read_text())
SAMPLE = Random(2477).randbytes(1024)
Size = tuple[int, int]
MODES = {"none": 0, "light": 2, "medium": 4, "strong": 8}


def chunks(value: int, width: int, count: int) -> list[int]:
    return [(value >> (i * width)) % (1 << width) for i in reversed(range(count))]


def indexed(name: str, digits: list[int]) -> Size:
    return len(digits), sum(int(COUNTS[name][i]) for i in digits)


def mnemonicode(data: bytes) -> Size:
    digits = []
    for i in range(0, len(data), 4):
        block = data[i : i + 4]
        value = int.from_bytes(block, "little")
        for _ in range(min(3, len(block))):
            value, index = divmod(value, 1626)
            digits.append(index)
        if len(block) == 3:
            digits[-1] += 1626
    return indexed("mnemonicode", digits)


def rfc_groups(data: bytes) -> Size:
    digits = []
    for i in range(0, len(data), 8):
        value = int.from_bytes(data[i : i + 8], "big")
        check = sum(chunks(value, 2, 32)) % 4
        digits.extend(chunks(value * 4 + check, 11, 6))
    return indexed("rfc", digits)


def voca(data: bytes, base: int) -> Size:
    value = int.from_bytes(data, "big")
    digits = []
    while value:
        value, digit = divmod(value, base)
        digits.append(digit)
    return indexed("voca", digits or [0])


def observed(data: bytes, name: str) -> Size:
    text = baudible.encode(data, ecc=name)
    assert baudible.decode(text) == data
    count = len(text.split())
    d = 5 * ((len(data) + 6) // 7 + 1)
    assert count == 3 + d + (d + 19) // 20 * (1 + MODES[name])
    return count, count


def sizes(data: bytes) -> dict[str, Size | None]:
    n = len(data)
    bits = 8 * n
    qwords = (bits + 9) // 10
    bell = 0
    while 2500**bell < 1 << bits:
        bell += 1
    cv = (bits + 5) // 6
    prefix = (n + 1) // 2
    hex_digits = data.hex()
    hex_syllables = 2 * n + sum(c in "07" for c in hex_digits)
    phonetic = hex_syllables + sum(c in "abcdef" for c in hex_digits)
    decimal = "".join(f"{b:03d}" for b in data)
    bip = int.from_bytes(data + sha256(data).digest()[:1], "big")
    rows: dict[str, Size | None] = {
        "Bell capacity only": (bell, bell),
        "QQID": None,
        "Q-words adaptation": (qwords, qwords),
        "Proquint bare / Go": (prefix, 2 * prefix),
        "Multiformats pro-": (prefix + 1, n + 1),
        "Sing-song direct": ((cv + 1) // 2, cv),
        "PGP": (n, 2 * n + n // 2),
        "Mnemonicode": mnemonicode(data),
        "Humanoid groups": rfc_groups(data),
        "Voca FULL integer": voca(data, 3177),
        "Voca VOICE integer": voca(data, 510),
        "Bytewords brutal": indexed("bytewords", list(data + crc32(data).to_bytes(4, "big"))),
        "BIP-39 English": indexed("bip39", chunks(bip, 11, 24)) if n == 32 else None,
        "Bubble Babble": (n // 2 + 1, 2 * (n // 2 + 1)),
        "Hex": (2 * n, hex_syllables),
        "Phonetic hex": (2 * n, phonetic),
        "Decimal triplets": (3 * n, 3 * n + sum(c in "07" for c in decimal)),
    }
    for mode in MODES:
        rows[f"Baudible {mode}"] = observed(data, mode)
    return rows


def cell(result: Size | None, bits: int) -> str:
    if result is None:
        return "not applicable"
    words, syllables = result
    return f"{words:,} / {syllables:,} / {bits / syllables:.2f}"


def table() -> str:
    short = sizes(SAMPLE[:32])
    long = sizes(SAMPLE)
    lines = ["| Method | 32 bytes | 1 KiB |", "| --- | ---: | ---: |"]
    for name, value in short.items():
        lines.append(f"| {name} | {cell(value, 256)} | {cell(long[name], 8192)} |")
    return "\n".join(lines)


def reliability() -> str:
    lines = [
        "| Mode | Field words | Within bound | Attempts | Frame bits/s | 1 KiB bits/s |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for name, r in MODES.items():
        n = 20 + r
        p = sum(comb(n, i) * 0.01**i * 0.99 ** (n - i) for i in range(r // 2 + 1))
        speed = 224 * 3.5 * p / (n + 1)
        whole = 8192 * 3.5 * p**37 / (3 + 37 * (n + 1))
        lines.append(f"| {name} | {n} | {p:.4%} | {1 / p:.4f} | {speed:.2f} | {whole:.2f} |")
    return "\n".join(lines)


def update(text: str) -> str:
    for label, content in (("sizes", table()), ("retries", reliability())):
        start, end = f"<!-- {label} -->", f"<!-- /{label} -->"
        before, rest = text.split(start)
        _, after = rest.split(end)
        text = f"{before}{start}\n{content}\n{end}{after}"
    return text


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="update the generated README tables")
    if parser.parse_args().write:
        readme = ROOT / "README.md"
        readme.write_text(update(readme.read_text(encoding="utf-8")), encoding="utf-8")
    else:
        print(table(), reliability(), sep="\n\n")
