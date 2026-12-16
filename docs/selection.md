# How we selected the v1 words

This is a modern US English reconstruction. The [1957 scan, pp. 500–501 and
514–516](https://bitsavers.trailing-edge.com/magazines/Bell_System_Technical_Journal/BSTJ_V36N02_195703.pdf#page=154)
identifies Thorndike's 1932 frequency book and describes sampling from about 2,500
monosyllables among the first 8,000 words. It does not enumerate that subset.
Searches for the preferred list under the authors, experiment number, and source book
turned up the [article archive](https://archive.org/details/bstj36-2-497), but no
verifiable copy or redistribution terms for the exact selection. It may survive elsewhere.

## Reproduce offline

The [inputs](../scripts/inputs/) are in the repository. See [data credits and pinned
revisions](../licenses/DATA.md). With the locked development environment installed,
run `python scripts/generate.py` from the checkout. The generator verifies SHA-256
before selection. The CMUdict digest covers the decompressed bytes.

| Input | SHA-256 |
| --- | --- |
| cmudict.dict | `81917843c7f44ce2b094ac63873c2c7a4cf802040792c455ba3ca406891c3d22` |
| small_en.msgpack.gz | `f94a80cba6a3857b260d0666b5432bb7ea9b85315574dee9c306e87f61298247` |
| exclude.txt | `97566e73ddb2e821574bb701c72fea14ad6a48dcb14bf100ec548d77d896206e` |

## Method and results

1. Intersect CMUdict with wordfreq English small. Its combined frequencies include
   subtitle dialogue, books, and web text. They approximate familiarity, not isolated
   word duration or human intelligibility. In [lexicon.tsv](lexicon.tsv), divide
   `zipf_x100` by 100 for log10 occurrences per billion tokens. The integer equals
   900 minus the zero-based frequency bucket after the header.
2. Require 3–7 ASCII letters, 3–6 phones, exactly one stress-marked vowel in
   **every** CMUdict entry, and a single ARPAbet sequence after stripping stress.
   Apply the manually reviewed exclusions for names, acronyms, ambiguous forms,
   offensive terms, and spelling variants. This filter is judgment-based. Common
   nouns that double as names remain. 3,839 spellings yield 3,645 distinct forms.
3. Reserve 23 hand-picked controls with pairwise phoneme Levenshtein distance at
   least three (for example, church/switch). Block their forms and all one-edit
   neighbors. For each remaining form choose the most frequent spelling, then the
   shorter, then ASCII order. This leaves 3,448 options.
4. Greedily maximize frequency in hundredths, subtracting 12 per phone away from
   four, 6 per letter away from four, and 12 per already selected one-edit neighbor.
   These are engineering heuristics for articulation, writing, and confusion.
   Resolve ties in ASCII order. Sort the 2,477 winners alphabetically, then append
   the controls in protocol order. Freeze the bytes for v1.
5. Median Zipf frequency is 4.11, minimum 3.01. Mean phone count is 3.9904.
   Only did, hers, his, its, and this have multiple source records, differing
   solely in stress. There are zero normalized collisions and [6,603 one-edit
   pairs](closest.tsv), including act/ant and adds/dads. Selecting the 2,477
   most frequent eligible words with ASCII tie breaks gives 10,205 pairs.

The model misses dialect mergers, reductions, and possible pronunciations absent
from CMUdict. For example, some readers split words like *world* into two syllables.
An absent homophone such as *plane* can still be transcribed for *plain*. Check
the shared spelling list. The one-edit metric gives every phone equal cost and
does not predict a measured error rate. All derived data follows the
[third-party terms](../licenses/DATA.md).
