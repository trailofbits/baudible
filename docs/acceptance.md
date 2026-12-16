# Baudible 1.0.0 acceptance results

Tested on December 16, 2026, on macOS 27.2.1 arm64. The wheel
`baudible-1.0.0-py3-none-any.whl` has SHA-256
`cec414acd3afac3314faa513460171d32b3ffb233973945b6a5759db809401b3`.
Its metadata declares Python ≥3.10 and no runtime dependencies.
The wheel contains the frozen vocabulary, type marker, code, and licenses.
The source distribution also contains the comparison and generation scripts,
compressed inputs, test suite, lockfile, and documentation.

## Development checks

Ran the following from the checkout with uv 0.12.5 and the locked dependencies.

```sh
uv sync --locked --all-groups --python 3.13
source .venv/bin/activate
python scripts/generate.py
python scripts/compare.py --write
git diff --exit-code README.md scripts/inputs/syllables.json docs/lexicon.tsv \
  docs/closest.tsv src/baudible/words.txt
ruff format --check
ruff check
ty check
pytest -q
prek run --all-files
uv build --offline
```

* All 76 pytest tests passed on Python 3.13.13, including Hypothesis cases,
  the README example, all 65,792 one- and two-byte inputs, all lengths from
  0 through 1,024 in each mode, and nonseekable pipelines. The CLI tests
  include a competing writer creating the destination during encoding.
  Formatting, lint, and type checks passed.
* Independent finite differences matched the interpolation parity. A deliberate
  one-point shift in parity evaluation failed all three protected fixed-vector
  tests. Restoring the specified points restored all tests.
* Regeneration reproduced the list, records, closest pairs, and tables byte
  for byte. We also rebuilt the syllable counts from the [pinned comparison
  sources](comparison.md). The [selection report](selection.md) gives data
  checksums and criteria. There are 2,500 normalized pronunciations, zero
  homophone collisions, and 6,603 one-edit pairs.
* A modified copy of the wheel's word list failed on import with a vocabulary
  SHA-256 error. A 4,650,576-byte single-line transcript generated from
  1,048,577 bytes with Python's Random(4) peaked at 1,414,102 bytes of
  Python allocations traced during verification. This excludes setup,
  interpreter overhead, OS buffers, and temporary disk storage.

## Installed CLI

To rerun on a Unix-like machine with `cmp`, both Python versions available
locally, and the built wheel, start in the checkout. Each iteration creates
a separate environment outside it. Keep the printed scratch directory for
inspection or discard it after testing.

```sh
set -euo pipefail
repo="$PWD"
scratch=$(mktemp -d)
echo "$scratch"
cd "$scratch"
for py in 3.10.20 3.13.13; do
  uv venv --offline --python "$py" "$py"
  uv pip install --offline --no-index --no-deps --python "$py/bin/python" \
    "$repo/dist/baudible-1.0.0-py3-none-any.whl"
  "$py/bin/python" -I -u "$repo/scripts/accept.py"
done
```

[The acceptance script](../scripts/accept.py) checks that the import comes
from that environment, verifies all 2,500 CLI entries against the package,
and generates a fresh random 1,048,577-byte file with five bytes in its
final payload block. The same file goes through encode, verify, and decode in
every mode within an environment. These are individual wall times in seconds,
including startup and file I/O. Verification ran separately from the two timed
operations. These numbers measure software performance only.

| Mode | 3.10 encode | 3.10 decode | 3.13 encode | 3.13 decode |
| --- | ---: | ---: | ---: | ---: |
| none | 0.323 | 0.584 | 0.313 | 0.530 |
| light | 0.424 | 0.725 | 0.421 | 0.695 |
| medium | 0.510 | 0.839 | 0.520 | 0.860 |
| strong | 0.703 | 1.087 | 0.727 | 1.069 |

Each environment also decoded two independently damaged light transcripts.
At frame 0, word 0, we substituted *act* in one and marked *blank* in the
other. The reports restored *snout* on 3.10 and *drift* on 3.13.
All twelve outputs matched their inputs by both `cmp` and SHA-256.

| Python | Input and all six outputs, SHA-256 |
| --- | --- |
| 3.10.20 | `617f1d5402843d9336c07f8000036ed67dcc0fc6c79d494d9862e8d7ea85670e` |
| 3.13.13 | `e0a05478c6c9aee945243f3c1405c2934f1f644ced15fc0d56d6819ee4471578` |

No timed human trials, accent study, or recognition evaluation was performed.
See the [follow-up experiment designs](experiments.md).
