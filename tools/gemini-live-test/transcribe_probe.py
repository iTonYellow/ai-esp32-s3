# /// script
# requires-python = ">=3.11"
# dependencies = ["google-genai", "python-dotenv"]
# ///
"""ทดสอบ gemini-transcribe-live-1: คำถามภาษาไทยขึ้นทีละคำระหว่างพูดได้ไหม

ป้อนเสียงสังเคราะห์ไทย (macOS Kanya) แบบเรียลไทม์ พร้อมหยุดคิด 5 วิ กลางคำถาม
แล้วพิมพ์ทุกข้อความถอดเสียงที่ได้ พร้อมเวลา เทียบกับช่วงที่กำลังพูด

รัน:  uv run transcribe_probe.py            (กดจบเอง: activityStart/End เหมือนหน้า AI)
      uv run transcribe_probe.py auto       (ตัดเงียบอัตโนมัติของเซิร์ฟเวอร์)
"""

import asyncio
import os
import sys
import tempfile
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types

sys.path.insert(0, str(Path(__file__).resolve().parent))
from manual_vad_probe import tts  # noqa: E402

HERE = Path(__file__).resolve().parent
load_dotenv(HERE / ".env")
API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODEL = os.getenv("TRANSCRIBE_MODEL", "gemini-transcribe-live-1").strip()
RATE = 16000
BLOCK = 1600  # 100 ms ตามที่เอกสารแนะนำ


async def main(auto):
    with tempfile.TemporaryDirectory() as tmp:
        q1 = tts("ช่วยสอนหน่อย คำว่า ขอบคุณที่รอ", tmp)
        q2 = tts("ภาษาอังกฤษพูดยังไง แบบสุภาพ ใช้ในอีเมลงาน", tmp)
    client = genai.Client(api_key=API_KEY, http_options={"api_version": "v1beta"})
    config = {
        "response_modalities": ["TEXT"],
        "input_audio_transcription": {"language_codes": ["th-TH"]},
    }
    if not auto:
        config["realtime_input_config"] = {"automatic_activity_detection": {"disabled": True}}

    t_conn = time.monotonic()
    async with client.aio.live.connect(model=MODEL, config=config) as s:
        t0 = time.monotonic()
        print(f"{MODEL} ต่อสำเร็จใน {t0 - t_conn:.2f} วิ | โหมด {'อัตโนมัติ' if auto else 'กดจบเอง'}")
        phase = ["-"]
        stats = {"interim": 0, "final": 0, "first_interim": None}
        done = asyncio.Event()

        def T():
            return time.monotonic() - t0

        async def rx():
            try:
                async for r in s.receive():
                    sc = r.server_content
                    if not sc:
                        continue
                    it = getattr(sc, "interim_input_transcription", None)
                    if it and it.text:
                        stats["interim"] += 1
                        if stats["first_interim"] is None:
                            stats["first_interim"] = T()
                        print(f"  [{T():5.2f}s] … ชั่วคราว ({phase[0]}): {it.text!r}")
                    if sc.input_transcription and sc.input_transcription.text:
                        stats["final"] += 1
                        print(f"  [{T():5.2f}s] ✔ ยืนยัน   ({phase[0]}): {sc.input_transcription.text!r}")
                    if sc.turn_complete:
                        print(f"  [{T():5.2f}s] turn_complete")
                        done.set()
            except Exception as e:  # noqa: BLE001
                print(f"  ❌ receive: {type(e).__name__}: {e}")
                done.set()

        async def send(pcm):
            for i in range(0, len(pcm), BLOCK * 2):
                await s.send_realtime_input(
                    audio=types.Blob(data=pcm[i:i + BLOCK * 2], mime_type=f"audio/pcm;rate={RATE}"))
                await asyncio.sleep(BLOCK / RATE)

        def mark(p):
            phase[0] = p
            print(f"  [{T():5.2f}s] ── {p}")

        task = asyncio.create_task(rx())
        if not auto:
            await s.send_realtime_input(activity_start=types.ActivityStart())
        mark("พูดท่อน 1")
        await send(q1)
        mark("หยุดคิด 5 วิ")
        await send(bytes(RATE * 2 * 5))
        mark("พูดท่อน 2")
        await send(q2)
        mark("กดพูดจบแล้ว")
        if auto:
            await s.send_realtime_input(audio_stream_end=True)
        else:
            await s.send_realtime_input(activity_end=types.ActivityEnd())
        try:
            await asyncio.wait_for(done.wait(), 8)
        except asyncio.TimeoutError:
            print("  (ไม่มี turn_complete ใน 8 วิ)")
        task.cancel()
        print(f"สรุป: ข้อความชั่วคราว {stats['interim']} ครั้ง, ยืนยัน {stats['final']} ครั้ง, "
              f"ชั่วคราวครั้งแรกที่ {stats['first_interim']}")


if __name__ == "__main__":
    asyncio.run(main("auto" in sys.argv[1:]))
