# แผนปรับปรุง Video to Markdown AI

## #55 Preview ว่างหลังเปิดลิงก์วิดีโอ — 2026-12-17
- [x] L1 ตรวจการนำทางอัตโนมัติของ QTextBrowser เทียบกับ anchorClicked handler — เสร็จ 2026-12-17 21:12 +07:00: baseline real mouse click ทำให้ toPlainText กลายเป็นค่าว่าง พร้อม Qt "No document for videomd://..." หลัง handler ถูกเรียก
- [x] L2 ให้ลิงก์เปิดผ่าน handler เพียงเส้นทางเดียว โดยคง Preview/scroll/editor/draft เดิม — เสร็จ 2026-12-17 21:13 +07:00: setOpenLinks(False), คง anchorClicked ไป validated handler; native Qt Windows 2 passed จำลอง player success/error โดยไม่เปิดวิดีโอผู้ใช้
- [x] L3 regression คลิกลิงก์จริงใน QTextBrowser (mock player), ตรวจเส้นทาง error ไม่ล้างเอกสาร, full checks/native Qt/build/update โดยรักษางานที่เปิดอยู่ — เสร็จ 2026-12-17 21:17 +07:00: native Qt 2 passed, full 533 passed/4 skipped, ruff/guard ผ่าน; build 682.3 MB/frozen selftest 0/invalid URI 2; installed selftest 0; PID 27008 Responding=True และ IsZoomed=True

อาการจากภาพ: ฝั่ง Markdown ยังมีข้อความ แต่ QTextBrowser ว่างหลังคลิกลิงก์แล้วปิด player ต้องแยกการเปิดวิดีโอออกจากการนำทางภายในตัวอ่าน ไม่อ่านหรือแก้ไขไฟล์ output ของผู้ใช้เพื่อทดสอบ

ผล checks ฉบับแก้ #55: 533 passed/4 skipped in 80.64s, ruff ผ่าน, encoding guard 0; test ยืนยันคลิกผ่าน viewport จริง (ไม่ใช่ emit signal อย่างเดียว), handler ครั้งเดียว, Preview text/scroll/editor draft/path และไฟล์บนดิสก์เดิมไม่เปลี่ยน ทั้ง rc=0 และ rc=4 ขณะทดสอบไม่เปิด player หรือเรียก provider จริง

ส่งมอบ #55: dist/preview-link-20261217; สำรองโปรแกรมเดิมที่ C:\Users\saraw\AppData\Local\Programs\VideoToMarkdownAI-backup-before-preview-link-20261217-2116 (ยกเว้นโมเดลซึ่งอยู่ที่เดิม เลือก C เพราะ D มีพื้นที่เหลือน้อยกว่า) ก่อน copy อัปเดตขณะแอปเดิมปิด ตรวจ config hash ก่อน/หลังตรงกันและโมเดล small/medium อยู่ครบ Installed exe SHA256 F2C2FC4B7CA811F5E519487E8080AE15158A1ACA008C4115C5D8BD1730551AE1; ยังรอเอกลองลิงก์กับวิดีโอจริง ไม่มีการอ่าน/แก้ output ของผู้ใช้ใน QA

## แก้ sidebar/status bar และทางเลือกนำเข้า — 2026-12-17 20:42 +07:00
- [x] U1 ย้ายปุ่มซ่อน/แสดงเมนูไปแถบด้านบนที่ไม่ขึ้นกับ status bar และจำกัดพื้นที่เนื้อหาด้วย scroll viewport เพื่อไม่ดันหน้าต่าง maximized เกินพื้นที่จอ — เสร็จ 2026-12-17 20:54 +07:00; native Qt Windows 2 เคสผ่าน (1.0/1.5) ตรวจ client rect + available screen geometry โดยไม่ resize/maximize ซ้ำ
- [x] U2 หน้า Import แยกแท็บ "ไฟล์ในเครื่อง" / "ลิงก์ YouTube" เป็นทางเลือกอย่างใดอย่างหนึ่ง แสดงช่องเลือกไฟล์เฉพาะโหมดไฟล์; รายการตรวจ/ปลายทางเป็นขั้นตอนร่วม — เสร็จ 2026-12-17 20:54 +07:00; ตรวจภาพและทดสอบ YouTube → enqueue โดย file picker ถูกห้ามเรียก
- [x] U3 เก็บรายการเตรียมงานแยกตามวิธีนำเข้าเมื่อสลับแท็บ ไม่รวมไฟล์สองวิธีเงียบ ๆ และล็อกการเปลี่ยนวิธีระหว่างดาวน์โหลด — เสร็จ 2026-12-17 20:54 +07:00; สลับแท็บ/ล้างเฉพาะวิธี/drag-drop/บล็อกการสลับระหว่างโหลดผ่าน
- [x] U4 regression status bar/ปุ่มอยู่ในหน้าจอโดยไม่ resize ขณะ maximized, สลับ source ไม่เสียรายการ, YouTube เสร็จส่งคิวได้โดยไม่เปิด file picker; full checks + native Qt + ภาพ + build/update พร้อมสำรอง — เสร็จ 2026-12-17 21:05 +07:00: 531 passed/4 skipped; native Qt 2 passed; build/frozen/installed selftest ผ่าน; เปิด PID 23364 IsZoomed=True และตรวจ Responding=True ซ้ำเวลา 21:04:57

ส่งมอบ import-flow: backup dist/installed-backup-before-import-flow-20261217-2103 (ยกเว้นโมเดลที่อยู่ที่เดิม), config hash ก่อน/หลังตรงกัน small/medium อยู่ครบ; installed SHA256 5893A9453B1F1C4DDB3F6738D3327AAD3BB96649290D135AA7559C993A52C9DA; ภายหลังมีคำขอแก้ Preview #55 ต่อ จึงต้องรักษาผลของ U1–U4 ใน build ถัดไป

ข้อสังเกตจากภาพจริง: เนื้อหาเต็มพื้นที่แนวตั้งและปุ่มกู้เมนูผูกกับ status bar จึงหายไปพร้อมกัน การตรวจรอบก่อนเพียง isVisible/IsZoomed ยังไม่พอ รอบนี้ต้องตรวจตำแหน่ง bar/button ให้อยู่ใน client rect หลัง toggle โดยไม่กด maximize ซ้ำ

รายละเอียด layout: _PageStack ใช้ minimumSizeHint ของหน้าปัจจุบันและ SetNoConstraint เพื่อให้หน้าอื่นที่ซ่อนอยู่ไม่บังคับความสูง viewport; รายการตรวจลดความสูงเพื่อให้ปุ่มส่งเข้าคิวอยู่ใกล้ขึ้น ภาพครบที่ docs/screenshots-import-flow/ ใช้ข้อมูลจำลอง ไม่แก้ provider หรือไฟล์ผู้ใช้

## รอบเพิ่มพื้นที่ทำงาน — 2026-12-17 20:24 +07:00
- [x] W1 เพิ่มปุ่มซ่อน/แสดง sidebar ที่กดคืนได้เสมอ และคีย์ลัด Ctrl+B ไม่เปลี่ยนหน้าหรือเนื้อหาที่กำลังแก้ — เสร็จ 2026-12-17 20:28 +07:00: ทดสอบคืนพื้นที่อย่างน้อย 240px และข้อความ draft/หน้าเดิมคงอยู่; ปุ่มอยู่มุมล่างขวาใน permanent status bar
- [x] W2 เพิ่มฟอนต์ เล็กมาก (0.8) / เล็ก (0.9) ก่อนขนาดปกติ ใช้ค่าตัวเลขเดิมเพื่อรักษา config และเลือกแล้วมีผลทันที — เสร็จ 2026-12-17 20:28 +07:00: ทดสอบ persist/reopen ทั้งสองค่า (effective 9pt/9.9pt ตามขอบเขตเดิม)
- [x] W3 เปิดหน้าต่างหลักด้วย showMaximized (ขยายเต็มพื้นที่ทำงาน โดยยังมี title bar และ taskbar ตามปกติ) — เสร็จ 2026-12-17 20:28 +07:00: เทสต์ GUI entry ผ่าน; รอผล native packaged startup ใน W4
- [x] W4 ทดสอบพฤติกรรม sidebar/พื้นที่คืนกลับ/ระดับฟอนต์/สถานะ maximized, checks ทั้งชุด, ภาพยืนยัน, build แยกและอัปเดตอย่างปลอดภัย — เสร็จ 2026-12-17 20:32 +07:00: 524 passed/4 skipped; ruff/guard ผ่าน; ภาพ 16 ภาพ; build 682.3 MB; frozen/installed selftest 0; invalid URI 2; native PID 29344 Responding=True และ Windows IsZoomed=True

ส่งมอบ Workspace controls 20:32 +07:00: แพ็กเกจ dist/workspace-20261217; สำรองโปรแกรมเดิมที่ dist/installed-backup-before-workspace-20261217-2031 (โมเดลอยู่ที่เดิม) ก่อน copy อัปเดตขณะแอปเดิมปิด ตรวจ config hash ก่อน/หลังตรงกัน โมเดล small/medium อยู่ครบ installed exe SHA256 F0BBD09E343C2DA962C2A8C20D55233811A45E5179A485ABF05A39318F25D655 ไม่แก้ provider/API key ไม่เรียก AI จริงใน QA

ปุ่ม sidebar ต้องอยู่นอก sidebar เพื่อให้เปิดกลับได้แม้ซ่อนเมนู; คงธีม Little Paper และข้อมูลผู้ใช้ทั้งหมด แอปที่ยังเปิดอยู่จะไม่ถูกปิดเพื่ออัปเดตโดยพลการ

## รอบ Cute Pastel — ตามคำขอใหม่ 17/12/2026 20:11 +07:00
- [x] C1 ค้นหางานอ้างอิงและกำหนดภาษาภาพ: สมุดบันทึกสีครีมกับสติกเกอร์ peach / mint / butter / periwinkle — เสร็จ 2026-12-17 20:12 +07:00
- [x] C2 ออกแบบ sidebar เป็นแถบสมุด มีตราประจำแอป เมนูสองบรรทัดและไอคอนบนพื้นสีแยกตามหน้า ปรับหน้าเอกสารให้เหมือนกระดาษอ่านจริง — เสร็จ 2026-12-17 20:15 +07:00
- [x] C3 ปรับรายละเอียดทั้งแอป: ปุ่มหลักสีมิ้นต์ ขอบบาง มุมโค้งที่มีลำดับ แท็บและแถบเครื่องมือพาสเทล ตัวอักษรเข้มอ่านชัด — เสร็จ 2026-12-17 20:15 +07:00; pytest 520 passed/4 skipped, ruff ผ่าน, guard 0
- [x] C4 ตรวจภาพจริงจาก offscreen ฟอนต์ปกติ/ใหญ่ รัน checks และ build แยก สำรองก่อนอัปเดต ไม่รบกวนแอปที่กำลังเปิด — เสร็จ 2026-12-17 20:18 +07:00: ภาพ 6 ภาพตรวจแล้ว, build 682.3 MB/frozen selftest 0/invalid URI 2, installed selftest 0; เปิดหน้าต่างจริง PID 34484 Responding=True

ส่งมอบ Little Paper 2026-12-17 20:18 +07:00: ตรวจว่าแอปเดิมปิดแล้วก่อนสำรองไฟล์โปรแกรมที่ dist/installed-backup-before-little-paper-20261217-2018 (ยกเว้นโมเดลที่อยู่ที่เดิม) แล้ว copy อัปเดตโดยไม่ลบ models ค่า config SHA256 ก่อน/หลังตรงกัน โมเดล small/medium อยู่ครบ ไม่แก้ API key/provider; installed exe SHA256 D92D1C46C8910F8DD95A3E50C589A0ED91AACBAFEE5351C487A70740721EF4F8; ยังรอเอกยืนยันความชอบด้านหน้าตา ไม่มี live-provider request ใน QA

แหล่งอ้างอิงที่จะใช้เป็นหลักคิด ไม่คัดลอกหน้าตา: Craft (https://www.craft.do/customize) เรื่องพื้นผิวและสีเอกสาร; Things (https://culturedcode.com/things/) เรื่องพื้นที่ว่างและลำดับคำสั่ง; Amie (https://amie.so/) เรื่องใช้สีแยกหมวดอย่างเป็นมิตร ออกแบบของโปรเจกต์นี้เป็นธีม "Little paper studio" พร้อมรูปตรากระดาษพับ/คลื่นเสียงที่วาดด้วย Qt โดยไม่ใช้ภาพตกแต่งภายนอก

## รอบปรับหน้าตาตามภาพของเอก (17/12/2026)
- [x] P1 ปรับธีม premium: sidebar สีเข้ม พื้นหลังเทาอ่อน การ์ดขาว ไอคอนเส้นคมชัดที่เมนูและปุ่ม — เสร็จ 2026-12-17 20:00 +07:00
- [x] P2 จัดหน้าเอกสารใหม่: ชื่อเอกสารกระชับ แถบคำสั่งหลัก เครื่องมือไอคอนขนาดเล็กพร้อม tooltip ลดพื้นที่เหนือเนื้อหา — เสร็จ 2026-12-17 20:00 +07:00 (เครื่องมือเดิมแสดงครบในแถวเดียว ไม่ต้องซ่อนในเมนู)
- [x] P3 ตรวจภาพที่ font 1.0/1.5, ทดสอบพฤติกรรมเครื่องมือเดิม และรัน checks ที่โปรเจกต์กำหนด — เสร็จ 2026-12-17 20:01 +07:00: 520 passed, 4 skipped; ruff ผ่าน; guard 0; ภาพ docs/screenshots-premium/ ตรวจแล้ว
- [x] P4 build แยก เก็บแพ็กเกจเดิม อัปเดตแอปโดยรักษา config/API key/โมเดล และไม่ปิดงานที่กำลังทำ — เสร็จ 2026-12-17 20:03 +07:00: build/frozen selftest ผ่าน; ตรวจแอปเดิมปิดแล้วจึงอัปเดตแบบ copy ไม่ลบ models; installed selftest 0; เปิดหน้าต่างจริง PID 12796 Responding=True

ผลส่งมอบรอบ Premium UI: แพ็กเกจ dist/premium-20261217/VideoToMarkdownAI (682.3 MB); สำรองไฟล์โปรแกรมก่อนอัปเดตที่ dist/installed-backup-before-premium-20261217-2002 (ยกเว้นโมเดลที่คงอยู่ที่เดิม) ค่า config hash ก่อน/หลังตรงกัน ไม่แก้ API key/provider; โมเดล small/medium อยู่ครบ; installed exe SHA256 5A8441C7E96A5A872BB3ECE51F537D14FB805C1B7705DC1F3E212CF105AEB1D9 เปิดแอปจากตำแหน่งเดิมได้แล้ว ไม่ได้เรียก provider จริงหรืออัดเสียงระหว่าง QA และยังรอเอกยืนยันความพอใจกับ UI

แนวทาง: สี navy/indigo กับการ์ดขาว จัดกลุ่มการอ่านกับการแก้ไขให้ชัด ใช้ไอคอนวาดใน Qt ไม่พึ่งฟอนต์ emoji หรือดาวน์โหลดไฟล์ภายนอก รักษา widget attributes และ dialog ยืนยันเขียนทับเดิม

ผู้รับผิดชอบ: หนูน้อย Codex | ผู้ใช้: เอก | เริ่ม 2026-12-17 (Asia/Bangkok)

## เป้าหมายและข้อจำกัด
ปรับโปรแกรมจาก README.md และ MANUAL.md ให้ใช้ง่าย อ่านชัด และลดงานซ้ำของ UI โดยรักษา local-first, cloud opt-in, Credential Manager, การยืนยันเขียนทับ และไฟล์ต้นฉบับทุกชนิด ไม่เปลี่ยน provider หรือข้อมูลของผู้ใช้ระหว่างทดสอบ

## Task list
- [x] T1 อ่าน README.md และ MANUAL.md ตรวจโค้ดและเทสต์เดิม — เสร็จ 2026-12-17 14:49 +07:00
- [x] T2 แก้ทางเดินหลังนำเข้าให้ไป Queue จริง และปรับเมนู/คำแนะนำภาษาไทยให้ชัด — เสร็จ 2026-12-17 14:52 +07:00
- [x] T3 ปรับ Queue: ค้นหา/กรองสถานะ, สรุปจำนวนงาน, จัดปุ่มหลายแถวให้พอดีจอ, แสดงรายละเอียดเต็มผ่าน tooltip และตารางอ่านอย่างเดียว — เสร็จ 2026-12-17 14:52 +07:00
- [x] T4 ลดการสร้าง widget ซ้ำใน Queue, รักษางานที่เลือกด้วย job_id และตำแหน่งเลื่อนหลัง refresh, ไม่เลือกผิดงานเมื่อรายการเปลี่ยน — เสร็จ 2026-12-17 14:52 +07:00
- [x] T5 ปรับหน้ารับไฟล์เป็นการ์ดขั้นตอน มีรายการไฟล์ที่เลือกและล้างรายการได้ พร้อมสถานะว่างที่บอกวิธีเริ่ม — เสร็จ 2026-12-17 14:52 +07:00
- [x] T6 เพิ่ม regression tests เฉพาะพฤติกรรมที่เปลี่ยน รัน pytest ทั้งชุด + ruff + encoding guard และถ่ายภาพ offscreen ตรวจ layout — เสร็จ 2026-12-17 15:07 +07:00: 523 passed, 1 skipped; ruff ผ่าน; guard 0; ภาพ 6 ภาพ
- [x] T7 ปรับ MANUAL/README/CHANGELOG/TASK_STATUS/TEST_REPORT พร้อมผลวิเคราะห์และหลักฐานจริง — เสร็จ 2026-12-17 15:07 +07:00: docs/UI_REVIEW_2026-12-17.md และภาพ/metrics; สถานะ build จะอัปเดตตามผลจริง
- [x] T8 build เวอร์ชันใหม่โดยเก็บ build เดิมไว้ ตรวจ selftest; ตรวจการติดตั้งที่ปลอดภัย รักษาโมเดล/ข้อมูล/งานที่กำลังทำ และรายงานขอบเขตที่ทดสอบจริง — เสร็จ 2026-12-17 15:13 +07:00: build 682.3 MB, selftest 0, invalid URI 2, install/selftest 0, small/medium model.bin SHA256 ตรงกัน; GUI แบบซ่อนยังยืนยันหน้าต่างไม่ได้ ไม่อ้าง owner acceptance
- [x] T9 แก้ dependency PyAV 19 ไม่เข้ากับ faster-whisper 1.2.1: กำหนด av>=16.1,<19 ใช้ 16.1.0 ตาม requirements.lock และรัน real STT tests ผ่าน 3 เคส — เสร็จ 2026-12-17 15:00 +07:00

## ผลวิเคราะห์เริ่มต้น
1. MainWindow._on_job_enqueued ใช้เลขหน้า 1 แบบตายตัว แต่หน้า 1 ปัจจุบันคือ Record ทำให้นำเข้าแล้วไปผิดหน้า
2. Queue.refresh สร้างทุก cell/progress bar ใหม่ทุก 2 วินาที แม้ข้อมูลเดิม และอ้างงานจากเลขแถวซึ่งอาจเปลี่ยนเมื่อเพิ่มงาน
3. Queue มี 8 ปุ่มในแถวเดียวและคอลัมน์กว้างรวมมากกว่าพื้นที่หน้าต่างเริ่มต้น ขาดเครื่องมือค้นหาและกรอง
4. Import แสดงไฟล์เพียง label ไม่เห็นรายการที่เลือกชัดเจน
5. Preview มี render debounce อยู่แล้ว จึงไม่เพิ่มกลไกซ้ำ
6. README มีจำนวนเทสต์และเลขบั๊กเก่า ต้องใช้ผลรันทดสอบปัจจุบันยืนยัน

## บันทึกความคืบหน้า
- เริ่มต้น: PowerShell ใน sandbox และ node_repl เปิดไม่สำเร็จ (CreateProcessWithLogonW 1920); อ่านไฟล์ได้ด้วย exec_command แบบยกระดับแล้ว
- 2026-12-17 14:55 +07:00: พบ .venv เดิมอ้าง Python 3.13 ของ C:\Users\user ซึ่งไม่มีบนเครื่องนี้ สร้าง environment แยกที่ .venv/runtime312 (Python 3.12.3) และกำลังติดตั้ง dependencies ไม่แก้ environment เก่า
- 2026-12-17 14:55 +07:00: เพิ่มการจัดเครื่องมือ Preview เป็นหลายแถวและปรับสีปุ่มหลัก/ข้อความรองให้เข้มอ่านชัด คงสีพาสเทล; เพิ่ม scripts/review_ui.py สำหรับภาพและ benchmark แบบแยกข้อมูล
- 2026-12-17 14:55 +07:00: เพิ่มตัวเลือก PythonExe/BuildTag ให้ build_windows.ps1 เพื่อสร้างแพ็กเกจใหม่แยกจาก dist เดิม พร้อมตรวจขอบเขตก่อนล้างไดเรกทอรี build
- 2026-12-17 15:00 +07:00: ชุดทดสอบรอบแรก 518 passed, 1 skipped, 3 failed (PyAV 19 metadata_errors); ตรวจ upstream แล้วจำกัดเวอร์ชันและ real STT ผ่าน 3/3 โดยไม่เปลี่ยนโค้ด engine
- 2026-12-17 15:00 +07:00: ภาพ offscreen ครั้งแรกไม่มีฟอนต์ (font database ว่าง ทำให้เป็นสี่เหลี่ยม) แก้เฉพาะสคริปต์ QA ให้โหลดฟอนต์ Windows จริง; ตรวจภาพใหม่แล้ว ปกติและ font 1.5 ใช้ความกว้าง 1200 ได้
- 2026-12-17 15:07 +07:00: ชุดทดสอบสุดท้าย 523 passed, 1 skipped in 80.23s; skip ยืนยันด้วย -rs ว่าเครื่องมี player จริง จึงจำลองเส้นทางไม่มี player ไม่ได้; benchmark ขณะไม่ได้รัน pytest: 36.73 → 2.73 ms และ progress bars สร้างซ้ำ 3000 → 0
- 2026-12-17 15:13 +07:00: แพ็กเกจใหม่ dist/ui-20261217/VideoToMarkdownAI (682.3 MB) เก็บ dist/VideoToMarkdownAI เดิมไว้ ติดตั้งใหม่ที่ C:\Users\saraw\AppData\Local\Programs\VideoToMarkdownAI (ตรวจแล้วไม่มีการติดตั้งเก่าหรือโปรเซสก่อนเริ่ม) ลงทะเบียน protocol/shortcut ผ่าน คัดลอกโมเดลทั้งสองและเทียบ hash ผ่าน
- 2026-12-17 15:13 +07:00: installed selftest rc=0; exe SHA256 4D0D67ECCA3B00DA25FC0FCF35D7DA57ABACF7F7D50152336653721620FEED14
- 2026-12-17 15:13 +07:00: native GUI smoke ผ่านโปรไฟล์จำลอง output-program/installed-ui-smoke ใช้ WindowStyle Hidden: โปรเซส Responding=True แต่ MainWindowTitle ว่าง จึงไม่ยืนยันหน้าต่างสำเร็จ ปิดโปรเซส QA ที่สร้างเองแล้ว (ต้อง terminate หลัง CloseMainWindow ไม่สำเร็จ) DB จำลองถูกสร้างและ log ไม่มี error; ไม่มี QA process ค้าง ไม่มี config.json ของโปรไฟล์จริงถูกสร้างหรือเขียนทับ

## ขอบเขตที่ยังรอผู้ใช้ลอง
- เปิดจาก Start Menu: Video to Markdown AI (หรือ exe ที่ติดตั้ง) ตรวจหน้าตาใหม่และ flow นำเข้า → คิว → เอกสาร ด้วย provider ของเอก
- ครั้งแรกบนบัญชี Windows นี้ยังมี Setup Wizard เพราะไม่ได้ย้าย config/API key จากบัญชีเก่าโดยพลการ
- ยังไม่มี live-provider หรือ owner runtime acceptance ในรอบปรับ UI นี้ ไม่ได้ปรับพารามิเตอร์โมเดล/คุณภาพเสียงจากข้อมูลผู้ใช้

## Prompt สำหรับ AI ทำต่อ (คัดลอกได้)
อ่าน plan.md, README.md, MANUAL.md และสถานะปัจจุบันก่อนแก้ไข ทำ Task ที่ยังไม่ติ๊กทีละข้อ รักษาไฟล์ผู้ใช้/provider/โมเดลเดิม ใช้ข้อมูลสังเคราะห์และ LOCALAPPDATA แยกในการทดสอบ ห้ามยิง provider จริงเพื่อเทสต์ UI สีอยู่ที่ app/ui/theme.py และคง attribute widget เดิม เมื่อเสร็จแต่ละ Task ให้อัปเดต plan.md พร้อมวันเวลา Asia/Bangkok และหลักฐาน ห้ามลบ plan.md ห้ามอ้าง owner acceptance จาก offscreen tests; สรุปไทย เรียกผู้ใช้ว่าเอก และเรียกตัวเองว่าหนูน้อย Codex
