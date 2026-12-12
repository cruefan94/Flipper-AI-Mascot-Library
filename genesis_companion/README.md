# Genesis Companion Studio
Standalone Raspberry Pi development branch. No Flipper firmware or Pironman service changes.

## Run local configuration prototype
From the repository root, run `python3 genesis_companion/studio.py` and open http://127.0.0.1:8765 on the Pi. For remote use, an SSH local port forward is preferred; do not expose the unauthenticated prototype on the LAN. Stop with Ctrl+C. Studio requires Python 3.10+ and Pillow. Preferences are stored in ~/.config/genesis-companion/settings.json (or XDG_CONFIG_HOME).

## Approved designs
01 Chibi Idol (approved dance preview), 02 Classic Anime, 05 Android Core, 06 Mechanic Girl, 09 Tactical Operator, 11 School Uniform, 12 Hacker Girl, 14 Medic AI. All eight names are registered. The approved Chibi Idol dance is bundled as the first native-resolution pack; the other artwork and animations remain pending. Preserve reviewed artwork and obtain approval for new designs/animations.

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

## Isolated preview setup and regression tests
Use a Python virtual environment, with no sudo and no changes to system services:

    cd genesis_companion
    python3 -m venv .venv
    .venv/bin/python -m pip install 'Pillow>=11,<13'
    .venv/bin/python -m unittest -v
    .venv/bin/python studio.py

The browser preview accepts local PNG/GIF files up to 4 MiB and PNG sprite sheets with explicit row/column counts. Preview imported files, then save them to the local animation library, or import/export versioned JSON packs. The bundled Chibi Idol dance opens automatically and its ID is protected against replacement. No hardware device is activated.

## Release quality gates
The four-day target is a planning constraint, not authorization to skip tests or reduce artwork quality. Require reviewed original sprite frames for all eight characters; passing automated and browser tests; validated OLED ownership and restoration; tested audio, AI, music synchronization and failure recovery; resource measurements on the actual Pi; and preservation of the original Genesis services. Never describe a source-only or partial implementation as a complete build. GitHub Actions runs compile and regression checks on Python 3.11 and 3.13; actual Pi and browser validation remain required.

## First milestone: local animation studio
Run `.venv/bin/python launch.py` on the Pi desktop to start the local server and open the browser. This does not install a system service or a menu shortcut. Close the terminal or press Ctrl+C to stop. Use the local library to preview, store and export native frame packs, including custom non-character graphics. Built-in artwork is kept separately from user imports. Select companion and display-mode preferences independently; these do not yet drive a physical display. The current preview preserves frame timing rather than using the saved FPS preference.

## Bundled artwork provenance
`assets/chibi-idol-dance.json`: derived from the owner-reviewed original eight-frame Chibi Idol GIF generated for Genesis (not from a third-party mascot). Original source SHA-256: 13521cd1d72ebf1a2a3e51f06060c95f0ca888427ac911fc0c73aaed5b220cab. Source GIF dimensions 437x437; native export 128x64, one bit per pixel, 8 sequential frames, 120 ms per frame. The high-resolution source is retained in the conversation, not yet checked into GitHub. Other character art must follow the same review and provenance process.

## Outstanding integration
Actual OLED driver/ownership and restoring telemetry, audio device selection and Bluetooth profiles, speech and AI, system-wide Pi/P4 audio capture, RGB, authenticated remote controls, desktop menu shortcut, remaining original art, and end-to-end Pi testing are not implemented or validated by this milestone. No changes to the Flipper firmware or existing Genesis services.

## Dance refinement — after base integration (owner requested)
Preserve the approved original Chibi Idol dance as a reference and fallback. After the base companion engine is functional, refine choreography for natural human-like movement: clear weight shifts, coordinated shoulders/arms/hips, anticipation and follow-through, secondary hair/clothing motion, expressive timing, and seamless loop boundaries. Create original key poses and manually reviewed in-between frames, rather than generic geometric motion or crossfading monochrome poses. Test native 128x64 readability and measured OLED refresh throughput; target roughly 12–16 distinct frames per dance cycle initially, adjusting timing and frame count to actual hardware. Beat-sync choreography using real playback timing, with tempo adaptation and smooth transitions between idle, dance, speech and alerts. Preserve the approved visual identity of each of the eight companions. New animation variants require owner preview approval before inclusion. Do not delay base integration for this polish pass or claim smooth physical playback until tested.

## Companion behaviour and browser music input
The behaviour lab uses timed local events and persistent character/state-to-pack assignments. Save companion settings, select automatic mode, and trigger an event to preview the corresponding animation. Warnings take priority over manual animation, speech, and music. Missing art is explicitly reported; no substitution of other characters. The only bundled animation is still the approved Chibi Idol dance. User-imported packs may be assigned separately to states; original built-in artwork remains read-only. This lab is not a hardware safety controller.

Choose a local audio file and press play to exercise the browser Web Audio analyser and low-frequency onset/tempo estimator. It renews a temporary music event while playing, clears only music on pause/end, and attempts to align the dance loop to two beats once tempo is estimated. This is approximate beat detection, not yet validated with real songs or a browser on the Pi. Audio stays on the browser device; it is not sent to the Pi or an external service. No microphone permission is requested. Browser restrictions and audio format support apply. For the Chibi Idol preview, select character 01, automatic animation, and enable music in the saved settings. Actual system-wide Pi/P4 audio, genre-specific choreography, voice/AI integration, and the post-base natural dance refinement remain outstanding.

CI additionally checks JavaScript syntax and a synthetic 120 BPM pulse train plus steady-energy input. It is not a substitute for real music or browser tests.

## Phase 3: local dialogue and optional offline speech
The eight built-in personalities have independent system prompts. Text chat uses a running OpenAI-compatible local AI server, default `http://127.0.0.1:8080/v1/chat/completions`. Set GENESIS_AI_URL to a literal loopback address and GENESIS_AI_MODEL to the installed model alias, optionally GENESIS_AI_KEY for local authentication, before launching Studio. No external URL, redirect, proxy or cloud fallback is supported. Use llama.cpp with a locally licensed, suitable small GGUF model and no tool/agent capabilities. Studio does not install or start the model server. Conversation history is off by default; when explicitly enabled, up to four exchanges stay in the current browser tab and are supplied to the local model on the next request. No persistent conversation storage is implemented; the local model server may have its own logging policy. Responses never authorize or execute hardware commands.

Optional offline voice: install `piper-tts` in the project virtual environment and obtain licensed local ONNX voices with their matching .onnx.json files. Set GENESIS_VOICE_01, GENESIS_VOICE_02, GENESIS_VOICE_05, GENESIS_VOICE_06, GENESIS_VOICE_09, GENESIS_VOICE_11, GENESIS_VOICE_12 and GENESIS_VOICE_14 to the respective model paths (GENESIS_VOICE_DEFAULT is an optional shared fallback). Enable voice in Studio settings. Piper runs as a bounded subprocess using its local model file; if synthesis fails, text remains available. The browser receives a temporary WAV and plays through its configured OS audio output. No P4 audio routing yet. The speech waveform meter supplies amplitude data and renews a talk event during playback; actual mouth sprites/phoneme synchronization remain outstanding.

Optional microphone: install `vosk` in the same virtual environment, obtain a licensed local English model directory, set GENESIS_VOSK_MODEL to its path. Use the explicit start/stop recording controls in a compatible localhost browser; recording stops after 20 seconds and is resampled to mono 16 kHz PCM WAV before local transcription. Review the transcript before sending. No automatic listening or recording retention is implemented. The browser device supplies the microphone (which may be a headset if its OS exposes the input). Current browser capture uses ScriptProcessorNode for compatibility and requires real-browser validation; plan a modern AudioWorklet alternative. A browser on a remote computer uses that computer's audio devices, not the Pi's. Bluetooth pairing, model installs, model performance, real speech output, end-to-end browser capture, and Pi integration remain unverified.

Tests exercise distinct prompts, loopback mock HTTP completion, invalid endpoint rejection, WAV validation, mocked speech error recovery and chat state handling. JavaScript syntax is checked; tests do not run actual language or speech models. Sources: https://github.com/ggml-org/llama.cpp/tree/master/tools/server ; https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/CLI.md ; https://github.com/alphacep/vosk-api/blob/master/python/example/test_simple.py .

## Phase 4: native display runtime and local installation
The server-side renderer emits 128×64, one-bit, row-major frames. `GET /api/display/frame` returns the render intent (frame, blank, or release), native bitmap, requested maximum refresh rate, state, and physical_output:false. Enable the native output preview in Studio to inspect the result. Companion/hybrid/music modes use the selected character's assigned art; hybrid also shows read-only CPU temperature, RAM and disk usage when available. Custom mode can use any saved pack. Original mode releases the display intent and off mode emits a blank frame; neither currently changes hardware. Missing character frames are identified explicitly; simulated warning events override entertainment and use a text fallback when warning artwork is absent. No thermal protection or fan control is implemented by this renderer. Actual telemetry may be unavailable and appears as --. The browser music analyser sends estimated two-beat phase to the native renderer; input expires and falls back to the pack's own timing. Speech amplitude is similarly transient. For a reviewed three-frame talking pack assigned to a character's talk state, frame order is closed, half-open, open; other talk packs play at normal timing. This is amplitude-based, not phoneme-based lip sync. No new artwork has been added; the approved original Chibi Idol dance remains unchanged.

The separate `display_bridge.py` module is a cooperative integration contract only. It reads bounded local frame responses and invokes callbacks supplied by the verified existing display owner. On release, timeout or invalid output it calls the owner's original display routine. It does not open GPIO, I2C, SPI, alter configuration, install a service or claim physical ownership. Integrate only after inspecting the installed original Pironman software and establishing a display-only hook that preserves cooling, RGB, and existing telemetry. Never block the cooling/control loop on a frame request; the owner must use an independent display scheduling path, or cache frames in a separate worker. Verify electrical bus, controller, format, refresh rate, original display restoration on exit/crash/reboot, and concurrent fan/RGB operation. No physical activation is allowed until those gates are met. Manufacturer reference: https://github.com/sunfounder/pironman (not Pironman 5 software).

### Read-only audit and isolated setup
From the repository's genesis_companion directory:

    python3 pi_audit.py
    sh setup_local.sh
    .venv/bin/python launch.py

The audit lists OS/architecture, board, known bus device nodes, service names/states, audio tools/devices and telemetry. It does not probe I2C addresses or write hardware. Redact Bluetooth/device names or other private details before sharing output. Setup requires Python 3.10+ and venv support; installs only Pillow into the project's virtual environment and runs the regression suite. No sudo, global install, automatic startup or change to Pi services. Optional speech/model packages and model downloads are separate. The setup command is intended for a Pi/Linux system; Windows can use the earlier virtual-environment steps adapted to Windows paths.

Optional desktop shortcut: `.venv/bin/python install_desktop.py` (creates only a current-user application menu entry, opens the local Studio in a browser, and keeps a terminal for stopping the app). Remove only the managed shortcut with `.venv/bin/python install_desktop.py --remove`. This is not a native graphical toolkit application. Local-only binding is unchanged; remote access requires a trusted SSH forward or future authenticated transport.

### Verification
Unit and local HTTP tests cover renderer timing, mode switching, character isolation, custom pack selection, warning fallback, mouth/beat frame selection, and cooperative owner fallback; desktop shortcut tests protect unrelated entries. CI includes Chromium smoke-test source exercising actual browser loading, default art, display modes, canvas pixels and chat against a stub model. CI success is not hardware validation, real audio/AI testing or a full artwork milestone. Future original expressions require reviewed source previews and explicit approval under the existing repository policy. Natural dance refinement remains after base integration.
