# Gemini Live WebSocket: สรุปสำหรับเขียน GeminiLiveProtocol (ขั้น 3)

ที่มา: aistudio.google.com/api-reference/live, docs/live-api/get-started-websocket, docs/live-api/session-management (อ่านเมื่อ 2026-12-11)
ช่องที่เขียนว่า "อนุมาน" คือเดาจาก schema เอกสารไม่ได้ยกตัวอย่างไว้ตรง ๆ

## การเชื่อมต่อ

- **Endpoint:** `wss://generativelanguage.googleapis.com/ws/google.ai.generativelanguage.v1beta.GenerativeService.BidiGenerateContent?key=API_KEY`
- **Ephemeral token (ไม่ใช้ในเวอร์ชันแรก):** ใช้ path `...BidiGenerateContentConstrained?access_token=TOKEN`
- **ชนิดเฟรม:** ทดสอบจริงแล้ว เซิร์ฟเวอร์ส่ง JSON มาเป็น **binary frame** (UTF-8) ทุกข้อความ
- **ข้อความใหญ่สุดที่เจอ:** ~26 KB ไลบรารี WebSocket ของ xiaozhi รับได้ถึง 256 KB
- **รูปแบบเสียงขาเข้า:** `mimeType` เป็น `audio/pcm;rate=24000`
- **ข้อความเสียงอาจมี key อื่นปนมาด้วย:** เจอ 3 จาก 20 ข้อความ โค้ดจึงต้องดูทั้งเสียงและ JSON ในข้อความเดียวกัน
- **resumption handle:** ยาว 36 ตัวอักษร

## ข้อความ setup (ส่งครั้งเดียว แล้วรอ `setupComplete` ก่อนส่งอย่างอื่น)

```json
{"setup":{
  "model":"models/gemini-4-live",
  "generationConfig":{"responseModalities":["AUDIO"],
    "speechConfig":{"voiceConfig":{"prebuiltVoiceConfig":{"voiceName":"Kore"}},"languageCode":"th-TH"}},
  "systemInstruction":{"parts":[{"text":"..."}]},
  "realtimeInputConfig":{"automaticActivityDetection":{"silenceDurationMs":800}},
  "inputAudioTranscription":{}, "outputAudioTranscription":{},
  "sessionResumption":{}, "contextWindowCompression":{"slidingWindow":{}}
}}
```

**ยืนยันแล้ว (2026-12-11):** ส่ง setup ข้างบนจาก Mac ไปเซิร์ฟเวอร์จริง ได้ `setupComplete` กลับมาใน 0.37 วินาที แปลว่าวาง `speechConfig` ใต้ `generationConfig` ถูกต้อง

## ข้อความจากบอร์ด

- **เสียง:** `{"realtimeInput":{"audio":{"data":"<base64 PCM16 16k mono>","mimeType":"audio/pcm;rate=16000"}}}`
- **จบสตรีม:** `{"realtimeInput":{"audioStreamEnd":true}}` (อนุมาน) ใช้ตอนปิดไมค์เกิน 1 วินาที

## ข้อความจากเซิร์ฟเวอร์ (key ระดับบนสุด)

| key | ใช้ทำอะไร |
|---|---|
| `setupComplete` | เริ่มส่งเสียงได้ |
| `serverContent.modelTurn.parts[].inlineData.data` | เสียงตอบแบบ base64 PCM16 24 kHz → ลำโพง |
| `serverContent.interrupted` | ล้างคิวเสียงที่รอเล่นทันที |
| `serverContent.generationComplete` → `turnComplete` | จบรอบ เข้าสถานะ "ถามต่อ" |
| `serverContent.inputTranscription.text` / `outputTranscription.text` | คำบรรยายบนจอ |
| `goAway.timeLeft` | ใกล้ถูกตัด ให้ต่อใหม่ด้วย handle |
| `sessionResumptionUpdate.newHandle` / `resumable` | เก็บ handle ล่าสุดไว้ใช้ต่อเซสชัน (ใช้ได้ 2 ชม.) |

## ข้อจำกัดที่กระทบการออกแบบ

- **เซสชันเสียง:** 15 นาทีถ้าไม่บีบอัด context ถ้าเปิด `slidingWindow` จะต่อได้นานขึ้น
- **การเชื่อมต่อ WebSocket แต่ละครั้ง:** อยู่ได้ราว 10 นาที ต้องต่อใหม่ด้วย resumption handle
- **ถ้าไม่มีข้อความจากบอร์ด 120 วินาที:** เซิร์ฟเวอร์ปิดเอง ด้วยรหัส 1008 และ ping/pong ไม่ช่วยต่อเวลา
  - **การตัดสินใจเพื่อประหยัด RAM, CPU และเน็ต:** ไม่ส่งความเงียบเลี้ยงการเชื่อมต่อไว้ ปิด WebSocket เมื่อพ้นช่วงถามต่อแล้ว และต่อใหม่ตอนได้ยินคำปลุก
  - **ต้นทุนของการตัดสินใจนี้:** ทุกรอบที่ต่อใหม่จะเสียเวลา TLS และ setup (บน Mac ~1 วินาที) แก้โดยเก็บเสียงไมค์ไว้ในบัฟเฟอร์ PSRAM ระหว่างรอเชื่อมต่อ เช่น 3 วินาที = 96 KB แล้วค่อยส่งตามไป
- **รหัสปิดการเชื่อมต่อ:**

  | รหัส | ความหมาย | ที่ต้องทำ |
  |---|---|---|
  | 1007 | JSON หรือ setup ผิด | บั๊กของเรา แก้โค้ด |
  | 1008 | key ผิด, idle ครบเวลา หรือ handle ซ้ำ | ตรวจ key และ handle |
  | 1011 | 429 โควตาเต็ม, 5xx หรือเซสชันยาวเกินกำหนด | ถอยแล้วลองใหม่ แสดงสถานะ "โควตาหมด" |

## โหมดหน้า AI: กดจบเอง (ทดสอบจริง 2026-12-11)

ทดสอบด้วย `tools/gemini-live-test/manual_vad_probe.py` ป้อนเสียงสังเคราะห์ไทย (macOS Kanya) แบบเรียลไทม์ทีละก้อน 32 ms โมเดล `gemini-4-live`

- **ปิดตัดเงียบ:** `realtimeInputConfig.automaticActivityDetection.disabled: true` แล้วส่ง `{"realtimeInput":{"activityStart":{}}}` ตอนเริ่ม และ `{"realtimeInput":{"activityEnd":{}}}` ตอนกด "พูดจบแล้ว"
  - หยุดคิด 5 วิ กลางคำถาม: ไม่ถูกตัดบท และไม่ตอบก่อนกดจบ ✅
  - กดจบ → เสียงตอบแรก: 0.50–0.60 วิ
  - **ระหว่างหยุดคิด ไม่ต้องส่งเสียงเลยก็ได้ (เคส A2):** ผลเหมือนส่งความเงียบ บนบอร์ดจึงข้ามเฟรมเงียบได้ ประหยัด base64, TLS และเน็ต
- **คำถามไม่ถอดเสียงระหว่างพูด:** `inputTranscription` มาครั้งเดียว 0.2–0.3 วิหลัง `activityEnd` ทั้งโหมดกดจบเองและโหมดตัดเงียบอัตโนมัติ จึงแสดงคำถามทีละคำบนจอระหว่างพูดไม่ได้
- **ตัดเงียบอัตโนมัติ + `audioStreamEnd` (เคส D):** ปิดรอบได้ทันที กดจบ → เสียงแรก 0.28 วิ แต่ถ้าหยุดคิดนานกว่า `silenceDurationMs` จะถูกตัดบท จึงไม่ใช้กับหน้า AI
- **"พูดใหม่" (ทิ้งคำถามที่พูดไปแล้ว):**

  | วิธี | ผล |
  |---|---|
  | ส่ง `activityStart` ซ้ำ | ❌ Gemini ตอบทั้งคำถามเก่าและใหม่ |
  | ส่งข้อความกำกับ "ให้ลืมเสียงก่อนหน้า" ใน `realtimeInput.text` | ❌ ยังตอบรวมกัน |
  | ปิด WebSocket แล้วต่อใหม่ด้วย resumption handle เดิม | ❌ เสียงที่ค้างยังติดไปกับ handle |
  | `activityEnd` แล้ว `activityStart` ทันที | ❌ เงียบ ไม่ได้คำตอบเลยใน 25 วิ |
  | **ปิด WebSocket แล้วต่อใหม่แบบไม่มี handle + ส่งประวัติแชตเป็นข้อความด้วย `clientContent` (`turnComplete:false`)** | ✅ ตอบเฉพาะคำถามใหม่ และยังจำบริบทเดิมได้ ใช้เวลาต่อใหม่ 0.5 วิ |

  บอร์ดจึงต้องเก็บประวัติแชตเป็นข้อความเอง (จาก input/output transcription) ไว้ใน PSRAM จำกัดขนาด เช่น 4 KB ล่าสุด

## ถอดเสียงสดด้วย `gemini-transcribe-live-1` (ทดสอบจริง 2026-12-11)

ทดสอบด้วย `tools/gemini-live-test/transcribe_probe.py` และ `text_to_live_probe.py`

- **Setup:** `responseModalities: ["TEXT"]`, `inputAudioTranscription: {"languageCodes": ["th-TH"]}` และปิดตัดเงียบอัตโนมัติ ใช้ `activityStart`/`activityEnd` เหมือนหน้า AI ส่งเสียง PCM 16 kHz ทีละ 100 ms
- **ต่อสำเร็จ:** 0.80 วิ
- **ข้อความชั่วคราว** (`serverContent.interimInputTranscription.text`):
  - คำแรกขึ้นที่ 0.67 วิหลังเริ่มพูด ช้ากว่าเสียงจริงราว 0.3–0.5 วิ
  - ส่งมาทุก 0.25–0.5 วิ เป็นข้อความสะสมทั้งก้อน แต่ละคำคั่นด้วยเว้นวรรค เช่น `'ช่วย สอน หน่อย คำ ว่า'` บนจอต้องตัดเว้นวรรคออก
  - ระหว่างหยุดคิดยังส่งข้อความเดิมซ้ำมาเรื่อย ๆ บอร์ดควรวาดจอใหม่เฉพาะเมื่อข้อความเปลี่ยน
- **ข้อความยืนยัน** (`serverContent.inputTranscription.text`): มาครั้งเดียว 0.38 วิหลัง `activityEnd` ไม่มีเว้นวรรค ไม่มี `turnComplete` ตามมา
- **ส่งคำถามเป็นข้อความให้ `gemini-4-live`** (`clientContent`, `turnComplete:true`): ได้เสียงตอบแรกใน 0.48–0.58 วิ จำบริบทข้ามรอบได้
- **รวมเวลาตั้งแต่กดจบถึงได้ยินเสียงตอบ:** ราว 0.9 วิ ส่วนแบบส่งเสียงให้ Live ตรง ๆ ใช้ 0.5 วิ แต่คำถามจะไม่ขึ้นจอระหว่างพูด
