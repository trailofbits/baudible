"""Rebuild the v1 vocabulary and audit data from checksummed offline inputs."""

import gzip
import hashlib
import heapq
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import msgpack

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "scripts/inputs"
CMU = "81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22"
FREQ = "f94a80cba6a3857b260d0666b5432bb7ea9b85315574dee9c306e87f61298247"
EXCLUDED = "97566e73ddb2e821574bb701c72fea14ad6a48dcb14bf100ec548d77d896206e"
Phones = tuple[str, ...]


def checked(data: bytes, expected: str) -> bytes:
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError(f"Corrupt dictionary input, expected SHA-256 {expected}")
    return data


def pronunciations() -> dict[str, set[Phones]]:
    data = gzip.decompress((INPUT / "cmudict.dict.gz").read_bytes())
    entries: dict[str, set[Phones]] = defaultdict(set)
    for line in checked(data, CMU).decode().splitlines():
        spelling, *phones = line.partition("#")[0].split()
        word = spelling.partition("(")[0]
        if word.isascii() and word.isalpha() and 3 <= len(word) <= 7:
            entries[word].add(tuple(phones))
    return entries


def frequencies() -> dict[str, int]:
    data = (INPUT / "small_en.msgpack.gz").read_bytes()
    buckets = msgpack.unpackb(gzip.decompress(checked(data, FREQ)), raw=False)[1:]
    return {word: 900 - index for index, bucket in enumerate(buckets) for word in bucket}


def normalized(variants: set[Phones]) -> Phones:
    forms = {tuple(p.rstrip("012") for p in row) for row in variants}
    if len(forms) != 1 or any(sum(p[-1].isdigit() for p in row) != 1 for row in variants):
        return ()
    return forms.pop()


CONTROLS = [
    "launch",
    "plain",
    "light",
    "guard",
    "strong",
    "stone",
    "fresh",
    "glass",
    "jump",
    "north",
    "drum",
    "sleep",
    "church",
    "ground",
    "switch",
    "dusk",
    "coast",
    "shield",
    "smile",
    "truth",
    "gift",
    "blank",
    "halt",
]


def distance(left: Phones, right: Phones) -> int:
    row = list(range(len(right) + 1))
    for i, a in enumerate(left, 1):
        prior, row = row, [i]
        for j, b in enumerate(right, 1):
            row.append(min(row[-1] + 1, prior[j] + 1, prior[j - 1] + (a != b)))
    return row[-1]


def neighbors(forms: set[Phones]) -> dict[Phones, set[Phones]]:
    """Index single deletions, insertions, and substitutions without all-pairs search."""
    near: dict[Phones, set[Phones]] = {p: set() for p in forms}
    groups: dict[tuple[int, Phones], list[Phones]] = defaultdict(list)
    for phones in forms:
        for i in range(len(phones)):
            short = phones[:i] + phones[i + 1 :]
            if short in forms:
                near[phones].add(short)
                near[short].add(phones)
            for other in groups[i, short]:
                near[phones].add(other)
                near[other].add(phones)
            groups[i, short].append(phones)
    return near


def candidates(freq: dict[str, int]) -> dict[str, Phones]:
    excluded = set(checked((INPUT / "exclude.txt").read_bytes(), EXCLUDED).decode().split())
    result = {}
    for word, variants in pronunciations().items():
        if word in freq and word not in excluded:
            phones = normalized(variants)
            if 3 <= len(phones) <= 6:
                result[word] = phones
    return result


def eligible(
    pool: dict[str, Phones], freq: dict[str, int], near: dict[Phones, set[Phones]]
) -> dict[Phones, str]:
    controls = {pool[w] for w in CONTROLS}
    if min(distance(a, b) for a, b in combinations(controls, 2)) < 3:
        raise ValueError("Controls too close")
    blocked = set(controls)
    for phones in controls:
        blocked.update(near[phones])
    best: dict[Phones, str] = {}
    for word in sorted(pool, key=lambda w: (-freq[w], len(w), w)):
        if pool[word] not in blocked:
            best.setdefault(pool[word], word)

    return best


def select(pool: dict[str, Phones], freq: dict[str, int]) -> list[str]:
    near = neighbors(set(pool.values()))
    best = eligible(pool, freq, near)
    penalties: dict[Phones, int] = defaultdict(int)

    def cost(p: Phones) -> tuple[int, str]:
        word = best[p]
        penalty = 12 * abs(len(p) - 4) + 6 * abs(len(word) - 4)
        return penalty + penalties[p] - freq[word], word

    if len(best) < 2477:
        raise ValueError(f"Only {len(best)} eligible words")
    queue = [cost(p) for p in best]
    heapq.heapify(queue)
    selected = []
    while len(selected) < 2477:
        score, word = heapq.heappop(queue)
        phones = pool[word]
        if (score, word) != cost(phones):
            heapq.heappush(queue, cost(phones))
            continue
        selected.append(word)
        for neighbor in near[phones]:
            penalties[neighbor] += 12
    return sorted(selected) + CONTROLS


def generate(root: Path) -> None:
    freq = frequencies()
    pool = candidates(freq)
    words = select(pool, freq)
    pairs = neighbors({pool[w] for w in words})
    names = {pool[w]: w for w in words}
    close = sorted((w, names[q]) for p, w in names.items() for q in pairs[p] if w < names[q])
    (root / "src/baudible/words.txt").write_bytes(("\n".join(words) + "\n").encode())
    rows = ["index\tword\tphones\tzipf_x100"]
    for i, word in enumerate(words):
        rows.append(f"{i}\t{word}\t{' '.join(pool[word])}\t{freq[word]}")
    (root / "docs/lexicon.tsv").write_bytes(("\n".join(rows) + "\n").encode())
    (root / "docs/closest.tsv").write_bytes(
        ("left\tright\n" + "".join(f"{a}\t{b}\n" for a, b in close)).encode()
    )
    print(f"{len(pool)} candidates, {len(names)} selected, {len(close)} one-edit pairs")


if __name__ == "__main__":
    generate(ROOT)
