# Gmail Approval Sender (GUI Version)

โปรแกรม Python สำหรับส่งอีเมลขออนุมัติเดินทางผ่าน Gmail API พร้อมหน้าจอที่ใช้งานง่าย

| Branch | ระบบ | หมายเหตุ |
|---|---|---|
| `main` | **macOS** | เวอร์ชันปัจจุบัน |
| `windows` | **Windows** | เวอร์ชันเดิมก่อนย้ายมา Mac |

## 🌟 คุณสมบัติ (เวอร์ชัน macOS)
- **เลือกวันที่จากปฏิทิน:** คลิกช่องวันที่ตรงไหนก็เปิดปฏิทิน (ชื่อเดือนภาษาไทย) มีโหมด 1 วัน / 2 วัน และเลื่อนวันที่สองให้อัตโนมัติ
- **แนบได้หลายไฟล์ พร้อมภาพตัวอย่าง:** เห็นภาพย่อของไฟล์ (PDF, รูปภาพ, Word, Excel ฯลฯ) คลิกภาพเพื่อเปิดดูไฟล์เต็ม กันแนบไฟล์ผิด
- **ตรวจสอบก่อนส่ง:** การ์ดสรุปผู้รับ (To/CC) วันที่ และไฟล์แนบ
- **ยืนยันก่อนส่งทุกครั้ง:** กล่องยืนยันมีปุ่มเริ่มต้นเป็น "ไม่" กด Enter เผลอก็ไม่ส่ง และเตือนถ้ายังไม่แนบไฟล์หรือวันที่ซ้ำกัน
- **แจ้งผลในหน้าจอ:** กำลังส่ง / สำเร็จ / ผิดพลาด และล็อกปุ่มกันกดส่งซ้ำ
- **ปุ่มออกจากโปรแกรม:** ถ้ากดออกระหว่างกำลังส่งจะถามยืนยันก่อน
- **เปิดแบบแอป:** ดับเบิลคลิกเปิดได้โดยไม่มีหน้าต่าง Terminal (ดูหัวข้อติดตั้งบน macOS)

## 📁 โครงสร้างไฟล์
ไฟล์ที่มีใน Git:
- `send_gmail_gui.py`: โปรแกรมหลัก
- `README.md`, `.gitignore`

ไฟล์ที่ต้องเตรียมเอง (ไม่ขึ้น Git เพราะมีข้อมูลส่วนตัว/ความลับ):
- `client_secret.json`: กุญแจ OAuth จาก Google Cloud (**ห้ามแชร์**)
- `config.json`: อีเมลผู้รับ (To, CC)
- `email_template_1day.html`, `email_template_2day.html`: เนื้อหาอีเมลสำหรับเดินทาง 1 วัน / 2 วัน
- `token.json`: สร้างให้อัตโนมัติหลังล็อกอินครั้งแรก (**ห้ามแชร์**)

ไฟล์ทั้งหมดต้องอยู่ในโฟลเดอร์เดียวกับ `send_gmail_gui.py`

## ☁️ เตรียม Google Cloud (ทำครั้งเดียว ใช้ได้ทั้ง macOS และ Windows)
1. เข้า [Google Cloud Console](https://console.cloud.google.com/) สร้างหรือเลือกโปรเจกต์
2. **APIs & Services → Library** → ค้นหา **Gmail API** → กด **Enable**
3. **Google Auth Platform → Overview → Get started**: ตั้งชื่อแอป, ใส่อีเมลของคุณ, Audience เลือก **External**
4. **Google Auth Platform → Audience → Test users** → เพิ่มอีเมลที่จะใช้ส่ง (ถ้าไม่เพิ่ม ตอนล็อกอินจะขึ้น `access_denied`)
5. **Google Auth Platform → Clients → Create client** → เลือก **Desktop app** → **Download JSON**
6. เปลี่ยนชื่อไฟล์ที่ได้เป็น `client_secret.json` แล้ววางในโฟลเดอร์โปรเจกต์

## ⚙️ ตั้งค่าไฟล์ (เหมือนกันทั้งสองระบบ)
**`config.json`**: `to_email` เป็นข้อความ, `cc_emails` เป็นรายการในวงเล็บ `[ ]` (ไม่มี CC ใส่ `[]`) และห้ามมีจุลภาคเกินท้ายรายการ
```json
{
  "to_email": "boss@example.com",
  "cc_emails": ["a@example.com", "b@example.com"]
}
```

**เทมเพลตอีเมล**: ไฟล์ HTML ที่โปรแกรมจะแทนค่าวันที่ให้ตอนส่ง
- `{travel_dates_thai}` → เช่น `24 พฤศจิกายน 2569` (โหมด 2 วัน: `24 พฤศจิกายน 2569 และ 26 พฤศจิกายน 2569`)
- `{travel_dates_numeric}` → เช่น `24/11/2569`

## 🍎 ติดตั้งบน macOS (branch `main`)
1. **ติดตั้ง Python 3.12 จาก [python.org](https://www.python.org/downloads/macos/)** (ไฟล์ .pkg)
   > อย่าใช้ Python ที่มากับ macOS (`/usr/bin/python3`) เพราะใช้ Tk 8.5 ที่เก่าเกินไป หน้าต่างจะขาวว่างเปล่า
2. ดาวน์โหลดโปรเจกต์แล้วสร้าง virtual environment:
   ```bash
   git clone https://github.com/NarinBoy/python-gmail-automation.git
   cd python-gmail-automation
   /Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12 -m venv .venv
   .venv/bin/python -m pip install --upgrade pip google-api-python-client google-auth-httplib2 google-auth-oauthlib tkcalendar
   ```
3. เตรียม `client_secret.json`, `config.json` และเทมเพลต (ดูหัวข้อด้านบน)
4. รันโปรแกรม:
   ```bash
   .venv/bin/python send_gmail_gui.py
   ```
5. **(แนะนำ) สร้างแอปไว้ดับเบิลคลิกเปิด** ไม่มีหน้าต่าง Terminal รันคำสั่งนี้ในโฟลเดอร์โปรเจกต์ครั้งเดียว จะได้ `ส่งเมลขออนุมัติ.app` ลากไปไว้ที่ Dock ได้:
   ```bash
   APP="ส่งเมลขออนุมัติ.app"; DIR="$(pwd)"
   mkdir -p "$APP/Contents/MacOS"
   cat > "$APP/Contents/Info.plist" <<'EOF'
   <?xml version="1.0" encoding="UTF-8"?>
   <!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
   <plist version="1.0"><dict>
     <key>CFBundleExecutable</key><string>launcher</string>
     <key>CFBundleIdentifier</key><string>local.gmail-approval-sender</string>
     <key>CFBundleName</key><string>ส่งเมลขออนุมัติ</string>
     <key>CFBundlePackageType</key><string>APPL</string>
   </dict></plist>
   EOF
   printf '#!/bin/zsh\ncd "%s" || exit 1\nexec "%s/.venv/bin/python" -W ignore send_gmail_gui.py >> "%s/app.log" 2>&1\n' "$DIR" "$DIR" "$DIR" > "$APP/Contents/MacOS/launcher"
   chmod +x "$APP/Contents/MacOS/launcher"
   ```
   > แอปจำตำแหน่งโฟลเดอร์โปรเจกต์ไว้ ถ้าย้ายโฟลเดอร์ต้องลบแอปแล้วสร้างใหม่ / error ที่ไม่ขึ้นบนหน้าจอจะถูกเก็บไว้ใน `app.log`

## 🪟 ติดตั้งบน Windows (branch `windows`)
1. **ติดตั้ง Python 3.12 จาก [python.org](https://www.python.org/downloads/windows/)** ตอนติดตั้งให้ติ๊ก **Add python.exe to PATH**
2. ดาวน์โหลดโปรเจกต์ (branch `windows`) แล้วสร้าง virtual environment ใน PowerShell:
   ```powershell
   git clone -b windows https://github.com/NarinBoy/python-gmail-automation.git
   cd python-gmail-automation
   python -m venv .venv
   .venv\Scripts\python -m pip install --upgrade pip google-api-python-client google-auth-httplib2 google-auth-oauthlib tkcalendar
   ```
   (ถ้า clone ไว้แล้ว ใช้ `git checkout windows` เพื่อสลับมาเวอร์ชัน Windows)
3. เตรียม `client_secret.json`, `config.json` และเทมเพลต (ดูหัวข้อด้านบน)
4. รันโปรแกรม **จากในโฟลเดอร์โปรเจกต์** (เวอร์ชัน Windows หาไฟล์ config จากโฟลเดอร์ที่รันคำสั่ง):
   ```powershell
   .venv\Scripts\python send_gmail_gui.py
   ```

## 🚀 การใช้งานครั้งแรก
- กดส่งครั้งแรก เบราว์เซอร์จะเปิดให้ล็อกอิน ให้เลือกบัญชีที่อยู่ใน Test users
- ถ้าขึ้นหน้า "Google hasn't verified this app" เป็นเรื่องปกติของแอปในโหมดทดสอบ: กด **Advanced** → **Go to … (unsafe)** → **Continue**
- ล็อกอินเสร็จจะได้ `token.json` ครั้งต่อไปไม่ต้องล็อกอิน
- แอปที่อยู่ในโหมด **Testing** การล็อกอินจะหมดอายุทุก 7 วัน (จะเด้งให้ล็อกอินใหม่เอง) ถ้าไม่อยากล็อกอินบ่อย ไปที่ **Google Auth Platform → Audience → Publish app**

## 🧰 ปัญหาที่พบบ่อย
| อาการ | สาเหตุ / วิธีแก้ |
|---|---|
| macOS: หน้าต่างขาว เห็นแค่ปุ่ม | ใช้ Python ของระบบอยู่ ให้ติดตั้ง Python จาก python.org แล้วสร้าง `.venv` ใหม่ |
| `access_denied` / Error 403 ตอนล็อกอิน | ยังไม่ได้เพิ่มอีเมลใน Test users |
| `Gmail API has not been used in project…` | ยังไม่ได้ Enable Gmail API |
| `ไม่พบไฟล์ client_secret.json` | ชื่อไฟล์ต้องเป็น `client_secret.json` พอดี และอยู่โฟลเดอร์เดียวกับโปรแกรม |
| `ไม่พบอีเมลผู้รับ (to_email)` | ไม่มี `to_email` หรือ `config.json` ผิดรูปแบบ (เช่น มีจุลภาคเกิน) |
| `ModuleNotFoundError` | รันด้วย Python คนละตัวกับที่ติดตั้งไลบรารี ให้รันผ่าน `.venv` ตามขั้นตอนด้านบน |

## 🔒 ความปลอดภัย (Security)
- **ห้าม** นำไฟล์ `config.json`, `token.json` และ `client_secret*.json` ขึ้นระบบจัดการเวอร์ชัน (เช่น Git) เด็ดขาด เพราะมีข้อมูลส่วนตัวและกุญแจ API ที่อาจรั่วไหลได้
- ไฟล์ `.gitignore` ของโปรเจกต์ตั้งค่าให้ติดตามเฉพาะไฟล์ `*.py` เท่านั้น (ละเว้นไฟล์อื่นทั้งหมด) ดังนั้นไฟล์ความลับเหล่านี้จึงถูกกันออกจาก Git ให้โดยอัตโนมัติอยู่แล้ว
