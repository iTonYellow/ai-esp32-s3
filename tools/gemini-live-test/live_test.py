# /// script
# requires-python = ">=3.11"
# dependencies = ["google-genai", "sounddevice", "numpy", "python-dotenv"]
# ///
"""ทดสอบคุยกับ Gemini Live เป็นภาษาไทยผ่านไมค์และลำโพงของ Mac

วัดเวลาตั้งแต่ "เราหยุดพูด" ถึง "ได้ยินเสียงตอบคำแรก" เพื่อเช็กเป้า 3 วินาทีของน้องตุ๊กกี้

รัน:  uv run live_test.py            (ลำโพง Mac: ปิดไมค์ระหว่างน้องพูด กันได้ยินเสียงตัวเอง)
      uv run live_test.py --duplex   (ใส่หูฟัง: พูดแทรกระหว่างน้องตอบได้)
กด Ctrl+C เพื่อจบและดูสรุป
"""

import argparse
import asyncio
import os
import sys
import threading
import time
from pathlib import Path

import numpy as np
import sounddevice as sd
from dotenv import load_dotenv
from google import genai
from google.genai import types

HERE = Path(__file__).resolve().parent
load_dotenv(HERE / ".env")

API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
MODEL = os.getenv("GEMINI_MODEL", "gemini-4-live").strip()
VOICE = os.getenv("GEMINI_VOICE", "Kore").strip()
SILENCE_MS = int(os.getenv("SILENCE_MS", "800"))
VOICE_RMS = float(os.getenv("VOICE_RMS", "500"))

IN_RATE, OUT_RATE = 16000, 24000
IN_BLOCK = 512  # 32 ms ต่อก้อน
TARGET_S = 3.0

SYSTEM_PROMPT = (
    "คุณคือ 'น้องตุ๊กกี้' ผู้ช่วยเสียงตั้งโต๊ะหน้าตาเป็นหุ่นแมว 8-bit "
    "พูดภาษาไทยเป็นหลัก เป็นกันเอง สุภาพ ใช้คำลงท้ายว่า 'ครับ' "
    "ตอบสั้น กระชับ 1-3 ประโยค เพราะผู้ฟังได้ยินเป็นเสียง ไม่ได้อ่าน "
    "ไม่ใช้สัญลักษณ์ markdown หรือรายการหัวข้อ"
)


class State:
    def __init__(self):
        self.lock = threading.Lock()
        self.play_buf = bytearray()
        self.last_audio_in = 0.0  # เวลาที่ได้รับเสียงตอบล่าสุด
        self.last_voice = None  # เวลาที่ไมค์ได้ยินเราพูดล่าสุด
        self.turn_started = False
        self.speaker = None
        self.latencies = []

    def playing(self):
        with self.lock:
            if self.play_buf:
                return True
        return time.monotonic() - self.last_audio_in < 0.3


def say(st, who, text):
    """พิมพ์คำถอดเสียงต่อเนื่อง ขึ้นบรรทัดใหม่เมื่อเปลี่ยนคนพูด"""
    if st.speaker != who:
        label = "\n🧑 คุณ: " if who == "user" else "\n🐱 ตุ๊กกี้: "
        sys.stdout.write(label)
        st.speaker = who
    sys.stdout.write(text)
    sys.stdout.flush()


async def send_mic(session, st, mic_q, duplex):
    while True:
        data = await mic_q.get()
        if not duplex and st.playing():
            data = bytes(len(data))  # ส่งความเงียบแทน กันน้องได้ยินเสียงตัวเอง
        else:
            arr = np.frombuffer(data, dtype=np.int16).astype(np.float32)
            if arr.size and float(np.sqrt(np.mean(arr * arr))) > VOICE_RMS:
                st.last_voice = time.monotonic()
        await session.send_realtime_input(
            audio=types.Blob(data=data, mime_type=f"audio/pcm;rate={IN_RATE}")
        )


async def receive(session, st):
    while True:
        async for resp in session.receive():
            sc = resp.server_content
            if not sc:
                if getattr(resp, "go_away", None):
                    print("\n⚠️  เซิร์ฟเวอร์แจ้งว่าจะตัดการเชื่อมต่อเร็ว ๆ นี้ (ครบเวลาเซสชัน)")
                continue

            if sc.input_transcription and sc.input_transcription.text:
                say(st, "user", sc.input_transcription.text)

            if sc.model_turn:
                for part in sc.model_turn.parts or []:
                    if part.inline_data and part.inline_data.data:
                        now = time.monotonic()
                        if not st.turn_started:
                            st.turn_started = True
                            if st.last_voice is not None:
                                lat = now - st.last_voice
                                st.latencies.append(lat)
                                mark = "✅" if lat <= TARGET_S else "❌"
                                sys.stdout.write(f"\n   ⏱  {lat:.2f} วินาที {mark}")
                                st.speaker = None
                        with st.lock:
                            st.play_buf.extend(part.inline_data.data)
                        st.last_audio_in = now

            if sc.output_transcription and sc.output_transcription.text:
                say(st, "model", sc.output_transcription.text)

            if sc.interrupted:
                with st.lock:
                    st.play_buf.clear()
                sys.stdout.write("\n   ✋ ถูกพูดแทรก หยุดตอบ")
                st.speaker = None

            if sc.turn_complete:
                st.turn_started = False
                st.last_voice = None
                st.speaker = None
                sys.stdout.write("\n")
                sys.stdout.flush()


def summary(st):
    lats = st.latencies
    print("\n\n===== สรุป =====")
    if not lats:
        print("ยังไม่มีรอบที่วัดเวลาได้")
        return
    ok = sum(1 for x in lats if x <= TARGET_S)
    print(f"จำนวนรอบ: {len(lats)}")
    print(f"เฉลี่ย {np.mean(lats):.2f} วิ | เร็วสุด {min(lats):.2f} | ช้าสุด {max(lats):.2f}")
    print(f"ทันเป้า {TARGET_S:.0f} วินาที: {ok}/{len(lats)} รอบ")
    print(f"(เวลานี้รวมช่วงรอเงียบ {SILENCE_MS} ms ที่ใช้ตัดสินว่าพูดจบแล้ว)")


async def run(duplex, st):
    client = genai.Client(api_key=API_KEY, http_options={"api_version": "v1beta"})
    config = {
        "response_modalities": ["AUDIO"],
        "system_instruction": SYSTEM_PROMPT,
        "speech_config": {
            "voice_config": {"prebuilt_voice_config": {"voice_name": VOICE}},
            "language_code": "th-TH",
        },
        "input_audio_transcription": {},
        "output_audio_transcription": {},
        "realtime_input_config": {
            "automatic_activity_detection": {"silence_duration_ms": SILENCE_MS}
        },
    }

    loop = asyncio.get_running_loop()
    mic_q = asyncio.Queue()

    def on_mic(indata, frames, t, status):
        loop.call_soon_threadsafe(mic_q.put_nowait, bytes(indata))

    def on_speaker(outdata, frames, t, status):
        n = len(outdata)
        with st.lock:
            chunk = bytes(st.play_buf[:n])
            del st.play_buf[:n]
        outdata[: len(chunk)] = chunk
        if len(chunk) < n:
            outdata[len(chunk):] = bytes(n - len(chunk))

    print(f"กำลังเชื่อมต่อ {MODEL} ...")
    async with client.aio.live.connect(model=MODEL, config=config) as session:
        mode = "พูดแทรกได้ (หูฟัง)" if duplex else "ปิดไมค์ระหว่างน้องพูด (ลำโพง)"
        print(f"เชื่อมต่อแล้ว ✅  เสียง {VOICE} | โหมด: {mode}")
        print("พูดภาษาไทยได้เลย เช่น 'สวัสดีน้องตุ๊กกี้ วันนี้เป็นยังไงบ้าง'  (Ctrl+C เพื่อจบ)\n")
        with sd.RawInputStream(samplerate=IN_RATE, channels=1, dtype="int16",
                               blocksize=IN_BLOCK, callback=on_mic), \
             sd.RawOutputStream(samplerate=OUT_RATE, channels=1, dtype="int16",
                                callback=on_speaker):
            async with asyncio.TaskGroup() as tg:
                tg.create_task(send_mic(session, st, mic_q, duplex))
                tg.create_task(receive(session, st))


def main():
    ap = argparse.ArgumentParser(description="ทดสอบ Gemini Live ภาษาไทย")
    ap.add_argument("--duplex", action="store_true",
                    help="ส่งเสียงไมค์ตลอดเวลา ใช้กับหูฟังเพื่อทดสอบการพูดแทรก")
    args = ap.parse_args()

    if not API_KEY:
        sys.exit(f"ยังไม่ได้ใส่ GEMINI_API_KEY ในไฟล์ {HERE / '.env'}")

    st = State()
    try:
        asyncio.run(run(args.duplex, st))
    except KeyboardInterrupt:
        pass
    except Exception as e:  # แสดงข้อผิดพลาดแบบอ่านง่าย
        while isinstance(e, BaseExceptionGroup) and e.exceptions:
            e = e.exceptions[0]
        print(f"\n❌ เกิดข้อผิดพลาด: {type(e).__name__}: {e}")
        msg = str(e).lower()
        if "not found" in msg or "not supported" in msg or "1008" in msg:
            print("   ลองเปลี่ยน GEMINI_MODEL ใน .env เป็น gemini-3.8-live")
        if "quota" in msg or "429" in msg or "exhausted" in msg:
            print("   โควตาตัวฟรีเต็ม รอสักพักแล้วลองใหม่")
    finally:
        summary(st)


if __name__ == "__main__":
    main()
