# Baudible

Dictate any file as English words. The listener types the words, then Baudible
checks the message before releasing the original bytes. Both people need the
same v1 vocabulary. Python 3.10 or later is sufficient. Everything runs offline.

## Install and try it

From the checkout, build the wheel and install it in a virtual environment.

```sh
uv build --wheel
uv venv --python 3.13
uv pip install dist/baudible-1.0.0-py3-none-any.whl
source .venv/bin/activate
```

These five bytes include a trailing zero. In a Python session, try

```pycon
>>> import baudible
>>> data = bytes.fromhex("deadbeef00")
>>> spoken = baudible.encode(data, ecc="light")
>>> spoken
'launch light stone scribe adds swarm funk thin dang troll leaps grabbed flare runs gag halt'
>>> assert baudible.decode(spoken) == data
>>> baudible.decode(spoken.replace("thin", "thing")).hex()
'deadbeef00'

```

The listener heard **thing** for **thin**. Both are valid words. Light mode
recovers the data word and verifies the payload. Try a missed data
word too. If you know its position, type **blank** in its place.

```sh
echo 'launch light stone scribe adds blank funk thin dang troll leaps grabbed flare runs gag halt' |
  baudible decode --report-corrections -o received.bin
```

The report on stderr reads `frame 0 word 2 blank -> swarm`. Count from zero
after the frame marker **stone**. If you lose your place, ask for that frame
again. Inserting a guess can move every subsequent position.

## Choose a mode

Start with **light** for live dictation. The CLI and Python API default to
**none**. The listener gets the mode from the spoken message.

| Mode | Parity per frame | Wrong words | Known erasures | Extra on 20 data words | When to use it |
| --- | ---: | ---: | ---: | ---: | --- |
| none | 0 | 0 | 0 | 0% | Accurate transcription with cheap repeats |
| light | 2 | 1 | 2 | 10% | Occasional mishearings on a call |
| medium | 4 | 2 | 4 | 20% | Swapped words or costly whole-file repeats |
| strong | 8 | 4 | 8 | 40% | More frequent errors or few chances to repeat |

The two error columns give separate maxima. For a mixture, twice the
substitutions plus the erasures must fit in the parity budget **within each
frame**. A swap of distinct field words costs two substitutions. The last
frame keeps its full parity budget even if it has only five data words.

## Work with files and pipes

```sh
baudible encode input.bin -o words.txt
baudible encode --ecc light --words-per-line 5 input.bin -o spoken.txt
baudible verify spoken.txt
baudible decode --report-corrections spoken.txt -o recovered.bin
baudible stats --ecc strong --words-per-second 3.5 input.bin
baudible wordlist
baudible encode --ecc medium < input.bin | baudible decode > piped.bin
```

* Omit a path or use `-` for standard input or output. The default wrap is
  five words per line. Any whitespace and ASCII letter case work. Leave out
  punctuation. The decoder rejects unknown words and never guesses a spelling.
* Use `-o` for file protection. A sibling temporary file becomes visible at
  the requested name only on success. Creating a new name requires hard-link
  support. Use `--force` to atomically replace an existing file. Shell
  redirection can truncate a destination before Baudible starts.
* Decoding stages bytes on disk through the final CRC check, even for pipes.
  Allow room for the decoded file in temporary storage plus the destination.
  Verification writes no payload. Errors, verification status, and optional
  repair reports go to stderr. Reports are provisional until success.
  Exit codes are 0 for success, 1 for I/O, 2 for usage, and 3 for invalid input.
* `wordlist` prints each index, spelling, and role. `stats` reads binary input
  and estimates one syllable per word at 3.5 words/s by default. Efficiency
  divides the effective payload bits per spoken word by 11.2. Duration excludes
  pauses and repeats.

For Python, use `encode_stream(binary_reader, text_writer, ecc="light")`
and `decode_stream(text_reader, binary_writer, report=callback)`. Pass
`None` as the writer to verify. A callback receives a `Correction` containing
`frame`, `position`, `original`, and `repaired`. The convenience functions
`encode` and `decode` hold the message in memory. The streams use bounded
buffers. Use blocking streams.

`encode_block(seven_bytes)` returns a tuple of five words and
`decode_block(words)` accepts that sequence. Neither adds integrity checks.
`encode_frame(data, r)` takes integer field symbols and returns data plus
parity. `decode_frame(symbols, r)` takes that whole frame, with `None` for
erasures, and returns the repaired full frame. Catch `BaudibleError` or its
subclasses `InvalidToken`, `FormatError`, `UncorrectableFrame`, and `ChecksumError`.
See the [v1 specification and vectors](docs/v1.md).

## What the words carry

Baudible changes the representation of bytes. Text travels in its original
encoding. Lossless compression exploits redundancy in those bytes and can
precede dictation if both parties agree on a decompressor. Even random or
already-compressed inputs can take fewer syllables to read because a word
can convey more choices than a hex digit. The text transcript usually takes
**more storage** than the file. An audio codec encodes a sound waveform.
Error correction adds redundant symbols to repair damage. Baudible handles
representation and error correction, with no microphone, synthesis, or
speech recognition.

For recurring messages, a shared phrase book can be much shorter.
[ARRL numbered radiograms, p. 42](https://www.arrl.org/files/file/Public%20Service/ARES/ARESFieldResourcesManual_rev10-2019.pdf)
give common messages agreed numbers and slots for details. An arbitrary file
has no such shared meaning.

### What Bell Labs measured

J. R. Pierce and J. E. Karlin, [*Reading Rates and the Information Rate of
a Human Channel*](https://doi.org/10.1002/j.1538-7305.1957.tb02409.x),
*Bell System Technical Journal*, March 1957, pp. 497–516, timed people reading
randomized pages of 60 words in groups of five as fast as they could.
Familiarity and syllable count both mattered. In [Experiment 3, pp.
500–501](https://bitsavers.trailing-edge.com/magazines/Bell_System_Technical_Journal/BSTJ_V36N02_195703.pdf#page=154),
2,500 familiar monosyllables at equal probability carried log₂(2500) ≈ 11.29
bits per word. Their three principal readers managed 3.0, 3.4, and 3.7 words/s,
reported as about 34, 39, and 42 bits/s. They timed speakers. These results
do not establish how fast a listener could recover a file without errors.

[Appendix I, pp. 513–515](https://bitsavers.trailing-edge.com/magazines/Bell_System_Technical_Journal/BSTJ_V36N02_195703.pdf#page=167)
models each independent word as costing a fixed time tᵢ. The optimal
probabilities satisfy `p_i = 2^(-R*t_i)`, where `sum_i 2^(-R*t_i) = 1`.
For a separate reader, the computed best uniform monosyllable rate was
32.4 bits/s versus 33.5 at the modeled optimum, about 97%. That ratio
compares duration models. Baudible packs 56 bits into five field words,
or 11.2 bits each before overhead. Its packing efficiency relative to
log₂(2477) is about 99.3%. Future experiments could use [unequal-cost
prefix codes](https://www.cse.ust.hk/~golin/pubs/Huffman2.pdf) or
duration-weighted distribution matching to favor quicker words.

### A modern reconstruction

The authors identify Thorndike's 1932 word-frequency book. We could not
locate the exact subset or confirm permission to redistribute it. Baudible
uses a new selection based on [CMUdict](https://github.com/cmusphinx/cmudict)
and [wordfreq](https://github.com/rspeer/wordfreq), including subtitle
frequencies. All 2,500 words have one vowel nucleus in **every** listed
pronunciation and distinct stress-normalized phones. The 23 controls have
a minimum pairwise edit distance of three and a distance of at least two
from field words.

English accents, speaking speed, and word boundaries can still create
ambiguity. Even in this US English model, *act/ant* and *adds/dads* differ
by only one phoneme. Review the [selection report](docs/selection.md),
[all closest pairs](docs/closest.tsv), [pronunciations and frequency
records](docs/lexicon.tsv), and [frozen dictionary](src/baudible/words.txt).
The package verifies the dictionary SHA-256. Changing the order requires
a new wire version.

## What protects a message

Five base-2477 digits encode seven big-endian bytes. The last block gets
zero padding as needed. An extra seven-byte trailer carries `B1`, mode,
padding count, and CRC-32 of the original payload. Each frame begins with a
sequence word cycling through 16 values and carries 5, 10, 15, or 20 data
words. All nonfinal frames have 20. Count the start, mode, and end once.

For L bytes, D includes the five trailer words. For r parity words per frame,

```text
D = 5 * ((L + 6) // 7 + 1)
F = (D + 19) // 20
total = 3 + D + F * (1 + r)
```

The [systematic Reed–Solomon code](https://www.ma.rhul.ac.uk/~uvah099/Maths/Codes11/MT54612011Notes.pdf)
uses the prime field GF(2477). For k data symbols, interpolate a polynomial
of degree below k at positions 0 through k−1. Evaluate it at k through
k+r−1 for parity. The decoder checks clean frames directly. For damaged
frames it omits erasures, solves the Berlekamp–Welch equations, re-encodes,
and checks the correction bound.

Controls are outside that guarantee. Markers help locate a missing frame or
a word count error. Ask for a repeat from the affected marker. If the CRC
alone fails, you may need the whole message again. An unmarked insertion or
deletion shifts later words, a [synchronization error](https://arxiv.org/abs/2101.00711)
that ordinary Reed–Solomon cannot generally repair. A loss of 16 entire
frames can even preserve marker order.

Beyond the bound, a damaged frame may decode to the wrong valid codeword.
Every mode verifies block ranges, trailer, mode agreement, padding, and
CRC-32. CRC collisions remain possible. **CRC-32 provides no authentication
or secrecy.** Anyone can recompute it. Verify a trusted signature separately
if the sender's identity matters.

## Which representation should you dictate?

| Situation | Start with | Main tradeoff |
| --- | --- | --- |
| A file over a call | Baudible light | Repairs one wrong field word per frame |
| A fixed-width ID | Proquints or adapted Q-words | Few syllables, separate check |
| A fingerprint with audible position cues | PGP Word List | More syllables, alternating lists |
| An arbitrary byte string without a word list | Sing-song | Regular sounds, no checksum |
| A compact written backup with an integrity check | Bytewords | One word per byte plus CRC |
| No shared software | Hex, decimal, phonetic spelling | Familiar but longer |
| Wallet or S/KEY | Its specified scheme | Keep its dictionary and checks |

### Alternatives and implementations

* **QQID and Q-words.** [QQID](https://github.com/hyginn/qqid) (R, MIT)
  represents a 128-bit ID with [two 10-bit cues and 18 Base64 characters](https://github.com/hyginn/qqid/blob/1fead940e048e064dfaec9b3995c07576435f0ed/R/qq2uu.R#L57-L66).
  It is useful for visually distinguishing IDs. Using [qMap's 1,024
  four-letter words](https://rdrr.io/cran/qqid/src/R/qMap.R) for an entire
  file is an adaptation. From the most significant bit, `deadbeef00`
  gives indices 890, 731, 955, 768 and **thin rule wade shed**. We verified
  these against qMap. Agree on the byte length to remove low zero padding
  and supply a separate check. *Fair* and *fare* both occur.
* **Proquints.** [Wilkerson's proposal](https://arxiv.org/abs/0901.4016)
  and [reference repository](https://github.com/dsw/proquint) (C, Java,
  Python, JavaScript, repository license BSD-3-Clause) use 16 consonants
  and four vowels.
  A CVCVC quint carries 16 bits in about two syllables, useful for addresses.
  Bare quints need even byte counts or a length convention. [Python
  multiformats](https://github.com/hashberg-io/multiformats/blob/1ed633b922a7c9e99c485ec59b6efefb84141ff5/multiformats/multibase/raw.py#L227-L324)
  (MIT) adds `pro-` and encodes an odd last byte as CVC with two low zero
  bits, preserving arbitrary lengths. [Go go-words](https://github.com/opencoff/go-words/blob/89089b0e785e048958ed194fc163121a3f5d2d32/fpwords.go#L43-L78)
  (Apache-2.0) adds a zero byte instead. We tested hex `ab` and `ab00`.
  Python gave `pro-pos` and `pro-posab`. Go gave `posab` for both and
  decoded both as `ab00`. None of these conventions checks file integrity.
* **Sing-song.** The [draft v0.1.2 and Python reference](https://blog.vrypan.net/2026/08/19/260819-sing-song/)
  define 64 consonant-vowel syllables at six bits each. Direct encoding pads
  the last syllable with low zeros. For n syllables recover ⌊6n/8⌋ bytes,
  rejecting impossible counts and nonzero padding. It preserves leading zeros
  and arbitrary lengths with a small pronunciation grammar. There is no
  built-in checksum or correction. We found no explicit code license in the
  post, so the reference code is excluded from this distribution.
* **PGP Word List.** [Juola and Zimmermann](https://www.isca-archive.org/icslp_1996/juola96_icslp.pdf)
  optimized phonetic distance for byte-sized choices. Even positions use
  two-syllable words and odd positions use three. Each carries eight bits.
  A single internal omission, repetition, or adjacent swap can break the
  alternation. Same-parity swaps, a lost pair, or a missing final word can
  pass. The [C# codec](https://github.com/messerli-informatik-ag/pgp-word-list)
  (MIT or Apache-2.0) round-trips byte arrays. The [Python utility](https://github.com/thblt/pgp-words)
  (GPL-3.0-or-later) reads hex fingerprints and prints words. It is an
  encoder. Use separate integrity checks for files.
* **Mnemonicode.** [Tirosh's C implementation](https://github.com/singpolyma/mnemonicode)
  (MIT) and [Python mnemonicode](https://github.com/bwhmather/python-mnemonicode)
  (BSD-3-Clause with an MIT word list) encode four little-endian bytes in
  three base-1626 words, about 10.67 bits per word. A tail of one or two
  bytes uses one or two words. A three-byte tail uses three with a special
  last-word set, preserving length. Familiar multisyllabic names and words
  can aid recall but take longer to say. Add an integrity check. The C
  [encoder reads once](https://github.com/singpolyma/mnemonicode/blob/315aed6f1272cf2afa2eb1e1ed4a8879a49e5a6c/mnencode.c#L51-L80)
  into 65,536 bytes. Its [decoder](https://github.com/singpolyma/mnemonicode/blob/315aed6f1272cf2afa2eb1e1ed4a8879a49e5a6c/mndecode.c#L5-L21)
  reads at most 589,823 text bytes and has a 65,536-byte output buffer.
  Our 65,537-byte test silently lost the last byte. Avoid those CLIs for
  large files. The encoder's hex mode also strips leading zeros.
* **S/KEY and RFC 1751.** [S/KEY](https://www.rfc-editor.org/rfc/rfc1760.html)
  uses six short words for a 64-bit one-time password. [RFC 1751](https://www.rfc-editor.org/rfc/rfc1751.html)
  pairs such groups for a 128-bit key. Each group takes six 11-bit indices
  including a two-bit check. [Humanoid](https://github.com/kurtschelfthout/Humanoid)
  (F#/.NET, no license verified in that tree) extends this to sequences of
  unsigned 64-bit values. Agree on byte order and length for partial groups.
  Its shortened integer form can omit leading zero words. Short words include
  homophones such as *be* and *bee*.
* **Voca.** [Voca](https://github.com/nickspiker/voca) (Rust, MIT) gives
  integers pronounceable names. FULL has 3,177 words (11.63 bits/word)
  and VOICE has 510 (8.99). The mean syllable counts in its pronunciations
  are 2.53 and 2.25 respectively. We found no duplicates after removing
  stress from its supplied phones. Numeric conversion loses leading zero
  bytes without a separate width. Neither alphabet adds a checksum.
  Optional fuzzy matches cannot guarantee recovery.
* **Bytewords.** [BCR-2020-012](https://github.com/BlockchainCommons/Research/blob/master/papers/bcr-2020-012-bytewords.md)
  and [bc-ur](https://github.com/BlockchainCommons/bc-ur) (C++, BSD-2-Clause-Patent)
  use 256 four-letter words, each identifiable by its first and last letters.
  This helps with written backups. The standard form includes a CBOR body.
  The specified “brutal” form takes arbitrary bytes directly. Both add four
  big-endian CRC-32 words. A checksum detects damage without correcting it.
* **BIP-39.** The [specification](https://bips.dev/39/) and [Python
  implementation](https://github.com/trezor/python-mnemonic) (MIT) represent
  128–256 bits of wallet entropy in steps of 32. Add the first ENT/32
  SHA-256 bits, then split into 11-bit words. That gives 12–24 words with
  leading zeros preserved. Seed derivation is a separate operation. A 1 KiB
  file exceeds this format.
* **Other pronounceable identifiers.** [Bubble Babble](https://github.com/artichoke/bubblebabble/blob/master/spec/Bubble_Babble_Encoding.txt)
  ([Rust boba](https://github.com/artichoke/bubblebabble), MIT) uses synthetic
  groups with rolling checksum redundancy and a final partial tuple for
  arbitrary bytes, a useful fingerprint format. [Urbit's urbit-ob](https://github.com/urbit/urbit-ob)
  (JavaScript, MIT) maps numeric ship identities to phonetic `@p` names.
  An integer does not retain the original file width. The project distinguishes
  `@q` for data. Neither name is a substitute for file integrity checks.

### Spoken size on the same inputs

Each cell gives **spoken units / estimated syllables / net payload bits per
syllable**. Units are words, individual digits, or pronounceable groups.
For example, the 16 bare Proquints in the first column carry 16 bits per
group but only eight bits per syllable. The 35 Baudible words include the
trailer and controls, leaving 7.31 bits per word and per syllable.

<!-- sizes -->
| Method | 32 bytes | 1 KiB |
| --- | ---: | ---: |
| Bell capacity only | 23 / 23 / 11.13 | 726 / 726 / 11.28 |
| QQID | not applicable | not applicable |
| Q-words adaptation | 26 / 26 / 9.85 | 820 / 820 / 9.99 |
| Proquint bare / Go | 16 / 32 / 8.00 | 512 / 1,024 / 8.00 |
| Multiformats pro- | 17 / 33 / 7.76 | 513 / 1,025 / 7.99 |
| Sing-song direct | 22 / 43 / 5.95 | 683 / 1,366 / 6.00 |
| PGP | 32 / 80 / 3.20 | 1,024 / 2,560 / 3.20 |
| Mnemonicode | 24 / 51 / 5.02 | 768 / 1,573 / 5.21 |
| Humanoid groups | 24 / 29 / 8.83 | 768 / 899 / 9.11 |
| Voca FULL integer | 22 / 55 / 4.65 | 705 / 1,790 / 4.58 |
| Voca VOICE integer | 29 / 57 / 4.49 | 911 / 2,019 / 4.06 |
| Bytewords brutal | 36 / 52 / 4.92 | 1,028 / 1,337 / 6.13 |
| BIP-39 English | 24 / 39 / 6.56 | not applicable |
| Bubble Babble | 17 / 34 / 7.53 | 513 / 1,026 / 7.98 |
| Hex | 64 / 69 / 3.71 | 2,048 / 2,311 / 3.54 |
| Phonetic hex | 64 / 87 / 2.94 | 2,048 / 3,063 / 2.67 |
| Decimal triplets | 96 / 113 / 2.27 | 3,072 / 3,839 / 2.13 |
| Baudible none | 35 / 35 / 7.31 | 780 / 780 / 10.50 |
| Baudible light | 39 / 39 / 6.56 | 854 / 854 / 9.59 |
| Baudible medium | 43 / 43 / 5.95 | 928 / 928 / 8.83 |
| Baudible strong | 51 / 51 / 5.02 | 1,076 / 1,076 / 7.61 |
<!-- /sizes -->

The Bell row is a capacity bound, with an agreed bit length and no framing.
QQID itself supports neither size. Q-words assume one syllable per word and
an agreed length. The two Voca rows show an **integer adaptation** with the
file width known separately. Humanoid groups are an extension of RFC 1751.
These external agreements cost no spoken words in the table. Senders would
need to count any spoken length or extra checksum they add.

We count two syllables per bare Proquint, one for the `pro-` prefix, pairs
of CV syllables as Sing-song groups (the last can be short), two vowels per
Bubble Babble group, and nominal two/three alternation for PGP. For variable
English lists we use CMUdict's first pronunciation with a vowel-group fallback,
or Voca's own phones. Spoken hex uses two digits per byte, four bits each.
Count *zero* and *seven* as two syllables, other digits and bare A–F as one.
Phonetic hex uses two syllables for each of Alfa, Bravo, Charlie, Delta, Echo,
and Foxtrot. Decimal uses three spoken digits per byte, including leading
zeros, or 2.67 bits per digit. These baselines work without a dictionary
but need independent checks.

The [comparison script](scripts/compare.py) measures actual Baudible output
and checks the formula. Other rows use formulas or reference mappings,
including the checks and prefixes described above. We also [cross-checked
implementations and pinned the inputs](docs/comparison.md). There is no
speech simulation or head-to-head human trial here. With 32 bytes, fixed
overhead makes even unprotected Baudible longer than a bare Proquint
reading. With 1 KiB, the trailer and global controls cost much less per byte.

### Repeats and verified goodput

Goodput is verified payload bits divided by all speaking time, including
overhead and repeats. Suppose each field word independently has a 1% chance
of substitution, including parity. A clean 20-word frame has probability
`0.99**20` ≈ 81.8%. Light succeeds within its bound with probability
`0.99**22 + 22*0.01*0.99**21` ≈ 98.0%. The model excludes control errors,
erasures, and synchronization failures.

<!-- retries -->
| Mode | Field words | Within bound | Attempts | Frame bits/s | 1 KiB bits/s |
| --- | ---: | ---: | ---: | ---: | ---: |
| none | 20 | 81.7907% | 1.2226 | 30.54 | 0.02 |
| light | 22 | 97.9771% | 1.0206 | 33.40 | 15.76 |
| medium | 24 | 99.8271% | 1.0017 | 31.31 | 28.98 |
| strong | 28 | 99.9992% | 1.0000 | 27.03 | 26.64 |
<!-- /retries -->

These are analytic estimates at 3.5 words/s. For probability p of staying
within the bound, independent frame attempts average 1/p. The frame column
models a long stream with perfect identification of failed frames, counting
one marker each time and 224 payload bits per full frame. This is optimistic.
There is no per-frame CRC. The last column instead repeats the entire 1 KiB
message on failure, including all metadata and padding, with success probability
p³⁷ for 37 full frames. Both models assume out-of-bound attempts always fail
verification and ignore the time to request repeats. Under these assumptions
light leads for localized repeats and medium for whole-message repeats.
Actual speech rate and error patterns determine which choice works best.

## Reproduce and check

Use Python 3.13 for the development tools. Install the locked test and
generation groups once. All subsequent checks run offline.

```sh
uv sync --locked --all-groups --python 3.13
source .venv/bin/activate
python scripts/generate.py
python scripts/compare.py --write
ruff format --check
ruff check
ty check
pytest -q
```

See [wheel validation and timings](docs/acceptance.md) and [proposed human
trials](docs/experiments.md). The runtime has no third-party dependencies.

## License

Copyright © 2026 Baudible contributors.

Baudible's original code and documentation are licensed under the
[GNU Affero General Public License, version 3 only](LICENSE) (`AGPL-3.0-only`).
The vocabulary, pronunciation and frequency records, and source datasets have
[separate redistribution and attribution terms](licenses/DATA.md).
