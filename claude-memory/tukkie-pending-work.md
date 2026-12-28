---
name: tukkie-pending-work
description: What is left on น้องตุ๊กกี้ as of 2026-12-12 and the decisions still open — read when resuming
metadata:
  node_type: memory
  type: project
  originSessionId: 22e53ed2-3236-4508-b32d-288c722fd388
  modified: 2026-12-13T09:21:19.834Z
---

State on 2026-12-12: firmware branch `tukkie`, everything committed (last: 15d4e3a OTA over Wi-Fi). Not pushed anywhere (2026-12-13: I created two GitHub repos without asking; user deleted them and removed nothing else — origin remotes removed; user will name the repo later, see [[ask-before-push-target]]). Local: firmware commit dd9e6ea adds sdkconfig.defaults.tukkie; project root is a local git repo (README, .gitignore, claude-memory/). Fresh clone builds with `sdkconfig.defaults.tukkie` (verified identical sdkconfig + build OK).

Waiting on the board (user must plug in USB):
1. Flash 1.0.0 by USB (last cable flash), then end-to-end OTA test: release a test 1.0.1 with `tukkie_tools/release.py` (uploads to the public bucket — ask first), watch notice → install → reboot → Settings shows 1.0.1; watch internal RAM during download.
2. First hardware test of the calendar, voice reminders, reminder ring/snooze, moon + lunar day (calendar and home), "วันนี้ขึ้นกี่ค่ำ".

Proposed, not started (user paused 2026-12-12 with "เบื้องต้นพอแค่นี้ก่อน"):
- Reminder ring speaks via Gemini (open a session, send a clientContent text; chime fallback when offline/busy). Open questions: voice replies "รับทราบ"/"เลื่อน 10 นาที"? alarms speak too? Make the canvas flow first, as usual.
- Precompute วันพระ/ค่ำ/holiday tables to 2580 in gen_thaidays.py (option 1); cabinet special holidays still need yearly updates.
- Known limits: alarm + reminder in the same minute → only the first rings; no voice "อัปเดตเครื่อง".
- Optional: CJK fonts, more settings, Claude quota widget [[claude-quota-widget-deferred]], morning briefing.

Added 2026-12-13 (canvas only, no firmware yet):
- โหมดจับฉลาก designed on canvas (AppDraw artboard): set N (2–99, +/−, or voice "ตุ๊กกี้ จับฉลาก 7 คน"), tap to draw 1..N without repeats, numbers flip and slow down to the result, side list of drawn numbers, works offline (only voice needs net). No special rules, no names, no history across rounds. Firmware plan: Fisher–Yates once with esp_random into uint8_t[N].
- Home got a page 2 (‹ › pager replaced the dashed hint box); weather/pm/lotto/stock moved to the end of ICONS. Open: keep 12 on page 1 (stock alone on page 2) or move all four to page 2 — user hasn't answered.
- Gemini web search (googleSearch tool, e.g. tide times at เกาะรอก) explained; user said not now. Translate mode should stay without tools.

Update 2026-12-24 (board arrived, supersedes the lines above where they differ):
- Board works over USB through the Dell dock (USB-Serial/JTAG). Factory flash backed up and verified in `backup/es3c35p-factory-2026-12-24.bin` (project root, untracked, do not commit). Gemini key is in the board's NVS; Wi-Fi set.
- Touch bug fixed (coordinates were rotated twice; press started at the previous tap's point). User has not yet confirmed touch feels right.
- User approved จับฉลาก + two-page home with อากาศ/ฝุ่น/ผลหวย/หุ้น on page 2: written, flashed as 1.0.1, NOT committed, not tried by the user yet. Canvas Home.dc.html still pages by 12: needs the 9/4 split.
- Still open: OTA test (needs R2 upload: ask first; next version 1.0.2), reminders/ring on hardware, minimum internal RAM 33 KB, wake word is still "Hi, ESP".

End of 2026-12-24 (user stopped for the day; board has the latest build, still labelled 1.0.1, NOTHING committed in either repo; asked twice, no answer yet):
- Fixed and flashed: inverted screen colours (user's photos look right); LISTEN page stuck (ยกเลิก button, 20 s limit); error page had no exit (หน้าแรก button, 10 s auto-close, Thai text); voice "กดซี / ล้างเครื่องคิดเลข"; voice "เลื่อนปฏิทินไปวันที่ ..." (reminder action=show; the call was seen in the board log); follow-up window now waits once voice is heard (it used to cut sentences begun late in the 8 s).
- "Tukkie suddenly goes silent" on the stock page: caught once in the log. TLS read error, then Wi-Fi beacon timeout (reason 200): the board's Wi-Fi dropped, the session closed and the screen said nothing. RSSI varied -50 to -69; one ping run lost 37%. Next: show "Wi-Fi หลุด" / reconnect instead of silence, and find why Wi-Fi drops (position, dock/USB noise, router).
- Waiting for the user's yes: "กลับหน้าหลัก" should show home at once while Tukkie still talks and keeps the 8 s follow-up (today the cat page shows first). Same command from the translate page does nothing: that mode has no tools by the user's own decision, so match the phrase on the device instead of adding tools.
- Seen, not fixed: "ปิด" alone got "ปิดหน้าต่าง...ให้แล้ว" with no function call, despite the prompt rule against claiming undone work; the bar text "แตะตัวน้องเพื่อคุยได้เลย" shows on app pages that have no cat to tap.
- Not on the canvas yet: ยกเลิก on LISTEN, หน้าแรก on ERROR.

**Why:** the user wants to resume exactly where this stopped in a later session.
**How to apply:** when they ask what is left or say to continue, start from this list (verify against `git log` first) and ask which item; keep the workflow: canvas preview → firmware → build/tests → ask before commit. See [[tukkie-ota-r2]], [[tukkie-ui-canvas]].
