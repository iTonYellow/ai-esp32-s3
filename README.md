# น้องตุ๊กกี้ (Tukkie)

ผู้ช่วยเสียงตั้งโต๊ะภาษาไทยบนบอร์ด ES3C35P (ESP32-S3) คุยผ่าน Gemini Live

repo นี้เก็บเอกสาร สคริปต์ทดสอบ และค่าที่ Claude Code ใช้ ส่วนโค้ดเฟิร์มแวร์อยู่อีก repo หนึ่ง:
[iTonYellow/tukkie-firmware](https://github.com/iTonYellow/tukkie-firmware) (branch `tukkie`)

| โฟลเดอร์ | มีอะไร |
|---|---|
| `docs/intent/` | ความต้องการที่ยืนยันแล้ว และลิงก์ดีไซน์ UI (canvas บน claude.ai) |
| `docs/plan/` | แผนเฟิร์มแวร์ ค่าตั้งต้น และรูปแบบข้อความ Gemini Live |
| `tools/gemini-live-test/` | สคริปต์ Python ทดสอบ Gemini Live จาก Mac |
| `.claude/skills/` | skills ของ Claude Code |
| `claude-memory/` | สำเนาความจำของ Claude สำหรับโปรเจกต์นี้ |
| `CLAUDE.md` | คู่มือให้ Claude Code |

## ตั้งเครื่องใหม่ (หลังลง OS ใหม่)

1. **ESP-IDF v6.1.1** ไว้ที่ `~/esp/esp-idf`
   ```sh
   mkdir -p ~/esp && cd ~/esp
   git clone -b v6.1.1 --recursive https://github.com/espressif/esp-idf.git
   cd esp-idf && ./install.sh esp32s3
   echo "alias get_idf='. \$HOME/esp/esp-idf/export.sh'" >> ~/.zshrc
   ```
2. **clone ทั้งสอง repo** โดยให้เฟิร์มแวร์อยู่ในโฟลเดอร์ `firmware/` ข้างใน
   ```sh
   git clone https://github.com/iTonYellow/tukkie-project.git ai-esp32-s3
   cd ai-esp32-s3
   git clone https://github.com/iTonYellow/tukkie-firmware.git firmware
   cd firmware && git remote add upstream https://github.com/78/xiaozhi-esp32.git
   ```
3. **build ครั้งแรก** ไฟล์ `sdkconfig` ไม่ได้เก็บใน git จึงต้องสร้างจาก `sdkconfig.defaults.tukkie` ก่อน ครั้งต่อไปใช้ `idf.py build` ได้เลย
   ```sh
   . ~/esp/esp-idf/export.sh
   idf.py -D SDKCONFIG_DEFAULTS=sdkconfig.defaults.tukkie build
   sh tukkie_tests/run.sh
   ```
4. **API key ของ Gemini** (ไม่ได้เก็บใน git)
   - สคริปต์ทดสอบ: สร้างไฟล์ `tools/gemini-live-test/.env` ใส่ `GEMINI_API_KEY=...`
   - บอร์ด: key เก็บอยู่ใน NVS ของบอร์ดแล้ว ลง OS ใหม่ไม่หาย
5. **Cloudflare** (สำหรับปล่อยอัปเดต OTA): `npx wrangler login`
6. **ความจำของ Claude:** คัดลอกกลับไปที่โฟลเดอร์ของโปรเจกต์ ชื่อโฟลเดอร์มาจาก path ของโปรเจกต์ ถ้าวางโปรเจกต์ไว้ที่อื่นต้องเปลี่ยนชื่อตาม
   ```sh
   mkdir -p ~/.claude/projects/-Users-iton-Developer-projects-ai-esp32-s3/memory
   cp claude-memory/*.md ~/.claude/projects/-Users-iton-Developer-projects-ai-esp32-s3/memory/
   ```

ถ้าความจำของ Claude เปลี่ยน ให้คัดลอกมาที่ `claude-memory/` แล้ว commit ใหม่
