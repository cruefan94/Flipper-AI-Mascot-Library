# Owner-approved original artwork — working sources

## 01 Chibi Idol — core expression sheet

Owner explicitly approved the new 3-column × 4-row Chibi Idol sheet on December 12, 2026. This is approval of the depicted 12 key poses; it is not approval of unreviewed derived animation cycles.

- Native source: [chibi-idol-core-poses.json](chibi-idol-core-poses.json)
- Native dimensions: 128 × 64, one-bit, row-major MSB-first, 1024 bytes per pose.
- 12 distinct native poses. Concatenated raw bitmap SHA-256: `bb641943f60ae579953fa5eec5d88b562257298d1c60fb761fbd6a9875cb3681`.
- High-resolution original: 1536 × 1024 PNG, source SHA-256 `6dc9035f229fd994f28965ec627988f82dda8297893fa57d65294fd9537535aa`. Original image is retained in the owner's lead-developer conversation, not uploaded as a full-resolution binary in this commit.
- Conversion: split into uniform 512 × 256 cells row-major, grayscale, LANCZOS resize to 128 × 64, threshold at 128 without dithering.
- Pose order: idle, blink, talk-closed, talk-half, talk-open, listen, think, happy, sad, sleep, alert, wave.
- Identity: flower accessory, short wavy hair, heart bow, sailor collar; preserve consistent proportions in subsequent art.

The original approved dance in `assets/chibi-idol-dance.json` is unchanged. This folder is deliberately outside the built-in animation pack directory. The pose source may be reused in new review candidates; do not count poses as finished distinct animations or route them into production without review of the actual sequences.

Sarah: core pose development is the lead developer's scope; your weight-shift and identity/HUD review batches remain separate until the owner approves them. Track approvals and work in [issue #2](https://github.com/cruefan94/Flipper-AI-Mascot-Library/issues/2). Codex remains excluded.
