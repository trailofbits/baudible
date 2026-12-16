"""Exercise an installed wheel with a fresh random input outside the checkout."""

import os
import platform
import subprocess
import sys
from hashlib import sha256
from importlib.metadata import requires, version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import baudible

CLI = Path(sys.executable).with_name("baudible")
SIZE = 1_048_577


def digest(path: Path) -> str:
    result = sha256()
    with path.open("rb") as source:
        while data := source.read(65536):
            result.update(data)
    return result.hexdigest()


def timed(directory: Path, *args: str) -> float:
    start = perf_counter()
    subprocess.run([CLI, *args], cwd=directory, check=True)
    return perf_counter() - start


def compare(source: Path, recovered: Path) -> None:
    subprocess.run(["cmp", source, recovered], check=True)
    original = digest(source)
    actual = digest(recovered)
    assert actual == original
    print(f"{recovered.name} cmp OK, SHA-256 {actual}")


def repair(directory: Path, original: Path) -> None:
    clean = directory / "light.txt"
    for kind in ("substitution", "erasure"):
        with clean.open("rb") as reader, (directory / kind).open("wb") as writer:
            first = reader.readline().split()
            replaced = first[3]
            wrong = b"adds" if replaced == b"act" else b"act"
            first[3] = wrong if kind == "substitution" else b"blank"
            writer.write(b" ".join(first) + b"\n")
            while data := reader.read(65536):
                writer.write(data)
        name = f"{kind}.bin"
        result = subprocess.run(
            [CLI, "decode", "--report-corrections", kind, "-o", name],
            cwd=directory,
            capture_output=True,
            check=True,
        )
        assert not result.stdout
        assert result.stderr == b"frame 0 word 0 " + first[3] + b" -> " + replaced + b"\n"
        print(result.stderr.decode().strip())
        compare(original, directory / name)


def main() -> None:
    package = Path(baudible.__file__).resolve()
    assert Path(sys.prefix) in package.parents
    assert not requires("baudible")
    print(
        f"Baudible {version('baudible')}, Python {platform.python_version()}, {platform.machine()}"
    )
    print(f"{SIZE} random bytes, {SIZE % 7} bytes in last block")
    with TemporaryDirectory() as scratch:
        directory = Path(scratch)
        source = directory / "input.bin"
        source.write_bytes(os.urandom(SIZE))
        print(f"input SHA-256 {digest(source)}")
        words = subprocess.check_output([CLI, "wordlist"], cwd=directory).decode().splitlines()
        assert tuple(line.split()[1] for line in words) == baudible.WORDS
        assert len(words) == 2500
        for mode in ("none", "light", "medium", "strong"):
            text = f"{mode}.txt"
            recovered = f"{mode}.bin"
            enc = timed(directory, "encode", "--ecc", mode, source.name, "-o", text)
            timed(directory, "verify", text)
            dec = timed(directory, "decode", text, "-o", recovered)
            print(f"{mode} encode {enc:.3f} s, decode {dec:.3f} s")
            compare(source, directory / recovered)
        repair(directory, source)


if __name__ == "__main__":
    main()
