# /// script
# requires-python = ">=3.11"
# dependencies = ["websockets", "python-dotenv", "google-genai"]
# ///
"""ทดสอบคำสั่งเสียงของแอปปลุก / โน้ต / ตั้งค่า / แปลภาษา กับ gemini-4-live

setup เหมือนเฟิร์มแวร์โหมดสั่งงาน (prompt + open_app + alarm + note + device)
ฝั่ง Mac ตอบ toolResponse แบบเดียวกับ tukkie_services.cc แล้วดูว่าน้องพูดอะไร
รัน:  uv run apps_probe.py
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

# ---- ต้องตรงกับ gemini_live_protocol.cc / tukkie_services.cc / tukkie_apps.h ----
PROMPT = ("คุณคือ 'น้องตุ๊กกี้' ผู้ช่วยเสียงตั้งโต๊ะหน้าตาเป็นหุ่นแมว 8-bit "
          "พูดภาษาไทยเป็นหลัก เป็นกันเอง สุภาพ ใช้คำลงท้ายว่า 'ครับ' "
          "ตอบสั้น กระชับ 1-3 ประโยค เพราะผู้ฟังได้ยินเป็นเสียง ไม่ได้อ่าน "
          "ไม่ใช้สัญลักษณ์ markdown หรือรายการหัวข้อ "
          "ถ้าผู้ใช้ขอเปิดแอปหรือหน้าจอในเครื่อง หรือถามเรื่องที่มีแอปอยู่แล้ว ให้เรียก open_app "
          "แล้วตอบรับสั้น ๆ ประโยคเดียว "
          "ตั้งปลุก จับเวลา ถามเรื่องปลุก ให้เรียก alarm จดหรืออ่านโน้ต ให้เรียก note "
          "ปรับเสียงหรือความสว่างจอ ให้เรียก device แล้วตอบตามผลที่ได้กลับมา "
          "ถ้าถามว่าคำหรือประโยคไหนในภาษาอื่นพูดว่าอะไร ให้ตอบคำแปลพร้อมคำอ่านไทย "
          "และเรียก open_app app=translate พร้อม language")
APPS = [("ai", "คุยถามตอบยาว สอนภาษา แก้ปัญหา"), ("note", "จดโน้ต"), ("translate", "แปลภาษา"),
        ("stock", "กราฟหุ้น"), ("weather", "พยากรณ์อากาศ"), ("pm", "ค่าฝุ่น PM2.5"),
        ("lotto", "ผลสลากกินแบ่ง"), ("calc", "เครื่องคิดเลข"), ("alarm", "นาฬิกาปลุก"),
        ("radio", "วิทยุ"), ("settings", "ตั้งค่าเครื่อง")]

def fn(name, desc, props, required):
    return {"name": name, "description": desc,
            "parameters": {"type": "OBJECT", "properties": props, "required": [required]}}

def enum(values, desc=None):
    p = {"type": "STRING", "enum": values}
    if desc:
        p["description"] = desc
    return p

DECLS = [
    fn("open_app", "เปิดแอปหรือหน้าจอบนอุปกรณ์ตุ๊กกี้ home=หน้าแรก" + "".join(f" {i}={s}" for i, s in APPS), {
        "app": enum(["home"] + [i for i, _ in APPS]),
        "expression": {"type": "STRING", "description": "ใช้กับ calc เท่านั้น: โจทย์ที่ผู้ใช้ให้คำนวณ เขียนด้วยตัวเลขและ "
                       "+ - * / ( ) % เช่น 25*4 หรือ (120+80)/2 ห้ามคิดคำตอบเอง ให้ตอบตามค่า value ที่ได้กลับมา"},
        "language": {"type": "STRING", "enum": ["en", "ja", "zh", "ko"], "description": "ใช้กับ translate เท่านั้น: ภาษาปลายทาง"},
    }, "app"),
    fn("alarm", "นาฬิกาปลุกและจับเวลาบนเครื่อง add=ตั้งปลุก (ใช้ time และ repeat) "
       "remove=ลบปลุก (ใช้ time) list=บอกปลุกทั้งหมด timer=จับเวลานับถอยหลัง (ใช้ minutes) "
       "cancel_timer=ยกเลิกจับเวลา ตอบผู้ใช้ตามผลที่ได้กลับมาเท่านั้น", {
        "action": enum(["add", "remove", "list", "timer", "cancel_timer"]),
        "time": {"type": "STRING", "description": "เวลาแบบ 24 ชั่วโมง HH:MM เช่น หกโมงครึ่ง=06:30 หกโมงเย็น=18:00 สองทุ่ม=20:00 ตีห้า=05:00"},
        "repeat": enum(["once", "daily", "weekdays", "weekends"], "ไม่บอก = once"),
        "minutes": {"type": "NUMBER", "description": "ใช้กับ timer: จำนวนนาที เช่น 5 หรือ 0.5"},
    }, "action"),
    fn("note", "โน้ตบนเครื่อง add=จดโน้ตใหม่ (ใช้ text) list=อ่านโน้ตทั้งหมด "
       "done=ทำเครื่องหมายว่าเสร็จ (ใช้ number) remove=ลบ (ใช้ number) "
       "clear_done=ลบโน้ตที่เสร็จแล้ว ตอบผู้ใช้ตามผลที่ได้กลับมาเท่านั้น", {
        "action": enum(["add", "list", "done", "remove", "clear_done"]),
        "text": {"type": "STRING", "description": "ข้อความที่จะจด สั้นและครบใจความ"},
        "number": {"type": "INTEGER", "description": "ลำดับโน้ตตามรายการจาก list เริ่มที่ 1"},
    }, "action"),
    fn("device", "ปรับเสียงลำโพงหรือความสว่างหน้าจอของเครื่อง ใช้ value (0-100) หรือ change", {
        "setting": enum(["volume", "brightness"]),
        "value": {"type": "INTEGER", "description": "ค่าใหม่ 0-100"},
        "change": enum(["up", "down"], "เพิ่มหรือลดทีละ 10"),
    }, "setting"),
]
SETUP = {"setup": {
    "model": "models/" + os.getenv("GEMINI_MODEL", "gemini-4-live"),
    "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
        "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}, "languageCode": "th-TH"}},
    "systemInstruction": {"parts": [{"text": PROMPT}]},
    "realtimeInputConfig": {"automaticActivityDetection": {"silenceDurationMs": 800}},
    "inputAudioTranscription": {}, "outputAudioTranscription": {},
    "tools": [{"functionDeclarations": DECLS}],
    "sessionResumption": {}, "contextWindowCompression": {"slidingWindow": {}}}}

# ---- จำลองข้อมูลในเครื่อง ----
state = {"alarms": ["07:00 จันทร์-ศุกร์"], "notes": ["โทรหาแม่"], "volume": 70}

def respond(f):
    a = f.get("args", {})
    n = f["name"]
    if n == "open_app":
        return {"result": "opened"}
    if n == "alarm":
        act = a.get("action")
        if act == "add":
            rep = {"daily": "ทุกวัน", "weekdays": "จันทร์-ศุกร์", "weekends": "เสาร์-อาทิตย์"}.get(a.get("repeat"), "ครั้งเดียว")
            state["alarms"].append(f"{a.get('time')} {rep}")
            return {"alarms": ", ".join(state["alarms"]), "result": f"ตั้งปลุก {a.get('time')} {rep}"}
        if act == "timer":
            return {"result": f"เริ่มจับเวลา {a.get('minutes')} นาที", "timer_left": f"{a.get('minutes')} นาที 0 วินาที"}
        return {"alarms": ", ".join(state["alarms"]), "result": "ok"}
    if n == "note":
        if a.get("action") == "add":
            state["notes"].insert(0, a.get("text", ""))
            res = "จดแล้ว"
        else:
            res = "ok"
        return {"notes": "\n".join(f"{i+1}. {t}" for i, t in enumerate(state["notes"])), "result": res}
    if n == "device":
        v = a.get("value", state["volume"] + (10 if a.get("change") == "up" else -10))
        state["volume"] = v
        return {a.get("setting", "volume"): v, "result": "ok"}
    return {"result": "unknown function"}

CMDS = ["ตั้งปลุกหกโมงครึ่งทุกวัน", "จับเวลาห้านาที", "จดไว้หน่อยว่าพรุ่งนี้ซื้อนม",
        "มีโน้ตอะไรบ้าง", "เสียงดังขึ้นหน่อย", "ขอบคุณภาษาญี่ปุ่นพูดว่าอะไร", "เปิดหน้าตั้งค่า"]

async def run(cmd, pcm):
    async with websockets.connect(URL, max_size=None) as ws:
        await ws.send(json.dumps(SETUP, ensure_ascii=False))
        r = await ws.recv()
        if b"setupComplete" not in (r if isinstance(r, bytes) else r.encode()):
            print("setup failed:", r[:400]); return
        async def send():
            for i in range(0, len(pcm), 1920):
                await ws.send(json.dumps({"realtimeInput": {"audio": {"data": base64.b64encode(pcm[i:i+1920]).decode(),
                                                                         "mimeType": "audio/pcm;rate=16000"}}}))
                await asyncio.sleep(0.06)
            for _ in range(60):
                await ws.send(json.dumps({"realtimeInput": {"audio": {"data": base64.b64encode(b"\0" * 1920).decode(),
                                                                         "mimeType": "audio/pcm;rate=16000"}}}))
                await asyncio.sleep(0.06)
        st = asyncio.create_task(send())
        t_end = time.monotonic() + len(pcm) / 32000
        said, calls, tool_answered, first = "", [], False, None
        try:
            while True:
                m = json.loads(await asyncio.wait_for(ws.recv(), 15))
                if "toolCall" in m:
                    fc = m["toolCall"]["functionCalls"]
                    calls += [f"{f['name']}({json.dumps(f.get('args', {}), ensure_ascii=False)})" for f in fc]
                    await ws.send(json.dumps({"toolResponse": {"functionResponses": [
                        {"id": f.get("id"), "name": f["name"], "response": respond(f)} for f in fc]}}, ensure_ascii=False))
                    tool_answered = True
                sc = m.get("serverContent", {})
                if first is None and any("inlineData" in p for p in sc.get("modelTurn", {}).get("parts", [])):
                    first = time.monotonic() - t_end
                said += sc.get("outputTranscription", {}).get("text", "")
                if sc.get("turnComplete"):
                    if tool_answered and not said:
                        continue
                    break
        except asyncio.TimeoutError:
            said += " [timeout]"
        st.cancel()
        print(f"{cmd!r}\n  เรียก: {calls or '-'}\n  น้องพูด (+{first and round(first, 2)}s): {said.strip()!r}")

async def main():
    with tempfile.TemporaryDirectory() as t:
        pcms = [tts(c, t) for c in CMDS]
    for c, p in zip(CMDS, pcms):
        await run(c, p)

if __name__ == "__main__":
    asyncio.run(main())
