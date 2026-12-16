# Experiments after v1

Keep experimental dictionaries, probability models, and synchronization
schemes outside the v1 implementation. Use a distinct version marker for
any incompatible wire trial. Always keep an unchanged v1 control condition.

## Measure confusion

Recruit speaker and listener pairs with different accents. With consent,
record randomized balanced word lists in quiet and noisy channels. Include
all controls and oversample one-edit pairs. Preserve the typed response
before correction. Tabulate intended word against received word, unknown
spelling, or erasure. Record unmarked gaps and insertions separately. Weight
oversampled pairs back to their observed rates on encoded files. Evaluate
any revised distance measure on speakers excluded from model fitting.

## Measure duration

Time isolated words and randomized runs, including pauses at markers.
Use training speakers to estimate durations and compare an unequal-cost
prefix code with a reversible distribution matcher. Include termination,
length, probability model identification, and error propagation in the
measurements. Hold out speakers and files when evaluating the estimated
advantage over v1.

## Test constrained speech recognition

With permission to use recordings, compare unconstrained transcription,
a fixed vocabulary, and a decoder constrained by frame position. Measure
wrong field words, false control words, and exact-message success. Evaluate
confidence thresholds for offering an erasure to the listener. Never
silently replace a transcription with an unverified guess.

## Test synchronization

Vary isolated and burst insertions, deletions, marker losses, adjacent swaps,
and whole-frame losses, including runs of 16. Compare repeat requests in v1
with experimental synchronization strings or additional frame checks.
Count overhead, detected failures, wrong alignments, and undetected errors.

## Run timed file transfers

Randomize the order of modes and baseline methods within speaker/listener
pairs. Include 32-byte and 1 KiB files, random bytes, text, and compressed
data. Provide equivalent practice. Require byte-for-byte agreement using an
independent reference. Count requests, repeats, and abandoned attempts.
Report verified payload bits divided by total speaking time across **all**
attempts, with failed attempts contributing time and zero verified bits.
Report elapsed time including transcription separately. Publish uncertainty
intervals by pair and per-channel results before recommending new defaults.
