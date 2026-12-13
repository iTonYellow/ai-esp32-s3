# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

**น้องตุ๊กกี้ (Tukkie)**: a Thai desk voice assistant on the ES3C35P board (ESP32-S3, 3.5" 320×480 touch LCD used landscape 480×320, mic, speaker). The user talks Thai; Gemini Live answers in Thai voice.

- `firmware/`: a fork of xiaozhi-esp32 (C++/ESP-IDF). It is its own git repo: our work is on branch `tukkie`; remote `upstream` is xiaozhi. No push remote yet: the user will name the repo; never create or pick one yourself.
- The project root is a separate local git repo (it ignores `firmware/` and `.env`), no remote yet. `README.md` has the new-machine setup steps. `claude-memory/` is a copy of Claude's memory for this project: when a memory changes, copy it there too.
- `firmware/AGENTS.md`: xiaozhi's rules for the core code (board chain, state machine, threading, what not to edit). Read it before touching anything outside `main/display/tukkie/`.
- `docs/intent/nong-tukkie.md`: confirmed goals and decisions. `docs/plan/firmware-plan.md`: step plan, baseline sizes, design notes. `docs/plan/gemini-live-ws.md`: the Gemini Live WebSocket wire format as verified.
- `tools/gemini-live-test/`: Python probes run on the Mac against the real Gemini Live API (`uv run <script>.py`, key in `tools/gemini-live-test/.env` as `GEMINI_API_KEY`). Use them to verify API behaviour (function calls, VAD, transcription) before changing firmware.
- UI designs live on a claude.ai canvas (`docs/intent` has the link). The canvas's `Home.dc.html`, `App*.dc.html` etc. are the spec for the screens.

## Commands

ESP-IDF v6.1.1 is at `~/esp/esp-idf` (`get_idf` alias = `. ~/esp/esp-idf/export.sh`). Run from `firmware/`.

```sh
. ~/esp/esp-idf/export.sh
idf.py build                                   # uses the existing sdkconfig (board lcdwiki-es3c35p, CONFIG_TUKKIE_ENABLE=y)
idf.py -p <port> flash monitor                 # needs the board on USB
sh tukkie_tests/run.sh                         # host tests for the pure-C++ Tukkie parts (no IDF needed)
clang-format -i <touched files>                # repo .clang-format; never mass-format
```

- Host tests: each test is one `c++ -std=c++17 -Wall -Wextra -Werror -I main` compile of `tukkie_tests/<x>_test.cc` + its source file; to run one, copy its line from `run.sh`. Logic that can be tested on the host (parsers, calc, lists, calendar, OTA manifest) is kept in files with no ESP-IDF/LVGL includes for that reason.
- `sdkconfig` is not in git. `sdkconfig.defaults.tukkie` holds the full board + Tukkie config: a fresh clone builds with `idf.py -D SDKCONFIG_DEFAULTS=sdkconfig.defaults.tukkie build`. After a menuconfig change, refresh that file (`idf.py save-defconfig`, move the output there, `git checkout sdkconfig.defaults`), or a fresh clone silently builds the old config.
- Do not run `python3 scripts/build.py lcdwiki-es3c35p` casually: it rewrites `sdkconfig` and the build dir (it was only used for the step-0 baseline).
- Release / OTA: `python3 tukkie_tools/release.py <version> "<note>" ... [--dry-run]` builds, then uploads to the public Cloudflare R2 bucket `tukkie-ota` with wrangler. Uploading is outward-facing: always ask the user first; `--dry-run` is fine. Commit `tukkie_version.txt` afterwards.

## Tukkie architecture (firmware)

Everything is behind `CONFIG_TUKKIE_ENABLE` (menu "Tukkie" in `main/Kconfig.projbuild`); core xiaozhi files only get small `#if CONFIG_TUKKIE_ENABLE` hooks (`application.cc`, `audio/audio_service.cc`). Keep it that way so upstream fixes still merge.

- **Voice path**: `main/protocols/gemini_live_protocol.{h,cc}` replaces xiaozhi's server protocol. Raw PCM (16 kHz up, 24 kHz down, no Opus encoder) over WebSocket+TLS straight to Gemini Live. Three modes with separate sessions/resumption handles: `kCommand` (server VAD, short replies, function calls), `kChat` (AI page, manual turn end, no tools), `kTranslate` (prompt from `Services::TranslatePrompt()`, no tools). `BuildSetupMessage()` assembles the setup JSON, including the function declarations.
- **AI page transcription**: `protocols/gemini_transcribe_client.*` runs a second socket to the transcribe model while on the AI page; the final text is sent to Live as `clientContent`.
- **Voice commands = Gemini function calls**: `open_app` is declared in `gemini_live_protocol.cc` from `tukkie::kApps`; the other functions come from `Services::AddFunctionDeclarations()`, which also pulls in `Feeds::` and `Radio::`. Results are returned to the model as JSON; helpers in `tukkie_fn.h`.
- **Screens**: `main/display/tukkie/`. `TukkieDisplay` (subclass of `LcdDisplay`) owns all pages. Plain LVGL objects only (no images/canvases/extra frame buffers), pixel art via `tukkie_pixel`, one 120 ms timer that only invalidates what changed. App pages (`Page >= kAlarm`) are built on open and deleted on close (`SyncDynPage`/`DestroyDynPage`), so a closed app holds no LVGL memory. Page code is split across `tukkie_pages*.cc` and `tukkie_page_*.cc`; shared styles and buttons are in `tukkie_ui.h`.
- **App registry**: `tukkie_apps.h` `kApps[]` is the single list used by the home grid (order = grid order) and by `open_app` (id, spoken description). It mirrors `ICONS` in the canvas's `Home.dc.html`; keep the two in step.
- **Data**: `Services` (singleton, mutex-guarded because the LVGL task and the WebSocket task both write) holds alarms, notes, reminders and settings in NVS namespace `tukkie`. NVS keys are persistent API. The display polls `Services::version()` to redraw after a voice change. `Feeds` fetches weather/PM2.5 (Open-Meteo), lottery (GLO API) and stocks (Yahoo) with no API keys, in short-lived PSRAM-stack tasks that exit when done; parsing is split into `tukkie_feed_parse.cc` for host tests.
- **OTA**: `tukkie_update.cc` + `tukkie_ota_manifest.cc` read `ota.txt` from `CONFIG_TUKKIE_OTA_MANIFEST_URL` (R2) instead of xiaozhi's OTA server.
- **Fonts**: `main/display/tukkie/fonts/` are generated C files (Mitr for Thai text, JetBrains Mono for numbers, Pixelify Sans). They contain only the glyph ranges in `fonts/README.md`: a new symbol in UI text will not render until the font is regenerated with `lv_font_conv` as described there. Pure-number labels use the `TUKKIE_NUM_*` fonts; labels that may hold Thai pick via `TukkieIsNumText()`.

## Working rules for this project

- Reply to the user in Thai.
- Every feature must use as little internal RAM and CPU as possible: state the resource cost when proposing a feature, prefer PSRAM for buffers/stacks, and measure on the board when possible. Compare sizes against the baseline in `docs/plan/firmware-plan.md`.
- Workflow for UI features: design on the canvas first and get the user's OK, then firmware, then build + `tukkie_tests/run.sh`, then ask before committing.
- The Gemini API key is read from NVS `tukkie/api_key`, falling back to `CONFIG_TUKKIE_GEMINI_API_KEY` in `sdkconfig`; never put a key in committed files or in R2 uploads (`release.py` checks the binary for it).
- A successful build is not a hardware test: say which parts still need the board.
