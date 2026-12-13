# /// script
# requires-python = ">=3.11"
# dependencies = ["websockets", "python-dotenv", "google-genai"]
# ///
"""ทดสอบ function call (open_app) กับ gemini-4-live ผ่าน WebSocket ดิบ แบบเดียวกับเฟิร์มแวร์

พูดคำสั่ง (เสียงสังเคราะห์ Kanya) โหมดสั่งงาน (VAD ฝั่งเซิร์ฟเวอร์) ดูว่าได้ toolCall ไหม
ตอบ toolResponse แล้วดูว่าน้องพูดยืนยันหรือไม่ และใช้เวลาเท่าไร
รัน:  uv run function_call_probe.py
"""
import asyncio, base64, json, os, sys, tempfile, time
from pathlib import Path
from dotenv import load_dotenv
import websockets
sys.path.insert(0, str(Path(__file__).resolve().parent))
from manual_vad_probe import tts

load_dotenv(Path(__file__).resolve().parent / ".env")
URL = ("wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta."
       "GenerativeService.BidiGenerateContent?key=" + os.environ["GEMINI_API_KEY"])
APPS = ["home", "ai", "note", "translate", "stock", "weather", "pm", "lotto", "calc", "alarm", "radio", "settings"]
SETUP = {"setup": {
    "model": "models/" + os.getenv("GEMINI_MODEL", "gemini-4-live"),
    "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}, "languageCode": "th-TH"}},
    "systemInstruction": {"parts": [{"text": "คุณคือ 'น้องตุ๊กกี้' ผู้ช่วยเสียงตั้งโต๊ะ พูดภาษาไทย ตอบสั้น 1-2 ประโยค "
        "ถ้าผู้ใช้ขอเปิดแอปหรือหน้าจอในเครื่อง ให้เรียก open_app แล้วตอบรับสั้น ๆ"}]},
    "tools": [{"functionDeclarations": [{
        "name": "open_app",
        "description": "เปิดแอปหรือหน้าจอบนอุปกรณ์ตุ๊กกี้ home=หน้าแรก ai=คุยถามตอบยาว note=โน้ต translate=แปลภาษา "
                       "stock=กราฟหุ้น weather=อากาศ pm=ฝุ่น PM2.5 lotto=ผลหวย calc=เครื่องคิดเลข alarm=นาฬิกาปลุก "
                       "radio=วิทยุ settings=ตั้งค่า",
        "parameters": {"type": "OBJECT", "properties": {
            "app": {"type": "STRING", "enum": APPS},
            "expression": {"type": "STRING", "description": "ใช้กับ calc เท่านั้น: โจทย์ที่ผู้ใช้ให้คำนวณ เขียนด้วยตัวเลขและ + - * / ( ) % เช่น 25*4 หรือ (120+80)/2 ห้ามคิดคำตอบเอง ให้ใช้ค่า value ที่ได้กลับมา"}},
            "required": ["app"]}}]}],
    "inputAudioTranscription": {}, "outputAudioTranscription": {},
    "realtimeInputConfig": {"automaticActivityDetection": {"silenceDurationMs": 800}}}}
CMDS = ["เปิดกราฟหุ้นให้หน่อย", "ขอเครื่องคิดเลข", "วันนี้อากาศเป็นยังไง", "กลับหน้าแรก"]
if len(sys.argv) > 1 and sys.argv[1] == "calc":
    CMDS = ["สิบห้าคูณสามเท่ากับเท่าไหร่", "คิดเลขให้หน่อย หนึ่งพันสองร้อย หารสาม", "ร้อยยี่สิบบวกแปดสิบ แล้วหารสอง"]

def respond(f):
    expr = f.get("args", {}).get("expression")
    if not expr:
        return {"result": "opened"}
    try:
        v = eval(expr.replace("%", "/100"), {"__builtins__": {}})
        return {"result": "opened", "expression": expr, "value": f"{v:g}"}
    except Exception:
        return {"result": "opened", "error": "คำนวณไม่ได้"}

async def run(cmd, pcm):
    async with websockets.connect(URL, max_size=None) as ws:
        await ws.send(json.dumps(SETUP, ensure_ascii=False))
        print("setup:", (await ws.recv())[:40])
        async def send():
            for i in range(0, len(pcm), 1920):
                await ws.send(json.dumps({"realtimeInput": {"audio": {"data": base64.b64encode(pcm[i:i+1920]).decode(),
                                                                         "mimeType": "audio/pcm;rate=16000"}}}))
                await asyncio.sleep(0.06)
            silence = b"\0" * 1920
            for _ in range(40):
                await ws.send(json.dumps({"realtimeInput": {"audio": {"data": base64.b64encode(silence).decode(),
                                                                         "mimeType": "audio/pcm;rate=16000"}}}))
                await asyncio.sleep(0.06)
        st = asyncio.create_task(send())
        t_end = time.monotonic() + len(pcm) / 32000
        said, first_audio, after_tool = "", None, None
        try:
            while True:
                m = json.loads(await asyncio.wait_for(ws.recv(), 15))
                if "toolCall" in m:
                    fc = m["toolCall"]["functionCalls"]
                    print(f"  toolCall +{time.monotonic()-t_end:.2f}s:", json.dumps(fc, ensure_ascii=False))
                    await ws.send(json.dumps({"toolResponse": {"functionResponses": [
                        {"id": f.get("id"), "name": f["name"], "response": respond(f)} for f in fc]}}))
                    after_tool = time.monotonic()
                sc = m.get("serverContent", {})
                if any("inlineData" in p for p in sc.get("modelTurn", {}).get("parts", [])) and first_audio is None:
                    first_audio = time.monotonic() - t_end
                said += sc.get("outputTranscription", {}).get("text", "")
                if sc.get("turnComplete"):
                    if after_tool and first_audio is None:
                        continue
                    break
        except asyncio.TimeoutError:
            print("  timeout")
        st.cancel()
        print(f"  {cmd!r}: เสียงแรก +{first_audio if first_audio is None else round(first_audio,2)}s พูดว่า {said!r}")

async def main():
    with tempfile.TemporaryDirectory() as t:
        pcms = [tts(c, t) for c in CMDS]
    for c, p in zip(CMDS, pcms):
        await run(c, p)

if __name__ == "__main__":
    asyncio.run(main())
