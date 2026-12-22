# Native HLD short-event indexing repair

The legacy `unpackTRB3.m` excludes event headers with size at most 32 words,
but its later TRB search used the unfiltered word buffer. In preserved station 2
HLD `mi0224366000439`, 36,225 headers include two complete 32-word events.
Each has one TRB header. The 36,222 retained events each have exactly one TRB;
the two discarded TRB headers caused the 36,222 versus 36,224 assignment error.

The decoder now masks a discarded event only when its declared size joins the
preceding and following event boundaries exactly. Ambiguous or overlapping
headers remain untouched and continue to fail closed. No retained event or
calibration calculation changes.

Isolated checks used a private copy of the installed native software and
preserved HLD bytes. The affected file decoded to a 24,884,665-byte DAT with
SHA256 `24002e503c6c39bca11379aa22fd48a9a2ce5d3cad3623742b561a9abf425b87`.
Control HLD `mi0225348060704` decoded to SHA256
`9438cc574439b3ad0033570283bfb569738b887bf5b2e9e24cb51789e0deae30`,
exactly matching its completed live DAT. The repaired DAT then completed an
isolated selftrigger Task 0–4 run: 36,222 rows, eight lake products, three
accepted fits. Its Task 2 record applied original fit
`calibration_mi0225002211028.json` under an explicit one-time 96-hour bound.
The ordinary operational reference bound remains 48 hours.

This is a patch-level correction to the intended empty-event exclusion.
Candidate `1.0.0-rc.1` remains unreleased; no release tag is implied.
