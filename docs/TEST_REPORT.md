# TEST_REPORT — ผลการทดสอบจริง

## Customer release กุญแจจริงของเอก — 2026-12-24 14:28 +07:00

- ใช้เฉพาะ D:/LicenseKeys/VideoToMarkdownAI/public.pem; Ed25519 SPKI SHA256 91BEDF348E4BF56F3FBF8B5CA90152A4B29E1BD2EF0B5BB3B0F8DC981EFD8F05; อ่าน entry ใน executable ยืนยัน public key ตรงต้นฉบับและ configure customer; PYZ ไม่มี Owner Manager ไม่เปิด private key
- Setup: dist/installers-customer-release-20261224/VideoToMarkdownAI-Setup-0.1.1-customer-release-20261224.exe, 249,778,067 bytes, SHA256 87F6AD4F2DC1D46FD73BFB2AD28A18744AFE3AAE4248335CE09E002C78C93174; พร้อม .sha256, SHA256SUMS.txt, release-info.json และ CUSTOMER-README-TH.md
- Frozen selftest rc=0, invalid URI rc=2; installed Customer เริ่ม locked, ขอ VMD1 ได้, CLI ไม่มีสิทธิ์ปฏิเสธก่อนสร้าง DB; wrong issuer ที่เซ็นด้วยกุญแจจำลองถูกปฏิเสธโดย profile เดิมไม่เปลี่ยนและยัง locked
- Installer QA ผ่านต่าง edition block/install/hash match/upgrade/uninstall; config, License, model, note, output, owner-key sentinel จำลองยังอยู่; config/License/registry/protocol ของเอกไม่เปลี่ยน; ไม่ติดตั้งทับ Owner
- Native Windows จาก payload จริง: activation dialog 365 วันพร้อมปุ่มขอรหัส/activate; ปิดเข้า Documents ได้ editor readonly copy/export มีให้ใช้ ออกจาก QA rc=0; ไม่มีการใช้ clipboard/request จริงใน native UI; ลบ profiles/request/wrong-issuer token ชั่วคราวแล้ว
- Full tests 611 passed/4 skipped in 71.58s, ruff ผ่าน, encoding guard 0; หลักฐาน output-program/customer-release-20261224-package-verification.json และ output-program/installer-qa-customer-release-20261224-customer/result.json
- ขอบเขต: ยังไม่ได้ออกหรือ activate License จริงด้วยกุญแจของเอก ไม่เปิด private key; positive activation/expired/renewal ผ่านกุญแจจำลองใน suite; QA /QA=1 ข้าม registry/shortcut/protocol integration จริง และยังไม่ได้ทดสอบ Windows เครื่องใหม่ โมเดล STT ก้อนใหญ่ไม่รวมใน Setup คู่มือ docs/CUSTOMER_QUICKSTART.md


## Owner License UI 0.1.1 — 2026-12-24 10:31 +07:00

- สาเหตุภาพเอก: Owner ถูกนโยบายปฏิเสธ request_code() แต่ dialog ยังแสดงปุ่มและขั้นตอนลูกค้า แล้วรายงานเป็น Windows/profile ผิดบริบท
- แก้แยก Owner/Customer/keyless: Owner แสดงพร้อมใช้งาน/ไม่ต้องเปิดใช้/ไม่มีวันหมดอายุ ซ่อนและ disable ฟอร์มลูกค้า มีคำอธิบายการใช้ Manager; header บอกรุ่น Owner; keyless ไม่เสนอปุ่มที่ใช้ไม่ได้; Customer ยังสร้างรหัสและ activate ได้
- tests: Licensing 29 เคส; full 611 passed/4 skipped in 75.87s; ruff ผ่าน; encoding guard 0; Owner/keyless เรียก handler ตรงก็ไม่แตะ service/clipboard หรือแสดง warning และไม่สร้าง license.json
- native Windows จาก frozen build: ปุ่มรุ่นเจ้าของพร้อมใช้งานเปิด dialog ที่มีเฉพาะข้อมูล Owner กับปุ่มกลับ ไม่มี form/ปุ่มขอรหัส กลับหน้าหลักและออกโปรแกรม rc=0 ใช้โปรไฟล์ชั่วคราว; ไม่ใช้ภาพ offscreen แทนหลักฐานนี้
- ตัวติดตั้งล่าสุด dist/installers-owner-ui-fix-20261224/VideoToMarkdownAI-Owner-Setup-0.1.1-owner-ui-fix-20261224.exe (249,777,319 bytes; SHA256 E19186787968AB959732488F41E522AF937EE2AC4E59301FC5F200EF9794BE9E); build selftest 0 และ invalid URI 2
- installer QA: ปฏิเสธต่าง edition ก่อน copy, install/hash match/upgrade/uninstall/data retention ผ่าน; installed selftest และ Owner mode ผ่าน; config/License/registry/protocol ของเอกตรงเดิม ผล output-program/installer-qa-owner-ui-fix-20261224-owner/result.json; ไม่ได้อัปเดตแอปจริงของเอก Manager เดิมไม่มีการเปลี่ยน


## ตัวติดตั้งแยกโปรแกรมหลักและ Manager — 2026-12-24 10:18 +07:00

- ส่งมอบ dist/installers-20261224-v2/ เป็น 2 Setup.exe: โปรแกรมหลัก Owner (249,776,140 bytes) และ License Manager (41,946,319 bytes) พร้อม .sha256 และ SHA256SUMS.txt; payload เดียวกับ License QA ที่ผ่านก่อนหน้า
- Inno Setup ต่อผู้ใช้ ไม่ต้อง admin มีภาษาไทย/อังกฤษ, shortcut และ uninstaller; โปรแกรมหลัก default folder เดิมเพื่อใช้โมเดล STT เดิมต่อ Manager อยู่คนละโฟลเดอร์ ไม่มีการรวม private key หรือ config/License จริง
- QA v2 ทั้งคู่: ติดตั้ง → hash exe ตรงต้นฉบับ → จำลองไฟล์ exe เก่าแล้วอัปเกรด → ถอน ผ่านทั้งหมด; config, License, model, note, output และ owner-key sentinel จำลองคงเดิม; คนละ edition ถูกบล็อกก่อน copy; Owner installed --selftest/--license-status ผ่าน
- guard ตรวจแพ็กเกจ: ปฏิเสธ customer-qa, private key ใน payload และ Owner ที่พยายามแพ็กเป็น Customer ผ่าน; ruff/encoding ผ่าน
- หลักฐาน output-program/installer-qa-20261224-v2-owner/result.json และ ...-manager/result.json; QA ใช้ /QA=1 ไม่สร้าง shortcut/Apps entry/protocol บนเครื่องจริง ตรวจ registry/config/License เอกก่อน/หลังตรงกัน และลบพื้นที่ชั่วคราวแล้ว ไม่ได้ทดสอบ shortcut/protocol จริงหรือ Windows เครื่องใหม่ ไม่ได้ติดตั้งทับแอปที่เอกใช้อยู่ คู่มือ docs/INSTALLER.md


## License ออฟไลน์ 365 วัน — 2026-12-24 10:03 +07:00

- ระบบแยกผลิตภัณฑ์ VMD1/VML1, Ed25519 ผ่าน cryptography; DPAPI ผูก Windows user/ที่อยู่โปรไฟล์, atomic write; มีหน้าจอเปิดใช้/ต่ออายุ และ Owner License Manager แยก
- หมดอายุยังอ่าน/ค้นหา/คัดลอก/export และดูวิดีโอจากเอกสารเดิมได้ บล็อกเริ่มงานใหม่ใน UI, Queue, CLI, pipeline, Recorder และ provider.generate; ไม่ลบข้อมูลเดิม
- checks ล่าสุด: 608 passed, 4 skipped in 102.03s; ruff ผ่าน; encoding guard 0; isolated fixtures ไม่ใช้ provider/วิดีโอจริง
- frozen customer QA: locked เริ่มต้น, CLI ปฏิเสธก่อนสร้าง DB, activate/reload active, copied profile locked, expired, renewal เก็บวันคงเหลือและเพิ่ม 365 วัน; ตรวจ archive ไม่มี scripts.license_owner; profiles/token ชั่วคราวถูกลบ ผล output-program/customer-qa-20261224-v2/result.json
- build: dist/license-owner-20261224-v2, dist/owner-dev-20261224, dist/customer-qa-20261224-v2; app selftest rc=0 + invalid URI rc=2 ทั้ง owner-dev/customer QA ไม่มีโมเดล STT ใน bundle ใช้การ resolve/cache ตามเดิม
- native Windows: Owner Manager แสดงไทยได้; frozen customer เปิด activation dialog แล้วปิดเพื่อเข้าหน้าหลัก maximized ได้ ปุ่มสิทธิ์อยู่ด้านบน หน้า Documents เปิดได้ ช่อง Markdown เป็น readonly; ปิดแอป QA ด้วย rc=0
- ปรับ CLI ตรวจสิทธิ์ก่อน import pipeline และกำหนด UTF-8 ให้ devnull ใน windowed entry หลัง QA รุ่นแรก timeout; รอบ v2 ผ่าน ไม่มีการใช้ผลรุ่นแรกแทนผลล่าสุด
- ขอบเขต: ยังไม่สร้างกุญแจขายจริง/ออกสิทธิ์จริง ไม่ติดตั้งทับแอปเดิม ไม่ทดสอบเครื่องลูกค้าใหม่หรือ live-provider; offline ใช้เวลา OS ไม่มี remote revoke/seat server; คู่มือ docs/LICENSING.md

## #60 TikTok — feasibility + ดาวน์โหลดจริง + suite (2026-12-21 +07:00)

- Feasibility probe (ก่อนเขียนโค้ด): direct TikTok = **connection reset** (เครือข่ายมหาวิทยาลัยบล็อก TikTok); ผ่าน proxy `muproxy-basic.mahidol:8080` = extraction สำเร็จ 3/3 รูปแบบ URL (เต็ม `@user/video/ID`, ลิงก์ย่อ `vm.tiktok.com/...`, path `/t/...`); YouTube ทำงานได้ทั้ง direct และผ่าน proxy
- กลไก proxy ในแอป: เปิดจาก Explorer = ไม่มี proxy env vars → yt-dlp อ่าน WinINET registry เอง (`ProxyEnable=1` → proxy มหาวิทยาลัย) → TikTok ใช้งานได้โดยไม่ต้องแก้โค้ด proxy; #58 (`trust_env=False`) เป็นของ httpx provider client เท่านั้น ไม่กระทบ yt-dlp; `curl_cffi` ที่ bundle อยู่รองรับ TikTok extractor
- หลักฐานดาวน์โหลดจริงด้วยโค้ดแอปจริง (`download_media()` ของ `app/media/remote_media.py` — opts `bestaudio/best` + `ffmpeg_location` ชุดเดียวกับ UI) และ**ลบ proxy env ทิ้งก่อนรัน** (จำลองเปิดจาก Explorer): `https://www.tiktok.com/@scout2015/video/6718335390845095173` → `.mp3` 0.17 MB, `is_supported_media()` = True, `probe_video()` = has_audio=True 10.8 วิ codec mp3; host ปลอม `vm.tiktok.com.evil.com` ถูกปฏิเสธด้วย `VideoInvalid` ก่อนแตะเน็ต
- ข้อค้นพบเชิงสิ่งแวดล้อม: proxy `muproxy-basic` ตอบ **407 เป็นหน้าต่าง ๆ** (curl: (7) CONNECT tunnel failed, response 407) — ไม่ใช่บั๊กโค้ด; เพิ่ม error map ไทย "พร็อกซีของเครือข่ายขอการยืนยันตัวตน (HTTP 407)…" + เคส "connection was reset" ให้ผู้ใช้เข้าใจสาเหตุ
- เทสต์: ใหม่ `tests/unit/test_feature60_tiktok.py` 35 เคส (accept/reject allowlist รวม suffix/userinfo trick/schemeless/lowercase, error map 407+reset, mp3, opts ผ่าน normalize, UI + ล็อกปุ่ม, CLI rc=1); `test_feature50_youtube.py` อัปเดตตาม rename (`remote_media`/`MediaDownloadError`/`validate_media_url`/`download_media`) + closed-set lock
- suite: **586 passed + 4 skipped**, ruff All checks passed, encoding guard 0, stray scan 0
- ส่งมอบ 2026-12-21 08:58 +07:00: build rc=0 (1378.8 MB; selftest rc=0; open-url smoke rc=2 invalid URI) → install OK (selftest OK, owner=VideoToMarkdownAI) → restore โมเดล STT 8 ไฟล์/1923 MB → relaunch PID 14760 Responding=True

## #59 YouTube 403 — yt-dlp ที่ bundle ใน exe เก่าเกินไป (2026-12-18 +07:00)

- อาการ: ผู้ใช้วาง `https://www.youtube.com/watch?v=Vx0TvDptVWc` → "โหลดไม่สำเร็จ: YouTube ส่ง HTTP 403" (error map ภาษาไทยทำงานถูกต้อง — ต้นเหตุอยู่ที่ dependency)
- สืบสวน: reproduce 403 ด้วย yt-dlp 2026.3.17 ใน .venv ทั้ง direct (`NO_PROXY=*`) และผ่าน registry proxy; คลิป "Me at the zoo" (`jNQXAC9IVRw`) ที่ดาวน์โหลดสำเร็จเมื่อ 2026-12-17 ก็ล้มเหมือนกัน → ไม่ใช่ IP/คลิป/เครือข่าย = เวอร์ชันเก่าไม่รองรับ player ใหม่ของ YouTube (yt-dlp เตือนว่า "YouTube extraction without a JS runtime has been deprecated, and some formats may be missing")
- แก้: `pip install -U yt-dlp` → **2026.12.12** (pypi เข้าตรงไม่ได้ — Connection reset; ผ่าน proxy `muproxy-basic.mahidol:8080` ได้) → retest `-f bestaudio/best` สำเร็จทั้ง direct และผ่าน proxy (42.86 MiB webm); yt-dlp เก่า + `--extractor-args youtube:player_client=tv` = "The page needs to be reloaded"
- หลักฐานจริง (โค้ดแอป): `download_youtube()` (app/media/youtube.py) + ffmpeg ที่ bundle → คลิปผู้ใช้ `สรุป คิดเร็วพูดฉลาด ... [Vx0TvDptVWc].webm` 44.94 MB ใน 2.5 วิ
- regression: `test_installed_ytdlp_meets_minimum` (ขอบล่าง 2026.12) — ถ้า .venv มี yt-dlp เก่า เทสต์แดงทันทีทั้งก่อน build; pyproject ยกขอบล่าง `>=2026.12.12`
- suite: **551 passed + 4 skipped in 42.19s**, ruff All checks passed, encoding 0

## #58 ERR19 — ต้นเหตุ system proxy สืบทอดเงียบ ๆ + การแก้ (2026-12-18 09:40 +07:00)

- หลักฐาน: log #57 ณ 09:15:51 — ฟอร์มถูกทุกช่อง (`url=https://172.29.84.14/api/models ca_bundle=...pem proxy=(empty)`) แต่ล้ม ERR19; traceback ชี้ `httpcore\_async\http_proxy.py` = ผ่าน proxy; probe: `getproxies_registry()` → `{http/https/ftp: http://muproxy-basic.mahidol:8080}`; `getproxies()` = `getproxies_environment() or getproxies_registry()` → shell dev มี `NO_PROXY` → direct (401 ผ่าน), process ที่เปิดจาก explorer (ไม่มี env proxy) → registry → httpx mounts `{'http://', 'https://'}` → MITM → ERR19; ProxyOverride มี `https://172.29.84.14` (browser bypass) แต่ httpx ไม่อ่าน; proxy :8080 TCP ตอบแต่ CONNECT ไม่ผ่าน (ReadTimeout)
- แก้: `http_client()` → `trust_env=False` (ช่อง Proxy ว่าง = direct เสมอ) + `detect_system_proxy()` + hint ใน `diagnose()` ทั้ง 2 branch + hint ช่อง Proxy ใน UI
- เทสต์ +11 (`test_provider_base.py` ใหม่ 8 + openwebui 3) → suite **550 passed + 4 skipped in 39.79s**, ruff All checks passed, encoding 0
- หมายเหตุวินิจฉัย: ข้อสรุป "ผมผ่านแต่คุณไม่ผ่าน" มีสาเหตุ — NO_PROXY ใน dev shell บล็อกการอ่าน registry; เทสต์/probe ต้องรันด้วย env สะอาดในอนาคต (ลบ NO_PROXY หรือทดสอบใน process ที่ไม่มี env proxy)

## #57 Test Connection — logging ทุกชั้นความล้มเหลว (2026-12-18 09:05 +07:00)

- Background: ผู้ใช้รายงาน ERR19 "self-signed certificate in certificate chain" จาก Test Connection ทั้งที่ probe ทุกทางผ่าน (server TLS 1.3 OK + CA ถูกต้อง → 401/200, certifi → ERR20 คงที่ ×6, ไม่มี proxy env/winhttp/user-machine, config ถูกต้องทุกช่อง, `AppConfig.load()+diagnose()` → "เชื่อมต่อสำเร็จ") และ app.log ไม่มีอะไรเลยนอกจาก 504 เวลา 08:37 → การล้มเหลวที่ชั้น TLS/TCP ไม่ทิ้งร่องรอย (httpx log เฉพาะคำขอที่ได้ response)
- แก้: `diagnose()` เพิ่ม logger `app.providers.openwebui` — INFO ตอนเริ่ม (url + ca_bundle + proxy จริงจากฟอร์ม), WARNING ทุก branch ล้มเหลว (timeout/connect_error/http_error/status≠200/html_catchall) พร้อม `exc_info=True`, INFO ตอนสำเร็จ
- เทสต์ +4: log มี url+exception ตอน ConnectError / log มีค่า ca+proxy จริง / ca ว่างต้องเห็น `(empty)` / **API key ไม่หลุดเข้า log** (security AC); suite **539 passed + 4 skipped in 40.27s**, ruff All checks passed, encoding guard 0
- ค้าง: build/install แล้วผู้ใช้กด Test Connection 1 ครั้ง → อ่าน app.log บรรทัด `diagnose:` เพื่อหาสาเหตุจริงของ ERR19

## #56 Test Connection — แสดงสาเหตุจริงของ ConnectError (2026-12-18 08:40 +07:00)

- Symptom: ผู้ใช้กด Test Connection (Open WebUI) → "ไม่สำเร็จ — เชื่อมต่อ server ไม่ได้ — ตรวจ base_url หรือว่า server ยังไม่ทำงาน" ทั้งที่ server ทำงานปกติ
- วินิจฉัย (หลักฐานรันจริง 2026-12-18):
  - server `https://172.29.84.14:443` → TLS 1.3 OK, cert valid ถึง 2027-08-18 (issuer "Open WebUI Local CA", SAN มี IP เดียวกัน); ต่อด้วย CA bundle ใน config → HTTP 401 (ไม่มี key = reachable ปกติ); `diagnose()` ด้วย config ปัจจุบัน → "เชื่อมต่อสำเร็จ"
  - พิสูจน์กลไก: `httpx.AsyncClient(verify=certifi)` (จำลองช่อง CA_fields ว่าง) → `ConnectError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: unable to get local issuer certificate` — httpx รายงาน TLS verify failure เป็น ConnectError ดังนั้นข้อความเดิมแยก "ปัญหา cert" ออกจาก "server ตาย" ไม่ได้เลย
- แก้: `diagnose()` แยก branch `httpx.ConnectError` — ข้อความมี "ssl"/"certificate" → ชี้ช่อง 'CA bundle' + แสดง detail จริง; ไม่ใช่ → hint base_url/server เดิม + detail จริง; branch `httpx.HTTPError` ทั่วไปเพิ่ม `str(e)[:160]`
- เทสต์: +2 เคสใหม่ (`tests/unit/test_provider_openwebui.py`) + เคสเดิม `test_diagnose_reports_connect_error` ยังผ่าน; suite **535 passed + 4 skipped in 40.45s**, ruff All checks passed, encoding guard suspect 0
- หมายเหตุ: config ผู้ใช้ถูกต้องมาตลอด (ca_bundle_path ชี้ `certs/openwebui_local_ca.pem` ทั้ง top-level และ profile) — ความล้มเหลวครั้งนั้นเกิดจากสภาพขณะกด (server ชั่วคราว/ฟอร์มตอนนั้น) ซึ่งข้อความเดิมยืนยันสาเหตุไม่ได้แล้ว build ใหม่จะบอกสาเหตุจริงทุกครั้ง
- ส่งมอบ 08:34 +07:00: dist build selftest rc=0 + invalid URI rc=2; สำรองโมเดล STT 8 ไฟล์ (medium 1.53GB + small 0.48GB) ไป `Temp\opencode\models56` ก่อน install.ps1 ลบ install dir, copy กลับครบ; installed selftest OK, protocol owner/command ถูกต้อง; เปิดแอปใหม่ PID 44872 Responding=True

## #55 Preview link navigation (2026-12-17 21:14 +07:00)
- Baseline: คลิก anchor ด้วย QTest.mouseClick จริง หลัง mock handler คืน 0 แล้ว QTextBrowser มี toPlainText="" และรายงาน No document for videomd://... จึงจับอาการได้ก่อนแก้
- แก้ setOpenLinks(False) ปิด default navigation ของ QTextBrowser ให้ anchorClicked handler เป็นผู้เปิดวิดีโอเส้นทางเดียว
- Native Qt Windows: test_preview_link_navigation.py **2 passed in 2.38s**, จำลอง player success/error ไม่เปิด player/วิดีโอจริง ตรวจ handler ครั้งเดียว, Preview text/scroll, editor draft/current path และไฟล์เดิมไม่เปลี่ยน
- Full suite **533 passed, 4 skipped in 80.64s**, ruff All checks passed, encoding guard 0; รวม #54/sidebar และ Import sources แล้ว
- ส่งมอบ 21:17 +07:00: dist/preview-link-20261217 682.3 MB/frozen selftest 0/invalid URI 2; installed selftest 0; เปิด PID 27008 Responding=True และ IsZoomed=True
- สำรองโปรแกรมเดิมที่ C:\Users\saraw\AppData\Local\Programs\VideoToMarkdownAI-backup-before-preview-link-20261217-2116 (ยกเว้นโมเดลที่คงอยู่ที่เดิม) ก่อน copy อัปเดตเมื่อแอปปิด config hash ไม่เปลี่ยน small/medium อยู่ครบ
- Installed SHA256 F2C2FC4B7CA811F5E519487E8080AE15158A1ACA008C4115C5D8BD1730551AE1; native click tests ใช้ player จำลอง ยังไม่อ้าง owner acceptance กับวิดีโอจริง

## #54 status bar / Import sources (2026-12-17 20:54 +07:00)
- Native Qt: `QT_QPA_PLATFORM=windows python -m pytest tests/unit/test_workspace_controls.py -k maximized_toggle` **2 passed, 4 deselected in 4.83s** (โค้ดฉบับสุดท้าย)
- หลัง showMaximized ครั้งเดียว ซ่อน/แสดงเมนู 5 ครั้งต่อ scale 1.0/1.5: geometry คงเดิม, isMaximized=True, status bar/ปุ่ม visible และ rect อยู่ทั้งใน window client rect กับ available screen geometry; scroll เนื้อหาไม่พาปุ่มด้านบนหาย
- Import regressions: แท็บแสดงเครื่องมือเฉพาะวิธี, รายการแต่ละวิธีไม่หายหรือผสมกัน, ล้างเฉพาะวิธี, YouTube download → enqueue โดย file picker ถูก monkeypatch ให้ error หากเรียก, source switch ถูกบล็อกขณะโหลด, drag/drop กลับโหมดไฟล์
- ภาพ 20 ภาพที่ docs/screenshots-import-flow/ ตรวจแล้ว; ลดพื้นที่รายการตรวจและให้ scroll bounds ตามหน้า active เพื่อให้ปุ่มส่งเข้าคิวอยู่สูงขึ้น
- Full checks ฉบับสุดท้าย: **531 passed, 4 skipped in 66.43s**, ruff All checks passed, encoding guard suspect chars 0; native available-screen check รวมอยู่ในโค้ดชุดนี้แล้ว
- ส่งมอบ import-flow ก่อนแก้ #55: build 682.3 MB/frozen + installed selftest 0; สำรองที่ dist/installed-backup-before-import-flow-20261217-2103, config hash คงเดิมและโมเดล small/medium อยู่ครบ; native PID 23364 IsZoomed=True และตรวจ Responding=True ซ้ำเวลา 21:04:57

## Workspace controls (2026-12-17 20:28 +07:00)
- pytest **524 passed, 4 skipped in 45.34s**; ruff ผ่าน; encoding guard 0
- regression ใหม่ 4 เคส: ซ่อน/เปิด sidebar ด้วยปุ่มและ Ctrl+B ขณะ editor มี draft (ข้อความ/หน้าเดิมคงอยู่และคืนพื้นที่อย่างน้อย 240px), ฟอนต์เล็ก 2 ค่าใช้จริงและอ่าน config กลับได้, GUI entry เรียก showMaximized
- ภาพฟอนต์ 0.8 / 0.9 / 1.0 / 1.5 พร้อม sidebar ซ่อน/แสดงอยู่ที่ docs/screenshots-workspace/ ตรวจภาพแล้ว ปุ่มแสดงเมนูยังเข้าถึงได้ขณะซ่อน
- ปรับเทสต์เดิมให้เลือกฟอนต์จากค่าตัวเลข แทนการผูกกับเลขลำดับ dropdown เพื่อรองรับตัวเลือกใหม่
- Build/update 20:32 +07:00: dist/workspace-20261217 682.3 MB; frozen/installed selftest 0, invalid URI 2; สำรองก่อน copy ที่ dist/installed-backup-before-workspace-20261217-2031 ขณะแอปเดิมปิด โดย config hash คงเดิมและโมเดลทั้งสองอยู่ครบ
- Native packaged startup: PID 29344 Responding=True; ตรวจ Windows user32.IsZoomed(MainWindowHandle) = True ยืนยันการเปิดแบบ maximized จริง ไม่ได้เรียก provider หรือเริ่มอัดเสียง
- Installed exe SHA256 F0BBD09E343C2DA962C2A8C20D55233811A45E5179A485ABF05A39318F25D655

## รอบ Little Paper / Cute Pastel (2026-12-17 20:16 +07:00)
- pytest **520 passed, 4 skipped in 40.34s** (registration 3 + player absence 1); ruff All checks passed; encoding guard suspect chars 0
- ตรวจภาพ Import/Queue/Documents × font 1.0/1.5 ที่ docs/screenshots-little-paper/ แล้ว ความกว้าง 1200 px ทั้งสอง scale; โครงเมนูวาดด้วย Qt delegate มีข้อความ accessible ผ่าน QListWidgetItem เดิม และรับคีย์บอร์ดตามเดิม
- ตรวจ typography อ่านหลังปรับ head/body สีและช่องว่างด้วยภาพจริง; เทสต์ renderer/เครื่องมือเดิมผ่าน ไม่แก้ข้อความ Markdown บนดิสก์
- แหล่งค้นคว้า/เหตุผล: docs/LITTLE_PAPER_DESIGN.md; ไม่มี provider request ใน QA
- Build/update 20:18 +07:00: แพ็กเกจ dist/little-paper-20261217 682.3 MB, frozen selftest 0, invalid URI 2; สำรองโปรแกรมเดิมที่ dist/installed-backup-before-little-paper-20261217-2018 (ไม่คัดลอกโมเดลซ้ำ) แล้ว copy อัปเดตเมื่อแอปปิด
- Config hash ตรงกันก่อน/หลัง, small/medium อยู่ครบ, installed selftest 0; เปิดหน้าต่าง native PID 34484 Responding=True; ไม่มี live-provider request หรือ owner UI acceptance ใน QA
- Installed exe SHA256 D92D1C46C8910F8DD95A3E50C589A0ED91AACBAFEE5351C487A70740721EF4F8

## รอบ Premium UI (2026-12-17 20:01 +07:00)
- pytest **520 passed, 4 skipped in 48.82s**: registration 3 ข้อข้ามเพื่อไม่แตะ handler ที่ติดตั้งแล้ว และ player absence 1 ข้อ; ไม่มี failed
- ruff: All checks passed; encoding guard: suspect chars 0
- เทสต์เครื่องมือ/หน้าจอเดิมเฉพาะส่วน: 37 passed ก่อนรันเต็ม ยืนยันการแทรก ค้นหา ซูม ตำแหน่งเครื่องมือ และฟอนต์ใหญ่ยังทำงาน
- ตรวจภาพ offscreen Import/Queue/Preview × font scale 1.0/1.5 ที่ความกว้าง 1200: `docs/screenshots-premium/`; icon เป็น QPainter vector ไม่ใช้ emoji/font ภายนอก
- ไม่ส่ง provider request จริง และไม่แก้เนื้อหาเอกสารที่เอกเปิดในภาพ
- Build/update 20:03 +07:00: แพ็กเกจ `dist/premium-20261217` 682.3 MB ผ่าน frozen selftest 0 และ malformed URI 2; สำรองโปรแกรมเดิมที่ `dist/installed-backup-before-premium-20261217-2002` (ไม่คัดลอกโมเดลซ้ำ) แล้วอัปเดตเมื่อไม่มีแอปเดิมรัน โดยคัดลอกไฟล์ ไม่ลบโมเดล
- Config hash ก่อน/หลังอัปเดตตรงกัน; small/medium อยู่ครบ; installed selftest 0; เปิดหน้าต่างจริง PID 12796 ชื่อ Video to Markdown AI และ Responding=True แล้ว ยืนยัน native startup ได้ ยังไม่อ้าง owner acceptance หรือ live-provider test
- Installed exe SHA256: `5A8441C7E96A5A872BB3ECE51F537D14FB805C1B7705DC1F3E212CF105AEB1D9`

> อัปเดตล่าสุด: 2026-12-17 — เอกสารนี้บันทึกเฉพาะสิ่งที่ **รันจริงบนเครื่องนี้** เท่านั้น
> คำสั่งทำซ้ำได้ทั้งหมดจาก dev checkout (ดูส่วน "วิธีรันซ้ำ" ด้านล่าง)

## 0. ผลล่าสุด — ปรับ UI / Queue / PyAV (2026-12-17 15:07 +07:00)

- Python 3.12.3 ที่ `.venv/runtime312` (environment แยก เพราะ .venv เดิมอ้างบัญชีเก่า), PySide6 6.12.1, faster-whisper 1.2.1, PyAV 16.1.0
- `python -m pytest`: **523 passed, 1 skipped in 80.23s** รวมเทสต์ใหม่ 10 ข้อ (UI 9 + decode gate 1) และถอดเสียงด้วยโมเดล small จริง 3 ข้อ
- `python -m ruff check app scripts tests entry_videomd.py`: **All checks passed!**; `python scripts/check_encoding.py`: **suspect chars: 0**
- ภาพ offscreen 6 ภาพ: Import / Queue / Preview ที่ font scale 1.0 และ 1.5; โหลดฟอนต์ Windows จริงสำหรับ offscreen และตรวจภาพด้วยตาแล้ว: [screenshots](screenshots/)
- Benchmark แยกจากการรัน pytest: 300 jobs × 10 refresh, median เดิม **36.73 ms**, ใหม่ **2.73 ms**, progress bars สร้างใหม่ **3000 → 0** เมื่อข้อมูลคงเดิม; ดู [metrics](screenshots/review-metrics.json) และ [ผลวิเคราะห์](UI_REVIEW_2026-12-17.md)
- ทุกเทสต์แยก LOCALAPPDATA; provider tests ใช้ mock transport; ไม่มี live provider request หรือไฟล์เสียงของผู้ใช้ในรอบนี้ ส่วน skip: test_player_adapter.py:63 — เครื่องนี้มี player จริง จึงทดสอบเส้นทางไม่มี player ไม่ได้ (ยืนยัน `pytest tests/unit/test_player_adapter.py -rs`: 7 passed, 1 skipped)
- Build/install และ owner acceptance: ดูบันทึกส่งมอบท้ายส่วนนี้และ plan.md ไม่ถือว่าภาพ offscreen เป็น owner acceptance

บันทึกส่งมอบ 2026-12-17 15:13 +07:00:
- Build: `scripts/build_windows.ps1 -PythonExe D:\VideoToMarkdownAI\.venv\runtime312\Scripts\python.exe -BuildTag ui-20261217` สำเร็จ ขนาด 682.3 MB; frozen selftest **rc=0** รวม decode gate; malformed videomd URI **rc=2**
- Install: `scripts/install.ps1 -SourceDir D:\VideoToMarkdownAI\dist\ui-20261217\VideoToMarkdownAI` สำเร็จ หลังตรวจว่าไม่มีโฟลเดอร์ติดตั้งเดิมหรือแอปกำลังรัน; shortcut/protocol registration ตรงกับ installed exe
- คัดลอกโมเดล small/medium จาก tools/models และ SHA256 ของ model.bin ตรงกันทั้งคู่; installed selftest **rc=0**; แพ็กเกจเดิมใน dist/VideoToMarkdownAI ไม่ถูกลบ
- Installed exe: `C:\Users\saraw\AppData\Local\Programs\VideoToMarkdownAI\VideoToMarkdownAI.exe`; SHA256 `4D0D67ECCA3B00DA25FC0FCF35D7DA57ABACF7F7D50152336653721620FEED14`
- Native GUI แบบซ่อนในโปรไฟล์จำลอง: Responding=True แต่ MainWindowTitle ว่าง จึง **ยังยืนยันหน้าต่าง native ไม่ได้**; CloseMainWindow ไม่สำเร็จ ต้อง terminate เฉพาะ QA process ที่สร้างเอง ปัจจุบันไม่มีค้าง DB จำลองถูกสร้างและ log ว่าง ไม่มีการอัด/รันงาน/provider call และไม่แตะ config จริง ผู้ใช้ยังต้องยืนยันหน้าตาและ flow จริง

## 1. สภาพแวดล้อมที่ทดสอบ (ประวัติรอบเดิม)

| รายการ | ค่า |
|---|---|
| OS | Windows 11 (build 10.0.26300) x64 |
| Python | 3.13.3 (MSC v.1943, AMD64) — venv `.venv` พร้อม `--system-site-packages` |
| CPU/GPU | ไม่มี NVIDIA GPU (`nvidia-smi` ไม่มี) → STT รัน CPU int8 |
| FFmpeg/ffprobe | BtbN build ใน `tools/ffmpeg/bin/` (ffmpeg 7.1) |
| โมเดล STT | faster-whisper `small` (CTranslate2) ใน `tools/models/faster-whisper-small/` — โหลดสำเร็จ ~0.7s |
| Player | VLC ติดตั้ง (`C:\Program Files\VideoLAN\VLC\vlc.exe`); **mpv 0.42.0 ติดตั้งแล้ว** (`C:\Program Files\MPV Player\mpv.exe` — winget `shinchiro.mpv`) |
| เครือข่าย | Python TLS ไป pypi/github ถูกบล็อก (WinError 10054); **มี live API test แล้ว**: Open WebUI ที่ `https://172.29.84.14` (CA: "Open WebUI Local CA" → `certs/openwebui_local_ca.pem`) |

## 2. ผลรันล่าสุด (2026-12-17, ครั้งที่ที่ยี่สิบเจ็ด — บั๊ก #47 capture wall-clock loop + full-pass VAD fallback; ก่อนหน้า = ครั้งที่ที่ยี่สิบหก บั๊ก #46 language consensus lock)

```
> python -m pytest        (เครื่องนี้ — videomd:// ลงทะเบียนจริงอยู่)
433 passed, 4 skipped

> python -m ruff check app scripts tests entry_videomd.py
All checks passed!

> python scripts\check_encoding.py
suspect chars: 0
```

(ก่อนหน้า: 2026-12-17 ครั้งที่ที่ยี่สิบหก = 425 + 4 หลังบั๊ก #46 language consensus + slice voting)

(ก่อนหน้า: 2026-12-17 ครั้งที่ที่ยี่สิบห้า = 417 + 4 หลังบั๊ก #45 full-pass + repeated_unit รายคำ + auto-save wav)

(ก่อนหน้า: 2026-12-15 ครั้งที่ที่ยี่สิบสี่ = 410 + 4 หลังบั๊ก #44 repetition gate + containment + strict script)

(ก่อนหน้า: 2026-12-15 ครั้งที่ที่ยี่สิบสาม = 404 + 4 หลังบั๊ก #43 STT gate + language lock)

(ก่อนหน้า: 2026-12-15 ครั้งที่ที่ยี่สิบสอง = 392 + 4 หลังบั๊ก #42 repeat guard)

(ก่อนหน้า: 2026-12-15 ครั้งที่ที่ยี่สิบเอ็ด = 386 + 4 หลัง Round 4.1 STT context)

(ก่อนหน้า: 2026-12-15 ครั้งที่สิบสี่ = 350 + 4 หลัง Round 1 (Meetily) A1–A4 — Transcript tab/Copy/Export/Re-run/DnD/font scale; ตรวจ layout ด้วย offscreen screenshot 5 รูปก่อน ship)

(ก่อนหน้า: 2026-12-14 ครั้งที่สิบสาม = 336 + 4 หลังบั๊ก #35 proxy_url — carrier ผ่าน save/snapshot/profiles ครบ + ช่อง Proxy UI + regression 3 + verify live ผ่าน proxy 200/466 models)

(ก่อนหน้า: 2026-12-14 ครั้งที่สิบเอ็ด = 331 + 4 หลังฟีเจอร์เครื่องมือ Markdown หน้า Completed + จัด layout ตามคำขอผู้ใช้ (เครื่องมือข้างเฟรมถูกข้าง — screenshot ตรวจก่อน ship))

(ก่อนหน้า: 2026-12-14 ครั้งที่สิบ = 305 + 4 หลังบั๊ก #33 คอลัมน์ Provider/Model แสดง "/" — แก้ 3 ชั้น + data repair 2 แถวใน DB ผู้ใช้ → rebuild/reinstall/relaunch เสร็จ)

(ก่อนหน้า: 2026-12-14 ครั้งที่เก้า = 302 + 4 หลังฟีเจอร์ลบงาน `app/storage/job_delete.py` — ผู้ใช้ยืนยัน "เยี่ยมเลยได้แล้วครับ" (ปุ่มลบ + confirm dialog ใช้จริงแล้ว) แต่พบช่องที่ 5 (Provider/Model) แสดงแค่ "/" บนงาน 2 ตัวล่าสุด (4248a58e, 4163b60a) → บั๊ก #33: `ImportPage._enqueue()` สร้าง job ไม่ส่ง provider/model + pipeline ไม่ backfill + UI render `''/''` = "/" → แก้ 3 ชั้น + regression 3 → 305 + 4)

(ก่อนหน้า: 2026-12-14 ครั้งที่แปด = 292 + 4 หลังบั๊ก #31 deadlock Qt + บั๊ก #32 ขาด VAD asset — ผู้ใช้ยืนยัน job เสร็จจริงทั้ง 2 ตัว (evidence: DB `completed` + provider 200 OK + ไฟล์ .md บนดิสก์) → ปิด #31/#32 ทางการ)

(ก่อนหน้า: 2026-12-14 ครั้งที่เจ็ด = 288 + 4 หลัง UI refresh pastel + บั๊ก #29; ผู้ใช้กด Retry แล้วทั้งหน้าต่างค้างบน exe ติดตั้ง (บั๊ก #31 — worker thread touch widget ข้าม thread → Qt deadlock) → แก้ `_RefreshBridge` +1 → 289; retry ต่อจึงล้มที่ STT ทุก job `ONNXRuntimeError NO_SUCHFILE silero_vad_v6.onnx` (บั๊ก #32 — PyInstaller ไม่ bundle `.onnx` ของ faster-whisper) → แก้ `--collect-data faster_whisper` + selftest gate + regression 3 → 292 + 4)

(ก่อนหน้า: 2026-12-14 ครั้งที่หก = 284 + 4 หลัง manual GUI check พบบั๊ก #22–#28; UI refresh 2026-12-14 เพิ่ม pastel theme `app/ui/theme.py` + regression `test_theme.py` +2 → 286; ผู้ใช้แจ้งว่าระหว่าง STT ยาว ๆ ไม่เห็นความคืบหน้า + ปุ่มกดซ้ำได้ (บั๊ก #29) → แก้ + regression `test_queue_progress_ui.py` +2 → 288 + 4)

Skip 4 รายการ: `test_find_player_none_available` (เครื่องนี้มี VLC ติดตั้งจริง) + 3 `test_protocol_registration` (skip โดย design เมื่อ `videomd://` ถูก register อยู่ — "refusing to disturb"; ยืนยัน Suite เขียวเต็มเมื่อ unregister ครั้งล่าสุด 2026-12-11)

## 3. จำนวน tests แยกไฟล์ (437 collected = 433 passed + 4 skipped)

| ไฟล์ | จำนวน | ครอบคลุม |
|---|---|---|
| tests/unit/test_round1_meetily_ui.py | 15 | **Round 1 (อ้างอิง Meetily, 2026-12-15)**: A4 font scale (apply+save+pre-select ใกล้ค่าสุด, re-layout แล้วชื่อ widget provider เดิมครบ, **บั๊ก #38: QSS ต้องมี font-size ตามสเกล + bound 9/22pt**), A1 transcript tab (โหลด segments, ข้าม text ว่าง, timestamp, คลิก → `videomd://open?id=...&t=...`), A1 sidecar หาย → hint, A2 คัดลอกเข้า clipboard, A2 Export .txt/.html (.md ต้นฉบับไม่ถูกแตะ), A2 Re-run (reset state+overwrite set, ปิดระหว่าง running, spawn worker แชร์ set เดียวกัน, dialog No → ไม่แตะงาน), A3 drop ไฟล์+โฟลเดอร์สแกนย่อย (กรอง .txt), A3 drop ไม่มีไฟล์รองรับ → แจ้ง |
| tests/unit/test_round2_stt_selection.py | 6 | **Round 2 (เลือกโมเดล STT, 2026-12-15)**: `available_stt_models()` สแกน `tools/models/faster-whisper-*` (ข้ามไฟล์/dir ที่ไม่ใช่โมเดล, ไม่มี dir → []), Settings combo เติมจากของที่มีจริง+pre-select ตาม cfg, เลือกแล้ว persist บนดิสก์ (`AppConfig.load`), ค่าที่ config เลือกแต่ไม่พบในเครื่องยังอยู่พร้อมคำอธิบาย, wizard เติมโมเดลที่พบจาก STT_CHOICES (ไม่ซ้ำ) |
| tests/unit/test_round3_record.py | 13 | **Round 3 (Record, 2026-12-15)**: rms_level (sig/เงียบ), `list_loopback_devices` กรอง isLoopbackDevice+channels>0, Recorder เขียน wav จริง + ส่ง AudioWindow ตามหน้าต่าง + **silence pad เดินตาม wall clock ไม่บล็อก (spike finding + บั๊ก #47 เขียนใหม่ — เดิมล็อกการบวมของลูปเก่า)**, ท่อนท้าย < 0.5s ข้าม / >= 0.5s ส่ง (sentinel ต้องอยู่ท้ายสุด — fix ระหว่างทาง), offset_segments เลื่อนเวลา, transcript markdown, gating ปุ่ม RecordPage (fake backend — ไม่ต้องมีอุปกรณ์เสียง), **บั๊ก #41: กด Stop → timer หยุดทันที + elapsed จับเวลา ณ จุดหยุด + status "กำลังถอดเสียงส่วนที่เหลือ"**, **บั๊ก #47: partial real-time stream (fake ที่ผลิตเฟรมตามเวลาจริง — ระดับ available แกว่งเหมือนของจริง) ต้องได้อัตราไฟล์ ≈ 1.0 + เสียงจริง >50% ในไฟล์ (ลูปเก่า: silence ทับทุกที่), การอ่านเพดาน MAX_READ_FRAMES เป๊ะทุกคำขอ + cleanup ยังทำงาน, หน้าต่างตัดที่ขอบเขตเวลาไฟล์แม่นยำ (ยาว round(sr×window) เฟรมเป๊ะ + offset = index×window_seconds)** |
| tests/unit/test_round4_translation.py | 57 | **Round 4 (realtime translation, 2026-12-15)**: gate — mock/ไม่ได้ตั้ง provider ปิด + แนะนำ Settings, openrouter ต้อง cloud_opt_in (2 ชั้น แบบ #17) + ผ่านเมื่อ opt-in + label ปลายทาง, HTTP ไม่มี allow_insecure_http = ปิด; `resolve_target_lang` auto heuristic ไทย↔อังกฤษ + explicit ชนะ; service ตัด quote ครอบ + bound 2000 + ข้อความว่างไม่เรียก provider; markdown มี "แปล:" เฉพาะท่อนที่มี + retro-compat; UI — gate ไม่ผ่านจะปลดติ๊กอัตโนมัติ + badge ปลายทาง + snapshot สถานะแปลตอน start; **Round 4.1: `rolling_context` ต่อ+ตัดท่อนท้าย, `transcribe(initial_prompt=)` ส่งต่อ model + bound 400 + ไม่ส่ง=ไม่เพิ่ม key**; **บั๊ก #42: `RepeatGuard` — ตัดข้อความซ้ำ/คล้ายซ้ำ (near-duplicate ไทยต่างกัน 1-2 อักษร), normalize case/space/punct, ข้อความว่างไม่ปนเปื้อน history, กลับมาพูดหัวข้อใหม่รับได้ + end-to-end fake engine 5 หน้าต่างข้อความเดิม → emit/แปลครั้งเดียว + context window แรกว่าง**; **บั๊ก #43: `foreign_ratio`/`script_of` (pure — จีน/Kana/Hangul/Cyrillic/Latin/Thai), `SegmentGate` confidence drops (no_speech>0.60/logprob<-1.30 + stats None = ข้าม gate), script gate (ล็อก th → จีน/เกาหลีตัด, ไทยปนอังกฤษเก็บ; en → จีนตัด), language lock (หน้าต่างเพลงไม่ล็อก, ล็อกแล้วไม่เปลี่ยน, config ชนะ auto), `gate_info_text`, engine carries stats + schema v1 ไม่เปลี่ยน, end-to-end `_run_stt` (ล็อก th → ดัน engine.options + ตัดท่อนแปลกปลอม); `is_transient_translation_error` (timeout/unreachable/429/5xx/httpx = transient, auth/config/format/raw = หยุด), `describe_translation_error` (TLS → คำแนะนำ CA bundle), worker retry transient แล้วสำเร็จ / give-up หลัง 3 ท่อน ติดกัน / หยุดทันทีเมื่อ auth**; **บั๊ก #45: `repeated_unit` คำสั้นไทย ("ติดติดติด มันค่าย" evidence จริง + คำเดิม ≥3 ในประโยค + false-positive guard ประโยคบรรยายจริง), gate drops short repeats, `auto_save_record_wav` (output_dir/fallback recordings/ไฟล์หาย=None), full-pass flow (engine ปลอมทั้งไฟล์ → gate ตัดท่อนซ้ำ → payload ครบ + status emit), full-pass error → fullpass_error ไม่emit result, `_on_fullpass_result` แทน _segments/_translations + rebuild view, `_full_pass_translate` หยุดทันทีเมื่อ auth (calls=1)**; **บั๊ก #46: `Transcript.language_probability` passthrough + schema v1 ไม่ serialize, `pick_language_vote` (เสียงข้างมาก ≥2+prob≥0.50 / เสียงเดี่ยว ≥0.75 / กระจายไม่ชนะ / abstain lang ว่าง / tie-break prob สูงสุด), `detect_language_votes` (4 slices + abstain slice ล้มเหลว + ไฟล์ <10 วิ=[] + decode ล้มเหลว=[] + signature decode_audio คืน ndarray เดียว — probe ไฟล์จริงจับ bug unpack), `SegmentGate` consensus (prob<0.35 ไม่โหวต, 2 คะแนนจึงล็อก, detect กระจายไม่ล็อก, None=นับแบบเดิม, config ชนะ), `gate_info_text` progress (1/2), `_run_stt` end-to-end consensus (ล็อกที่หน้าต่าง 2) + เคสไฟล์จริง es-0.27 ไม่ล็อกสเปน, full-pass vote ทั้งไฟล์ทับ lock 'es' เก่า / config override ไม่เรียก vote / vote กระจาย = auto + เตือน Settings**; **บั๊ก #47: full-pass VAD fallback — ผ่าน gate แล้ว 0 ท่อน + ไฟล์ ≥20s + vad on → retry `vad=False` ผ่าน gate ชุดเดิม + status emit, ไฟล์สั้น (<20s)/VAD ปิดอยู่ = ไม่ retry, retry exception = คงผล pass แรก (ไม่มี fullpass_error) + emit ว่างตามจริง, log เต็มเส้น (start/votes/transcribe stats/gate kept/fallback/done)** |
| tests/integration/test_pipeline_sidecar.py | 1 | **A1**: pipeline เขียน `<stem>.transcript.json` ข้าง .md เสมอ (artifact temp ถูกลบ) — `Transcript.from_dict` round-trip + artifact kind `transcript_sidecar` |
| tests/unit/test_markdown_preview_tools.py | 26 | **เครื่องมือ Markdown (2026-12-14)**: renderer `md_to_html()` (heading/bold/code/highlight/fence/mermaid label/details allowlist/script escape/videomd ทั้ง `&`+`&amp;`), allowlist สคีมี RFC (javascript:/file:/data-text ปฏิเสธ — colon เดียว), ภาพ relative → file URL, toolbar 7+4 ปุ่ม, **pane align (เครื่องมือข้างเฟรมถูกข้าง)**, snippet ห่อ/placeholder, ซูมฟอนต์, ค้นหา N/ทั้งหมด, save confirm AC-18, b64 bound 10MB |
| tests/unit/test_job_provider_display.py | 2 | **บั๊ก #33 (2026-12-14)**: ImportPage สร้าง job พร้อม provider/model จาก cfg + คอลัมน์ 5 แสดง "ไม่ระบุ" เมื่อ NULL (ไม่ใช่ "/") |
| tests/unit/test_job_delete.py | 10 | **ลบงาน (2026-12-14)**: plan เก็บ output .md + `<stem>_frames/` + temp dir `videomd_audio_*`; ลบไฟล์+dir+DB row ตาม FK; วิดีโอต้นฉบับไม่ถูกลบแม้ artifact ชี้; งาน running/ไม่พบ → E_JOB_DELETE; ไฟล์ล็อก → abort ทั้งก้อน DB ไม่แตะ; ไฟล์หาย = ข้ามเงียบ; video row เหลือเมื่อมี job อื่น; UI gating + confirm No/Yes |
| tests/unit/test_protocol_handler.py | 30 | `videomd://` parser/validator — adversarial (path traversal, shell metachars, nan/inf, key เพิ่ม, ยาวเกิน) |
| tests/unit/test_markdown_export.py | 23 | render, frontmatter (YAML-safe title), links จาก segment จริง, sanitize (garble scripts/HTML/control), atomic write, manifest, **footer backtick regression (มี/ไม่มี model)** |
| tests/integration/test_frames.py | 14 | **T401**: scene-change + uniform samples, aHash+mean-luma dedup (solid-color blind spot), JPEG export ไม่แตะ source — ffmpeg จริง |
| tests/unit/test_t406_features.py | 14 | **T406**: review questions (validator/roundtrip/render), length presets (directive/fallback/prompt/fingerprint), user template dir (override/missing/fingerprint invalidation) |
| tests/unit/test_vision.py | 13 | **T402**: privacy gate 2-กุญแจ (`E_VISION_PRIVACY`), vision message format, grounded prompt, JSON retry bound, sanitize output, bound checks |
| tests/unit/test_provider_openwebui.py | 17 | respx mocks: health/list/generate, api_prefix, 401/429/5xx/timeout, Bearer header, HTTP opt-in, **บั๊ก #39: ปฏิเสธ 200+HTML (SPA catch-all) + diagnose() รายงานสาเหตุจริง 5 กรณี** |
| tests/unit/test_export_assets.py | 12 | **T405**: relative refs (forward-slash), atomic replace, ไม่แตะ source, missing frame → text fallback, embed base64 + size bound, ไม่ leak absolute path |
| tests/unit/test_vision_merge.py | 12 | **T403/T404**: ผูก evidence ด้วยเวลาจริง, unmatched ไม่ยัดบท, `needs_review` (code/uncertain), warnings มี timestamps |
| tests/unit/test_config_transfer.py | 11 | **T309**: export/import settings, secret-key scan 2 ชั้น, key ไม่ย้าย, enterprise CA carry + warn |
| tests/unit/test_chunker.py | 9 | ตัด chunk ไม่ขาด segment, overlap, `[id= t=]` markers, token approx |
| tests/unit/test_storage.py | 9 | SQLite WAL/migrations, video dedup signature + relink checksum, job states, recover_interrupted, secrets API |
| tests/unit/test_validators.py | 9 | chapters: id ไม่มีจริง/ลำดับ/ซ้ำ → drop; coverage warning; overview sanitize; glossary drop เงียบ |
| tests/unit/test_media.py | 9 | ffprobe (duration/codec/audio), extract_audio จริง, disk check, wav duration, **Thai filename regression (บั๊ก #15)** |
| tests/unit/test_provider_local.py | 9 | Ollama (health/list/generate payload/empty reject) + LM Studio (list/generate/401→auth) — respx |
| tests/unit/test_player_adapter.py | 8 (7+1skip) | find_player (configured/which/fallback/none), argv `--start=`, `shell=False`, real subprocess launch |
| tests/unit/test_models.py | 8 | Transcript/Chapter validate (ids เรียง, ไม่เกิน duration), format_timestamp, id generators |
| tests/integration/test_pipeline_vision.py | 6 | **T402–T405 pipeline จริง**: evidence + refs บนดิสก์, privacy fail ดัง, provider ล่ม = best-effort warning, disabled = ไม่ egress, embed mode |
| tests/integration/test_pipeline_e2e.py | 7 | full pipeline: probe→extract→(STT stub)→summarize(mock)→render→export; checksum ต้นไม่เปลี่ยน; OutputExists; cancel; no-audio; provider=None; progress stages; **backfill provider ให้ job เก่าจากคิว GUI (#33)** |
| tests/integration/test_batch_endurance.py | 5 | **T310**: batch 12 วิดีโอ, no duplicates, outage → failed + recovery, disk-full fail-fast |
| tests/integration/test_open_url_flow.py | 5 | handle_open_url: resolve+launch (stub player), unknown id→3, missing file→3, invalid URI→2, throttle |
| tests/unit/test_disk_space.py | 4 | disk-full fail-fast (`E_DISK_FULL`) |
| tests/unit/test_first_run.py | 7 | **T503**: wizard logic, provider choices, mock rejection ใน GUI path, **exec-path regression บั๊ก #22 (fake wizard ไม่มี attribute `Accepted`)** |
| tests/unit/test_paths.py | 6 | **T501**: `resource_root()` frozen-aware (`sys._MEIPASS`) |
| tests/unit/test_pipeline_fingerprint.py | 5 | cache invalidation: config/model/**template hash** (T304) |
| tests/unit/test_prompts.py | 4 | prompt contract: mock dispatch tokens (CHAPTERS_JSON/OVERVIEW_JSON), untrusted-data markers, garble-free — regression กัน prompt แก้จน mock พัง |
| tests/integration/test_cli_entry.py | 3 | --cli mock provider path, unknown provider fail, --register-protocol routing |
| tests/integration/test_protocol_registration.py | 3 | **HKCU จริง**: register/read/unregister round-trip, foreign ownership guard, dry-run ไม่เขียน |
| tests/integration/test_ui_shell.py | 3 | MainWindow offscreen construct + nav switch; mock ไม่อยู่ใน production registry |
| tests/integration/test_whisper_real.py | 3 | **faster-whisper ของจริง** บน WAV ที่ ffmpeg extract จาก fixture: valid Transcript, duration≈6s, progress/cancel + **offline (socket blocked)** (T502) |
| tests/unit/test_config.py | 12 | AppConfig/ProviderConfig, **ไม่มี secret fields (structural)**, env override, validate_for_use (รวม regression บั๊ก #20), resolve ffmpeg |
| tests/unit/test_provider_openrouter.py | 8 | cloud opt-in guard, default/custom base_url, Bearer header, 401 mapping, **proxy_url ส่งถึง http_client + ไม่กรอก=direct (#35)** |
| tests/unit/test_whisper_engine.py | 3 | `resolve_local_model`: path passthrough, ชื่อไม่รู้จักคงเดิม, `small` → `tools/models/` |
| tests/unit/test_provider_settings.py | 6 | **Manual check 2026-12-14**: หน้า Settings carry `ca_bundle_path` (bug #25) + pre-select provider ตาม cfg (bug #26) + **สลับ provider โหลดค่าตัวเอง/สลับกลับไปค่าไม่หาย + profile survive save (bug #34)** + **ช่อง Proxy URL roundtrip (#35)** + **บั๊ก #40: กด save แล้ว config จริงของผู้ใช้ต้องไม่ถูกแตะ (isolation)** |
| tests/unit/test_queue_worker.py | 2 | **Manual check 2026-12-14 (bug #27)**: QRunnable ไม่มี `.start`/`isRunning` ใน PySide6 6.12 + Signal บน QRunnable ใช้ไม่ได้ → schedule ผ่าน `QThreadPool` + callback object; กด Start จริง → worker รัน pipeline ครบ stage → job completed |
| tests/unit/test_main_window_open_output.py | 1 | **Manual check 2026-12-14 (bug #28)**: กด "เปิด output" ต้องโหลดไฟล์ + สลับ nav ไปหน้า Preview (เดิมโหลดเข้า stack แต่ไม่สลับหน้า → "ไม่มีอะไรเกิดขึ้น") |
| tests/unit/test_theme.py | 2 | **UI refresh 2026-12-14**: pastel stylesheet selectors ครบ (`#primary/#danger/#sidenav/#card/#h2` + accent จริง) + `STATE_COLORS` ต้องครอบคลุมทุก state ใน `STATE_TH` |
| tests/unit/test_queue_progress_ui.py | 2 | **บั๊ก #29 (2026-12-14)**: คอลัมน์ Progress = `QProgressBar` จริง + status line บอกงาน/stage/% + แถว running tint พื้น + Start/Retry ปิดระหว่างมี worker + ปุ่มเปิด/ยกเลิกต้องเลือกแถวก่อน |
| tests/unit/test_queue_thread_bridge.py | 1 | **บั๊ก #31 (2026-12-14)**: worker จบงาน → `refresh()` ต้องวิ่งบน GUI thread เท่านั้น (spy thread ident — ยืนยัน queued connection ผ่าน `_RefreshBridge` ไม่ให้ worker thread touch widget) |
| tests/unit/test_build_vad_assets.py | 3 | **บั๊ก #32 (2026-12-14)**: selftest FAIL เมื่อขาด `silero_vad_v6.onnx` / PASS เมื่อมี (monkeypatch `get_assets_path` สองทาง) + build script ต้องมี `--collect-data faster_whisper` |

## 4. อะไรรันของจริง vs. ใช้ double (พูดตรง ๆ)

**ของจริง (ไม่มี mock):**
- ffprobe/ffmpeg ทุก call ใน unit+integration (binary จริงจาก `tools/`)
- SQLite ทุกงาน (ไฟล์ DB จริงใน tmp)
- Windows registry HKCU — register/unregister `videomd://` จริง (round-trip + cleanup)
- faster-whisper `small` — โหลดโมเดลจริง + inference จริงบน fixture (ผล output ไม่ assert เนื้อหา เพราะ fixture เป็น tone ไม่มีเสียงพูด)
- subprocess launch (fake `mpv.exe` = สำเนา cmd.exe — พิสูจน์ Popen path จริง)
- **Live integration (2026-12-11)**: Open WebUI จริงที่ `https://172.29.84.14` (health/list_models/generate) + วิดีโอเสียงพูดไทย TTS (`tests/fixtures/sample_thai_speech.mp4`, สร้างด้วย `scripts/make_thai_speech_fixture.ps1`) รันผ่าน pipeline เต็ม → `output/live_demo/` (สคริปต์ `scripts/live_provider_test.py` สำหรับ re-verify)

**Double (ระบุเหตุผล):**
- `WhisperEngine.transcribe` stub ใน e2e pipeline test — fixture ไม่มีเสียงพูดจริง STT จะว่าง → Summarizer ปฏิเสธ (พฤติกรรมถูก) จึงใช้ transcript สังเคราะห์เพื่อทดสอบ downstream ทั้งหมด; เส้นทาง STT จริงมี test แยก (`test_whisper_real.py`)
- `MockProvider` แทน LLM — deterministic, ไม่มี network; provider HTTP จริงทดสอบผ่าน respx (mock ที่ network layer ไม่ใช่ logic)
- Player launch ใน open-url flow tests — stub `open_at` (ไม่มี mpv; VLC GUI เปิดไม่ได้ใน test)

## 5. Acceptance criteria matrix (blueprint §13)

| AC | สถานะ | หลักฐาน / เหตุผล |
|---|---|---|
| AC-01 Thai MP4 → transcript + segments | **VERIFIED (live)** | วิดีโอคนจริง `การเดินทาง_5_ระยะของโปรเจกต์.mp4` (382s): detect 'th' **p=1.00**, transcript + segments + times ครบ (8 chapters, t=0–365s จาก segment จริง), artifact `transcript_json`/`chapter_json` persist ใน DB; คุณภาพ: บางช่วงถอดไม่ชัดจากโมเดล `small` (เช่น "โปรเจก" ขาด "ต์") — **ไม่แต่งเนื้อหาแทน** (§5e) |
| AC-02 ไทย-อังกฤษ terms ถูกเก็บรักษา | **VERIFIED (live)** | วิดีโอจริง (หัวข้อบริหารโครงการ): ศัพท์อังกฤษคงอยู่ครบในบริบทไทย — SOW, Stakeholder Register, SWOT Analysis, Project Charter, Scope Statement, EVM, CCB, QC (9 รายการใน "ศัพท์สำคัญ"); ข้อไม่ชัดถูก flag 12 จุด `[ต้องตรวจสอบจากวิดีโอ]` + section ข้อจำกัด (§5e) |
| AC-03 วิดีโอ 60–120 นาที | **PARTIAL** | chunker unit tests (ข้อความยาวสังเคราะห์) ผ่าน; ยังไม่ได้รัน full pipeline กับวิดีโอยาวจริง |
| AC-04 MP4 สั้น → .md valid + links | **VERIFIED** | e2e + unit: UTF-8, YAML frontmatter parse ได้, links derive จาก segment จริง, ไม่แต่งเวลา |
| AC-05 คลิก timestamp → เปิด+seek ≤2s | **VERIFIED (live)** | วัดด้วย mpv IPC (`scripts/live_seek_test.py`): target 10.00/25.50/45.25s → time-pos delta **0.00s** ทั้ง 3, open+seek wall ~0.3–0.4s; **E2E**: `Start-Process "videomd://open?id=...&t=25"` → HKCU handler → resolve → mpv เปิดไฟล์ที่ t=25 จริง |
| AC-06 วิดีโอถูกย้าย → relink, ไม่เล่นผิดไฟล์ | **PARTIAL** | resolver + relink candidates + checksum verify ผ่านใน tests; UI dialog ยัง manual |
| AC-07 URI ไม่ถูกต้อง → reject | **VERIFIED** | 30 adversarial tests + flow test (exit 2, ไม่ launch) |
| AC-08 Open WebUI key จริง → models + summary | **VERIFIED (live)** | `scripts/live_provider_test.py --generate` ต่อ `https://172.29.84.14`: health OK, list_models ได้ 2 ตัว (รวม `vllm/Qwen/Qwen4-35B-A3B-FP8` ที่ตั้งค่า), generate ตอบจริง; **end-to-end**: MP4 ไทย (TTS) → STT จริง → สรุปผ่าน Open WebUI จริง → `output/live_demo/sample_thai_speech_a9ef40928f6f.md` (encoding guard 0 suspects) |
| AC-09 401/403/429/timeout → error ชัด + bounded retry | **VERIFIED (unit + live)** | respx tests ทั้ง OpenWebUI และ OpenRouter; **live**: key ผิด/หมดอายุ → HTTP 401 → `E_PROVIDER_AUTH` พร้อมข้อความ server จริง ("session expired or token invalid") |
| AC-10 provider ล้ม → ไม่มี cloud fallback | **VERIFIED** | `test_unreachable_no_cloud_fallback` + ไม่มี fallback path ใน manager (mock ไม่อยู่ใน registry ด้วย) |
| AC-11 crash กลาง job → recover ปลอดภัย | **PARTIAL** | `recover_interrupted()` (running→paused) + atomic writes ผ่าน tests; ยังไม่ได้ simulate crash จริง |
| AC-12 duplicate import → ระบุ + ให้ผู้ใช้เลือก | **PARTIAL** | dedup signature tests ผ่าน; UI prompt manual |
| AC-13 key ไม่อยู่ใน config/logs/DB/.md | **VERIFIED (code level)** | structural test กัน secret fields; ไม่มี code path ที่เขียน key ลงที่เหล่านั้น; ยังไม่ทำ live leak audit (T508) |
| AC-14 ไม่มีเสียง/ไฟล์เสีย → fail ชัด ไม่แต่งสรุป | **VERIFIED** | `E_NO_AUDIO` e2e test (job failed, code ถูก); Summarizer ปฏิเสธ transcript ว่าง |
| AC-15 batch 10+ วิดีโอ | **VERIFIED** | `tests/integration/test_batch_endurance.py`: batch 12 วิดีโอทุก job completed + disk-full fail-fast + API outage/recovery (2026-12-11) |
| AC-16 Markdown ใน Second Brain จริง | **CLOSED (ตามการตัดสินใจผู้ใช้ 2026-12-11 + fallback ของ blueprint)** | ผู้ใช้ระบุ: deliverable คือไฟล์ .md → import เข้า SB เพื่ออ่าน/เก็บ; ข้อจำกัดที่บันทึกแล้ว: SB strip `videomd://` โดย design (ตรวจ source จาก app.asar — DOMPurify regex, §5c) → ใน SB คำ timestamp เป็น text; คลิก-ข้ามเวลาทำงานผ่าน viewer ที่ส่ง custom scheme ผ่าน OS (พิสูจน์ E2E แล้ว §5d); ถ้าต้องการคลิกใน SB อนาคต: patch 3 จุดพร้อมใช้ใน §5c |
| AC-17 clean Windows install | **PARTIAL** | install/uninstall/upgrade + OS deep link ผ่าน exe ที่ build จริงแล้ว (§5f, 2026-12-11); เหลือ clean-machine acceptance (`docs/CLEAN_MACHINE_TEST.md` — T507 ต้องมีเครื่องที่สอง) |
| AC-18 regenerate ไม่เขียนทับเงียบ ๆ | **VERIFIED** | `OutputExists` + overwrite flag + checksum ต้นไม่เปลี่ยน (e2e); manual GUI 2026-12-14 (T114): Preview page แก้ → "บันทึก (ยืนยันการเขียนทับ)" → dialog "เขียนทับไฟล์เดิม?" → Yes → เฉพาะ disposable copy เปลี่ยน (mtime +22 bytes), ไฟล์อื่นไม่แตะ |

สรุป: **VERIFIED 13 (ในนั้น 5 live; AC-16 ปิดด้วย fallback "adapter verified" + ข้อจำกัดบันทึกแล้ว), PARTIAL 5 (AC-17 เหลือเฉพาะ clean-machine — ติด hardware), NOT DONE 0** — จาก 18 ข้อ

## 5b. หลักฐาน live integration (2026-12-11)

**สภาพ:** Open WebUI `https://172.29.84.14` (cert: "Open WebUI Local CA" — Windows trust แล้วแต่ certifi ไม่รู้จัก → export CA ไป `certs/openwebui_local_ca.pem` แล้วตั้ง `ca_bundle_path` ใน config), model `vllm/Qwen/Qwen4-35B-A3B-FP8`, key ใน Windows Credential Manager (ไม่มีใน config/log/DB — ตรวจแล้ว)

**ลำดับผลการทดสอบ:**
1. TLS handshake + `GET /api/models` ไม่มี key → **401 → `E_PROVIDER_AUTH`** (error mapping ถูกต้องในสภาพจริง)
2. key ครั้งแรก (คนละประเภทกับ Open WebUI API key) → 401 "session expired or token invalid" → ผู้ใช้สร้าง key ใหม่ใน Settings → Account → API Keys
3. key ใหม่: `scripts/live_provider_test.py --generate` → **health OK; models: `n-fang-dee`, `vllm/Qwen/Qwen4-35B-A3B-FP8` (ตรงกับการตั้งค่า); generate ตอบ "OK"** → PASS
4. **End-to-end จริง:** `tests/fixtures/sample_thai_speech.mp4` (50.8s, เสียงพูดไทย TTS Microsoft Pattara + ภาพ testsrc, สร้างด้วย `scripts/make_thai_speech_fixture.ps1`) → ffprobe จริง → extract WAV จริง → faster-whisper `small` CPU int8 (detect 'th' p=0.96, ~2 นาที) → chunk → สรุปผ่าน Open WebUI จริง (2 call, HTTP 200) → render → atomic export → `output/live_demo/sample_thai_speech_a9ef40928f6f.md`

**ข้อค้นพบจาก live run (ตรงไปตรงมา):**
- คุณภาพ STT บนเสียง TTS+โมเดล `small`: บางช่วงถอดไม่ชัด/ผิด (เช่น "ตรงเวลานั้นได้..." เพี้ยน) — **โมเดลไม่แต่งสรุปแทน**: ใส่ `[ต้องตรวจสอบจากวิดีโอ]` และ listing ใน sections "ประเด็นที่ต้องตรวจสอบ"/"ข้อจำกัด" ตามออกแบบ (พฤติกรรม grounded ตาม AC-01/02 โดยโครงสร้าง)
- โมเดล leak ตัวอักษรจีน/ไซริลลิกปนใน output → แก้ด้วย prompt rule + `sanitize_ai_text` garble-strip (บั๊ก #12) → output ใหม่ผ่าน encoding guard 0 suspects
- Footer template มี double backtick เมื่อมี model_id (บั๊ก #13) → แก้ + regression test แล้ว; live output ล่าสุด footer ถูกต้อง
- `generated_at` + timestamp ในไฟล์ live = เวลาเครื่องจริง (14:27–14:32 +07:00)

## 5c. Second Brain integration — ผลการตรวจ source จริง (T206, 2026-12-11)

**วิธี:** ไม่มี source บนดิสก์ → แยก `app.asar` ของแอปที่ติดตั้ง (`C:\Users\user\AppData\Local\Programs\SecondBrain\resources\app.asar`, v1.1.0-beta.22) ด้วย `npx @electron/asar extract-file` แล้วอ่านโค้ดจริง (main/preload/renderer/shared) + รัน regex ของ SB กับ `videomd://` จริงด้วย node

**Stack ที่พบ:** Electron (CommonJS, ไม่ bundle) + **marked v18** + **DOMPurify 3.x** + d3/mermaid/xterm; vault เก็บเป็น .md ใน `%APPDATA%\SecondBrain\secondbrain-data\vaults\`

**ลำดับการป้องกัน link 4 ชั้น (พร้อมหลักฐาน):**
1. `src/renderer/renderer.js:3150-3153` — `DOMPurify.sanitize` ด้วย `ALLOWED_URI_REGEXP` **custom**: อนุญาตเฉพาะ `data:image/*;base64`, `http(s)/ftp(s)`, `mailto/tel/callto/cid/xmpp`, `file:` และ relative — **ตรวจแล้วด้วย node ด้วย regex ตัวเดียวกัน: `videomd://video/vid_abc123?t=42.5` → STRIPPED** (href ถูกตัด → `<a>` ไม่มี href → ไม่คลิกได้)
2. `src/renderer/renderer.js:3222-3239` — click handler: `https?://` → `openWebUrl` (ผ่าน `normalizeWebUrl`), อื่น ๆ → `openExternal` IPC ซึ่งเรียก `shell.openPath()` (**filesystem path ไม่ใช่ URI** — `videomd://...` จะพัง)
3. `src/main/main.js:377-392` — `setWindowOpenHandler` + `will-navigate`: `normalizeWebUrl` แล้ว `shell.openExternal`; catch ทุก exception → **บล็อก protocol อื่นเงียบ ๆ**
4. `src/shared/external-url.js:11` — `normalizeWebUrl` allowlist `{http:, https:}` เท่านั้น

**ข้อสรุปตรงไปตรงมา:**
- Markdown ของเรา render ใน SB ได้ (marked มาตรฐาน) แต่ **ลิงก์ `videomd://` ไม่คลิกได้** เพราะ SB บล็อก custom scheme โดย design (security-first — ถูกต้องสำหรับ app ที่รับไฟล์จากที่อื่น)
- **ไม่มี adapter ฝั่งเราที่ถูกต้องได้**: ทางเลือกที่ "ผ่าน" ได้จริงคือใส่ `file:///D:/.../video.mp4` (SB อนุญาต `file:`) แต่ (ก) เสีย timestamp seek ทั้งคู่ — เปิดทั้งคลิป ไม่ถึงวินาที, (ข) leak absolute path ใน .md ที่อาจแชร์ต่อ, (ค) ขัด blueprint ที่กำหนด `videomd://` deep-link — จึง **ไม่ทำ**
- ช่องทางที่ถูกต้อง: **SB ต้องเพิ่ม `videomd:` เข้า allowlist** — patch ขั้นต่ำ 3 จุด (ส่งให้ทีม SB ได้ทันที):
  1. `external-url.js`: เพิ่ม allowlist แบบ explicit เช่น `['http:','https:','videomd:']` + validate host/path ของ `videomd:` (ควร match กับ allowlist ฝั่งเรา: host `open`, id รูปแบบ `vid_[0-9a-f]{16}`, `t` เป็น float)
  2. `renderer.js:3152`: เพิ่ม `videomd` ใน `ALLOWED_URI_REGEXP`
  3. `renderer.js:3226-3236`: แยกเคส `videomd:` → IPC ใหม่ที่เรียก `shell.openExternal(url)` (ไม่ใช่ `shell.openPath`) + `main.js` เพิ่ม handler ที่ validate ซ้ำด้วย regex เดียวกับข้อ 1 (defense-in-depth)
- ฝั่งเราพร้อมแล้ว: `videomd://` จดทะเบียนใน HKCU แล้ว (`tests/integration/test_protocol_registration.py` — HKCU จริง round-trip ผ่าน), `app/player/open_url.py` รับ `--open-url` + validate + resolve + seek — พอ SB เรียก `shell.openExternal("videomd://open?id=...&t=...")` Windows จะ route มาที่แอปเราเอง
- **T207 (คลิกจริงใน SB) ยังทำไม่ได้จนกว่า SB จะ ship patch ข้างบน** — ห้ามอ้างว่า verified; เมื่อ SB แก้แล้วทดสอบซ้ำด้วย .md ที่ export จริงจาก `output/`
- **การตัดสินใจ (ผู้ใช้, 2026-12-11): ไม่ต้องส่ง patch นี้** — deliverable คือไฟล์ .md ที่ import เข้า SB เพื่ออ่าน/เก็บ; คลิกจากใน SB ไม่จำเป็น → AC-16 ปิดตาม fallback ของ blueprint ("adapter verified" — adapter ฝั่งเราพิสูจน์ E2E ระดับ OS แล้ว §5d); patch ข้างบนเก็บไว้เป็น optional future work เท่านั้น

## 5d. หลักฐาน live: AC-05 deep-link + seek (2026-12-11)

**ติดตั้ง:** mpv 0.42.0 ผ่าน winget (`shinchiro.mpv` → `C:\Program Files\MPV Player\mpv.exe`)

**1. Seek accuracy (mpv IPC จริง):** `scripts/live_seek_test.py` — เปิด mpv ด้วย `--start=T` แล้วอ่าน `time-pos` ผ่าน `--input-ipc-server` (named pipe):

```
[OK ] target   10.00s -> time-pos   10.00s (delta 0.00s, open+seek wall 0.4s, duration=55.1s)
[OK ] target   25.50s -> time-pos   25.50s (delta 0.00s, open+seek wall 0.3s, duration=55.1s)
[OK ] target   45.25s -> time-pos   45.25s (delta 0.00s, open+seek wall 0.3s, duration=55.1s)
RESULT: PASS (all within tolerance)
```

delta **0.00s** ทั้ง 3 target (tolerance AC-05 = 2s), เปิด+seek ใช้เวลา ~0.3–0.4s

**2. E2E deep-link (จำลองคลิกจริง):** ลงทะเบียน HKCU (`installer_registration.register()` → command = `.venv python scripts/open_url_dev.py --open-url "%1"`) แล้ว:

```
Start-Process "videomd://open?id=vid_92250d01a9ef40928f6f&t=25"
→ Windows ShellExecute → HKCU\Software\Classes\videomd → validate → resolve (DB)
→ mpv เปิด sample_thai_speech.mp4 ที่ t=25 (process จริง, window title "sample_thai_speech.mp4 - mpv")
```

**ข้อค้นพบระหว่างทาง (บั๊ก #16):** argv เดิมของ adapter ใช้ `--no-video-title-show` ซึ่ง **ไม่ใช่ option ของ mpv** (unit test เดิมใช้ fake exe จึงจับไม่ได้) → mpv 0.42 exit rc=1ทันที → แก้: ตัด flag ออก (mpv ไม่มี title OSD โดยไม่ต้องสั่ง) + เพิ่ม candidate `C:\Program Files\MPV Player\` ใน `find_player()` (winget ติดตั้งที่นั้น ไม่ใช่ `C:\Program Files\mpv\`)

**หมายเหตุ:** VLC ยังไม่ได้เปิด GUI เทียบ (mpv เป็น primary adapter แล้ว);AC-05 ปิดด้วย mpv

## 5e. หลักฐาน live: วิดีโอภาษาไทยจากคนจริง (AC-01/AC-02, 2026-12-11)

**Input:** `การเดินทาง_5_ระยะของโปรเจกต์.mp4` (ผู้ใช้ให้) — 34.06 MB, 382.4s, H.264 720p24 + AAC mono, เสียงพูดไทยคนจริง (เนื้อหา: ภาพรวมการบริหารโครงการ)

**คำสั่ง:** `python -m app.main --cli "การเดินทาง_5_ระยะของโปรเจกต์.mp4" --output-dir output\real_thai` → **EXIT 0**

**ขั้นตอนที่พิสูจน์ใน run นี้:**

| ขั้นตอน | ผล |
|---|---|
| Probe (ffprobe) | ผ่าน — ชื่อไฟล์ไทย decode ถูกต้อง (หลังแก้บั๊ก #15) |
| Extract audio | 382.4s → WAV |
| STT (faster-whisper small, CPU int8) | VAD filter removal 2.7s; **Detected language 'th' p=1.00** |
| Summarize (Open WebUI live) | 2 POST `/api/chat/completions` → **200 OK** ทั้งคู่ |
| Export | `output\real_thai\การเดินทาง_5_ระยะของโปรเจกต์_c8a8424388ed.md` (29,288 bytes, 222 บรรทัด) + `video_links.json` |
| Artifacts (DB) | `transcript_json`, `chapter_json`, `markdown` persist ของ job `job_a43963d2` (completed) |

**คุณภาพ output (ตรวจแล้ว):**

- **โครงสร้างครบตาม template**: frontmatter (video_id/filename/duration/language/provider/model) + สรุปภาพรวม + สิ่งที่จะได้เรียนรู้ + เนื้อหาตามช่วงเวลา (8 chapters) + สรุปสิ่งสำคัญ + ศัพท์สำคัญ (9 รายการ) + ข้อจำกัดและประเด็นที่ควรตรวจสอบ
- **Deep-links ถูกต้องทั้ง 8**: `videomd://open?id=vid_84d096cfc8a8424388ed&t=...` — id ตรง DB, t = 0/48/79/134/156/236/285/365 (ทั้งหมด ≤ 382s, มาจาก segment จริง ไม่แต่ง), แต่ละ chapter มี `<!-- source segments: x-y -->`
- **ศัพท์เทคนิคคงอยู่ (AC-02)**: SOW (Statement of Work), Stakeholder Register, SWOT Analysis, Project Charter, Scope Statement, EVM, CCB, QC — คงเป็นอังกฤษในประโยคไทย + มีคำอธิบายไทยกำกับ; รวมศัพท์ไทย "ไฟเขียว"
- **Grounded behavior ทำงาน (AC-02 ครึ่งหลัง)**: 12 จุด `[ต้องตรวจสอบจากวิดีโอ]`; section ข้อจำกัดระบุถ้อยคำที่ไม่ชัดจริงจาก transcript ("จากการมีประสบการณ์มาได้ดี", "สร้างรากฐานราคาที่แข็งแกร่งขึ้น") — **ไม่แต่งเนื้อหาแทน**
- **Sanitizer ทำงาน**: garble chars (CJK/ไซริลลิก) = **0** ในไฟล์ output (โมเดล live เคย leak ใน run ก่อน ๆ — garble-strip กันได้สำเร็จ)
- **Security**: `video_links.json` เก็บเฉพาะ filename (ไม่มี absolute path)

**Quality caveats (ตามตรง):** โมเดล `small` บน CPU ถอดเสียงบางช่วงไม่ครบถ้วน ("โปรเจก" ขาด "ต์" หลายจุด, ประโยคบางส่วนไม่ชัด) — เป็นข้อจำกัดของโมเดล ไม่ใช่ pipeline bug; กลไก flag/ข้อจำกัดครอบคลุมจุดเหล่านั้นแล้ว; ถ้าต้องการ accuracy สูงขึ้น ใช้โมเดล `medium`/`large-v3` (config `stt_model`)

**Job history ใน DB:** job แรกของวิดีโอนี้ = `failed` (บั๊ก #15 cp874 — error ถูกบันทึกไว้), job ตามมา = `completed` — พิสูจน์ error persistence ด้วย

## 5f. หลักฐาน build + install/uninstall จริง (T501/T504, 2026-12-11)

**Build (PyInstaller onedir):** `dist/VideoToMarkdownAI/` = 1366.2 MB (exe 65 MB) — bundle templates + ffmpeg/ffprobe ใน `_internal`; ไม่ bundle torch (ไม่ถูก import), ffplay, model; `--selftest` rc=0 (import chains + template + ffmpeg resolve จาก `_MEIPASS`), invalid-URI rc=2

**Install จริง (`scripts\install.ps1`):**

| จุดตรวจ | ผล |
|---|---|
| Copy → `%LOCALAPPDATA%\Programs\VideoToMarkdownAI` | OK |
| Start Menu shortcut | OK |
| `--register-protocol` (HKCU) | rc=0; owner=`VideoToMarkdownAI`; command=`"...Programs\VideoToMarkdownAI\VideoToMarkdownAI.exe" --open-url "%1"` |
| Post-install selftest (exe ที่ติดตั้ง) | rc=0 |
| Invalid URI ผ่าน exe ที่ติดตั้ง | rc=2 (contract ถูก) |
| **OS deep link ผ่าน exe ที่ติดตั้ง** | `Start-Process "videomd://open?id=vid_92250d01a9ef40928f6f&t=25"` → ShellExecute → HKCU → exe ที่ติดตั้ง → mpv เปิดจริง (ยืนยันด้วย process list แล้วปิด) |

**Uninstall จริง (`scripts\uninstall.ps1`):** rc=0; registry `videomd` key **หาย**; install dir **หาย**; shortcut **หาย**; `%LOCALAPPDATA%\VideoToMarkdownAI` (config/DB/data) **ยังอยู่** (default ไม่ purge)

**Upgrade scenario:** รัน `install.ps1` ซ้ำ → ไฟล์ถูกแทน + registry re-point + owner marker กลับมา — OK

**หมายเหตุ tooling:** PowerShell `&` ไม่รอ GUI-subsystem exe → smoke/install scripts ใช้ `Start-Process -Wait -PassThru` ทั้งหมด (บั๊ก #18)

## 5g. หลักฐาน live: visual enrichment (T407, 2026-12-12)

**Probe — model live รับ image input หรือไม่:** ส่งเฟรมสังเคราะห์ (fixture tone — ไม่ใช่เนื้อหาส่วนตัว) ผ่าน OpenAI vision message format (`image_url` + base64 data-URI) ไปที่ `https://172.29.84.14` model `vllm/Qwen/Qwen4-35B-A3B-FP8` → **HTTP 200 + คำอธิบายภาพจริง** ("ภาพสีดำทั้งหมด ไม่เห็นรายละเอียดหรือวัตถุใดๆ ชัดเจน" — ตรงกับเฟรม solid color จริง) → model รองรับ vision

**Full pipeline run (vision เปิด, privacy approved — รันกับ config ในหน่วยความจำเท่านั้น ไม่แก้ config.json ของผู้ใช้ + SQLite DB ชั่วคราว):**

| จุดตรวจ | ผล |
|---|---|
| วิดีโอ | `การเดินทาง_5_ระยะของโปรเจกต์.mp4` (382s — สไลด์ + ไทย/อังกฤษปน; วิดีโอเดียวกับที่ผู้ใช้อนุมัติให้รัน live ใน §5e) |
| Elapsed | 585.5s (STT CPU int8 + vision calls + summarize) |
| Output | `output/live_vision_demo/การเดินทาง_5_ระยะของโปรเจกต์_8e4d481aba5b.md` (43,908 bytes) |
| Frames | 4 เฟรมบนดิสก์ (`*_frames/frame_0000..0003.jpg`), 4 image refs ใน .md — **relative ทั้งสิ้น, missing = 0** |
| Evidence grounding | คำอธิบายตรงเนื้อหาสไลด์จริง: สไลด์ "ระยะที่ 3" สีเขียวมรกต/teal + compass N/E/S/W + กล่อง EVM/CCB/Risk Monitoring/QC + ป้าย "NotebookLM" มุมล่างขวา (ตรวจเทียบเฟรมจริง — ไม่ใช่เนื้อหาแต่ง) |
| Unmatched frames | 1 เฟรม (t=00:03:44) ตกเป็น unmatched → ไป section "ภาพเฟรมที่ไม่ผูกกับบทใด" — **ไม่ถูกยัดเข้าบท** (กติกา T403 ทำงานกับของจริง) |
| Review markers | OCR ไม่ชัด → `[ต้องตรวจสอบจากวิดีโอ]` ปรากฏใน evidence notes + limitations |
| Review questions (T406) | 6 ข้อจากเนื้อหาจริง (เช่น "EVM, CCB และ QC ... มีหน้าที่ต่างกันอย่างไร?") |
| Garble | CJK = 0, Cyrillic = 0 (sanitizer + prompt rule ทำงานกับโมเดลเดียวกับที่เคย leak ใน §5b) |
| Source video | ไม่ถูกแตะ (ffmpeg อ่านอย่างเดียว) |

**ข้อจำกัดที่บันทึกไว้ตรง ๆ:**
- วิดีโอนี้ไม่มี **code screenshot** — ทาง `contains_code → needs_review` ยังพิสูจน์ด้วย unit tests เท่านั้น (`test_vision.py`, `test_vision_merge.py`); ยังไม่มี live evidence กับเฟรมโค้ดจริง
- ประเมินด้วยวิดีโอ 1 เรื่อง (ไม่ใช่หลายสไตล์/หลาย provider) — coverage เพิ่มได้เมื่อผู้ใช้ให้วิดีโอเพิ่ม
- ผลรันเต็มเก็บไว้ที่ `output/live_vision_demo/` (รวมโฟลเดอร์เฟรม) เพื่อตรวจเองได้

## 5h. หลักฐาน manual GUI check (2026-12-14 — T503/T305/T114/T202)

รัน GUI จริงใน sandbox (`LOCALAPPDATA` ชั่วคราว แยกจากข้อมูลจริง + DB/shards ของตัวเอง, API key ว่าง — ไม่แตะ Credential Manager ของ Windows user) — ผู้ใช้กดเองทุกปุ่ม ผมตรวจหลักฐานบนดิสก์/DB/log หลังทุกขั้นตอน:

| งาน | ผล | หลักฐาน |
|---|---|---|
| T503 first-run wizard | **VERIFIED** | ผู้ใช้ผ่านหน้า 1–3 + Test Connection + Finish สำเร็จ → sandbox `config.json` ถูกบันทึกครบ (provider/model/values) |
| T305 queue worker (fail path) | **VERIFIED** | ตั้ง `base_url` ชี้ server ที่ไปไม่ถึง → กด Start → job `…0000000000002` → Error column `E_PROVIDER_UNREACHABLE` + ข้อความไทย; DB ยืนยัน `state=failed` + `error_code` |
| (bonus) T305 live end-to-end | **VERIFIED** | รันจริงกับ provider จริง: STT ไทย p=0.96 + 2× POST `/api/chat/completions` 200 OK → job completed + output `.md` จริง |
| T114 preview edit-save (AC-18) | **VERIFIED** | แก้ข้อความ → "บันทึก (ยืนยันการเขียนทับ)" → dialog ยืนยัน → เฉพาะ disposable copy เปลี่ยน (mtime +22 bytes), ไฟล์อื่นไม่แตะ |
| T202 relink | **VERIFIED** | mpv เปิดไฟล์จริง (screenshot) → rename ไฟล์ → กดเปิดซ้ำ → dialog Relink → เลือกไฟล์ใหม่ → DB อัปเดต path เป็นไฟล์ที่มีจริง |

ระหว่างทางพบบั๊ก #22–#28 (บันทึกใน §6) — ทั้งหมดแก้แล้วพร้อม regression tests; findings ที่ไม่ถือเป็นบั๊ก (candidate improvements): ไม่มี dialog เฉพาะ provider-failure (error อยู่ในตาราง), warning "เปิดวิดีโอไม่สำเร็จ (code 3)" เด้งหลัง relink สำเร็จ (misleading), ช่อง key ใน wizard เป็นจุดแสดงจุดแต่ค่าไม่ถูกส่งเข้า log/config

## 5i. หลักฐาน manual check: Round 1 (Meetily) (2026-12-15)

ผู้ใช้ทดสอบบน exe ที่ติดตั้งจริง — รอบแรก PID 5900 (build fix #38), รอบยืนยันสุดท้าย PID 21536 (build หลังบั๊ก #39/#40):

| รายการ | ผล | หลักฐาน |
|---|---|---|
| A4 ขนาดฟอนต์ใน Settings (การแสดงผล) | **VERIFIED** | รอบแรก "ไม่เห็นเปลี่ยนเลย" → พบบั๊ก #38 (§6) → แก้ + ship รอบใหม่ → ผู้ใช้ยืนยัน "ได้แล้ว" (ตัวอักษรทั้งแอปเปลี่ยนจริง) |
| A1 แท็บ Transcript | **VERIFIED** | screenshot ผู้ใช้ (15/12 10:50): แท็บ "Transcript" แสดง 32 ท่อนพร้อม timestamp (00:00:13…00:07:34) + hint คลิกเพื่อ seek; การคลิก → mpv seek ใช้ adapter ที่ live verify แล้วใน §5d (AC-05) |
| A2 คัดลอก / Export / Re-run (AC-18) | **VERIFIED (Export)** | ผู้ใช้: "Export เป็น Html และ txt ได้"; ส่วน คัดลอก/Re-run ไม่มีรายงานจากผู้ใช้ (ปุ่มมีจริง + regression tests ครอบคลุม) |
| A3 drag-and-drop Import | **VERIFIED** | ผู้ใช้: "ลากไฟล์ .mp4 เข้าหน้า Import ได้" |
| Test Connection หลังแก้ #39/#40 | **VERIFIED** | ผู้ใช้: "Test Connection ผ่าน" (config กู้คืน + diagnose() แสดงสาเหตุจริง) |

หมายเหตุ: งานเก่าที่ไม่มี sidecar `<stem>.transcript.json` ต้องกด "รันซ้ำ (Re-run)" สักครั้งก่อนจึงจะเห็นแท็บ Transcript

**Round 1 ปิดอย่างเป็นทางการ 2026-12-15** — A1–A4 + #38 + #39/#40 ครบ; ไปต่อ Round 2 (เลือกโมเดล STT)

## 5j. หลักฐาน manual check: Round 2 — เลือกโมเดล STT (2026-12-15)

ผู้ใช้ทดสอบบน exe ที่ติดตั้งจริง (PID 29312, build Round 2):

| รายการ | ผล | หลักฐาน |
|---|---|---|
| การ์ด STT ใน Settings + เลือกโมเดลได้ | **VERIFIED** | ผู้ใช้: "ทดลองใช้ ใช้โมเดล medium ได้แล้วครับ" |
| โมเดล `medium` ติดตั้งในเครื่อง + ใช้ถอดเสียงได้ | **VERIFIED** | download จาก HF `Systran/faster-whisper-medium` ผ่าน proxy (model.bin 1457.1 MB) + load-verify `WhisperModel(int8)` OK ก่อนติดตั้ง + copy เข้าแอป (4 ไฟล์ 1459.7 MB) |

**Round 2 ปิดอย่างเป็นทางการ 2026-12-15** — ไปต่อ Round 3 (Record audio + WASAPI loopback spike)

## 5k. หลักฐาน manual check: Round 3 — หน้า Record (2026-12-15)

ผู้ใช้ทดสอบบน exe ที่ติดตั้งจริง (Round 3 build, PID 42656):

| รายการ | ผล | หลักฐาน |
|---|---|---|
| Round 3ครั้งแรก: ถอดเสียง YouTube ได้ realtime | **VERIFIED** | screenshot: transcript `[00:00:00 → 00:00:05] Go, go, go...` ฯลฯ + level meter + จับเวลา |
| บั๊ก #41: เวลายังเดิน + ข้อความยังขึ้นต่อหลังกด Stop | **FOUND → FIXED** | screenshot ผู้ใช้ (Stop @02:16 → เวลาดู 04:23) → fix `0d9056d`: จับเวลาทันที + status "กำลังถอดเสียงส่วนที่เหลือ…" |
| หลังแก้ #41: Stop แล้วเวลายืน + สถานะ "อัดเสร็จ" + ปุ่มบันทึกพร้อม | **VERIFIED** | screenshot ผู้ใช้: ยืนที่ 00:40 (จุดกด Stop), สถานะ "อัดเสร็จ (00:01:24) — บันทึกไฟล์เสียงหรือ Transcript ได้", transcript ครบ 4 ท่อนพร้อม timestamp |

**Round 3 ปิดอย่างเป็นทางการ 2026-12-15** — ไปต่อ Round 4 (realtime translation + cloud opt-in gate)

## 5l. หลักฐาน live: บั๊ก #47 capture fix — probe ของโค้ดที่ ship บน loopback จริง (2026-12-17)

Probe `probe47_ship.py` เรียก `Recorder.run` ของโค้ดจริง (`app/audio/capture.py` หลังแก้) บนอุปกรณ์ loopback จริงของผู้ใช้ (index 23 'Headphones (ERAZER XP7) [Loopback]', 44.1 kHz stereo) — เล่นโทนเทสต์ 22 วิผ่าน SoundPlayer แล้วอัด 10 วิ:

| รายการ | ผล | หลักฐาน |
|---|---|---|
| สัดส่วนความยาวไฟล์ vs wall clock | **VERIFIED** | `wall=10.01s file=9.98s ratio=0.997` (ลูปเดิมบนเครื่องนี้: ratio 2.136) |
| หน้าต่างเสียงตัดที่ขอบเขตแม่นยำ | **VERIFIED** | window 0 = 220500 เฟรม (5.000s เป๊ะ), window 1 (tail) = 219773 (4.984s) |
| เสียงจริงอยู่ในไฟล์ครบ ไม่ถูก silence ทับ | **VERIFIED** | loud bins 94/99 (94.9%), silent gaps ≥0.1s ภายในโทน = **0** |
| สัญญาณตรงต้นทาง | **VERIFIED** | correlation envelope กับโทนต้นทาง = 0.991 |
| เคสเงียบ (จาก probe ก่อนหน้า) | VERIFIED | ratio 0.997 ไม่บล็อก (spike finding คงอยู่) |

**หมายเหตุ**: ผู้ใช้ต้อง manual re-test เคสอัดเดิม (วิดีโอ/เสียงที่เล่นตอน 09:48) ยืนยันว่า transcript ไม่ว่างอีก — หลักฐาน user-side จะเพิ่มใน §5m หลัง re-check

## 5m. หลักฐาน manual re-test: บั๊ก #47 ปิด — transcript ไม่ว่างแล้ว + เซสชันเต็มจบสวย (2026-12-17)

ผู้ใช้ re-test บน exe ที่ ship แล้ว (#47, commit `65f5921`) — อัดเซสชันจริง 11:31 (วิดีโอไทย ~6.4 นาที):

| รายการ | ผล | หลักฐาน |
|---|---|---|
| #47: transcript ไม่ว่างเปล่า + ภาษาไทยถูกต้อง | **VERIFIED** | screenshot ผู้ใช้: realtime transcript ภาษาไทยอ่านออก + คำแปลไทย, สถานะ "ภาษา: th (ล็อกทั้งเซสชัน) · ตัดท่อน…39" (เดิม: ว่างเปล่า + ล็อก 'en') |
| capture wall-vs-file ratio ในเซสชันจริง | **VERIFIED** | app.log 11:31:53 `record capture finished: wall=385.9s file=385.7s ratio=0.999` (เดิม 2.136) |
| full-pass language vote ทั้งไฟล์ | **VERIFIED** | app.log 11:34:01 `votes=[('th',0.99)×4] -> 'th'` (prob ~0.99 ทุก slice) |
| full-pass จบครบ + แปล | **VERIFIED** | app.log: transcribe(vad=True) 101 raw segments @11:56:15 → gate kept=46 (unclear=52 foreign=3 repetitive=0) → translate 46 ท่อน (httpx 200 ทุกคำขอ) → `full-pass done: 46 segments` @11:58:03 |
| auto-save .wav (#45 C) | **VERIFIED** | `output-program/record_20261217_113348.wav` 64.9 MB |

**อาการใหม่ที่พบจากเซสชันนี้** (ไม่ใช่ regression ของ #47): full-pass transcribe ใช้เวลา 22 นาที 14 วิบนไฟล์ 385.7 วิ (3.45x realtime) ระหว่างนั้นสถานะไม่แสดง progress + ปุ่มบันทึกล็อก → ผู้ใช้รายงาน "โปรแกรมเหมือนค้าง/ช้า" → เปิดติดตามเป็น **บั๊ก #48** (ดู TASK_STATUS)

**บั๊ก #47 ปิดอย่างเป็นทางการ 2026-12-17** — ผู้ใช้ยืนยันด้วยตาเห็นผล Thai ที่ถูกต้องบน exe ที่ ship จริง

## 5n. หลักฐานอัตโนมัติ: ฟีเจอร์ #49 — ไฟล์เสียงล้วน (.wav/.mp3) ผ่าน probe + pipeline ครบเส้น (2026-12-17)

บริบท: ผู้ใช้บันทึก .wav จากหน้า Record สำเร็จแล้ว (#48) แต่ Import เดิมรับเฉพาะ .mp4 และ `probe_video` ปฏิเสธไฟล์ที่ไม่มี video stream — ขยายเป็น allowlist 9 ฟอร์แมต (`app/media/formats.py` กลาง) + probe ยอม audio-only; หลักฐานการทดสอบ:

| รายการ | ผล | หลักฐาน |
|---|---|---|
| `probe_video` ไฟล์เสียงล้วน wav (pcm_s16le, สร้างด้วย ffmpeg lavfi) | **PASS** | `video_codec=""`, `width=height=0`, duration ~2 วิ, ไม่ raise (เดิม: `VideoInvalid("ไม่มี video stream")`) |
| `probe_video` ไฟล์ mp3 (libmp3lame) | **PASS** | `audio_codec="mp3"`, ไม่ raise |
| ไฟล์เสียงปลอม (bytes มั่ว ชื่อบันทึกเป็น .wav) | **PASS** | ยัง raise `ProbeFailed/VideoInvalid` ตามเดิม — การตรวจไม่หลวม |
| allowlist + scan (recursive/flat) + case-insensitive | **PASS** | 18 เคสใน `tests/unit/test_bug49_audio_import.py` |
| ImportPage drag-drop .wav/.mp3 → pending (.txt ยังกรอง) | **PASS** | เคส GUI offscreen |
| **e2e pipeline บน .wav** (probe → ffmpeg extract → stub STT → MockProvider → .md) | **PASS** | `tests/integration/test_pipeline_e2e.py::test_pipeline_end_to_end_audio_only_wav`: job completed, frontmatter `lecture.wav`, manifest `relative_path=lecture.wav`, duration > 0 |
| suite ทั้งก้อน | **PASS** | **460 passed + 4 skipped (464 collected)** — จาก 441 ของ #48 (+22 unit #49, +1 e2e) |

หมายเหตุ: การบันทึกเป็น .mp4 แทนการขยายรายการไฟล์ถูกปฏิเสธด้วยเหตุผลด้านคุณภาพ (re-encode AAC แบบ lossy + pipeline decode กลับเป็น 16kHz PCM เสมอ = work ซ้ำซ้อน) — ดู TASK_STATUS #49

## 5o. หลักฐาน: ฟีเจอร์ #50 — ลิงก์ YouTube → ดาวน์โหลดจริง → probe ผ่าน (2026-12-17)

บริบท: ผู้ใช้ขอ "ใส่ link youtube แล้วแปลงเป็น markdown"; engine ใหม่ `app/media/youtube.py` (yt-dlp + ffmpeg ที่ bundle) + แถบลิงก์บนหน้า Import + CLI `--url`; หลักฐานการทดสอบ:

| รายการ | ผล | หลักฐาน |
|---|---|---|
| URL allowlist —YouTube จริง 9 เคส (watch/youtu.be/music/m/schemeless/whitespace) | **PASS** | `tests/unit/test_feature50_youtube.py` |
| URL allowlist —host ปลอม 10 เคส (`youtube.com.evil.com`, `youtube.com@evil.com`, `youtu.beX`, `javascript:`, `ftp:` ฯลฯ) | **PASS** | ปฏิเสธทุกเคสด้วย `VideoInvalid`; allowlist เป็น closed set (ล็อกในเทสต์) |
| ดาวน์โหลด**จริงกับเน็ต** (คลิปสาธารณะ "Me at the zoo", 19 วิ) | **PASS** | `Me at the zoo [jNQXAC9IVRw].webm` = 0.25 MB (bestaudio ไม่ re-encode) + progress hook รายงาน %/ความเร็ว/ETA ครบ |
| ไฟล์ดาวน์โหลดผ่าน `probe_video` (entry ของ pipeline) | **PASS** | `has_audio=True`, `audio_codec=opus`, duration 19.0 วิ, audio-only (video_codec="") |
| opts ที่ส่ง yt-dlp (audio default / video merge mp4 / ffmpeg_location = โฟลเดอร์ / noplaylist / outtmpl `ชื่อ [id].ext`) | **PASS** | spy ผ่าน fake `yt_dlp` module — suite ไม่ต่อเน็ต |
| cancel + error map ไทย (private/unavailable/region/age/membership/unsupported) | **PASS** | `YoutubeDownloadError` E_YT_DOWNLOAD + ข้อความไทยทุกเคส |
| UI ImportPage (widget/ล็อกปุ่ม/done→pending/fail→warning) + worker bridge (แพทเทิร์น #27/#31) | **PASS** | เทสต์ offscreen + worker run ตรง |
| CLI `--url` ลิงก์ไม่ถูกต้อง → rc=1 (ก่อนแตะเครือข่าย) | **PASS** | validate ก่อน download เสมอ |
| suite ทั้งก้อน | **PASS** | **510 passed + 4 skipped (514 collected)** — จาก 460 ของ #49 (+50) |

ข้อจำกัด v1 (ระบุใน MANUAL §2a): คลิป login/age-restricted/membership ไม่รองรับ (ไม่มี cookies), playlist ดึงคลิปเดียว (`noplaylist`), yt-dlp ถูก pin ตอน build — เมื่อ YouTube เปลี่ยนระบบต้อง ship เวอร์ชันใหม่พร้อม yt-dlp ที่อัปเดตแล้ว

**ปิด 2026-12-17**: ผู้ใช้ manual ใช้งานจริงและยืนยัน ("ครับ ได้แล้วครับ") — รวมถึงสอบถามแล้วเข้าใจว่า "รวมวิดีโอ (mp4)" เป็นตัวเลือกเฉพาะเมื่อใช้ Vision (ไม่ติ๊กสำหรับการถอด/สรุปเนื้อหาปกติ)

## 6. บั๊กที่พบและแก้จาก tests ระหว่างพัฒนา

- **#54 (17/12/2026)**: status bar/ปุ่มกู้ sidebar อยู่นอกจอหลังซ่อนในหน้าต่าง maximized → header ปุ่มแยกจาก status bar + scroll viewport + _PageStack bounds ตามหน้า active; native tests ตรวจ rect อยู่ใน available screen หลัง toggle โดยไม่ maximize ซ้ำ
- **#55 (17/12/2026)**: Preview ว่างหลังคลิกลิงก์วิดีโอ เพราะ QTextBrowser default navigation setSource(videomd://...) หลัง anchorClicked → setOpenLinks(False); real-click baseline ล้มก่อนแก้และ regression native Windows 2 เคสผ่านหลังแก้ (จำลอง player success/error)

เพิ่มเติม 17/12/2026 (#51–#53):

- **#51**: หลังเพิ่มงานไปหน้า Record เพราะ hardcode index 1; ใช้ stack.indexOf(queue_page) แทน — เทสต์กดปุ่มเพิ่มงานจริงและตรวจหน้าปลายทาง
- **#52**: refresh สร้าง widget ซ้ำและ selection อิงเลขแถว; ใช้ snapshot/widget เดิมและเลือกตาม job_id — เทสต์ progress bar identity, reorder, ลบงานที่เลือก, hidden selection, scroll, ค้นหา error เต็ม และตารางอ่านอย่างเดียว
- **#53**: fresh install ดึง PyAV 19 ซึ่งลบ metadata_errors ทำให้ real STT tests ล้ม 3 ข้อ; จำกัด av>=16.1,<19 (ทดสอบ 16.1.0 ตาม lock) และ selftest decode เสียงสังเคราะห์เพื่อจับกรณี import ผ่านแต่ถอดรหัสไม่ได้ — real STT 3 ข้อกลับมาผ่าน และ regression จำลอง decode TypeError จับได้

รายการประวัติเดิม:

1. `db.migrate()` query `schema_version` ก่อนตารางเกิด → bootstrap ก่อน
2. `build_link` ปฏิเสธ finite seconds ทุกค่า (inverted check) → `math.isfinite`
3. `AppConfig.load()` ข้าม `VIDEOMD_PROFILE` env override เมื่อไม่มีไฟล์ config
4. `OpenWebUIProvider` ไม่ส่ง Bearer headers ที่สร้างไว้
5. `validate_overview` ปน glossary warnings ลง `limitations` ที่ผู้ใช้เห็น
6. `_run_cli` สาขา mock ส่ง provider=None → pipeline fail (แก้: สร้าง MockProvider)
7. Frontmatter title ถูก markdown-escape → YAML parse ผิด (แก้: raw ใน YAML, escape เฉพาะ heading)
8. Template footer italic ปิดผิดตำแหน่ง
9. OpenRouter hardcode endpoint ทั้งที่ validation บังคับ base_url + 401 ไม่ map เป็น auth error
10. **CLI รัน STT ไม่เจอโมเดลในเครื่อง** — ชื่อ `small` ไม่ resolve ไป `tools/models/faster-whisper-small/` (faster-whisper พยายามดึงจาก Hub) → เพิ่ม `resolve_local_model` (local-first) + tests 3
11. **Prompt มี garble ปน + token หาย** — แก้ prompt ครั้งหนึ่งมีตัวอักษรจีน/ไซริลลิกปน และ token `CHAPTERS_JSON`/`OVERVIEW_JSON` หาย → MockProvider dispatch พัง (3 e2e tests fail) → เขียน prompts ใหม่ + `tests/unit/test_prompts.py` (4 tests: dispatch tokens, markers, garble-free)
12. **โมเดล live leaking CJK/ไซริลลิก** เข้า output ไทย (พบใน `output/live_demo` ครั้งแรก: มีตัวอักษรจีนปนกลางประโยคไทย + คำไซริลลิกปนใน summary) → (ก) เพิ่มกฎ script-purity ใน system prompt (ข) `sanitize_ai_text` strip script ranges ที่ encoding guard flag (defense in depth) + tests 3 — output ใหม่: 0 suspects
13. **Template footer double backtick** — `{% if summary_model %}` มี backtick เกิน → `` `openwebui`` `` เมื่อมี model (live run พบ; mock tests ไม่เจอเพราะ model_id ว่าง) → แก้ template + regression test (มี/ไม่มี model, backtick balanced)
14. **Sample generator ใช้ uuid4** → filename เปลี่ยนทุกครั้งที่ regenerate, artifact เก่าค้างใน `docs/samples/` → pin `FIXED_VIDEO_ID` + ลบของเก่าก่อนสร้าง (filename now stable: `sample_tone_6s_000000000001.md`)
15. **Thai filename ทำลาย subprocess media calls** (พบจริงจาก `การเดินทาง_5_ระยะของโปรเจกต์.mp4`): `subprocess.run(..., text=True)` ไม่ระบุ encoding → decode stderr ของ ffprobe/ffmpeg ด้วย cp874 (locale ไทย) → `UnicodeDecodeError` ใน reader thread → stdout เป็น `None` → JSON parse ล้ม (`E_UNKNOWN`) → แก้ `app/media/probe.py` + `app/media/ffmpeg.py` เป็น `encoding="utf-8", errors="replace"` + regression tests 2 ตัว (Thai filename ทั้ง probe และ extract) — `tests/unit/test_media.py` 9 passed
16. **mpv argv มี phantom option `--no-video-title-show`** (พบเมื่อติดตั้ง mpv 0.42.0 จริง): option นี้ไม่มีใน mpv → `Fatal error` rc=1 ทุกครั้งการ launch; unit tests เดิมผ่านเพราะใช้ fake exe (cmd.exe) ที่ไม่ validate option → แก้: ตัด flag ออก +docstring ระบุเวอร์ชันที่ verify แล้ว (`docs/TEST_REPORT.md` §5d)
17. **`cloud_opt_in` ของ OpenRouter ไม่ถูกบังคับที่ config level** (พบโดย `scripts/security_fuzz.py` §9.4): เดิมบังคับแค่ที่ provider layer — config ที่ไม่มี opt-in ผ่าน `validate_for_use()` ได้ → เพิ่ม fail-fast ใน `ProviderConfig.validate_for_use()` + regression test `test_openrouter_requires_explicit_cloud_opt_in` (บังคับ 2 ชั้น)
18. **วัด exit code ของ windowed exe ผิดใน PowerShell** (พบระหว่าง T501 smoke test): `& exe` ของ PowerShell **ไม่รอ** GUI-subsystem process → `$LASTEXITCODE` เป็นค่าเก่า (false result) → แก้ `build_windows.ps1`/`install.ps1`/`uninstall.ps1` ใช้ `Start-Process -Wait -PassThru` ทุกครั้งที่เรียก exe ที่ build แบบ `--windowed`
19. **PS 5.1 parse `.ps1` เป็น ANSI เมื่อไม่มี BOM** (พบระหว่าง T501): อักขระ non-ASCII (em dash) ใน build script ทำให้ parse error ทั้งไฟล์ → กติกา: `.ps1` ทั้งหมด ASCII-only (คอมเมนต์/ข้อความภาษาอังกฤษ), ข้อความไทยอยู่ใน Python/Qt layer
20. **การแทรก `VisionConfig` ทำ `ProviderConfig.validate_for_use` หาย** (พบระหว่าง T402, Phase 4): แก้ `app/core/config.py` โดยวาง block ใหม่ทับ → validation (base_url scheme, HTTP opt-in, model_id, openrouter cloud opt-in) หายไปเงียบ ๆ → 37 tests ตก → กู้คืน method + regression tests ใน `test_config.py`
21. **State `visualizing` ชน CHECK constraint ใน SQLite schema** (พบระหว่าง T405 integration): `JOB_STATES` เพิ่มค่าใหม่ไม่ได้เพราะ schema เดิมมี CHECK listing states — table-recreation migration มีต้นทุนเกินจำเป็น → ตัดสินใจให้ vision stage reuse state `"summarizing"` (progress 0.85) แทน
22. **First-run wizard crash ตอนกด Finish** (พบจริงใน manual GUI check 2026-12-14, T503): `wizard.exec() != wizard.Accepted` — PySide6 6.12 (Qt 6.12) ตัด inherited enum access ผ่าน instance (`QDialog.Accepted`) → `AttributeError: 'Wizard' object has no attribute 'Accepted'` → config ไม่ถูกบันทึก เงียบ ๆ (caught ใน `_run_gui`) → แก้เป็น scoped `QtWidgets.QWizard.DialogCode.Accepted` + regression test `test_run_wizard_rejected_path_does_not_crash` (fake wizard ไม่มี attribute `Accepted` เหมือนของจริง — ยืนยันทั้ง path Rejected/Accepted ไม่ crash); probe ยืนยันแล้วว่า `QMessageBox.Yes` (unscoped, own-class) ยังใช้ได้ → `markdown_preview.py`/`import_dialog.py` ปลอดภัย
23. **ข้อความ Test Connection misleading ตอน TLS fail** (พบใน manual check เดียวกัน): sandbox ไม่มี `ca_bundle_path` → self-signed cert ของ Open WebUI Local CA verify ไม่ผ่าน → `health_check` return False → แสดง "provider ตอบไม่ใช่ 200" ซึ่งเข้าใจผิด (ไม่ใช่เรื่อง status code) → (ก) แก้ข้อความใน wizard เป็น "... หรือเชื่อมต่อ/TLS ล้มเหลว (ตรวจ base_url, cert/CA ของ server, key หรือ service)" (ข) **เพิ่มช่อง "CA bundle (TLS/cert)" + ปุ่มเลือกไฟล์ในหน้า provider ของ wizard** — verify แล้วว่าใส่ `certs/openwebui_local_ca.pem` แล้ว health_check = True กับ server จริง; `WizardResult.apply` Carry `ca_bundle_path` มาพร้อม provider (ทดสอบใน `test_apply_sets_all_fields`)
24. **`AppConfig.save()` ไม่สร้างโฟลเดอร์ปลายทาง** (พบระหว่างแก้ #22): ถ้า `app_data_dir()` ยังไม่เกิด (เช่น GUI flow ที่ไม่เรียก `setup_logging` ก่อน) `write_text` จะ `FileNotFoundError` → เพิ่ม `config_path.parent.mkdir(parents=True, exist_ok=True)` ใน `save()` + regression test (save ลง path ที่ nested ยังไม่มีโฟลเดอร์)
25. **หน้า Settings ทำ `ca_bundle_path` หาย + ไม่มีช่องให้กรอก** (พบใน manual check 2026-12-14 — ผู้ใช้กด Test Connection ที่หน้า Settings ไม่ผ่านแม้ใช้ server จริง): `_current_config()` ไม่รวม `ca_bundle_path` → ทุกครั้งที่ผู้ใช้กด "บันทึกการตั้งค่า" ค่า CA ใน config ถูก overwrite เป็นว่าง + UI ไม่มีช่องกรอก → เพิ่มช่อง "CA bundle (TLS/cert)" + ปุ่มเลือกไฟล์ (เหมือน wizard) + รวม field ใน `_current_config`/`_load_provider` + แก้ข้อความ fail ให้ครอบคลุม TLS + regression tests 2 ตัว (`tests/unit/test_provider_settings.py`)
26. **หน้า Settings ไม่ pre-select provider ตาม config** (พบระหว่างเขียน test ของ #25): combo แสดงตัวแรกตามลำดับ `known_provider_ids()` (lmstudio) ไม่ใช่ `cfg.provider.provider_id` → ผู้ใช้ที่เปิดหน้ามาแล้วยกดบันทึกทันทีจะ **overwrite config ด้วย provider ผิด + ฟิลด์ว่าง** → แก้: `findData(cfg.provider.provider_id)` + `setCurrentIndex` ตอนสร้างหน้า + regression test
27. **ปุ่ม "เริ่มงานที่รอ" crash ทันที** (พบใน manual check 2026-12-14 — T305): `'QueueWorker' object has no attribute 'start'` + `'Signal' object has no attribute 'connect'` — PySide6 6.12 (Qt 6.12) ตัด inherited `QThread.start()`/`isRunning()` ออกจาก `QRunnable` instance (และ Signal ที่ประกาศบน QRunnable ก็ไม่ถูก bind — เข้าถึง `.connect`/`.emit` ทำให้ process crash ทันที) → แก้: schedule ผ่าน `QtCore.QThreadPool.globalInstance().start(worker)` + `QueueWorker.finished_all` เปลี่ยนจาก Qt Signal เป็น `_FinishedCallback` (plain object, `connect()`/`call()`) + `wait_finished()` (threading.Event) สำหรับตรวจว่าจบหรือยัง + `QueuePage` track worker เองด้วย list (ไม่มี `isActive()` แล้ว) + mock provider สร้างใน worker เองเมื่อ cfg เป็น mock (ไม่ผ่าน manager registry) + regression tests 2 ตัว (`tests/unit/test_queue_worker.py`: พิสูจน์ absence ของ `.start`, กด Start จริงแล้ว job รันครบ stage → completed)
28. **กด "เปิด output" แล้วดูไม่มีอะไรเกิดขึ้น** (พบใน manual check 2026-12-14 — T114): `open_output` เชื่อมตรงเข้า `preview_page.load_file` เท่านั้น — ไฟล์ถูกโหลดเข้า `PreviewPage` ซึ่งอยู่ใน stack แต่ **nav ไม่สลับหน้า** (preview อยู่ใต้ nav item "Completed") → ผู้ใช้ยืนหน้า Queue จึงไม่เห็นอะไรเลย → แก้: `_on_open_output()` โหลดแล้ว `nav.setCurrentRow(stack.indexOf(preview_page))` + regression test `test_main_window_open_output.py` (กดปุ่มจริง → nav สลับ + editor มีเนื้อหา)
29. **ระหว่าง STT ยาว ๆ ไม่เห็นความคืบหน้าเลย + ปุ่มยัง Active กดซ้ำได้** (พบใน manual use 2026-12-14 — ผู้ใช้รันวิดีโอ ~17:50 จริง): ต้นเหตุ 2 ชั้น — (ก) `whisper_engine` เรียก `progress_callback` จริงทุก ~0.5s แต่ `pipeline.stt_progress` แค่เรียก callback ในหน่วยความจำ **ไม่ persist ลง DB** → ตาราง Queue (refresh ทุก 2s) เห็น 0% ค้างทั้งช่วง + (ข) `QueuePage` ไม่มี gating ใดๆ — Start/Retry กดย้ำได้ระหว่างรัน, ปุ่มเปิด output/วิดีโอ/ยกเลิก enabled แม้ไม่ได้เลือกแถว → แก้: `stt_progress` เขียน `jobs.set_state(job_id, "transcribing", frac)` ลง DB ตรง ๆ; คอลัมน์ Progress เปลี่ยนเป็น `QProgressBar` จริง + "%"; แถว running tint พื้น `#EFE9F8`; status line บนหัวตารางบอก "กำลังทำงาน: <ไฟล์> — <stage> <pct>%"; `_update_buttons()` ปิด Start/Retry ระหว่างมี worker (`wait_finished(0)`) ปิดทันทีหลังกด Start (ไม่รอ refresh) และปุ่มเปิด/ยกเลิกต้องเลือกแถวก่อน + regression tests 2 ตัว (`tests/unit/test_queue_progress_ui.py`)
30. **Job ล้ม HTTP 405 จาก `api_prefix` + ข้อความ error/placeholder misleading** (พบใน manual use 2026-12-14 — ผู้ใช้รันวิดีโอ 10:57 จริง, STT ผ่าน แต่ summarize ล้ม): config มี `api_prefix: "/open-webui"` (likely พิมพ์ตาม placeholder เดิมของช่อง "API prefix" ที่ขึ้น "(เช่น /open-webui)") → provider สร้าง URL `https://172.29.84.14/open-webui/api/chat/completions` → server (ซึ่ง serve API ที่ root —พิสูจน์แล้วจาก 200 OK เดิม) ตอบ **405 Method Not Allowed** → job `job_9b15c831…` fail `E_PROVIDER_CONFIG`; ยิ่งทำให้เข้าใจผิด ข้อความ `ProviderConfigError` เดิม "การตั้งค่า provider **ไม่ครบถ้วน**" ทั้งที่ค่าครบแต่**ผิด** → แก้ 3 ชั้น: (ก) revert config จริง `api_prefix → ""` + verify `health_check()=True` + `list_models()` เห็น `vllm/Qwen/Qwen4-35B-A3B-FP8`; (ข) placeholder ช่อง API prefix เป็น "เว้นว่างไว้ — กรอกเฉพาะเมื่อ server อยู่ใต้ subpath"; (ค) ข้อความ `ProviderConfigError` เป็น "การตั้งค่า provider ผิด/ไม่ครบ — ตรวจ base_url, API prefix, Model หรือที่อยู่ server"; หมายเหตุ: แอป exit code 1 หลัง job ล้ม — ไม่มี traceback ใน stderr/log และไม่มี crash ใน Windows Event Log (น่าจะเป็นจากการปิด/kill ด้วย Task Manager — ไม่มีหลักฐาน crash)
31. **กด Retry/Start แล้วทั้งหน้าต่างค้าง (Not Responding) — deadlock Qt ข้าม thread** (พบใน manual use 2026-12-14 บน exe ที่ติดตั้งจริง): ผู้ใช้กด Retry → นาฬิกาทราย + หน้าต่าง "(Not Responding)" ค้างถาวร; หลักฐาน: process CPU รวม ~1.2s (ไม่ทำงานเลย), DB ไม่ขยับ, app.log ไม่มี entry ใหม่ = GUI thread บล็อกบน lock ไม่ใช่ busy-loop → ต้นเหตุ: `QueueWorker.run()` ปิดท้ายด้วย `finished_all.call()` ซึ่งต่อตรงเข้า `self.refresh` (queue_view) → **refresh() วิ่งบน worker thread** และแตะ widget (`setRowCount/setItem/setCellWidget`) ข้าม thread affinity → Qt internal lock deadlock; event ถัดไปของ GUI thread (timer refresh/คลิกผู้ใช้) รอ lock เดียวกัน → ทั้งสอง thread ค้าง → แก้: เพิ่ม `_RefreshBridge(QtCore.QObject)` + `Signal refresh_now` — worker เรียก `bridge.refresh_now.emit` (emit จาก thread ไหนก็ได้ Qt จะ queue การเรียก receiver ไป GUI thread อัตโนมัติ) + regression test `tests/unit/test_queue_thread_bridge.py` (spy thread ident ของ refresh ยืนยันวิ่งบน GUI thread เท่านั้น); บทเรียน: callback object ของ bug #27 แก้ปัญหา Signal-unbind แต่ทำ callback ข้าม thread โดยไม่ได้ marshal กลับ GUI thread
32. **Job STT ล้มทุกตัวใน exe ที่ติดตั้ง — `ONNXRuntimeError NO_SUCHFILE silero_vad_v6.onnx`** (พบ 2026-12-14 หลังแก้ #31 ผู้ใช้กด Retry → GUI ไม่ค้างแล้วแต่ job ล้มทันที): faster-whisper 1.2.1 `vad.py` resolve asset ผ่าน `get_assets_path()` = `dirname(__file__) + "/assets"` → ใน frozen exe ชี้ `_internal\faster_whisper\assets\silero_vad_v6.onnx` แต่ PyInstaller **ไม่ bundle `.onnx` data files** ให้เอง (ไม่มี hook ของ faster_whisper; build args มีแต่ `--collect-data tokenizers`) → โฟลเดอร์ `_internal\faster_whisper` ไม่มีอยู่เลย (โมดูลอยู่ใน PYZ, `__file__` ชี้-path-ที่ไม่มีดิสก์) → แก้ 2 ชั้น: (ก) `build_windows.ps1` เพิ่ม `--collect-data faster_whisper` (bundle asset จริง) + hotfix copy asset เข้า exe ที่ติดตั้งให้ผู้ใช้ใช้ต่อได้ทันที; (ข) `_run_selftest()` ตรวจ `silero_vad_v6.onnx` ผ่าน `get_assets_path()` — ขาด = FAIL → build smoke gate จับบั๊กแบบนี้ก่อนติดตั้งทุกครั้ง + regression 3 ตัว (`tests/unit/test_build_vad_assets.py`: selftest FAIL/PASS สองทางโดย monkeypatch + guard ข้อความในสคริปต์ build); บทเรียน: dependency ที่มี data files (`.onnx`/`.yaml`/`.json`) ต้องตรวจ explicit ว่าถูก collect ใน bundle — import ผ่านแต่ data หาย = crash ตอน runtime เท่านั้น
33. **คอลัมน์ 5 (Provider/Model) ในตาราง Queue แสดงแค่ "/" บนงานจากคิว GUI** (พบ 2026-12-14 หลังผู้ใช้ยืนยันปุ่มลบงานใช้ได้แล้ว — ผู้ใช้: "ทำไมช่องที่ 5 จึงมีแค่ /"): งาน 2 ตัวล่าสุด (`4248a58e`, `4163b60a`) `provider_id`/`model_id` = NULL ใน DB ขณะที่งานเก่า (11 ธ.ค. สร้างผ่าน pipeline ตรง) มีค่าครบ → ต้นเหตุ: `ImportPage._enqueue()` เรียก `jobs.create(vid)` ไม่ส่ง provider/model (ทั้งที่หน้ามี `self.cfg`) + `run_pipeline()` ใช้ job ที่มีอยู่แล้ว (`jobs.get(job_id)`) โดยไม่ backfill + UI render `f"{None or ''}/{None or ''}"` = "/" → แก้ 3 ชั้น: (ก) `import_dialog.py` สร้าง job พร้อม `provider_id`/`model_id` จาก cfg; (ข) `pipeline.py` — job เดิมที่ขาด provider/model บันทึก provider ที่รันจริงกลับตอนเริ่มรัน (ข้อมูลเก่าที่รันแล้วได้แก้ไปด้วย); (ค) `queue_view.py` — ค่าว่างแสดง "ไม่ระบุ" ไม่ใช่ "/"; regression 3 ตัว (`tests/unit/test_job_provider_display.py` 2 + `test_pipeline_e2e.py::test_pipeline_backfills_provider_for_gui_created_job` 1); data repair: 2 แถวเก่าใน DB ผู้ใช้ backfill เป็น openwebui (หลักฐาน: job รันเสร็จผ่าน openwebui จริง — log 200 OK); บทเรียน: ช่องข้อมูลที่ nullable ต้องมี display fallback ที่อ่านง่ายเสมอ + จุดสร้าง record ทุกเส้นทางต้องกรอกฟิลด์สำคัญให้ครบ

34. **สลับ Provider เป็น OpenRouter แล้ว Base URL/Model ID/CA ยังค้างค่าของ OpenWebUI เดิม** (พบ 2026-12-14 จาก screenshot ผู้ใช้): `_load_provider()` เดิมโหลดค่าจาก cfg เฉพาะเมื่อ `cur.provider_id == pid` — ถ้าสลับ combo เป็น provider อื่น ช่องฟอร์มไม่ถูกแตะเลย → ผู้ใช้เห็น URL/CA ของ provider เก่าปนกับ provider ใหม่ (เสี่ยงบันทึก config ผิด) → แก้: (ก) เพิ่ม `AppConfig.provider_profiles` (dict non-secret ต่อ provider — persist ใน config.json); (ข) `_load_provider()` snapshot ค่าของ provider ก่อนสลับ (`_snapshot(prev)`) แล้วโหลดของใหม่จาก profile → default (`PROVIDER_DEFAULTS`: openrouter=`https://openrouter.ai`, ollama/lmstudio=local port, openwebui=ว่างเพราะขึ้นกับหน่วยงาน); (ค) `_save()` snapshot provider ที่ active ด้วย; regression 2 ตัว (`test_provider_settings.py`: สลับไป-กลับค่าไม่ค้าง/ไม่หาย + profile survive save/reopen) → suite 333 + 4

35. **Test Connection OpenRouter ไม่สำเร็จบนเครือข่ายองค์กร — Python TLS โดน RST ทั้งที่ PowerShell ใช้ได้** (พบ 2026-12-14 จากผู้ใช้: "Test Connection: ไม่สำเร็จ"): หลักฐาน — `Invoke-WebRequest https://openrouter.ai/api/v1/models` = HTTP 200 แต่ `httpx.get()` ใน venv = `ConnectError [WinError 10054]`; ต้นเหตุ: เครือข่าย (mahidol) บังคับผ่าน proxy — IE/Windows settings มี `ProxyEnable=1, ProxyServer=http://muproxy-basic.mahidol:8080` ซึ่ง PowerShell/เบราว์เซอร์อ่านอัตโนมัติ แต่ **Python httpx ไม่อ่าน IE proxy settings** (ยืนยัน: `httpx.get(..., proxy=...)` = HTTP 200, 466 models) — เดิมไม่มีทางกรอก proxy ที่ไหนเลย → แก้: (ก) `ProviderConfig.proxy_url` (ว่าง = direct); (ข) `http_client(..., proxy_url)` → `httpx.AsyncClient(proxy=...)` ทั้ง 4 providers; (ค) หน้า Settings เพิ่มช่อง "Proxy URL" + hint + carry ผ่าน save/_snapshot/profiles; regression 3 (`test_provider_openrouter.py` 2: spy ยืนยัน proxy ส่งถึง + ไม่กรอก = direct, `test_provider_settings.py` 1: roundtrip ช่อง) → suite 336 + 4; หมายเหตุ: นี่คือ root cause เดียวกับ network constraint ที่บันทึกใน TASK_STATUS (pypi/github TLS fail) — powershell Schannel ผ่าน, Python ผ่าน proxy เท่านั้น

**Round 1 (Meetily) 2026-12-15 — บั๊กที่พบ+แก้ระหว่างพัฒนา (ต่อเลขจาก #35):**

36. **อักษรจีนปนในโค้ดใหม่ 3 จุด** ระหว่างเขียน Round 1 — comment 2 จุด (`jobs.py`, `queue_view.py` — คำจีนความหมายว่า "จะถูก") + dialog text 1 จุด (`import_dialog.py` — คำจีนความหมายว่า "กำลังจะ") — encoding guard จับได้ทั้งหมดก่อน commit → แก้ทันทีทุกจุด (ยืนยันว่า guard ทำงานตาม-designed); บทเรียน: การพิมพ์ไทย-ปนอังกฤษเร็ว ๆ มีแนวโน้มหลุด CJK → guard ต้องรันหลังทุก edit เสมอ
37. **เทสต์ใหม่ 2 ตัว fail ครั้งแรกจากตัวเทสต์เอง (ไม่ใช่ product code)**: (ก) `_FakeWorker` ขาด `wait_finished()` → `_update_buttons` AttributeError — จริง ๆ แล้วเป็นหลักฐานดีว่า gating path ถูกเรียกใน flow Re-run; (ข) assertion ของ export .txt มีอักษรเวียดนามปนในข้อความทดสอบเอง → encoding guard จับ → แก้เป็นข้อความไทยสะอาด; บทเรียน: ข้อความทดสอบเองก็ติดโรคเดียวกัน — guard ต้องครอบคลุม `tests/` (ครอบคลุมอยู่แล้ว)
38. **เปลี่ยนขนาดฟอนต์ใน Settings แล้ว "ไม่เห็นเปลี่ยนเลย"** (พบทันทีหลัง ship Round 1 — ผู้ใช้ทดสอบจริง): ต้นเหตุ (reproduce ด้วย offscreen วัด font ของ widget จริง — app.font=16.5pt แล้วแต่ widget ยัง 9.0pt): QSS กติกา `* { font-family }` บังคับให้ทุก widget resolve ฟอนต์จาก stylesheet ล้วน — ขนาดที่ไม่ระบุใน QSS ตกกลับ default 9pt **ไม่สืบทอดจาก `QApplication.setFont()`** → ตั้ง font อย่างเดียวไม่มีผลกับ UI; ยิ่งกว่านั้น `MainWindow` เดิมส่ง `self` เข้า `apply_font_scale` (ตั้งผลบน window เท่านั้น ไม่ใช่ app) และเทสต์ A4 เดิมวัดแค่ `qapp.font()` จึงผ่านทั้งที่ UI ไม่เปลี่ยน → แก้: (ก) `app_stylesheet(scale)` ฝัง `font-size: Npt` ในกฎ `*`; (ข) `apply_font_scale()` ตั้งทั้ง app font + re-apply stylesheet (bound scale 0.75–2.0 → 9–22pt); (ค) `MainWindow` เรียกบน `QApplication.instance()`; (ง) `apply_theme(app, scale)` รองรับ scale ตั้งแต่ต้น; หลักฐาน: screenshot เทียบ 1.0 vs 1.5 ตัวอักษร/ปุ่ม/sidebar ใหญ่ขึ้นชัดเจน; regression 1 (`test_font_scale_bug38_stylesheet_carries_font_size`) → suite **351 + 4**; บทเรียน: เทสต์ฟีเจอร์ที่ผู้ใช้เห็นต้องวัดสิ่งที่ render จริง (QSS/widget font) ไม่ใช่ค่ากลางอย่าง `qapp.font()` เท่านั้น

39. **Test Connection ให้ผล misleading — `health_check` ตอบ True ให้ HTML catch-all ของ SPA** (พบ 2026-12-15 จากผู้ใช้: "Test Connection ไม่ผ่าน" ทั้งที่ CLI พิสูจน์ว่าเชื่อมต่อได้): config ผู้ใช้มี `api_prefix: "openwebui"` (ผิด — server serve API ที่ root; พิสูจน์แล้ว `/api/models` = JSON จริง vs `/openwebui/api/models` = **200 เป็น HTML ของ SPA catch-all**) → `Fetch Models` ล้ม JSONDecodeError, `generate` ล้ม HTTP 405 แต่ `health_check` เดิมตรวจแค่ `status_code == 200` → **false positive** + ข้อความ fail เดิมกว้างเกินไป → แก้: (ก) `OpenWebUIProvider.diagnose() -> (ok, detail)` แยกสาเหตุจริง: timeout/connect/TLS/401-403 (key)/429/5xx/**200 แต่ content-type HTML หรือขึ้นต้น `<` = prefix ผิด** — `health_check()` สร้างบน diagnose; (ข) หน้า Settings + first-run wizard แสดง detail จริง; regression 5 (`test_provider_openwebui.py`) → suite 357 + 4; หมายเหตุการวินิจฉัย: exact path ของแอป (widget จริง + ค่าตาม screenshot) ผ่าน — server เสถียร (health 200 ×3) + keyring key valid → ปัญหาจึงอยู่ที่ค่า prefix ผิด + การวัดผลผิด ไม่ใช่ credentials

40. **pytest เขียนทับ config.json จริงของผู้ใช้ทุกครั้งที่รัน — ต้นเหตุ "config หายทุกทีปรับโปรแกรม"** (พบ 2026-12-15 จากอาการผู้ใช้ 2 ข้อ: config หายหลังอัปเดต + Test Connection fail; หลักฐานสด: รัน full suite แล้วไฟล์ `%LOCALAPPDATA%\VideoToMarkdownAI\config.json` ถูกเขียนทับใน 1 นาทีต่อด้วยค่า `https://x.local`/`m1`/openrouter ตรงกับ `test_profile_survives_save_and_reload`): ต้นเหตุ — fixture isolate LOCALAPPDATA มีแค่ใน `cfg` (ไม่ autouse) → เทสต์ที่กด `btn_save` โดยสร้าง `AppConfig` เองเขียนลง path จริง; ship pipeline รัน pytest ทุก release → config ผู้ใช้ถูก wipe ทุกครั้งอัปเดต (provider กลายเป็น openrouter ฟิลด์ว่าง + profiles กลายเป็นค่าเทสต์) → ผู้ใช้ต้องตั้งใหม่ทุกที; ยิ่งกว่านั้นค่า prefix ที่ผู้ใช้พิมพ์ใหม่ ("openwebui") กลายเป็นต้นเหตุบั๊ก #39 ต่อ → แก้: (ก) **autouse fixture `_isolate_appdata`** ใน `tests/conftest.py` redirect LOCALAPPDATA ไป tmp ทุกเทสต์; (ข) regression ล็อกพฤติกรรม `test_settings_save_never_touches_real_user_config` (capture path จริงตอน import → กด save → mtime/size ต้องไม่เปลี่ยน); หลักฐาน: hash ไฟล์จริงเหมือนเดิมทุก byte ก่อน–หลัง suite + กู้คืน config ผู้ใช้ด้วยค่าจริง (openwebui/172.29.84.14/model เดิม) พร้อมแก้ `api_prefix → ""` + verify `diagnose()=True` + `list_models()` เห็น 3 models จริง; บทเรียน: fixture ที่ "กัน side effect ต่อโลกจริง" ต้อง autouse ทุกเทสต์ — ไม่พออ้างว่าเทสต์ที่เสี่ยงจะจำใช้เอง
41. **กด Stop หน้า Record แล้วเวลายังเดิน + ข้อความยังขึ้นต่อ** (พบ 2026-12-15 จาก manual check ผู้ใช้ — screenshot: Stop @02:16 → เวลาดู 04:23): การอัดหยุดจริงที่กด Stop แต่ UI รอ STT thread ถอด backlog ใน queue จนหมดก่อนค่อย update สถานะ (ถอดหน้าต่าง ~5 วิ ใช้เวลาจริงหลายวิบน CPU → อัดนาน = backlog ยาว) → ดูเหมือนยังไม่หยุด; แก้ (`record_page.py`): `stop_recording()` หยุด timer + จับ elapsed ณ จุดกด + status_label ใหม่ "กำลังถอดเสียงส่วนที่เหลือ…" (backlog ยังเติมจนครบ ไม่หาย); regression `test_bug41_stop_freezes_timer_and_shows_status` (timer ต้องไม่ active + elapsed = 01:05 @65s + status ถูกตั้ง); หลักฐานปิด: screenshot ผู้ใช้หลัง fix — เวลายืน 00:40, สถานะ "อัดเสร็จ (00:01:24)"
42. **Whisper hallucination loop บนหน้า Record — ประโยคเดิมซ้ำ 7-12 ครั้งติดกัน** (พบ 2026-12-15 จาก manual check ผู้ใช้ — `output-program/transcript.md`: "ใจความรัก Happy Transformation" ×7 และ "คำว่าคิดสรัสท์ยังไม่มีทางศัตรู" ×12 ทอด 02:10–03:37 + "ใครคนที่หลงข้างคิด" ×3): หลักฐานเชิงโครงสร้าง — ไฟล์อัดยาว 264.2 วิ แต่วิดีโอต้นฉบับ (`Cariber ความสำเร็จที่เรียนได้.mp4`) ยาวเพียง 125.4 วิ → ช่วงท้ายเป็นเงียบ/เสียงค้างที่โมเดล hallucinate ซ้ำ (พฤติกรรมรู้กันของ Whisper บนเพลง/เงียบ) และหน้า Record ตัดเสียงเป็นหน้าต่าง 5 วิถอดอิสระต่อกัน → hallucination เดิมถูกซ้ำทุกหน้าต่าง; ยิ่งกว่านั้น rolling context (Round 4.1) ป้อนข้อความ loop เป็น initial_prompt กลับโมเดล = เติมเชื้อให้ loop; แก้: `RepeatGuard` ใน `record_page.py` — normalize (เฉพาะ alnum, lowercase) + เทียบ `SequenceMatcher.ratio() >= 0.85` กับข้อความที่รับล่าสุด 2 รายการ → ตัดข้อความซ้ำ/คล้ายซ้ำ; ข้อความที่ถูกตัดไม่ emit ไม่เข้าคิวแปล และ**ไม่เข้า context** (ตัด fuel ของ loop); regression 6 (`test_round4_translation.py`: 5 pure + 1 end-to-end ด้วย fake engine — 5 หน้าต่างข้อความเดิม → emit 1 + คิวแปล 1 + sentinel ปิดงาน); trade-off ที่ยอมรับ: ท่อนซ้ำโดยเจตนา (ท่อนฮุกเพลง) ยุบเหลือครั้งเดียว — เหมาะกับบรรยาย/เสียงพูดซึ่งเป็น use case หลัก; บทเรียน: การถอดเสียงแบบแบ่งหน้าต่างต้องมี anti-repeat layer เสมอ + ข้อความที่โมเดล hallucinate ห้ามป้อนกลับเป็น context; หมายเหตุการใช้งาน: ไฟล์วิดีโอที่มีในเครื่องให้ใช้หน้า Queue (ถอดทั้งไฟล์ใน pass เดียว) จะได้คุณภาพดีกว่า Record — Record เหมาะกับการถอด realtime เมื่อไม่มีไฟล์ต้นฉบับ

43. **Record ถอดข้อความปนภาษา (จีน/อังกฤษปนไทย) + การแปลตายทั้งเซสชันจาก TLS ชั่วคราว** (พบ 2026-12-15 จาก manual check ผู้ใช้ — screenshot): (ก) บรรยาย/พูดไทยแต่ transcript ปนจีน ("感叹那是好", "西瓜"), อังกฤษ ("I lost it. Have you yet?") สลับกับไทยเพี้ยน ต่อหน้าต่าง 5 วิเปลี่ยน "ภาษา" ไปมา; (ข) กล่อง translation ล้ม `[SSL: CERTIFICATE_VERIFY_FAILED]` ครั้งเดียวแล้ว**หยุดแปลทั้งเซสชัน** despite server จริงปกติ (ตรวจซ้ำ: OpenSSL+CA bundle handshake OK, httpx+bundle → 200, `create_provider()` + generate → OK; CA file valid — server reissued leaf cert = transient event) — ต้นเหตุ (ก): `stt_language=''` (auto) → Whisper detect ภาษา**แยกต่อหน้าต่าง 5 วิ** (หน้าต่างเพลง/ไม่ชัด → detect ผิดเป็น zh/en) + `avg_logprob`/`no_speech_prob` จาก faster-whisper ถูกทิ้งใน `Segment`; แก้ A — language lock: `SegmentGate.observe_language()` ล็อกภาษาจากหน้าต่างแรกที่ผ่าน confidence (มี segment speech-like; หน้าต่างเพลงไม่ล็อกกัน detect ผิด) → ดัน `engine.options.language` หน้าถัดไป + GUI แสดง "ภาษา: th (ล็อกทั้งเซสชัน)"; ผู้ใช้ระบุภาษาใน Settings = ล็อกตาม config ตั้งแต่ต้น; แก้ B — gate: `Segment` รับ stats (optional, **ไม่ serialize — sidecar schema v1 คงที่, regression ล็อกไว้**), `SegmentGate.keep()` ตัด `no_speech_prob>0.60` หรือ `avg_logprob<-1.30` (เพลง/ไม่ชัด) + ท่อนที่อักษรส่วนใหญ่เป็นสคริปต์แปลกเทียบภาษาที่ล็อก (จีนล้วนตัด, ไทยปนอังกฤษเก็บเพราะ latin ใน expected set ของ th); นับสถิติ + แถวสถานะใต้การ์ดควบคุม; แก้ D — translation worker: เดิม fail ครั้งเดียว `failed=True` ทั้งเซสชัน → ตอนนี้ transient (AppError `retryable` + httpx TransportError + ssl.SSLError ดิบ) retry ท่อนเดิม 2 ครั้ง (backoff 2s/5s), transient ติดกันครบ 3 ท่อนค่อย emit error ครั้งเดียวแล้วหยุด, non-transient (auth/config/format) หยุดทันที, TLS message เพิ่มคำชี้แนะ "ตรวจ CA bundle ใน Settings → Provider + Test Connection"; AC-10 คงเดิม (ไม่มี implicit fallback ข้าม provider; อัด/ถอดไม่หยุดเมื่อแปลล้ม); regression 12 (`test_round4_translation.py` รวม 31) → suite **404 passed + 4 skipped** (408 collected); บทเรียน: STT แบบแบ่งหน้าต่างควรล็อกภาษาหลัง detect ครั้งแรกที่มั่นใจได้เสมอ + confidence จาก engine ต้องไม่ถูกทิ้ง + งาน realtime ที่พึ่งเครือข่าย remote ต้องแยก "error ชั่วคราว" จาก "config ผิด" ให้ retry ต่างกัน; **สถานะ: ผู้ใช้ manual check รอบถัดมา — #43 ทำงานครบตามหลักฐาน (ล็อก th, ตัด 15 ท่อน, ไม่มีจีนปน) แต่พบอาการใหม่ → ต่อเป็น #44**  <!-- guard:allow-cjk -->

44. **Record hallucination ภาษาไทยวนซ้ำ ("ขอบคุณค่ะ" ×2-3 ต่อท่อน จากเสียงเพลง/BGM)** (พบ 2026-12-15 จาก manual check ผู้ใช้ — screenshot หลัง #43): ภาษาล็อก th แล้ว + gate ตัด 15 ท่อน + ไม่มีจีนปน แต่ท่อนเสียงเพลง/BGM ยังเพี้ยนเป็นคำไทยวนซ้ำ + ประโยคเพี้ยนปน; probe หลักฐาน: (ก) เสียงเงียบ digital 12 วิ → Whisper medium = **0 segments ทั้ง VAD on/off** (ตัดข้อสงสัยเรื่องเงียบ/VAD); (ข) ถอด region จริงของวิดีโอ (02:10–03:35) → บรรยายจริง logprob -0.12..-0.16, no_speech สูงสุด 0.93 บนเสียงพูดจริง, **compression_ratio สูงสุด 2.39** → ของเพี้ยนเกิดจาก Whisper hallucinate บนเสียงดนตรี + chain ข้ามหน้าต่าง escape `RepeatGuard` เดิม: ratio ของ SequenceMatcher สำหรับ containment = 2n/(m+n) ≈ 0.67 < 0.85 เสมอ — แก้ A: `repeated_unit()` (pure — normalize แล้วเป็นหน่วยเดิมซ้ำ ≥2 รอบแบบ exact-periodic → ตัด; หน่วย < 3 ตัวอักษรไม่จับ) + `Segment.compression_ratio` จาก faster-whisper (optional, **ไม่ serialize — schema v1 คงที่**) + gate ratio > **2.6** (จูนจาก probe: ของจริง 2.39 ไม่ถูกตัด, loop หนักมัก > 2.7; upstream FW ใช้ 2.4) นับ `dropped_repetitive` + แถวสถานะ; แก้ B: `RepeatGuard` containment rule — ข้อความใหม่มี phrase เดิม (normalize ≥6 ตัว; "ขอบคุณค่ะ" เหลือ 7 หลังตัด Mn) ปรากฏครบทั้งก้อน → ตัด + threshold 0.85→0.80 (เทสต์ #42 เดิมผ่านหมด) + false-positive guard (phrase สั้น < 6 ไม่ trigger); แก้ C: **strict script สำหรับ th/en** — ล็อกแล้วเจออักษรสคริปต์แปลก 1 ตัวก็ตัด (เดิมต้อง >50% — "пыแบบนั้น" escape); ภาษาอื่นยังใช้ ratio gate; AC-10/Queue/หน้าต่าง 5 วิ ไม่แตะ; regression 6 (`test_round4_translation.py` รวม 37) → suite **410 passed + 4 skipped** (414 collected); บทเรียน: threshold แบบ ratio ไม่จับ pattern การโตขึ้นทีละคำของ chain — ต้องมี exact-periodic + containment layer เสมอ และค่า threshold ของ gate ต้องจูนจาก probe ข้อมูลจริงของผู้ใช้ ไม่ใช่ค่า upstream โดยตรง; **สถานะ: ปิด 2026-12-17 — manual check ผู้ใช้ (`output-program/transcript.md` 255.1s): ไม่มี loop "ขอบคุณค่ะ" ×N, ไม่มีจีนปน, ไม่มีประโยคซ้ำติดกัน — อาการเดิมของ #42/#43/#44 หายหมด; symptom ที่เหลือเป็นประเภทใหม่ → ต่อเป็น #45**  <!-- guard:allow-cjk -->
45. **Record คุณภาพฉบับเต็ม: เพี้ยนจากเส้นทาง realtime + คำสั้นซ้ำ escaped gate** (พบ 2026-12-17 จาก manual check ผู้ใช้ — `output-program/transcript.md` หลัง #44): symptom (ก) "ติดติดติด มันค่าย" — คำไทยสั้นซ้ำ 3 ครั้ง หลบ `repeated_unit` เพราะ normalize ตัดสระ/การันต์ (Mn) แล้ว "ติด" เหลือ "ตด" 2 ตัวอักษร < min_unit 3 และการซ้ำอยู่กลางประโยค (ตรวจ exact-periodic ทั้งข้อความไม่ผ่าน); symptom (ข) ข้อความเพี้ยนจากเสียงพูดจริง — พิสูจน์ว่าไม่ได้เกิดจากเพลง/BGM: probe ไฟล์ต้นฉบับ region เดียวกัน (02:10–03:35) ได้ข้อความสะอาด ("จะเห็นเลยว่า Project Charter ที่เป็นผลลับจากระยะแรก", logprob -0.12) แต่เส้นทาง realtime (หน้าต่าง 5 วิ + เสียงผ่าน loopback) เพี้ยน — ผู้ใช้ approve ขอบเขต A+B+C; แก้ A: `_run_full_pass()` — กด Stop แล้วถอดเสียงทั้งเซสชันใน pass เดียว (แพทเทิร์นเดียวกับ Queue ที่ผู้ใช้ยืนยันแล้วว่าครบถ้วนกว่า) → แทนที่ฉบับ realtime ใน GUI + export; reuse engine จาก thread STT (โมเดลโหลดแล้ว + language lock ค้าง) ผ่าน SegmentGate/RepeatGuard ชุดเดิม; เปิดแปลไว้ = แปลฉบับเต็มซ้ำ (transient retry กติกาเดิม, AC-10 ไม่แตะ); bridge signals ใหม่ `fullpass_status/fullpass_result/fullpass_error` (bug #31 pattern — worker ไม่แตะ widget); full pass ล้มเหลว → คงฉบับ realtime + แจ้งสถานะ (ไม่มีข้อมูลหาย); แก้ B: `repeated_unit()` ตรวจรายคำเพิ่ม — หน่วยเดิมซ้ำ ≥3 ครั้งในคำเดียว (min_unit 2 ต่อ token — จับ "ตดตดตด") + คำเดิม (>1 อักษรดิบ) ปรากฏ ≥3 ครั้งในประโยค (ตรวจทั้งข้อความเดิมไม่เปลี่ยน); แก้ C: `auto_save_record_wav()` — สำเนา .wav อัตโนมัติไป `cfg.output_dir` หรือ `%LOCALAPPDATA%\VideoToMarkdownAI\recordings\record_<timestamp>.wav` (ไฟล์เดิมอยู่ใน temp ถูกลบเมื่อปิด app → อนาคตวินิจฉัยคุณภาพเสียงอัดไม่ได้; ล้มเหลว = ข้ามเงียบ); regression 7 (`test_round4_translation.py` รวม 44) → suite **417 passed + 4 skipped** (421 collected); บทเรียน: การ normalize ตัด Mn ทำให้หน่วยคำไทยสั้นต่ำกว่า min_unit เสมอ — ตรวจซ้ำต้องคิดทั้ง raw และ normalized; และเส้นทาง realtime แบบแบ่งหน้าต่างมีเพี้ยนในตัวเองเสมอเมื่อเทียบกับ full-file pass — ทางแก้ที่ถูกต้องคือให้ผู้ใช้ได้ full pass เป็นฉบับสุดท้าย ไม่ใช่ไล่จูน gate ต่อไป; **สถานะ: ผู้ใช้ manual check แล้ว — อาการเพี้ยน/คำสั้นซ้ำเดิมหาย แต่พบอาการใหม่ (ภาษาผิดทั้งฉบับ) → ต่อเป็น #46**

46. **Record ฉบับเต็มเป็นสเปนทั้งฉบับจากวิดีโอไทย — language lock จากหน้าต่างเพลงแรก + full-pass สืบทอด lock ผิด** (พบ 2026-12-17 จาก manual check ผู้ใช้ — `output-program/transcript.md` 08:36: วิดีโอบรรยายไทย แต่ทั้งฉบับเป็นสเปน): หลักฐาน `app.log` เซสชัน 08:19 — มี detection เดียวตลอดเซสชัน = `Detected language 'es' with probability 0.27` (หน้าต่าง 5 วิแรกเป็นเพลง/BGM → Whisper hallucinate 'es') แล้วไม่มี detection อีกเลย = lock 'es' บังคับทุก 105 หน้าต่าง + full-pass (#45 A); กุญแจที่มองข้าม: faster-whisper detect Language ไม่ผ่าน threshold 0.5 จะ **fallback คืนภาษา "น่าจะใช่ที่สุด" เสมอ** — แต่ engine ทิ้ง `info.language_probability` → gate #43 (ล็อกทันทีที่หน้าต่างแรก speech-like) ไม่เห็นเลยว่า detect นั้นไม่มั่นใจ (segment เพลงผ่าน confidence gate: lp -1.13 ≥ -1.30, nsp 0.56 ≤ 0.60); วินิจฉัย: probe `probe_windows.py` จำลอง realtime ทั้งไฟล์ — 96 หน้าต่าง (0-480 วิ): 'es' เฉพาะ [0-5] 0.27 (สองหลัง 0.29/0.52 ไม่มี segment), 'th' ชัดหลายหน้าต่าง (0.90/0.93/0.95), hallucination กระจาย (en/ko/id/jw/te/zh ส่วนใหญ่ <0.5); ผู้ใช้ approve A+B+C; แก้ A: `Transcript.language_probability` ← `info.language_probability` (ไม่ serialize — schema v1 คงที่); แก้ B: realtime lock = **consensus** — `observe_language()` นับคะแนนเฉพาะหน้าต่างที่มี segment + prob ≥ **0.35** + (speech-like หรือ prob ≥ 0.50), ภาษาใดครบ **2 หน้าต่าง**จึงล็อก, probability None = นับแบบเดิม (fake engine ไม่เปลี่ยนพฤติกรรม), แถวสถานะ "กำลังยืนยันภาษา th (1/2)"; แก้ C: full-pass โหมด auto **ไม่สืบทอด lock realtime** — `detect_language_votes()` decode ครั้งเดียว + detect 4 slices (5%/35%/60%/85%, slice 30 วิ, VAD ให้ slice เพลง abstain, <10 วิ/l้มเหลว = abstain) + `pick_language_vote()` (ข้างมาก ≥2+prob สูงสุด ≥0.50 หรือเดี่ยว ≥0.75, tie-break prob สูงสุด) → ผู้ชนะบังคับ engine + gate; ไม่ผ่านเกณฑ์ = auto + เตือน "ตั้งภาษาใน Settings"; config override ทุกอย่าง; **bug ในโค้ดแก้เองที่ probe จับได้**: `decode_audio()` คืน ndarray เดียวไม่ใช่ tuple → unpack exception ถูกกลืน = abstain ทุก slice เงียบๆ → แก้ + regression ล็อก signature; หลักฐานหลังแก้: probe ไฟล์จริงปัญหา → votes [th 0.33, id 0.51, id 0.35, th 0.65] → **winner 'th'**; regression 8 (`test_round4_translation.py` รวม 52) → suite **425 passed + 4 skipped** (429 collected); บทเรียน: (1) confidence ที่ engine รับมาต้องส่งต่อถึง consumer เสมอ — การทิ้ง `language_probability` ทำให้ gate ตัดสินใจจากข้อมูลไม่ครบ; (2) "ล็อกจากหลักฐานชิ้นแรก" อันตรายเมื่อหลักฐานชิ้นแรกอาจเป็น outlier — consensus หลายตัวอย่างคือรูปที่ถูก; (3) exception handler ที่คืนค่าว่างเงียบๆ ต้องมี probe จริงยืนยันเสมอ — เทสต์ด้วย fake ที่ตรงกับสมมติฐานผิดของโค้ดจะผ่านแม้ฟีเจอร์พังทั้งก้อน; **สถานะ: รอผู้ใช้ manual check ปิด**

## 7. วิธีรันซ้ำ

```powershell
cd D:\VideoToMarkdownAI
.\.venv\Scripts\Activate.ps1
python -m pytest                     # ทั้ง suite (~20s; รวม real-STT tests)
python -m pytest tests -q --ignore=tests/integration/test_whisper_real.py   # ไม่รันโมเดล (~3s)
python -m ruff check app scripts tests
python scripts\check_encoding.py
python scripts\make_sample_output.py   # สร้างตัวอย่าง .md ใหม่ (real pipeline + fixture, filename คงที่)
python scripts\live_provider_test.py --generate   # live test Open WebUI (ต้องมี key ใน Credential Manager + config ชี้ base_url/CA)
```

หมายเหตุ: real-STT tests ข้ามอัตโนมัติถ้า `tools/models/faster-whisper-small/model.bin` ไม่มี; protocol-registration tests ข้ามถ้า `videomd://` ถูก register โดยแอปอื่นแล้ว (ไม่กวน registration ต่างถิ่น)
