"""Provider settings page — เลือก provider, base URL, key (vault), models, test."""
from __future__ import annotations

from PySide6 import QtWidgets

from ..core.config import AppConfig, ProviderConfig
from ..core.errors import AppError
from ..providers.manager import create_provider, known_provider_ids
from ..storage import secrets

PROVIDER_LABELS = {
    "openwebui": "Open WebUI (หน่วยงาน) — P0",
    "ollama": "Ollama (local)",
    "lmstudio": "LM Studio (local)",
    "openrouter": "OpenRouter (cloud — ต้อง opt-in)",
}

# บั๊ก #34: ค่า default ต่อ provider ตอนสลับที่ยังไม่มี profile บันทึกไว้
# (openwebui URL ขึ้นกับหน่วยงาน → ไม่มีความ general; ให้ผู้ใช้กรอกเอง)
PROVIDER_DEFAULTS = {
    "openwebui": {},
    "ollama": {"base_url": "http://127.0.0.1:11434"},
    "lmstudio": {"base_url": "http://127.0.0.1:1234"},
    "openrouter": {"base_url": "https://openrouter.ai"},
}


class ProviderSettingsPage(QtWidgets.QWidget):
    # A4: ขนาดฟอนต์ทั้งแอป (Meetily มี font size selector ใน Preferences)
    FONT_SCALE_CHOICES = ((0.8, "เล็กมาก"), (0.9, "เล็ก"), (1.0, "ปกติ"),
                          (1.15, "ใหญ่"), (1.3, "ใหญ่ขึ้น"), (1.5, "ใหญ่มาก"))

    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        outer = QtWidgets.QVBoxLayout(self)
        outer.setContentsMargins(28, 24, 28, 24)
        outer.setSpacing(12)
        h = QtWidgets.QLabel("ตั้งค่า")
        h.setObjectName("h2")
        hint = QtWidgets.QLabel(
            "API key เก็บใน Windows Credential Manager เท่านั้น — ไม่อยู่ใน config/log/export")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        outer.addWidget(h)
        outer.addWidget(hint)

        # A4: เรียบเรียงเป็น section card + scroll (แบบ Meetily Preferences)
        scroll = QtWidgets.QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.Shape.NoFrame)
        outer.addWidget(scroll, 1)
        col = QtWidgets.QWidget()
        col_lay = QtWidgets.QVBoxLayout(col)
        col_lay.setContentsMargins(0, 0, 8, 0)
        col_lay.setSpacing(14)

        # --- การ์ด: การแสดงผล (ขนาดฟอนต์) ---
        display_card = QtWidgets.QFrame()
        display_card.setObjectName("card")
        dc_lay = QtWidgets.QVBoxLayout(display_card)
        dc_lay.setContentsMargins(20, 16, 20, 16)
        dc_lay.setSpacing(8)
        dt = QtWidgets.QLabel("การแสดงผล")
        dt.setObjectName("cardTitle")
        dc_lay.addWidget(dt)
        frow = QtWidgets.QHBoxLayout()
        frow.addWidget(QtWidgets.QLabel("ขนาดตัวอักษร:"))
        self.font_scale = QtWidgets.QComboBox()
        for scale, label in self.FONT_SCALE_CHOICES:
            self.font_scale.addItem(label, scale)
        # pre-select ตาม cfg (ใกล้ค่าที่สุด) — ต่อ signal หลัง set เท่านั้น
        best = min(range(len(self.FONT_SCALE_CHOICES)),
                   key=lambda i: abs(self.FONT_SCALE_CHOICES[i][0] - cfg.ui_font_scale))
        self.font_scale.setCurrentIndex(best)
        fhint = QtWidgets.QLabel("เปลี่ยนทันทีทั้งแอป — บันทึกอัตโนมัติ (มีผลกับหน้าต่างถัดไปด้วย)")
        fhint.setObjectName("hint")
        fhint.setWordWrap(True)
        frow.addWidget(self.font_scale)
        frow.addWidget(fhint)
        frow.addStretch(1)
        dc_lay.addLayout(frow)
        col_lay.addWidget(display_card)

        # --- Round 2: การ์ดเลือกโมเดล STT (สแกน models ที่ติดตั้งในเครื่อง) ---
        from ..transcription.whisper_engine import available_stt_models

        stt_card = QtWidgets.QFrame()
        stt_card.setObjectName("card")
        sc_lay = QtWidgets.QVBoxLayout(stt_card)
        sc_lay.setContentsMargins(20, 16, 20, 16)
        sc_lay.setSpacing(8)
        st = QtWidgets.QLabel("Speech-to-Text (STT) — ทำงานในเครื่องเท่านั้น")
        st.setObjectName("cardTitle")
        sc_lay.addWidget(st)
        srow = QtWidgets.QHBoxLayout()
        srow.addWidget(QtWidgets.QLabel("โมเดล:"))
        self.stt_model = QtWidgets.QComboBox()
        avail = available_stt_models()
        # ผู้ใช้เลือกได้เฉพาะโมเดลที่มีในเครื่อง + ค่าที่ config เลือกอยู่ (ระบุถ้าไม่พบ)
        candidates = list(dict.fromkeys(avail + [cfg.stt_model, "small", "medium"]))
        for name in candidates:
            label = name if name in avail else f"{name} — ไม่พบในเครื่อง"
            self.stt_model.addItem(label, name)
        idx = self.stt_model.findData(cfg.stt_model)
        if idx >= 0:
            self.stt_model.setCurrentIndex(idx)
        shint = QtWidgets.QLabel(
            "เปลี่ยนทันที — บันทึกอัตโนมัติ (มีผลกับงานถัดไป; โมเดลใหม่ต้องคัดลอกเข้าโฟลเดอร์ models)")
        shint.setObjectName("hint")
        shint.setWordWrap(True)
        srow.addWidget(self.stt_model)
        srow.addWidget(shint)
        srow.addStretch(1)
        sc_lay.addLayout(srow)
        col_lay.addWidget(stt_card)

        # --- การ์ด: AI Provider (ฟอร์มเดิมครบทุกฟิลด์ — ชื่อ widget ไม่เปลี่ยน) ---
        prov_card = QtWidgets.QFrame()
        prov_card.setObjectName("card")
        pc_lay = QtWidgets.QVBoxLayout(prov_card)
        pc_lay.setContentsMargins(20, 16, 20, 16)
        pc_lay.setSpacing(10)
        pt = QtWidgets.QLabel("AI Provider")
        pt.setObjectName("cardTitle")
        pc_lay.addWidget(pt)

        form = QtWidgets.QFormLayout()
        self.provider = QtWidgets.QComboBox()
        for pid in known_provider_ids():
            self.provider.addItem(PROVIDER_LABELS.get(pid, pid), pid)
        # บั๊ก #26: เดิมไม่ pre-select ตาม cfg.provider — เปิดหน้ามาจะโชว์ตัวแรก
        # (lmstudio) และถ้าผู้ใช้กดบันทึกโดยไม่แตะ combo จะ overwrite config ด้วย
        # provider ผิด + ฟิลด์ว่าง
        idx = self.provider.findData(cfg.provider.provider_id)
        if idx >= 0:
            self.provider.setCurrentIndex(idx)
        self.base_url = QtWidgets.QLineEdit()
        self.api_prefix = QtWidgets.QLineEdit()
        # incident 2026-12-14: placeholder เดิม "(เช่น /open-webui)" ชวนให้กรอก →
        # server ที่ serve API ที่ root ตอบ 405 → job ล้ม; เปลี่ยนเป็นถ้อยคำที่เป็นกลาง
        self.api_prefix.setPlaceholderText("เว้นว่างไว้ — กรอกเฉพาะเมื่อ server อยู่ใต้ subpath")
        self.model = QtWidgets.QLineEdit()
        self.ca = QtWidgets.QLineEdit()
        # บั๊ก #35: เครือข่ายบังคับ proxy — ผู้ใช้กรอก proxy ขององค์กรเอง (ว่าง = direct)
        self.proxy = QtWidgets.QLineEdit()
        self.proxy.setPlaceholderText("เว้นว่างถ้าเชื่อมต่อตรงได้ — เช่น http://proxy.corp:8080")
        ca_btn = QtWidgets.QPushButton("เลือกไฟล์…")
        ca_btn.clicked.connect(self._pick_ca)
        ca_row = QtWidgets.QHBoxLayout()
        ca_row.addWidget(self.ca)
        ca_row.addWidget(ca_btn)
        ca_w = QtWidgets.QWidget()
        ca_w.setLayout(ca_row)
        proxy_row = QtWidgets.QHBoxLayout()
        proxy_row.addWidget(self.proxy)
        proxy_w = QtWidgets.QWidget()
        proxy_w.setLayout(proxy_row)
        proxy_hint = QtWidgets.QLabel(
            "จำเป็นเมื่อเครือข่ายบังคับผ่าน proxy องค์กร (เบราว์เซอร์ใช้ได้แต่แอป-connect ไม่ได้) — "
            "ดูค่าได้จาก Windows Settings → Network → Proxy; "
            "เว้นว่าง = แอปเชื่อมต่อตรง ไม่สืบทอด proxy ของระบบ")
        proxy_hint.setWordWrap(True)
        self.key_edit = QtWidgets.QLineEdit()
        self.key_edit.setEchoMode(QtWidgets.QLineEdit.Password)
        self.key_edit.setPlaceholderText("•••••• (เก็บใน vault)")
        self.timeout = QtWidgets.QDoubleSpinBox()
        self.timeout.setRange(5, 600)
        self.timeout.setValue(cfg.provider.timeout_seconds)
        self.cloud_optin = QtWidgets.QCheckBox("ยืนยันว่าเข้าใจว่า OpenRouter ส่งข้อมูลออก cloud (cost/privacy)")
        self.allow_http = QtWidgets.QCheckBox("อนุญาต HTTP ไม่เข้ารหัส (เฉพาะ local host ตาม policy)")
        form.addRow("Provider:", self.provider)
        form.addRow("Base URL:", self.base_url)
        form.addRow("API prefix:", self.api_prefix)
        form.addRow("Model ID:", self.model)
        form.addRow("CA bundle (TLS/cert):", ca_w)
        ca_hint = QtWidgets.QLabel(
            "จำเป็นเมื่อ server ใช้ใบรับรองลงนามเอง (เช่น Open WebUI Local CA) — เลือกไฟล์ .pem ของ CA")
        ca_hint.setWordWrap(True)
        form.addRow(ca_hint)
        form.addRow("Proxy URL:", proxy_w)
        form.addRow(proxy_hint)
        form.addRow("API key:", self.key_edit)
        form.addRow("Timeout (วินาที):", self.timeout)
        form.addRow("", self.cloud_optin)
        form.addRow("", self.allow_http)
        pc_lay.addLayout(form)

        btn_row = QtWidgets.QHBoxLayout()
        btn_row.setSpacing(8)
        self.btn_save = QtWidgets.QPushButton("บันทึกการตั้งค่า")
        self.btn_save.setObjectName("primary")
        self.btn_test = QtWidgets.QPushButton("Test Connection")
        self.btn_models = QtWidgets.QPushButton("Fetch Models")
        self.btn_test_summary = QtWidgets.QPushButton("Test Summary")
        for b in (self.btn_save, self.btn_test, self.btn_models, self.btn_test_summary):
            btn_row.addWidget(b)
        btn_row.addStretch(1)
        pc_lay.addLayout(btn_row)

        # --- T309: settings transfer (no credentials ever leave/import via file) ---
        transfer_row = QtWidgets.QHBoxLayout()
        self.btn_export = QtWidgets.QPushButton("Export การตั้งค่า…")
        self.btn_import = QtWidgets.QPushButton("Import การตั้งค่า…")
        self.btn_export.setToolTip("บันทึกค่า non-secret เป็น JSON (ไม่มี API key)")
        self.btn_import.setToolTip(" โหลดการตั้งค่าจาก JSON (key ต้องตั้งใหม่ใน vault)")
        transfer_row.addWidget(self.btn_export)
        transfer_row.addWidget(self.btn_import)
        transfer_row.addStretch(1)
        pc_lay.addLayout(transfer_row)

        self.log = QtWidgets.QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(160)
        pc_lay.addWidget(self.log)
        col_lay.addWidget(prov_card)
        col_lay.addStretch(1)
        scroll.setWidget(col)

        self.provider.currentIndexChanged.connect(self._load_provider)
        self.btn_save.clicked.connect(self._save)
        self.btn_test.clicked.connect(self._test_connection)
        self.btn_models.clicked.connect(self._fetch_models)
        self.btn_test_summary.clicked.connect(self._test_summary)
        self.btn_export.clicked.connect(self._export_settings)
        self.btn_import.clicked.connect(self._import_settings)
        self.font_scale.currentIndexChanged.connect(self._on_font_scale)
        self.stt_model.currentIndexChanged.connect(self._on_stt_model)
        self._load_provider()

    def _on_stt_model(self, _index: int):
        """Round 2: เลือกโมเดล STT → บันทึกทันที (มีผลกับงาน pipeline ถัดไป)."""
        name = self.stt_model.currentData()
        if not name:
            return
        self.cfg.stt_model = str(name)
        self.cfg.save()

    def _on_font_scale(self, _index: int):
        """A4: เลือกขนาดฟอนต์ → บันทึก config + ใช้ทันทีทั้งแอป (ไม่ต้อง restart)."""
        from . import theme

        scale = float(self.font_scale.currentData())
        self.cfg.ui_font_scale = scale
        self.cfg.save()
        app = QtWidgets.QApplication.instance()
        if app is not None:
            theme.apply_font_scale(app, scale)

    # ------------------------------------------------------------------
    # T309: settings export / import (credentials excluded by design + policy)
    def _export_settings(self):
        from ..core.config_transfer import export_settings

        path, _ = QtWidgets.QFileDialog.getSaveFileName(
            self, "Export การตั้งค่า", "videomd-settings.json", "JSON (*.json)")
        if not path:
            return
        try:
            export_settings(self.cfg, path)
            self._info(f"Export สำเร็จ: {path} (ไฟล์ไม่มี API key — by design + policy scan)")
        except AppError as e:
            self._info(f"Export ล้มเหลว: {e.user_message_th} [{e.code}]")

    def _import_settings(self):
        from dataclasses import fields as dc_fields

        from ..core.config_transfer import import_settings

        path, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "Import การตั้งค่า", "", "JSON (*.json)")
        if not path:
            return
        try:
            new_cfg, warnings = import_settings(path)
        except AppError as e:
            self._info(f"Import ล้มเหลว: {e.user_message_th} [{e.code}] — {e.detail}")
            return
        # apply in-place (keep the shared AppConfig reference used by the app)
        for f in dc_fields(AppConfig):
            setattr(self.cfg, f.name, getattr(new_cfg, f.name))
        self.cfg.save()
        self._load_provider()
        self._info(f"Import สำเร็จจาก {path} — ตรวจแล้วและบันทึกแล้ว")
        for w in warnings:
            self._info(f"หมายเหตุ: {w}")

    # ------------------------------------------------------------------
    def _current_config(self) -> ProviderConfig:
        return ProviderConfig(
            provider_id=self.provider.currentData(),
            base_url=self.base_url.text().strip(),
            api_prefix=self.api_prefix.text().strip(),
            model_id=self.model.text().strip(),
            timeout_seconds=float(self.timeout.value()),
            cloud_opt_in=self.cloud_optin.isChecked(),
            allow_insecure_http=self.allow_http.isChecked(),
            ca_bundle_path=self.ca.text().strip(),  # บั๊ก #25: เดิมทำหายตอนบันทึก
            proxy_url=self.proxy.text().strip(),    # บั๊ก #35: เดิมไม่มีช่องให้กรอก
        )

    def _pick_ca(self):
        f, _ = QtWidgets.QFileDialog.getOpenFileName(
            self, "เลือกไฟล์ CA (.pem)", "", "CA certificates (*.pem *.crt);;ทุกไฟล์ (*)")
        if f:
            self.ca.setText(f)

    def _load_provider(self):
        pid = self.provider.currentData()
        # บั๊ก #34: ก่อนสลับ provider — snapshot ค่าของ provider เก่าก่อน (ไม่หาย)
        # แล้วโหลดค่าของ provider ใหม่จาก profile/default แทนที่จะโชว์ค่าค้าง
        prev = getattr(self, "_current_pid", None)
        if prev and prev != pid:
            self._snapshot(prev)
        cur = self.cfg.provider
        if pid == cur.provider_id:
            src = {
                "base_url": cur.base_url,
                "api_prefix": cur.api_prefix,
                "model_id": cur.model_id,
                "ca_bundle_path": cur.ca_bundle_path,
                "proxy_url": cur.proxy_url,
                "timeout_seconds": cur.timeout_seconds,
                "cloud_opt_in": cur.cloud_opt_in,
                "allow_insecure_http": cur.allow_insecure_http,
            }
        elif pid in self.cfg.provider_profiles:
            src = {**PROVIDER_DEFAULTS.get(pid, {}), **self.cfg.provider_profiles[pid]}
        else:
            src = dict(PROVIDER_DEFAULTS.get(pid, {}))
        self.base_url.setText(str(src.get("base_url", "")))
        self.api_prefix.setText(str(src.get("api_prefix", "")))
        self.model.setText(str(src.get("model_id", "")))
        self.ca.setText(str(src.get("ca_bundle_path", "")))
        self.proxy.setText(str(src.get("proxy_url", "")))
        if "timeout_seconds" in src:
            self.timeout.setValue(float(src["timeout_seconds"]))
        self.cloud_optin.setChecked(bool(src.get("cloud_opt_in", False)))
        self.allow_http.setChecked(bool(src.get("allow_insecure_http", False)))
        self._current_pid = pid
        key = secrets.get_api_key(pid) if pid else ""
        self.key_edit.setText(key)
        self.cloud_optin.setEnabled(pid == "openrouter")
        self.allow_http.setEnabled(True)

    def _snapshot(self, pid: str):
        """เก็บค่าบนฟอร์ม (non-secret) ของ pid ไว้ใน cfg.provider_profiles —
        ผู้ใช้สลับ provider กลับมาค่าเดิมไม่หาย; persist ตอน _save() (cfg.save)."""
        self.cfg.provider_profiles[pid] = {
            "base_url": self.base_url.text().strip(),
            "api_prefix": self.api_prefix.text().strip(),
            "model_id": self.model.text().strip(),
            "ca_bundle_path": self.ca.text().strip(),
            "proxy_url": self.proxy.text().strip(),
            "timeout_seconds": float(self.timeout.value()),
            "cloud_opt_in": self.cloud_optin.isChecked(),
            "allow_insecure_http": self.allow_http.isChecked(),
        }

    def _save(self):
        cfgp = self._current_config()
        self.cfg.provider = cfgp
        self._snapshot(cfgp.provider_id)  # บั๊ก #34: persist profile ของ provider ที่ active
        self.cfg.save()
        key = self.key_edit.text()
        if key:
            secrets.set_api_key(cfgp.provider_id, key)
        self._info("บันทึกการตั้งค่าแล้ว (key → Credential Manager)")

    def _info(self, msg: str):
        self.log.appendPlainText(msg)

    def _provider(self):
        return create_provider(self._current_config())

    def _test_connection(self):
        import asyncio

        try:
            p = self._provider()
            # บั๊ก #39: ใช้ diagnose() (ถ้ามี) เพื่อรายงานสาเหตุจริง ไม่ใช่ข้อความกว้าง
            diagnose = getattr(p, "diagnose", None)
            if diagnose is not None:
                ok, detail = asyncio.run(diagnose())
            else:
                ok = asyncio.run(p.health_check())
                detail = ("provider ตอบไม่ใช่ 200 หรือเชื่อมต่อ/TLS ล้มเหลว "
                          "(ตรวจ base_url, CA bundle/cert ของ server, key หรือ service)")
            if ok:
                self._info(f"Test Connection: สำเร็จ — {detail}")
            else:
                self._info(f"Test Connection: ไม่สำเร็จ — {detail}")
        except AppError as e:
            self._info(f"Test Connection ล้มเหลว: {e.user_message_th} [{e.code}]")

    def _fetch_models(self):
        import asyncio

        try:
            p = self._provider()
            models = asyncio.run(p.list_models())
            self.model.setText(models[0] if models else "")
            self._info(f"พบ {len(models)} models: {', '.join(models[:10])}{'…' if len(models) > 10 else ''}")
        except AppError as e:
            self._info(f"Fetch Models ล้มเหลว: {e.user_message_th} [{e.code}]")

    def _test_summary(self):
        from ..licensing import ui_require_active

        if not ui_require_active(self):
            return
        import asyncio

        try:
            p = self._provider()

            async def call():
                msgs = [
                    {"role": "system", "content": "ตอบสั้นๆ"},
                    {"role": "user", "content": "ทักทายสั้นๆ 1 บรรทัด (ทดสอบการเชื่อมต่อ — ไม่ใช่ข้อมูลจริง)"},
                ]
                return await p.generate("", msgs)

            text = asyncio.run(call())
            self._info(f"Test Summary สำเร็จ: {text[:120]}")
        except AppError as e:
            self._info(f"Test Summary ล้มเหลว: {e.user_message_th} [{e.code}]")
