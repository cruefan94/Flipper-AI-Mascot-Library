# Speech artwork review batch 04 — December 12, 2026

**Review only. No production artwork added, approved routes changed, or hardware activated.**
Lead developer generated a new seven-character atlas using the approved concept sheet; Chibi Idol's three mouth poses are taken from the previously approved native pose source. The seven new rows and all new derived sequences require the owner's review. Sarah's motion/dance work remains separate. Codex is excluded.

## Delivered artifact

Owner received `Genesis_Eight_Companions_Speech_Review_04.zip` in the lead conversation. It includes the new source atlas, approved Chibi native source, eight three-frame JSON candidates, eight enlarged GIFs, native contact index, reproducible conversion script, manifest and checksums. Unapproved candidate art is deliberately not published to the repository.

- Source atlas: 1199 × 1312; SHA-256 `46f12553e13148de0a6a1723ae3e00fe99e753ae73f82a166081193f6f165ffb`.
- Chibi pose JSON SHA-256 `5502cb32fee8d9ec1a132bc64828a7e9b1914382ba35c1dbc7fad21683634e5e`.
- Crop row edges 0,186,369,557,742,929,1111,1312; column edges 0,400,797,1199. Aspect-preserving resize into 128 × 60 then center on black 128 × 64 canvas, grayscale threshold 128, no dithering. Chibi native poses retained unchanged.
- Each pack: closed, half-open, open mouth in that order; 140 ms each, 420 ms demonstration cycle. Runtime amplitude selection is intended to use the existing three-frame talk convention. Character designs stay separate; no claims of phoneme lip-sync or complete character animation libraries.

| Character | Candidate pack | SHA-256 |
|---|---|---|
| 01 Chibi Idol | chibi-idol-talk-review-04.json | de2556ff095e034ca6d2779bba74b796b303861ad9741ada47969844aff58d43 |
| 02 Classic Anime | classic-anime-talk-review-04.json | d570c188b81db60b5f2f86590d0681c4c9bb04a46c5a7a17ea814ea644d8f31f |
| 05 Android Core | android-core-talk-review-04.json | bc08780aa779d951bafb2fc5edb2ef451112aba3d3e4114f5d56217573fe682c |
| 06 Mechanic Girl | mechanic-girl-talk-review-04.json | 6908d740a1df067cc3fed32d0d05e0a5ced5a72e720fce7212e22dd90dfdd1da |
| 09 Tactical Operator | tactical-operator-talk-review-04.json | a1d2d7e546b05b61032735d3afcdcbc82f733b551f49f939dadd240b3c5346fe |
| 11 School Uniform | school-uniform-talk-review-04.json | b537c373beb57bc2e25b77408187d98b2b7bde96f07f52c11aff110004deb1b4 |
| 12 Hacker Girl | hacker-girl-talk-review-04.json | db86d8e0e0f6810bb1ec14d07c470b70dbf827a5eb10701448a69e6981984edb |
| 14 Medic AI | medic-ai-talk-review-04.json | abf612d56b9691563118315a26ed0a150a7dca179c0ef34021d1270013de5b30 |

## Verified locally
24 unique 1024-byte one-bit frames, eight JSON bitmap round trips, each GIF contains three frames at intended duration with exact native pixel round trips, visual native contact-sheet inspection, and ZIP integrity. These are local conversion checks; actual Studio import/runtime, live voice and physical OLED remain untested for these candidates. Character artwork is pending owner review and may need alignment/refinement.

## Next gate
Obtain owner approval for the seven new speech designs and derived sequences, then validate them through Studio and route approved packs. Expand original blink, emotion and body-motion art. The complete 40+ animations and 20+ emotional expressions per character remain unfinished. No deadline or review milestone waives quality requirements.
