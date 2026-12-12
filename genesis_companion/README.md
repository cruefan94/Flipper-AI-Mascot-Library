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
