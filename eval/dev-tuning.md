# Strip settings, tuned on the dev photo track only (30 invoices, `data/dev-photo`)

Haiku 5.5, medium effort. Read 1 is the whole-page recording; read 2 is the strips; the merge is
agree, a check decides, or hold. The dev set was never used for the holdout or the eval set, and dev
misses may be looked at freely. Each row is one run of 30 strips calls (scratch recordings).

| Config (strips / overlap / enlargement) | All 7 right | Paid right | Paid with a wrong field | Held | Cost for 30 | s per invoice |
|---|---|---|---|---|---|---|
| whole page only (read 1) | 29/30 | 27 | 0 | 1 | $0.022 | 4.0 |
| 3 / 0.15 / 2.0x | 28/30 | 26 | 0 | 2 | $0.071 | 9.2 |
| 3 / 0.15 / 3.0x | 27/30 | 25 | 0 | 3 | $0.087 | 9.9 |
| 4 / 0.15 / 1.5x | 28/30 | 27 | 0 | 1 | $0.056 | 8.8 |
| 4 / 0.15 / 2.0x | 28/30 | 26 | 0 | 2 | $0.070 | 8.8 |
| 4 / 0.25 / 2.0x | 28/30 | 26 | 0 | 2 | $0.073 | 9.2 |

What it shows: the whole-page read is already 29 of 30 on dev, so dev has almost no misses for a second
read to fix (the one dev miss is an IBAN digit, 6 read as 8, that the strips read repeated). Every strips
setting only added holds, mostly a free-text reference or a BIC that the two reads wrote differently.
Larger enlargement did worse (3.0x held three). Frozen: **4 strips, 15% overlap, 1.5x enlargement**
(the cheapest and the only setting that held no more than read 1 alone). Dev cannot show a gain; the
holdout is the test.
