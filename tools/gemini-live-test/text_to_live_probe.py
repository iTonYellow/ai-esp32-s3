# /// script
# requires-python = ">=3.11"
# dependencies = ["google-genai", "python-dotenv"]
# ///
"""วัดเวลา: ส่งคำถามเป็น "ข้อความ" (จาก gemini-transcribe-live-1) ให้ gemini-4-live แล้วได้เสียงตอบแรกเร็วแค่ไหน

ใช้ประเมินแนวทางหน้า AI: ไมค์ → Transcribe (ขึ้นจอทีละคำ) → กดจบ → ส่งข้อความ → Gemini Live ตอบเป็นเสียง
รัน:  uv run text_to_live_probe.py
"""
import asyncio, os, time
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv(Path(__file__).resolve().parent / ".env")
QS = ["ช่วยสอนหน่อยคำว่าขอบคุณที่รอภาษาอังกฤษพูดยังไงแบบสุภาพใช้ในอีเมลงาน", "แล้วแบบไม่ทางการล่ะ"]

async def main():
    c = genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options={"api_version": "v1beta"})
    cfg = {"response_modalities": ["AUDIO"],
           "system_instruction": "คุณคือ 'น้องตุ๊กกี้' ผู้ช่วยเสียงตั้งโต๊ะ พูดภาษาไทย ลงท้าย 'ครับ' ตอบสั้น 1-2 ประโยค",
           "speech_config": {"voice_config": {"prebuilt_voice_config": {"voice_name": os.getenv("GEMINI_VOICE", "Kore")}},
                             "language_code": "th-TH"},
           "output_audio_transcription": {},
           "realtime_input_config": {"automatic_activity_detection": {"disabled": True}}}
    async with c.aio.live.connect(model=os.getenv("GEMINI_MODEL", "gemini-4-live"), config=cfg) as s:
        for q in QS:
            t = time.monotonic(); first = None; text = ""
            await s.send_client_content(turns=[types.Content(role="user", parts=[types.Part(text=q)])], turn_complete=True)
            async for r in s.receive():
                sc = r.server_content
                if not sc: continue
                if sc.model_turn and first is None and any(p.inline_data for p in sc.model_turn.parts or []):
                    first = time.monotonic() - t
                if sc.output_transcription and sc.output_transcription.text: text += sc.output_transcription.text
                if sc.turn_complete: break
            print(f"ส่งข้อความ → เสียงแรก {first:.2f} วิ | {q!r} → {text!r}")

asyncio.run(main())
