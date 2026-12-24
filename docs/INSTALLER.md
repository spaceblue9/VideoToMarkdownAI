# ตัวติดตั้ง Windows — โปรแกรมหลักและ License Manager

รุ่นลูกค้า 0.1.1 ที่ใช้ public key จริงของเอก: `dist/installers-customer-release-20261224/VideoToMarkdownAI-Setup-0.1.1-customer-release-20261224.exe` ต้องเปิดใช้ License 365 วัน ดู [ขั้นตอนสำหรับลูกค้า](CUSTOMER_QUICKSTART.md) หากทดสอบเครื่องที่มี Owner ให้เลือกโฟลเดอร์ใหม่ เช่น `VideoToMarkdownAI-Customer`

อัปเดต 0.1.1 แก้หน้าสิทธิ์ Owner: ใช้ `dist/installers-owner-ui-fix-20261224/VideoToMarkdownAI-Owner-Setup-0.1.1-owner-ui-fix-20261224.exe` แทนโปรแกรมหลัก 0.1.0 ด้านล่าง รุ่น Owner แสดงพร้อมใช้งานและไม่มีฟอร์มขอรหัสเครื่อง ปิดโปรแกรมก่อนติดตั้งอัปเดตในโฟลเดอร์เดิม License Manager 0.1.0 ด้านล่างใช้ต่อได้

ส่งมอบเป็น 2 ไฟล์แยก ใน `dist/installers-20261224-v2/`:

| ไฟล์ | ใช้ทำอะไร |
| --- | --- |
| `VideoToMarkdownAI-Owner-Setup-0.1.0-20261224-v2.exe` | โปรแกรมใช้งานสำหรับเอก รุ่น Owner ไม่บังคับ License |
| `VideoToMarkdownAI-LicenseManager-Setup-0.1.0-20261224-v2.exe` | เครื่องมือเจ้าของ สำหรับสร้างกุญแจ ออก License และต่ออายุ |

## ติดตั้ง

1. บันทึกงานและปิดโปรแกรมเดิมก่อนอัปเดต
2. เปิดไฟล์ตัวติดตั้งโปรแกรมหลัก เลือกภาษาและติดตั้งตามขั้นตอน ค่าเริ่มต้นคือ `%LOCALAPPDATA%\Programs\VideoToMarkdownAI` ซึ่งตรงกับที่ติดตั้งเดิมของเอก
3. เปิดไฟล์ตัวติดตั้ง License Manager แยกอีกครั้ง ค่าเริ่มต้นคือ `%LOCALAPPDATA%\Programs\VideoToMarkdownAI-LicenseManager`
4. เปิดแต่ละโปรแกรมจาก Start Menu เลือกสร้าง shortcut บน Desktop ได้ระหว่างติดตั้ง ทั้งสองติดตั้งเฉพาะผู้ใช้ปัจจุบัน ไม่ขอสิทธิ์ admin

ตัวติดตั้งไม่ลบ config, API key, License, output หรือโมเดลที่มีอยู่ การอัปเดตในโฟลเดอร์เดิมจึงใช้โมเดล small/medium ของเอกต่อได้ ไม่ได้รวมโมเดล STT ก้อนใหญ่ในไฟล์ Setup: เครื่องใหม่ต้องดาวน์โหลดโมเดลผ่านโปรแกรมหรือกำหนดที่อยู่โมเดลที่มีอยู่ก่อน และตั้งค่า AI provider ตามคู่มือหลัก

ถอนการติดตั้งผ่าน Windows Settings → Apps หรือ `unins000.exe` ในโฟลเดอร์โปรแกรมได้ จะเก็บข้อมูลผู้ใช้ โมเดลที่มีอยู่ และไฟล์ที่ผู้ใช้สร้างเพิ่มไว้ การถอนโปรแกรมหลักจะล้าง `videomd://` เฉพาะเมื่อ registry ยังชี้ executable ของการติดตั้งนั้น

ถ้าโฟลเดอร์ปลายทางมี `package-info.json` ของคนละ edition ตัวติดตั้งจะหยุดก่อนคัดลอกไฟล์ ให้ถอน edition เดิมก่อนหรือเลือกอีกโฟลเดอร์ ไม่เปลี่ยน edition เงียบ ๆ

## ขอบเขตรุ่น Owner

รุ่น Owner สำหรับเอกใช้งานและทดสอบ ไม่ใช่รุ่นแจกขายที่บังคับ License ส่วน Manager เก็บไว้กับเจ้าของเท่านั้น ไม่ส่งให้ลูกค้า

ก่อนทำรุ่นลูกค้า ให้สร้างกุญแจจริงผ่าน Manager เก็บ private key และรหัสผ่านในที่ส่วนตัว แล้ว build โปรแกรมด้วย `-Customer -LicensePublicKey public.pem -BuildTag <ชื่อใหม่>` จากนั้นสร้าง installer `-Flavor customer` ดู [คู่มือ License](LICENSING.md) ตัวสร้าง installer ปฏิเสธแพ็กเกจ `customer-qa` และไฟล์ private key/ข้อมูลสิทธิ์ที่ปะปนใน payload

## สร้างตัวติดตั้งซ้ำ

ต้องมี Inno Setup 6 และใช้ Python environment ของ checkout นี้:

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1 -SourceDir dist\owner-dev-20261224\VideoToMarkdownAI -Flavor owner -BuildTag <ชื่อใหม่> -PythonExe .venv\runtime312\Scripts\python.exe
powershell -ExecutionPolicy Bypass -File scripts\build_installer.ps1 -SourceDir dist\license-owner-20261224-v2\VideoToMarkdownAI-LicenseManager -Flavor manager -BuildTag <ชื่อใหม่> -PythonExe .venv\runtime312\Scripts\python.exe
```

ใช้ tag ใหม่เพื่อรักษาไฟล์เดิม Output คือ `dist/installers-<tag>/` พร้อมไฟล์ `.sha256` ตรวจสอบความครบถ้วนได้ด้วย `Get-FileHash <Setup.exe> -Algorithm SHA256` ตัวติดตั้งรอบนี้ยังไม่ได้ลงลายเซ็นผู้เผยแพร่

## หลักฐานทดสอบ

ตรวจทั้งสองไฟล์ด้วย `scripts/qa_installer_package.py`: ติดตั้งลง temporary directory, ตรวจ hash executable ตรง payload, จำลองอัปเกรด, ถอนติดตั้ง และตรวจข้อมูลจำลองยังอยู่ครบ โปรแกรมหลักที่ติดตั้งผ่าน selftest และเป็นโหมด Owner

QA ใช้ `/QA=1` เพื่อปิด shortcut, รายการ Apps และ protocol registration บนเครื่องจริง จึงไม่ใช่ผลทดสอบการกด shortcut หรือการลงทะเบียน protocol จริงจากตัวติดตั้ง และยังไม่ได้ทดสอบบน Windows เครื่องใหม่ ตรวจ config/License และ registry ของเอกก่อน/หลังแล้วไม่เปลี่ยน

อ้างอิงรูปแบบ installer: [Inno Setup สิทธิ์ติดตั้ง](https://jrsoftware.org/inno-setup/documentation/topic_setup_privilegesrequired.htm), [คำสั่ง Setup](https://jrsoftware.org/inno-setup/documentation/topic_setupcmdline.htm), [คำสั่งถอนติดตั้ง](https://jrsoftware.org/inno-setup/documentation/topic_uninstcmdline.htm)
