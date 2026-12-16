# Comparison inputs and verification

## Pinned source snapshots

* [hyginn/qqid](https://github.com/hyginn/qqid/tree/1fead940e048e064dfaec9b3995c07576435f0ed)
* [dsw/proquint](https://github.com/dsw/proquint/tree/af91d5bb77c182504a1cda5bdb11b2d3a5edb96a)
* [hashberg-io/multiformats](https://github.com/hashberg-io/multiformats/tree/1ed633b922a7c9e99c485ec59b6efefb84141ff5)
* [opencoff/go-words](https://github.com/opencoff/go-words/tree/89089b0e785e048958ed194fc163121a3f5d2d32)
* [messerli-informatik-ag/pgp-word-list](https://github.com/messerli-informatik-ag/pgp-word-list/tree/73e0180e69d1246d9f3f37fc1047dd77de50b40b)
* [thblt/pgp-words](https://github.com/thblt/pgp-words/tree/0c95b82de3cfda2e189cf334e948c701f61fb752)
* [singpolyma/mnemonicode](https://github.com/singpolyma/mnemonicode/tree/315aed6f1272cf2afa2eb1e1ed4a8879a49e5a6c)
* [bwhmather/python-mnemonicode](https://github.com/bwhmather/python-mnemonicode/tree/ece6501729413f2bd76d922cb139fc933abf5952)
* [kurtschelfthout/Humanoid](https://github.com/kurtschelfthout/Humanoid/tree/e68362e6b0f1fbb65f55028b0788177f89841eaa)
* [nickspiker/voca](https://github.com/nickspiker/voca/tree/00b134a5fc93abcfc4625c1c7b02002520f84e5a)
* [BlockchainCommons/Research](https://github.com/BlockchainCommons/Research/tree/e4a4fbb186e2e7625ccdf7149aec4f0a5adaf850)
* [BlockchainCommons/bc-ur](https://github.com/BlockchainCommons/bc-ur/tree/4479fb81b2350ae8bafa042a5572b9c64c2c32ca)
* [trezor/python-mnemonic](https://github.com/trezor/python-mnemonic/tree/b57a5ad77a981e743f4167ab2f7927a55c1e82a8)
* [artichoke/bubblebabble](https://github.com/artichoke/bubblebabble/tree/19a781aff8ed09ea1b62feca363e43a5ca9077cd)
* [urbit/urbit-ob](https://github.com/urbit/urbit-ob/tree/3808c277fba9444a30946fc38c84c4751eae8d5f)

For the other references see the dated papers, standards and Sing-song v0.1.2
linked in the [README](../README.md). We inspected the pinned source files and
license notices. We did not execute every project or audit its dependencies.

## Reproduce the estimates

Use Python 3.13.13 with Baudible installed. Run `python scripts/compare.py`
or pass `--write` to replace the generated size and retry tables in the README.
No network or comparison packages are required. The [count file](../scripts/inputs/syllables.json)
stores one decimal syllable count per alphabet index. It contains no external
word lists. To recompute it, put the pinned qqid, python-mnemonicode,
python-mnemonic, Research, Humanoid, and voca trees in one directory under
their repository names. Run `python scripts/measure_lists.py DIRECTORY`.
It checks the six file hashes, verifies the Q-word example, and uses the
bundled CMUdict. Use the first unnumbered pronunciation and count stress-marked
vowels. For missing words count contiguous groups of a/e/i/o/u/y, minimum one.
This fallback affects 5 of 1,633 Mnemonicode entries, 1 of 2,048 BIP-39 entries,
0 of 256 Bytewords entries, and 58 of 2,048 Humanoid entries. Voca supplies
its own stress-marked phones. The 510-entry prefix is VOICE.

The sample is `random.Random(2477).randbytes(1024)`. Use its first 32 bytes
for the short case. SHA-256 digests are

* 32 bytes — `586ccdd4a861d2aa4531056f0322915ac4525e19908a69c7101b515b55065138`
* 1 KiB — `5a62ce93a63407ee76adc216e18669984d830e0415144f44e7b4a9500e5891b0`

The comparisons use full byte lengths for integer conversions, big-endian
except for Mnemonicode. For the RFC-style groups we sum the 32 two-bit values
modulo four per 64-bit chunk. Voca uses the minimal number of base-N digits.
The byte width must be agreed outside the integer representation. We count
English BIP-39 indices after appending the first SHA-256 byte to 256 bits.
The Bytewords checksum is in network order.

## Cross-checks with upstream implementations

These observations supplement the formulas. They are separate from the
offline table generator.

* Python 3.13.13 with multiformats 0.3.1.post4, bases 0.3.0,
  multiformats-config 0.3.1, typing-extensions 4.16.0 and typing-validation
  1.2.12. Encode with `multibase.encode(data, "proquint")` and call
  `multibase.decode` on the result.
* Go 1.26.7 using only the pinned go-words `fpwords.go`. Call
  `words.ToWords(data)` and `words.FromWords(text)`. Here are the observed
  results (hex for bytes).

| Input | Python text | Python output | Go text | Go output |
| --- | --- | --- | --- | --- |
| 00 | pro-bab | 00 | babab | 0000 |
| 0000 | pro-babab | 0000 | babab | 0000 |
| ab | pro-pos | ab | posab | ab00 |
| ab00 | pro-posab | ab00 | posab | ab00 |
| ab0000 | pro-posab-bab | ab0000 | posab-babab | ab000000 |
| ab000000 | pro-posab-babab | ab000000 | posab-babab | ab000000 |

* Sing-song v0.1.2 direct Python reference `encode` and `decode` returned
  both samples intact. We counted 22 and 683 hyphen-separated groups, or
  43 and 1,366 CV syllables.
* Compiled the pinned C mnencode and mndecode with mnemonic.c and
  mn_wordlist.c. Feeding raw bytes through both tools returned both samples,
  with 24 and 768 words. The pronounced estimates from their output were
  51 and 1,573 syllables. For the limit check, generate each length using
  a fresh Random(2477). Lengths 65,535 and 65,536 round-tripped. For 65,537
  the commands succeeded but returned only the first 65,536 bytes.
