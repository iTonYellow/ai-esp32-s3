# /// script
# requires-python = ">=3.11"
# dependencies = ["websockets", "python-dotenv", "google-genai"]
# ///
"""ทดสอบคำสั่งเสียงของแอปอากาศ / ฝุ่น / หวย / หุ้น / วิทยุ กับ gemini-4-live

ใช้ setup เดียวกับ apps_probe.py แล้วเพิ่ม prompt และฟังก์ชัน weather / lotto / stock / radio
ให้ตรงกับ tukkie_feeds.cc / tukkie_radio.cc ฝั่ง Mac ตอบผลแบบที่เครื่องตอบ (ข้อมูลจริงวันที่
11 ธ.ค. 2569 จาก tukkie_tests/data) แล้วดูว่าน้องเรียกฟังก์ชันถูกไหมและพูดอะไร
รัน:  uv run net_probe.py
"""
import asyncio

import apps_probe as ap

ap.PROMPT = ap.PROMPT.replace(
    "ปรับเสียงหรือความสว่างจอ ให้เรียก device แล้วตอบตามผลที่ได้กลับมา ",
    "ปรับเสียงหรือความสว่างจอ ให้เรียก device แล้วตอบตามผลที่ได้กลับมา "
    "ถามอากาศหรือฝุ่น ให้เรียก weather ถามผลหวยหรือตรวจหวย ให้เรียก lotto "
    "ถามราคาหุ้น ให้เรียก stock เปิดหรือปิดวิทยุ ให้เรียก radio "
    "ข้อมูลเหล่านี้ต้องมาจากฟังก์ชันเท่านั้น ห้ามเดาตัวเลขเอง ")
ap.SETUP["setup"]["systemInstruction"]["parts"][0]["text"] = ap.PROMPT

STATIONS = [("cool", "Cool Fahrenheit 93", "เพลงฟังสบาย"), ("top", "Top Radio 93.5", "เพลงฮิต"),
            ("smooth", "Smooth 105.5", "เพลงสากลฟังสบาย"), ("chili", "Chili Radio", "เพลงสากลยุคเก่า"),
            ("luktung", "ลูกทุ่งรักไทย 90", "ลูกทุ่ง"), ("isan", "อีสาน FM 98", "ลูกทุ่งอีสาน"),
            ("traffic", "สวพ. 91", "ข่าวจราจร"), ("news", "Family News 106", "ข่าว")]

ap.DECLS += [
    ap.fn("weather", "พยากรณ์อากาศและค่าฝุ่น PM2.5 ของจริงจากอินเทอร์เน็ต (วันนี้ถึงอีก 3 วัน) "
          "ถ้าผู้ใช้ถามถึงที่อื่น ให้ส่ง place พร้อม latitude และ longitude ของที่นั้น "
          "(เครื่องจะจำไว้เป็นที่ใหม่) ผลมีทั้งอากาศและฝุ่น เรียกครั้งเดียวต่อคำถามพอ "
          "ตอบตามข้อมูลที่ได้กลับมาเท่านั้น ห้ามเดา", {
              "show": ap.enum(["weather", "pm"], "หน้าที่จะเปิด: pm=ถามเรื่องฝุ่นหรือคุณภาพอากาศ weather=เรื่องอื่น"),
              "place": {"type": "STRING", "description": "ชื่อจังหวัดหรือเมืองภาษาไทย เช่น เชียงใหม่"},
              "latitude": {"type": "NUMBER", "description": "ละติจูดของ place"},
              "longitude": {"type": "NUMBER", "description": "ลองจิจูดของ place"},
          }, "show"),
    ap.fn("lotto", "ผลสลากกินแบ่งรัฐบาลงวดล่าสุดของจริง และตรวจเลขของผู้ใช้ (ใช้ number) "
          "ตอบตามผลที่ได้กลับมาเท่านั้น ห้ามเดา", {
              "action": ap.enum(["result", "check"]),
              "number": {"type": "STRING", "description": "เลขที่จะตรวจ 6 หลัก (หรือ 3 หรือ 2 หลัก) เป็นตัวเลขล้วน"},
          }, "action"),
    ap.fn("stock", "ราคาหุ้นล่าสุดของจริง (ล่าช้าราว 15 นาที) show=ดูราคา add=เพิ่มเข้ารายการ "
          "remove=เอาออกจากรายการ ตอบตามผลที่ได้กลับมาเท่านั้น ห้ามเดา", {
              "action": ap.enum(["show", "add", "remove"]),
              "symbol": {"type": "STRING", "description": "สัญลักษณ์แบบ Yahoo Finance: หุ้นไทยต่อท้าย .BK เช่น PTT.BK KBANK.BK "
                         "ดัชนี SET=^SET.BK SET50=^SET50.BK หุ้นสหรัฐไม่ต้องต่อท้าย เช่น AAPL"},
          }, "action"),
    ap.fn("radio", "เปิดหรือปิดวิทยุออนไลน์ play=เปิดสถานี (ใช้ station) stop=ปิด สถานีที่มี:"
          + "".join(f" {i}={n} ({g})" for i, n, g in STATIONS)
          + " ถ้าผู้ใช้ไม่ระบุสถานี ให้เลือกตามแนวเพลงที่ขอ หรือ cool", {
              "action": ap.enum(["play", "stop"]),
              "station": {"type": "STRING", "enum": [i for i, _, _ in STATIONS]},
          }, "action"),
]
ap.SETUP["setup"]["tools"] = [{"functionDeclarations": ap.DECLS}]

WEATHER = ("{place} ตอนนี้ 33 องศา ฝนปรอย รู้สึกเหมือน 39 องศา ความชื้น 61% | วันนี้ (2026-12-11) "
           "ฝนตกเล็กน้อย 27-33 องศา โอกาสฝน 75% | พรุ่งนี้ (2026-12-12) ฝนปรอย 26-32 องศา โอกาสฝน 43% "
           "| PM2.5 37 ไมโครกรัม ระดับปานกลาง คนที่แพ้ง่ายควรลดเวลาอยู่กลางแจ้ง")
LOTTO = ("งวดวันที่ 1 ธันวาคม 2569 รางวัลที่ 1 272375 เลขหน้า 3 ตัว 276 866 "
         "เลขท้าย 3 ตัว 417 792 เลขท้าย 2 ตัว 83")
QUOTES = {"^SET.BK": "SET 1437.67 ลบ 17.77 (-1.22%)", "PTT.BK": "PTT 38.00 ลบ 0.40 (-1.04%)",
          "AOT.BK": "AOT 52.00 ลบ 1.00 (-1.89%)"}


def respond(f):
    a = f.get("args", {})
    n = f["name"]
    if n == "weather":
        return {"result": WEATHER.format(place=a.get("place", "กรุงเทพฯ"))}
    if n == "lotto":
        r = LOTTO
        if a.get("number"):
            won = {"272375": "ถูก รางวัลที่ 1 6,000,000 บาท"}.get(a["number"], "ไม่ถูกรางวัล")
            r += f" | เลข {a['number']} {won}"
        return {"result": r}
    if n == "stock":
        sym = a.get("symbol", "")
        return {"result": QUOTES.get(sym, " | ".join(QUOTES.values()) if not sym else f"error: ไม่พบหุ้น {sym}")}
    if n == "radio":
        if a.get("action") == "stop":
            return {"result": "ปิดวิทยุแล้ว"}
        name = dict((i, n) for i, n, _ in STATIONS).get(a.get("station"), "Cool Fahrenheit 93")
        return {"result": f"กำลังเปิด {name} จะเริ่มเล่นหลังพูดจบ ตอบสั้น ๆ ประโยคเดียว"}
    return ap_respond(f)


ap_respond = ap.respond
ap.respond = respond
ap.CMDS = ["อากาศวันนี้เป็นยังไง", "พรุ่งนี้ที่เชียงใหม่ฝนจะตกไหม", "ฝุ่นวันนี้เยอะไหม",
           "หวยงวดนี้ออกอะไร", "ตรวจหวยเลขสองเจ็ดสองสามเจ็ดห้า", "หุ้นปตทวันนี้เท่าไหร่",
           "ดัชนีเซ็ทวันนี้เป็นยังไง", "เปิดวิทยุเพลงลูกทุ่งหน่อย", "ปิดวิทยุ"]

import sys
if len(sys.argv) > 1:
    ap.CMDS = sys.argv[1:]

if __name__ == "__main__":
    asyncio.run(ap.main())
