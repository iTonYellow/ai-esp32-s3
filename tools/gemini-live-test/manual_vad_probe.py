# /// script
# requires-python = ">=3.11"
# dependencies = ["google-genai", "numpy", "python-dotenv"]
# ///
"""ทดสอบโหมดหน้า AI แบบอัตโนมัติ (ไม่ต้องพูดเอง): ปิดตัดเงียบ แล้วบอกจบเองด้วย activityEnd

ใช้เสียงสังเคราะห์ภาษาไทยของ macOS (Kanya) ป้อนเข้า Gemini แบบเรียลไทม์ แล้วตรวจ 3 เรื่อง
  A  หยุดคิด 5 วิ กลางคำถาม (ส่งความเงียบระหว่างหยุด): ไม่ถูกตัดบท, คำถามถอดเสียงมาระหว่างพูดไหม
  A2 เหมือน A แต่ไม่ส่งอะไรเลยระหว่างหยุด (ประหยัด CPU/เน็ตบนบอร์ด)
  B  พูดใหม่: ส่ง activityStart ซ้ำ แล้วถามคำถามใหม่ ดูว่า Gemini ตอบคำถามไหน
  C  พูดใหม่: ปิดการเชื่อมต่อกลางคำถาม แล้วต่อใหม่ด้วย resumption handle เดิม
  D  เปิดตัดเงียบอัตโนมัติ 6 วิ แล้วกดจบด้วย audioStreamEnd
  E  พูดใหม่: ส่งข้อความกำกับให้ลืมเสียงก่อนหน้า
ผลเมื่อ 2026-12-11 อยู่ใน docs/plan/gemini-live-ws.md (B, C, E ล้างคำถามเก่าไม่ได้)

รัน:  uv run manual_vad_probe.py            (ทุกเคส)
      uv run manual_vad_probe.py B          (เฉพาะเคส B)
"""

import asyncio
import os
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

HERE = Path(__file__).resolve().parent
load_dotenv(HERE / ".env")
API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODEL = os.getenv("GEMINI_MODEL", "gemini-4-live").strip()
VOICE = os.getenv("GEMINI_VOICE", "Kore").strip()

REDO = ("[ระบบ: ผู้ใช้กดปุ่ม 'พูดใหม่' ให้ลืมเสียงพูดทั้งหมดก่อนข้อความนี้ "
        "แล้วตอบเฉพาะสิ่งที่ผู้ใช้พูดหลังจากนี้เท่านั้น]")
RATE, BLOCK = 16000, 512  # 32 ms ต่อก้อน เหมือนบนบอร์ด
SYSTEM_PROMPT = (
    "คุณคือ 'น้องตุ๊กกี้' ผู้ช่วยเสียงตั้งโต๊ะ พูดภาษาไทย ใช้คำลงท้ายว่า 'ครับ' "
    "ตอบสั้น 1-2 ประโยค ไม่ใช้ markdown"
)


def tts(text, tmp):
    """สร้างเสียงพูดไทยด้วย macOS แล้วแปลงเป็น PCM 16 kHz mono"""
    aiff = Path(tmp) / f"{abs(hash(text))}.aiff"
    wav = aiff.with_suffix(".wav")
    subprocess.run(["say", "-v", "Kanya", "-o", str(aiff), text], check=True)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", f"LEI16@{RATE}", "-c", "1",
                    str(aiff), str(wav)], check=True)
    with wave.open(str(wav)) as w:
        return w.readframes(w.getnframes())


class Log:
    def __init__(self):
        self.t0 = time.monotonic()
        self.phase = "-"
        self.user_text = []
        self.model_text = []
        self.first_audio = None
        self.end_at = None
        self.audio_before_end = False
        self.done = asyncio.Event()

    def t(self):
        return time.monotonic() - self.t0

    def mark(self, phase):
        self.phase = phase
        print(f"  [{self.t():5.2f}s] ── {phase}")


async def stream(session, pcm, log):
    for i in range(0, len(pcm), BLOCK * 2):
        await session.send_realtime_input(
            audio=types.Blob(data=pcm[i:i + BLOCK * 2], mime_type=f"audio/pcm;rate={RATE}"))
        await asyncio.sleep(BLOCK / RATE)


async def silence(session, seconds, send_zeros):
    n = int(seconds * RATE / BLOCK)
    zero = bytes(BLOCK * 2)
    for _ in range(n):
        if send_zeros:
            await session.send_realtime_input(
                audio=types.Blob(data=zero, mime_type=f"audio/pcm;rate={RATE}"))
        await asyncio.sleep(BLOCK / RATE)


async def receive(session, log):
    try:
        async for resp in session.receive():
            u = getattr(resp, "session_resumption_update", None)
            if u and u.new_handle and getattr(log, "handle_box", None) is not None:
                log.handle_box["h"] = u.new_handle
            sc = resp.server_content
            if not sc:
                continue
            if sc.input_transcription and sc.input_transcription.text:
                txt = sc.input_transcription.text
                log.user_text.append(txt)
                print(f"  [{log.t():5.2f}s] 🧑 ถอดเสียง ({log.phase}): {txt!r}")
            if sc.model_turn:
                for p in sc.model_turn.parts or []:
                    if p.inline_data and p.inline_data.data and log.first_audio is None:
                        log.first_audio = log.t()
                        if log.end_at is None:
                            log.audio_before_end = True
                        print(f"  [{log.t():5.2f}s] 🔊 เสียงตอบแรก ({log.phase})")
            if sc.output_transcription and sc.output_transcription.text:
                log.model_text.append(sc.output_transcription.text)
            if sc.interrupted:
                print(f"  [{log.t():5.2f}s] ✋ interrupted")
            if sc.turn_complete:
                print(f"  [{log.t():5.2f}s] ✔ turn_complete")
                log.done.set()
                return
    except Exception as e:  # noqa: BLE001
        print(f"  ❌ receive: {type(e).__name__}: {e}")
        log.done.set()


async def run_case(client, name, steps, clips, rt=None, handle_box=None, resume=None):
    print(f"\n=== เคส {name} ===")
    config = {
        "response_modalities": ["AUDIO"],
        "system_instruction": SYSTEM_PROMPT,
        "speech_config": {"voice_config": {"prebuilt_voice_config": {"voice_name": VOICE}},
                          "language_code": "th-TH"},
        "input_audio_transcription": {},
        "output_audio_transcription": {},
        "realtime_input_config": rt or {"automatic_activity_detection": {"disabled": True}},
        "session_resumption": {"handle": resume} if resume else {},
    }
    async with client.aio.live.connect(model=MODEL, config=config) as session:
        log = Log()
        log.handle_box = handle_box
        rx = asyncio.create_task(receive(session, log))
        for kind, arg in steps:
            if kind == "start":
                log.mark("activityStart")
                await session.send_realtime_input(activity_start=types.ActivityStart())
            elif kind == "say":
                log.mark(f"พูด: {arg}")
                await stream(session, clips[arg], log)
            elif kind == "pause":
                log.mark(f"หยุดคิด {arg[0]} วิ ({'ส่งความเงียบ' if arg[1] else 'ไม่ส่งอะไร'})")
                await silence(session, arg[0], arg[1])
            elif kind == "streamend":
                log.mark("audioStreamEnd (กด พูดจบแล้ว)")
                log.end_at = log.t()
                await session.send_realtime_input(audio_stream_end=True)
            elif kind == "text":
                log.mark("ส่งข้อความกำกับ (กด พูดใหม่)")
                await session.send_realtime_input(text=arg)
            elif kind == "abort":
                log.mark("ปิดการเชื่อมต่อกลางคำถาม (พูดใหม่)")
                rx.cancel()
                return log
            elif kind == "wait":
                log.mark(f"รอ {arg} วิ")
                await asyncio.sleep(arg)
            elif kind == "end":
                log.mark("activityEnd (กด พูดจบแล้ว)")
                log.end_at = log.t()
                await session.send_realtime_input(activity_end=types.ActivityEnd())
        try:
            await asyncio.wait_for(log.done.wait(), 20)
        except asyncio.TimeoutError:
            print("  ⌛ ไม่ได้ turn_complete ใน 20 วิ")
        rx.cancel()

    lat = f"{log.first_audio - log.end_at:.2f} วิ" if log.first_audio and log.end_at else "-"
    print(f"  ผล: ตอบก่อนกดจบ = {'ใช่ ❌' if log.audio_before_end else 'ไม่ ✅'} | "
          f"กดจบ→เสียงแรก = {lat}")
    print(f"  คำถามที่ถอดได้: {''.join(log.user_text)!r}")
    print(f"  คำตอบ: {''.join(log.model_text)!r}")
    return log


async def case_c(client, clips):
    """พูดใหม่แบบปิดการเชื่อมต่อทิ้ง แล้วต่อใหม่ด้วย resumption handle"""
    box = {}
    await run_case(client, "C1 แนะนำตัว (เก็บ handle)",
                   [("start", None), ("say", "intro"), ("end", None)], clips, handle_box=box)
    if not box.get("h"):
        print("  ❌ ไม่ได้ handle")
        return
    await run_case(client, "C2 ถามคำถามเก่า แล้วตัดทิ้งกลางทาง",
                   [("start", None), ("say", "old"), ("abort", None)], clips, resume=box["h"])
    t = time.monotonic()
    await run_case(client, "C3 ต่อใหม่ด้วย handle เดิม แล้วถามว่าผมชื่ออะไร",
                   [("start", None), ("say", "who"), ("end", None)], clips, resume=box["h"])
    print(f"  (รวมเวลาต่อใหม่ + ถาม + ตอบ {time.monotonic() - t:.1f} วิ)")


async def main(only):
    if not API_KEY:
        sys.exit(f"ยังไม่ได้ใส่ GEMINI_API_KEY ในไฟล์ {HERE / '.env'}")
    texts = {
        "q1a": "ช่วยสอนหน่อย คำว่า ขอบคุณที่รอ",
        "q1b": "ภาษาอังกฤษพูดยังไง แบบสุภาพ ใช้ในอีเมลงาน",
        "old": "เมืองหลวงของประเทศญี่ปุ่นคืออะไร",
        "new": "หนึ่งบวกหนึ่งเท่ากับเท่าไหร่",
        "intro": "สวัสดี ผมชื่อต้นนะ",
        "who": "ผมชื่ออะไร",
    }
    with tempfile.TemporaryDirectory() as tmp:
        clips = {k: tts(v, tmp) for k, v in texts.items()}
    cases = {
        "A": [("start", None), ("say", "q1a"), ("pause", (5, True)), ("say", "q1b"), ("end", None)],
        "A2": [("start", None), ("say", "q1a"), ("pause", (5, False)), ("say", "q1b"), ("end", None)],
        "E": [("start", None), ("say", "old"), ("pause", (1, True)), ("text", REDO),
              ("say", "new"), ("end", None)],
        "E2": [("start", None), ("say", "q1a"), ("pause", (1, True)), ("text", REDO),
               ("say", "who"), ("end", None)],
        "B": [("start", None), ("say", "old"), ("pause", (1, True)),
              ("start", None), ("say", "new"), ("end", None)],
    }
    client = genai.Client(api_key=API_KEY, http_options={"api_version": "v1beta"})
    if not only or "C" in only:
        await case_c(client, clips)
    if not only or "D" in only:
        rt = {"automatic_activity_detection": {"silence_duration_ms": 6000}}
        await run_case(client, "D (ตัดเงียบอัตโนมัติ 6 วิ + audioStreamEnd)",
                       [("say", "q1a"), ("pause", (3, True)), ("say", "q1b"), ("pause", (0.3, True)),
                        ("streamend", None)], clips, rt=rt)
    for name, steps in cases.items():
        if only and name not in only:
            continue
        try:
            await run_case(client, name, steps, clips)
        except Exception as e:  # noqa: BLE001
            while isinstance(e, BaseExceptionGroup) and e.exceptions:
                e = e.exceptions[0]
            print(f"  ❌ {type(e).__name__}: {e}")


if __name__ == "__main__":
    asyncio.run(main(set(sys.argv[1:])))
