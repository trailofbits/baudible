import os
import subprocess
import sys
import tracemalloc
from io import BytesIO, StringIO
from pathlib import Path
from random import Random
from tempfile import TemporaryFile

import pytest

import baudible as b
from baudible.vocabulary import MODES

CLI = Path(sys.executable).with_name("baudible.exe" if os.name == "nt" else "baudible")


def run(*args: str, data: bytes = b"") -> subprocess.CompletedProcess[bytes]:
    return subprocess.run([CLI, *args], input=data, capture_output=True, check=False)


def test_pipeline() -> None:
    data = Random(7).randbytes(65539)
    result = subprocess.run(
        [
            "bash",
            "-c",
            'set -euo pipefail; "$1" encode --ecc medium - | "$1" decode - -o -',
            "baudible",
            CLI,
        ],
        input=data,
        capture_output=True,
        check=True,
    )
    assert result.stdout == data and not result.stderr


def test_reporting_and_wrapping() -> None:
    data = bytes.fromhex("deadbeef00")
    encoded = run("encode", "--ecc", "light", "--words-per-line", "3", data=data)
    assert encoded.stdout.split() == b.encode(data, ecc="light").encode().split()
    assert len(encoded.stdout.splitlines()) == 6
    bad = encoded.stdout.replace(b"gag", b"BAG")
    result = run("verify", data=bad)
    assert result.returncode == 0 and b"verified" in result.stderr and not result.stdout
    decoded = run("decode", "--report-corrections", data=bad)
    assert decoded.stdout == data
    assert decoded.stderr == b"frame 0 word 11 BAG -> gag\n"


@pytest.mark.parametrize(
    ("mode", "a", "bsize"),
    [("none", 35, 780), ("light", 39, 854), ("medium", 43, 928), ("strong", 51, 1076)],
)
def test_stats(mode: str, a: int, bsize: int) -> None:
    for size, total in [(32, a), (1024, bsize)]:
        data = bytes(size)
        assert len(b.encode(data, ecc=mode).split()) == total
        stats = run("stats", "--ecc", mode, data=data)
        assert stats.returncode == 0 and not stats.stderr
        assert f"total words {total}\n" in stats.stdout.decode()
        assert f"estimated duration {total / 3.5:.2f} s" in stats.stdout.decode()
        assert f"effective bits per spoken word {8 * size / total:.4f}" in stats.stdout.decode()


def test_wordlist_and_empty_stats() -> None:
    lines = run("wordlist").stdout.decode().splitlines()
    assert len(lines) == 2500
    assert lines[2498] == "2498\tblank\terasure placeholder"
    assert [line.split()[1] for line in lines] == list(b.WORDS)
    result = run("stats", "--words-per-second", "1")
    assert b"total words 9\n" in result.stdout and b"9.00 s" in result.stdout


def test_files_and_cleanup(tmp_path: Path) -> None:
    target = tmp_path / "result"
    words = tmp_path / "words"
    target.write_bytes(b"keep me")
    for mode in MODES:
        result = run("encode", "--ecc", mode, "-o", str(words), "--force", data=b"new")
        assert result.returncode == 0 and not result.stdout
        assert words.read_text().split() == b.encode(b"new", ecc=mode).split()
        assert run("decode", str(words), "-o", str(target)).returncode == 1
        assert target.read_bytes() == b"keep me"
    assert run("decode", str(words), "-o", str(target), "--force").returncode == 0
    assert target.read_bytes() == b"new"
    assert run("encode", str(target), "-o", str(words)).returncode == 1
    assert run("decode", str(tmp_path / "missing")).returncode == 1
    assert run("decode", "-o", str(tmp_path / "absent"), data=b"bad").returncode == 3
    assert set(tmp_path.iterdir()) == {target, words}


def test_reject_without_output(tmp_path: Path) -> None:
    target = tmp_path / "keep"
    target.write_bytes(b"unchanged")
    message = b.encode(bytes(2000)).encode()
    for bad in (
        message.replace(b"act", b"adds", 1),
        message + b" act",
        b"\xff",
        b"launch plain stone " + b"a" * 2_000_000,
    ):
        for args in [(), ("--force", "-o", str(target))]:
            result = run("decode", *args, data=bad)
            assert result.returncode == 3 and result.stderr and not result.stdout
            assert b"Traceback" not in result.stderr
            assert target.read_bytes() == b"unchanged"
            assert list(tmp_path.iterdir()) == [target]


@pytest.mark.parametrize(
    "args",
    [
        ["encode", "--words-per-line", "0"],
        ["encode", "--ecc", "unknown"],
        ["stats", "--words-per-second", "nan"],
        ["stats", "--words-per-second", "-1"],
    ],
)
def test_usage(args: list[str]) -> None:
    result = run(*args)
    assert result.returncode == 2 and not result.stdout


def test_stream_memory() -> None:
    with TemporaryFile("w+", encoding="ascii") as spoken:
        payload = Random(4).randbytes(1_048_577)
        b.encode_stream(BytesIO(payload), spoken, words_per_line=10**9)
        assert spoken.tell() > 4_000_000
        spoken.seek(0)
        tracemalloc.start()
        try:
            b.decode_stream(spoken, None)
            _, peak = tracemalloc.get_traced_memory()
        finally:
            tracemalloc.stop()
        assert peak < 3_000_000


def test_short_writes() -> None:
    class ShortWriter(BytesIO):
        def write(self, data: object) -> int:
            return 0

    class ShortTextWriter(StringIO):
        def write(self, data: str) -> int:
            return 0 if data == "\n" else len(data)

    with pytest.raises(OSError):
        b.decode_stream(StringIO(b.encode(b"data")), ShortWriter())
    with pytest.raises(OSError):
        b.encode_stream(BytesIO(), ShortTextWriter())


def test_stats_breakdown() -> None:
    result = run("stats", "--ecc", "strong", data=bytes(32))
    assert result.stdout.decode().splitlines() == [
        "mode strong",
        "original bytes 32",
        "padding bytes 3",
        "data words 25",
        "trailer words 5",
        "frames 2",
        "parity words 16",
        "control words 5",
        "total words 51",
        "estimated syllables 51",
        "effective bits per spoken word 5.0196",
        "efficiency vs 11.2 bits per data word 44.82%",
        "estimated duration 14.57 s at 3.5 words/s",
    ]


def test_atomic_no_clobber_race(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from baudible.cli import main

    target = tmp_path / "output"
    source = tmp_path / "input"
    source.write_bytes(b"original")
    real_link = os.link

    def create_first(staged: str, name: Path) -> None:
        name.write_bytes(b"another writer")
        real_link(staged, name)

    monkeypatch.setattr(os, "link", create_first)
    monkeypatch.setattr(sys, "argv", ["baudible", "encode", str(source), "-o", str(target)])
    assert main() == 1
    assert target.read_bytes() == b"another writer"
    assert set(tmp_path.iterdir()) == {source, target}
