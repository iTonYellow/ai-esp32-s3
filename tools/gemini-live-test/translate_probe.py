# /// script
# requires-python = ">=3.11"
# dependencies = ["websockets", "python-dotenv", "google-genai"]
# ///
"""ทดสอบแอปแปลภาษา 3 โหมด (แปล / ล่าม / ฝึก) กับ gemini-4-live แบบเดียวกับเฟิร์มแวร์

เสียงสังเคราะห์ของ macOS: ไทย Kanya, อังกฤษ Daniel, ญี่ปุ่น Kyoko
ดูว่าถอดเสียงขาเข้าถูกภาษาไหม และน้องพูดคำแปลเป็นภาษาปลายทางจริงไหม
รัน:  uv run translate_probe.py [nolang]
  nolang = ไม่ส่ง speechConfig.languageCode (เทียบกับ th-TH)
"""
import asyncio, base64, json, os, subprocess, sys, tempfile, time, wave
from pathlib import Path
from dotenv import load_dotenv
import websockets

load_dotenv(Path(__file__).resolve().parent / ".env")
URL = ("wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta."
       "GenerativeService.BidiGenerateContent?key=" + os.environ["GEMINI_API_KEY"])

# ต้องตรงกับ main/display/tukkie/tukkie_translate.cc (BuildTranslatePrompt)
LANG = {"en": "ภาษาอังกฤษ", "ja": "ภาษาญี่ปุ่น", "zh": "ภาษาจีนกลาง", "ko": "ภาษาเกาหลี"}

def prompt(mode, code):
    L = LANG[code]
    if mode == "translate":
        return (f"คุณคือเครื่องแปลภาษาชื่อ 'น้องตุ๊กกี้' ผู้ใช้จะพูดภาษาไทยมา ให้แปลเป็น{L}ที่เป็นธรรมชาติ "
                f"แล้วพูดเฉพาะคำแปลเป็น{L}อย่างชัดเจนหนึ่งครั้ง ตามด้วยคำว่า 'อ่านว่า' และคำอ่านเป็นตัวอักษรไทย "
                f"ถ้าผู้ใช้ถามว่าคำไหนใน{L}พูดว่าอะไร ให้ตอบแบบเดียวกัน "
                f"ถ้าผู้ใช้พูด{L}มา ให้แปลเป็นภาษาไทย ห้ามตอบคำถามหรือคุยเรื่องอื่น ไม่ใช้ markdown")
    if mode == "interpret":
        return (f"คุณคือล่ามแปลสดระหว่างคนสองคน คนหนึ่งพูดภาษาไทย อีกคนพูด{L} "
                f"ทุกครั้งที่ได้ยินภาษาไทย ให้พูดคำแปลเป็น{L} ทุกครั้งที่ได้ยิน{L} ให้พูดคำแปลเป็นภาษาไทย "
                f"พูดเฉพาะคำแปลเท่านั้น ห้ามตอบคำถาม ห้ามเติมคำอธิบาย ห้ามทักทายเอง "
                f"แปลด้วยน้ำเสียงและความสุภาพเท่ากับต้นฉบับ")
    return (f"คุณคือ 'น้องตุ๊กกี้' ครูสอน{L}สำหรับคนไทย ใจดี อธิบายเป็นภาษาไทย ใช้คำลงท้ายว่า 'ครับ' "
            f"เมื่อผู้ใช้ถามคำศัพท์ ความหมาย การออกเสียง หรือการใช้ ให้บอกคำใน{L} คำอ่านไทย ความหมาย "
            f"และตัวอย่างประโยคสั้น ๆ หนึ่งประโยคพร้อมคำแปล ถ้าผู้ใช้ลองพูด{L} ให้ชมและแก้ให้ถูก "
            f"ตอบ 2-5 ประโยค ไม่ใช้ markdown")

def setup(mode, code, lang_code):
    speech = {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}}
    if lang_code:
        speech["languageCode"] = "th-TH"
    return {"setup": {
        "model": "models/" + os.getenv("GEMINI_MODEL", "gemini-4-live"),
        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": speech},
        "systemInstruction": {"parts": [{"text": prompt(mode, code)}]},
        "inputAudioTranscription": {}, "outputAudioTranscription": {},
        "realtimeInputConfig": {"automaticActivityDetection": {"silenceDurationMs": 800}}}}

VOICE = {"th": "Kanya", "en": "Daniel", "ja": "Kyoko"}
CASES = [  # (โหมด, ภาษาปลายทาง, [(ภาษาที่พูด, ข้อความ), ...])
    ("translate", "ja", [("th", "ห้องน้ำอยู่ที่ไหนครับ")]),
    ("translate", "en", [("th", "ขอบคุณภาษาอังกฤษพูดว่าอะไร")]),
    ("interpret", "en", [("th", "อันนี้ราคาเท่าไหร่ครับ"), ("en", "It is two hundred baht, but I can give you a discount.")]),
    ("interpret", "ja", [("ja", "駅はどこですか"), ("th", "เดินตรงไปแล้วเลี้ยวซ้ายครับ")]),
    ("practice", "en", [("th", "คำว่า delicious ใช้ยังไง")]),
]

def tts(lang, text, tmp):
    aiff = Path(tmp) / f"{abs(hash(text))}.aiff"
    wav = aiff.with_suffix(".wav")
    subprocess.run(["say", "-v", VOICE[lang], "-o", str(aiff), text], check=True)
    subprocess.run(["afconvert", "-f", "WAVE", "-d", "LEI16@16000", "-c", "1", str(aiff), str(wav)], check=True)
    with wave.open(str(wav)) as w:
        return w.readframes(w.getnframes())

async def turn(ws, pcm):
    for i in range(0, len(pcm), 1920):
        await ws.send(json.dumps({"realtimeInput": {"audio": {"data": base64.b64encode(pcm[i:i+1920]).decode(),
                                                                 "mimeType": "audio/pcm;rate=16000"}}}))
        await asyncio.sleep(0.06)
    t_end = time.monotonic()
    async def silence():
        for _ in range(60):
            await ws.send(json.dumps({"realtimeInput": {"audio": {"data": base64.b64encode(b"\0" * 1920).decode(),
                                                                     "mimeType": "audio/pcm;rate=16000"}}}))
            await asyncio.sleep(0.06)
    st = asyncio.create_task(silence())
    heard, said, first = "", "", None
    try:
        while True:
            m = json.loads(await asyncio.wait_for(ws.recv(), 20))
            sc = m.get("serverContent", {})
            heard += sc.get("inputTranscription", {}).get("text", "")
            said += sc.get("outputTranscription", {}).get("text", "")
            if first is None and any("inlineData" in p for p in sc.get("modelTurn", {}).get("parts", [])):
                first = time.monotonic() - t_end
            if sc.get("turnComplete"):
                break
    except asyncio.TimeoutError:
        said += " [timeout]"
    st.cancel()
    return heard.strip(), said.strip(), first

async def main():
    with_lang = not (len(sys.argv) > 1 and sys.argv[1] == "nolang")
    print("speechConfig.languageCode:", "th-TH" if with_lang else "(ไม่ส่ง)")
    with tempfile.TemporaryDirectory() as t:
        cases = [(m, c, [(l, x, tts(l, x, t)) for l, x in turns]) for m, c, turns in CASES]
    for mode, code, turns in cases:
        print(f"\n== {mode} / {code}")
        async with websockets.connect(URL, max_size=None) as ws:
            await ws.send(json.dumps(setup(mode, code, with_lang), ensure_ascii=False))
            r = await ws.recv()
            if b"setupComplete" not in (r if isinstance(r, bytes) else r.encode()):
                print("setup failed:", r[:300]); continue
            for lang, text, pcm in turns:
                heard, said, first = await turn(ws, pcm)
                print(f"  พูด({lang}) {text!r}\n    ได้ยิน: {heard!r}\n    น้องพูด (+{first and round(first,2)}s): {said!r}")

if __name__ == "__main__":
    asyncio.run(main())
