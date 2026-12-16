"""Command line entry point for Baudible."""

import argparse
import os
import sys
from collections.abc import Generator
from contextlib import contextmanager, nullcontext
from io import TextIOWrapper
from math import isfinite
from pathlib import Path
from tempfile import mkstemp
from typing import BinaryIO

from baudible.codec import CHUNK, Correction, decode_stream, encode_stream
from baudible.errors import BaudibleError
from baudible.vocabulary import END, ERASURE, MODE, MODES, PARITY, SEQUENCE, START, WORDS, mode_id


def _width(value: str) -> int:
    width = int(value)
    if width < 1:
        raise argparse.ArgumentTypeError("expected a positive word count")
    return width


def _rate(value: str) -> float:
    rate = float(value)
    if not isfinite(rate) or rate <= 0:
        raise argparse.ArgumentTypeError("expected a positive finite speaking rate")
    return rate


def _parse() -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="baudible", description="Dictate and verify binary files")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("wordlist", help="show v1 indices, words, and roles")
    for command, help_text in (
        ("encode", "convert bytes to words"),
        ("decode", "verify words and recover bytes"),
        ("verify", "check a message without writing bytes"),
        ("stats", "estimate speaking time for binary input"),
    ):
        sub = commands.add_parser(command, help=help_text)
        sub.add_argument("input", nargs="?", default="-", help="input file (default stdin)")
        if command in ("encode", "stats"):
            sub.add_argument("--ecc", choices=MODES, default="none", help="default none")
        if command in ("encode", "decode"):
            sub.add_argument("-o", "--output", default="-", help="output file (default stdout)")
            sub.add_argument("--force", action="store_true", help="replace an existing output file")
        if command in ("verify", "decode"):
            sub.add_argument("--report-corrections", action="store_true", help="report to stderr")
        if command == "encode":
            sub.add_argument("--words-per-line", type=_width, default=5, help="default 5")
        if command == "stats":
            sub.add_argument("--words-per-second", type=_rate, default=3.5, help="default 3.5")
    return parser.parse_args()


@contextmanager
def _output(path: str, force: bool) -> Generator[BinaryIO, None, None]:
    if path == "-":
        yield sys.stdout.buffer
        sys.stdout.buffer.flush()
        return
    target = Path(path)
    if not force and os.path.lexists(target):
        raise FileExistsError(f"{path} exists. Use --force to replace it.")
    fd, name = mkstemp(dir=target.parent, prefix=".baudible-")
    try:
        with os.fdopen(fd, "wb") as stage:
            yield stage
        if force:
            os.replace(name, target)
        else:
            os.link(name, target)
    finally:
        Path(name).unlink(missing_ok=True)


def _wordlist() -> None:
    roles = {START: "start v1", ERASURE: "erasure placeholder", END: "end"}
    for i, name in enumerate(MODES):
        roles[MODE + i] = f"mode {i} {name}"
    for i in range(16):
        roles[SEQUENCE + i] = f"sequence {i}"
    for i, word in enumerate(WORDS):
        print(i, word, roles.get(i, "data or parity"), sep="\t")


def _stats(source: BinaryIO, ecc: str, speed: float) -> None:
    size = 0
    while data := source.read(CHUNK):
        size += len(data)
    payload = 5 * ((size + 6) // 7)
    frames = (payload + 5 + 19) // 20
    parity = frames * PARITY[mode_id(ecc)]
    controls = 3 + frames
    total = payload + 5 + parity + controls
    bits = 8 * size / total
    print(f"mode {ecc}\noriginal bytes {size}\npadding bytes {(-size) % 7}")
    print(f"data words {payload}\ntrailer words 5\nframes {frames}")
    print(f"parity words {parity}\ncontrol words {controls}\ntotal words {total}")
    print(f"estimated syllables {total}\neffective bits per spoken word {bits:.4f}")
    print(f"efficiency vs 11.2 bits per data word {bits / 11.2:.2%}")
    print(f"estimated duration {total / speed:.2f} s at {speed:g} words/s")


def _report(change: Correction) -> None:
    print(
        f"frame {change.frame} word {change.position} {change.original} -> {change.repaired}",
        file=sys.stderr,
    )


def _encode(source: BinaryIO, args: argparse.Namespace) -> None:
    with _output(args.output, args.force) as output:
        writer = TextIOWrapper(output, encoding="ascii", newline="\n")
        try:
            encode_stream(source, writer, ecc=args.ecc, words_per_line=args.words_per_line)
        finally:
            writer.detach()


def _run(args: argparse.Namespace) -> None:
    if args.command == "wordlist":
        _wordlist()
        return
    if args.command in ("encode", "stats"):
        with nullcontext(sys.stdin.buffer) if args.input == "-" else open(args.input, "rb") as src:
            if args.command == "encode":
                _encode(src, args)
            else:
                _stats(src, args.ecc, args.words_per_second)
        return
    reporter = _report if args.report_corrections else None
    with (
        nullcontext(sys.stdin) if args.input == "-" else open(args.input, encoding="utf-8")
    ) as text:
        if args.command == "verify":
            decode_stream(text, None, report=reporter)
            print("verified Baudible v1 message", file=sys.stderr)
        else:
            with _output(args.output, args.force) as destination:
                decode_stream(text, destination, report=reporter)


def main() -> int:
    """Run the CLI and return 0 on success, 1 for I/O, 2 for usage, or 3 for invalid input."""
    args = _parse()
    try:
        _run(args)
        sys.stdout.flush()
    except (BaudibleError, UnicodeError) as error:
        print(f"baudible: {error}", file=sys.stderr)
        return 3
    except OSError as error:
        print(f"baudible: {error}", file=sys.stderr)
        return 1
    return 0
