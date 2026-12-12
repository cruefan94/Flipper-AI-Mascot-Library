# Genesis Companion Studio
Standalone Raspberry Pi development branch. No Flipper firmware or Pironman service changes.

## Run local configuration prototype
From the repository root, run `python3 genesis_companion/studio.py` and open http://127.0.0.1:8765 on the Pi. For remote use, an SSH local port forward is preferred; do not expose the unauthenticated prototype on the LAN. Stop with Ctrl+C. Python standard library only. Preferences are stored in ~/.config/genesis-companion/settings.json (or XDG_CONFIG_HOME).

## Approved designs
01 Chibi Idol (approved dance preview), 02 Classic Anime, 05 Android Core, 06 Mechanic Girl, 09 Tactical Operator, 11 School Uniform, 12 Hacker Girl, 14 Medic AI. Names are registered; production artwork is not yet included. Preserve reviewed artwork and obtain approval for new designs/animations.

## Required implementation
- Native 128x64 sequential bitmap frames, timing metadata, validated PNG/GIF imports and preview.
- 20+ expressions and 40+ animations per character; speech lip sync and beat-driven dance; hardware alerts take precedence.
- Optional offline Vosk/Piper and existing local AI runtime; eight configurable voices, opt-in cloud and memory, push-to-talk, USB/Bluetooth/Android microphone and Pi/P4/headphone output.
- Safe OLED ownership handoff and restoration, existing telemetry/cooling preserved, optional RGB effects.
- Desktop launcher, authenticated remote dashboard, Genesis device protocol, persistent preferences, opt-in startup.
- Verify actual Pi OLED driver, audio stack, resources and service configuration before hardware integration. No hardware access or service changes in this prototype.
- Verify voice/model licenses, resource usage, animation fidelity, security and real-device behavior before release.

## Original artwork policy — owner approved
All eight built-in Genesis companions and their animation frames must be created specifically for this project, based on the owner-approved original concepts and Chibi Idol dance preview. Do not copy existing anime, game or television characters, download third-party mascot sprites, or substitute image-search results for production artwork. Maintain consistent character design across expressions, dance, speech and idle sequences. Retain editable source artwork, sequential native-resolution exports, timing metadata and provenance records. Review newly designed animations before committing them in accordance with repository policy. Third-party software and appropriately licensed voice models may be used separately; do not imply exclusive legal ownership of AI-generated artwork without review. User-imported custom assets remain separate from the built-in original library.
