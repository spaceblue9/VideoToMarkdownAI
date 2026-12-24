# แผนปรับปรุง Video to Markdown AI

## บันทึกและส่ง GitHub — 2026-12-24

- [x] GREL1 ตรวจ diff/staged files, secrets และไฟล์ส่วนตัว ไม่เพิ่ม build/dist/config/License/private key; ยืนยัน checks ล่าสุดและ remote — เสร็จ 2026-12-24 14:36 +07:00; 39 ไฟล์ไม่มี secret/token/device request/Installer binary; staged diff check ผ่าน, ruff/encoding ผ่าน; full tests ล่าสุด 611 passed/4 skipped; fetch แล้ว HEAD ตรง origin/main ที่ 18ef4e6
- [x] GREL2 commit ระบบ License, Owner/Customer UI, เครื่องมือ Manager, ตัวติดตั้ง/QA และคู่มือ — เสร็จ 2026-12-24 14:37 +07:00; local commit e2fd549de54f68903970e694b4ab7ae8be86985d, 39 files/1926 insertions/7 deletions
- [ ] GREL3 push main ไป origin และตรวจ remote HEAD/working tree พร้อมบันทึกผล — BLOCKED 2026-12-24 14:42 +07:00; git push ตอบ Invalid username or token / Authentication failed; GitHub connector อ่าน repo ได้แต่ create_tree ถูก 403 Resource not accessible by integration จึงยังไม่มี commit ใหม่นี้บน remote

เอกยืนยัน "ได้แล้วครับ" และสั่ง commit/push วันที่ 2026-12-24 14:35 +07:00 โดยไม่ได้ระบุรายการทดสอบผู้ใช้เพิ่มเติม เก็บผล QA รายละเอียดเดิมไว้ตามจริง

Prompt ต่อ: GREL1–GREL2 เสร็จแล้ว GREL3 รอเอกยืนยันตัวตน GitHub ใหม่ผ่าน git credential-manager github login --browser --username spaceblue9 --force (ไม่ส่ง token ในแชต) แล้ว fetch/ตรวจ remote ใหม่และ git push origin main ปกติ ไม่ force; commit หลัก e2fd549 เก็บ source License/Installer ครบและมี docs commit บันทึกสถานะตามหลัง ต้องตรวจ local HEAD ตรง remote refs/heads/main หลัง push สำเร็จ ห้าม stage private key, License จริง หรือ dist/build/output-program; payload ชั่วคราวสำหรับการส่งผ่าน connector อยู่ output-program/git-publish.json และไม่ได้เข้า Git ไม่มี remote commit ใหม่จากการลอง connector เพราะถูก 403

## Customer installer ด้วยกุญแจจริงของเอก — 2026-12-24

- [x] CREL1 ตรวจ public.pem ที่เอกระบุว่าเป็น Ed25519 public key และบันทึก fingerprint; อ่านเฉพาะ public key ไม่เปิด private key — เสร็จ 2026-12-24 14:22 +07:00; 113 bytes, SPKI SHA256 91BEDF348E4BF56F3FBF8B5CA90152A4B29E1BD2EF0B5BB3B0F8DC981EFD8F05; PEM SHA256 5BE96B54F6E7820634F1553D36B53FE2A1C15F52F49907B584D8FDCE831482B6
- [x] CREL2 build -Customer รุ่น 0.1.1 ด้วยกุญแจจริง แยก tag/โฟลเดอร์จาก Owner และ customer-qa; ตรวจ baked key ตรงไฟล์ที่ได้รับและไม่มีโมดูล Owner Manager — เสร็จ 2026-12-24 14:24 +07:00; frozen selftest rc=0/invalid URI rc=2; อ่าน entry ใน executable ยืนยัน customer bootstrap และ PEM ตรงต้นฉบับ; PYZ ไม่มี scripts.license_owner; payload SHA256 807010E68DA27913984B9E794C2B37C7AE21B5172B9EEBE6041C64DB99D1A28C
- [x] CREL3 สร้างตัวติดตั้ง Customer และตรวจติดตั้ง/อัปเกรด/ถอนแบบแยกพื้นที่; ไม่มี License ต้อง locked, ขอรหัสเครื่องได้, CLI งานใหม่ถูกบล็อก, รหัสจากกุญแจอื่นเปิดใช้ไม่ได้; ไม่ออก License จริงแทนเอก — เสร็จ 2026-12-24 14:27 +07:00; ทั้งหมดผ่าน รวม wrong-issuer แล้ว license store ไม่เปลี่ยน; installed selftest ผ่าน; config/License/registry/protocol จริงตรงเดิม หลักฐาน output-program/installer-qa-customer-release-20261224-customer/result.json
- [x] CREL4 ตรวจ native Windows หน้าลูกค้า/อ่านเอกสารเดิม, SHA256 และเอกสารส่งมอบ; ไม่ติดตั้งทับ Owner หรือแก้ข้อมูลจริง ไม่แจก Manager/private key ไปกับลูกค้า — เสร็จ 2026-12-24 14:28 +07:00; native dialog แสดงเปิดใช้ 365 วัน ปุ่มขอรหัส/activate มีให้ใช้; ปิดเข้า Documents ได้ editor readonly และ copy/export ยังอยู่; QA exit 0; full tests 611 passed/4 skipped in 71.58s, ruff/encoding ผ่าน

Prompt ต่อ: CREL1–CREL4 เสร็จแล้ว รุ่นลูกค้าจริง 0.1.1 อยู่ dist/installers-customer-release-20261224/VideoToMarkdownAI-Setup-0.1.1-customer-release-20261224.exe ใช้ D:/LicenseKeys/VideoToMarkdownAI/public.pem ที่เอกให้และตรวจ baked key ตรงแล้ว ดู docs/CUSTOMER_QUICKSTART.md, output-program/customer-release-20261224-package-verification.json และ output-program/installer-qa-customer-release-20261224-customer/result.json ห้ามเปิด private key ไม่เคยออก/activate License จริงใน QA; เอกใช้ Manager เลือกกุญแจคู่เดิมเพื่อออกรหัสจาก VMD1 ของลูกค้า หากทดสอบบนเครื่อง Owner ให้เลือกโฟลเดอร์ Customer อื่น ยังไม่ได้ติดตั้งทับ Owner หรือแก้ข้อมูลจริง ถ้า build ใหม่ใช้ Python .venv/runtime312/Scripts/python.exe และ tag ใหม่ รักษา package เก่าทั้งหมด

ส่งมอบ Customer 0.1.1 — 2026-12-24 14:28 +07:00: Setup 249,778,067 bytes SHA256 87F6AD4F2DC1D46FD73BFB2AD28A18744AFE3AAE4248335CE09E002C78C93174; public SPKI SHA256 91BEDF348E4BF56F3FBF8B5CA90152A4B29E1BD2EF0B5BB3B0F8DC981EFD8F05; ไม่มี private key/Manager ใน payload ไม่รวมโมเดล STT ก้อนใหญ่; ยังไม่ได้ทดสอบ activate ด้วย License ที่ออกจากกุญแจจริงหรือบน Windows เครื่องใหม่; positive/expired/renewal ใช้กุญแจจำลองใน suite

## แก้หน้าสิทธิ์ของรุ่น Owner — 2026-12-24

- [x] OUI1 ยืนยันสาเหตุ: Owner ไม่สร้างรหัสเครื่องตามนโยบาย แต่ dialog แสดงขั้นตอนลูกค้าและจับ error เป็น Windows/profile ผิดบริบท — เสร็จ 2026-12-24 10:27 +07:00; service.request_code() ปฏิเสธ development อย่างตั้งใจ ตัว dialog ไม่ตรวจ edition
- [x] OUI2 แยกหน้าจอ Owner/Customer/ตัวติดตั้งไม่พร้อม ซ่อนฟอร์มเปิดใช้ของ Owner แสดงวิธีใช้ Manager และให้ปุ่มสถานะหลักบอกรุ่นชัด — เสร็จ 2026-12-24 10:27 +07:00; Owner แสดงพร้อมใช้งาน/ไม่มีวันหมดอายุ ไม่มีขั้นตอนลูกค้า 365 วันใน status; keyless ไม่เปิดฟอร์ม; version 0.1.1
- [x] OUI3 regression กดขอรหัสใน Owner ไม่เรียก backend/clipboard/error; Customer ยังสร้างรหัสและเปิดใช้ได้; full checks — เสร็จ 2026-12-24 10:28 +07:00; Licensing 29 เคส, full 611 passed/4 skipped in 75.87s; ruff และ encoding ผ่าน
- [x] OUI4 build และสร้างตัวติดตั้งโปรแกรมหลักฉบับแก้ใหม่ ทดสอบแพ็กเกจ/installer แยกโปรไฟล์ รักษาข้อมูลและตัวติดตั้งเดิม ไม่แก้ Manager ที่ทำงานได้อยู่แล้ว — เสร็จ 2026-12-24 10:31 +07:00; build selftest 0/invalid URI 2; native Windows คลิกปุ่ม Owner เห็นหน้าใช้งานทันที ไม่มีฟอร์มลูกค้า ปิดกลับได้ และออก QA rc=0; installer install/upgrade/uninstall/data retention ผ่าน

Prompt ต่อ: OUI1–OUI4 เสร็จแล้ว เวอร์ชัน 0.1.1 แก้ UI Owner ที่เคยแสดงปุ่มลูกค้าโดยผิดบริบท ดู app/ui/license_dialog.py และผล full tests 611 passed/4 skipped ตัวติดตั้งล่าสุด dist/installers-owner-ui-fix-20261224/VideoToMarkdownAI-Owner-Setup-0.1.1-owner-ui-fix-20261224.exe; QA output-program/installer-qa-owner-ui-fix-20261224-owner/result.json ผ่านแล้ว Manager 0.1.0 เดิมใช้ต่อได้ อย่าปลดล็อก Customer หรือสร้างกุญแจจริงแทนเอก ใช้ Python .venv/runtime312/Scripts/python.exe และ tag ใหม่ ไม่ติดตั้งทับแอปที่เอกกำลังเปิด

ส่งมอบ Owner UI 0.1.1 — 2026-12-24 10:31 +07:00: Setup 249,777,319 bytes SHA256 E19186787968AB959732488F41E522AF937EE2AC4E59301FC5F200EF9794BE9E; ใช้ payload dist/owner-ui-fix-20261224; ทดสอบ native ในโปรไฟล์ชั่วคราว ไม่แตะ config/License/protocol จริง ไม่มี private key ใหม่ และไม่เรียก AI จริง

## Package installer — 2026-12-24

- [x] PKG1 ตรวจ build/เครื่องมือ installer และระบุรุ่นให้ชัด: เอกยืนยันแยกตัวติดตั้งโปรแกรมใช้งานกับ Manager เป็น 2 ไฟล์ ใช้ Owner dev สำหรับเอก; Customer ต้อง public key จริง ห้ามใช้ customer-qa — เสร็จ 2026-12-24 10:12 +07:00; พบ Inno Setup 6 พร้อม Thai.isl
- [x] PKG2 สร้าง Inno Setup แบบติดตั้งต่อผู้ใช้ ไม่ต้อง admin พร้อม shortcut/uninstall และรักษา config, License, output และโมเดลเดิม — เสร็จ 2026-12-24 10:12 +07:00; แยก AppId/โฟลเดอร์ Owner กับ Manager ไม่มี wildcard ลบข้อมูล; uninstall ล้าง protocol เฉพาะ command ที่ชี้ exe ของตัวเอง
- [x] PKG3 ทำสคริปต์สร้าง installer ซ้ำได้ แยกชื่อรุ่น/โฟลเดอร์ output ไม่ทับแพ็กเกจเก่า ไม่รวมกุญแจส่วนตัว — เสร็จ 2026-12-24 10:18 +07:00; scripts/build_installer.ps1 + installer_package.py; ปฏิเสธ customer-qa, private key ปะปน และการใช้ Owner payload เป็น Customer ผ่าน
- [x] PKG4 compile Setup.exe จริง ตรวจติดตั้ง/อัปเกรด/ถอนแบบแยกพื้นที่ QA และไม่แก้ protocol/shortcut/config ของเอก พร้อม SHA256/คู่มือ/ผลทดสอบ — เสร็จ 2026-12-24 10:18 +07:00; ทั้ง Owner และ Manager v2 ผ่าน install/hash match/upgrade/uninstall/data retention และปฏิเสธคนละ edition ก่อน copy; Owner installed selftest ผ่าน ผล output-program/installer-qa-20261224-v2-{owner,manager}/result.json

Prompt ต่อ: PKG1–PKG4 เสร็จแล้ว อ่าน docs/INSTALLER.md และ docs/LICENSING.md ก่อน ตัวติดตั้งล่าสุด 2 ไฟล์แยกอยู่ dist/installers-20261224-v2/ ใช้ Owner dev dist/owner-dev-20261224 และ License Manager dist/license-owner-20261224-v2 เป็น payload; ทดสอบด้วย scripts/qa_installer_package.py ผ่านทั้งสองไฟล์โดยไม่แก้ข้อมูล/registry ของเอก ไม่ได้ติดตั้งทับโปรแกรมจริง หากต้อง build ใหม่ใช้ scripts/build_installer.ps1 และ tag ใหม่ ห้ามส่ง customer-qa เป็นรุ่นขาย รุ่นลูกค้ายังต้อง public.pem จริงของเอก ใช้ Inno Setup C:/Program Files (x86)/Inno Setup 6/ISCC.exe และ Python .venv/runtime312/Scripts/python.exe

ส่งมอบ Package 2026-12-24 10:18 +07:00: Owner Setup 249,776,140 bytes SHA256 87115E3C70BAF4C3441648A4215E73EB7C81B5F3222A884DB70E4C9DBEE4AFC0; Manager Setup 41,946,319 bytes SHA256 A268A5AFE8B58EEAF26B9AC44A4E3FF068E1A52DE5E30B6FDE938F24B6DED652; default main app folderเดิมเพื่อใช้โมเดล medium/small ต่อ ไม่รวมโมเดลใหญ่ใน Setup ไม่สร้างกุญแจจริง ไม่ติดตั้งบนเครื่องลูกค้าใหม่หรือทดสอบ protocol/shortcut จริงใน QA; คู่มือ docs/INSTALLER.md

## License แบบ Project Blueprint — 2026-12-24
เอกยืนยัน: ออฟไลน์ 365 วัน ผูกเครื่อง/โปรไฟล์ หมดอายุยังอ่านงานเดิมได้ ใช้ product/key/prefix ของ VideoToMarkdownAI แยกจาก Blueprint
- [x] LIC1 core: Ed25519 ผ่าน cryptography, claims เข้มงวด, เริ่ม/หมดอายุ/ต่ออายุ, DPAPI ผูก Windows user และโฟลเดอร์โปรไฟล์, atomic write ไม่แตะ config/API key — เสร็จ 2026-12-24 09:53 +07:00; ทดสอบ Windows DPAPI และกติกาสิทธิ์ด้วยกุญแจจำลอง
- [x] LIC2 หน้าจอสิทธิ์ลูกค้า: คัดลอกรหัสเครื่อง วางรหัสเปิดใช้ ดูสถานะ/หมดอายุ; ไม่มี private key ในแอปลูกค้า — เสร็จ 2026-12-24 09:53 +07:00; Qt dialog activation/reload ผ่าน
- [x] LIC3 เจ้าของ: เครื่องมือแยกสร้างกุญแจเข้ารหัสนอก repo ออกรหัส/ต่ออายุพร้อมตรวจสรุปก่อนยืนยัน ไม่สร้างกุญแจจริงแทนเจ้าของ — เสร็จ 2026-12-24 09:53 +07:00; build เครื่องมือแยกผ่าน ทดสอบ encrypted PEM/DPAPI ด้วยกุญแจจำลองเท่านั้น
- [x] LIC4 บังคับสิทธิ์ใน pipeline/CLI/Queue/Record/AI test ไม่ใช่ซ่อนปุ่มอย่างเดียว; expired อ่าน/คัดลอก/export งานเดิมได้ ไม่ลบข้อมูล — เสร็จ 2026-12-24 09:53 +07:00; ทดสอบ 24 เคสรวม provider จริง 4 แบบถูกบล็อกก่อน transport และ Queue ไม่แตะงานเดิม
- [x] LIC5 build แยก Owner development / Customer (ต้อง public key) ฝังค่าใน executable ไม่รับ runtime env/config เพื่อปลดล็อก; frozen ที่ bootstrap หายต้อง locked — เสร็จ 2026-12-24 10:03 +07:00; frozen customer QA ผ่าน locked/activate/reload/expired/renew/copied-profile และ inventory ไม่มี scripts.license_owner; owner-dev selftest ผ่าน
- [x] LIC6 unit/integration/native Windows DPAPI + GUI; เอกสารและ build ตรวจด้วย synthetic key/profile; ไม่ติดตั้งรุ่นที่ล็อกแอปเจ้าของก่อนมีรหัสจริง — เสร็จ 2026-12-24 10:03 +07:00; 608 passed/4 skipped in 102.03s, ruff/encoding ผ่าน; native Windows owner GUI และ customer activation → main window → document editor readonly ผ่าน; ปิด process QA และลบ temp profiles แล้ว

อ้างอิงที่อ่านจริง: D:/AI-Bootstrapper-Desktop/documents/license.md, desktop/core/license.ts, desktop/shared/license-contract.ts และ scripts/blueprint-license-owner.mjs; เก็บ public key ในแอปลูกค้าเท่านั้น แยกไฟล์ license จากข้อมูลงาน เวลาระบบออฟไลน์ไม่ใช่ trusted time จึงไม่มี remote revoke/การควบคุมจำนวนเครื่องแบบ server

Prompt ทำงานต่อ (ไม่สร้างกุญแจจริงแทนเจ้าของ):
```text
อ่าน plan.md ส่วน License และ docs/LICENSING.md ก่อน โค้ดและ QA LIC1–LIC6 เสร็จแล้ว ดู docs/TEST_REPORT.md และ output-program/customer-qa-20261224-v2/result.json ใช้ Python .venv/runtime312/Scripts/python.exe ห้ามแตะ config/API key/output/License จริง ห้ามติดตั้ง customer-qa ทับแอปเจ้าของ สำหรับรุ่นแจกขายรอเอกสร้างกุญแจเองผ่าน dist/license-owner-20261224-v2/VideoToMarkdownAI-LicenseManager/VideoToMarkdownAI-LicenseManager.exe แล้ว build -Customer ด้วย public.pem ของเอกและ tag ใหม่เท่านั้น ไม่ใส่ private key ใน repo หรือ bundle รุ่นทดลองสำหรับเจ้าของอยู่ dist/owner-dev-20261224/VideoToMarkdownAI โปรแกรมติดตั้งเดิมยังไม่ถูกอัปเดต งานนี้ยังไม่ได้ commit/push
```

ส่งมอบ License 2026-12-24 10:03 +07:00: คู่มือ docs/LICENSING.md; Owner Manager dist/license-owner-20261224-v2 (SHA256 exe 2B026861D3E635F5C46E3C3FACFA82DE3D4DCC6B36888608894DE0B21DFAA065); Owner dev dist/owner-dev-20261224 (SHA256 exe 0B0CA4CEAA76FF23A45022BAD53EA02B172CD41A7112FD2E216847410D351E7F); customer-qa-20261224-v2 เป็นกุญแจจำลองห้ามแจกจริง ไม่สร้างกุญแจขายจริง ไม่ติดตั้งทับแอปเดิม ไม่เรียก provider หรือสื่อจริงระหว่าง QA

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
