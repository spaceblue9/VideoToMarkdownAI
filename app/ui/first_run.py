"""T503: First-run wizard — output folder, STT model, provider + key + test, player.

โครงสร้าง 2 ส่วน:
- logic แยกจาก Qt (ทดสอบได้): `is_first_run`, `WizardResult.apply`
- Qt: `FirstRunWizard` (QWizard 4 หน้า) — show ใน `_run_gui` เมื่อ first run
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..core.config import AppConfig, ProviderConfig
from ..providers.manager import known_provider_ids

WELCOME_TH = (
    "ยินดีต้อนรับสู่ Video to Markdown AI\n\n"
    "โปรแกรมนี้จะช่วยแปลงวิดีโอ/เสียง (MP4, WAV, MP3, ...) เป็นไฟล์ Markdown สรุปภาษาไทย "
    "พร้อม timestamp ที่คลิกเปิดวิดีโอได้\n\n"
    "การตั้งค่าเริ่มต้นปลอดภัย: STT ทำงานในเครื่องเท่านั้น "
    "การสรุปผ่าน AI provider ที่คุณกำหนด (ไม่มี cloud fallback อัตโนมัติ)"
)

STT_CHOICES = [
    ("small", "small (~460MB) — เร็วพอสำหรับบทเรียนทั่วไป (แนะนำ)"),
    ("medium", "medium (~1.5GB) — แม่นยำขึ้น ช้าลง"),
]


def is_first_run() -> bool:
    """True when no config file exists yet (fresh install / new Windows user)."""
    return not AppConfig().config_path.exists()


@dataclass
class WizardResult:
    output_dir: str = ""
    stt_model: str = "small"
    provider: ProviderConfig = field(default_factory=ProviderConfig)
    api_key: str = ""  # empty = skip (user can add later in Settings)

    def apply(self, cfg: AppConfig) -> None:
        """Apply choices to cfg (caller saves + stores the key via secrets)."""
        if self.output_dir:
            cfg.output_dir = self.output_dir
        if self.stt_model:
            cfg.stt_model = self.stt_model
        if self.provider.provider_id and self.provider.base_url:
            cfg.provider = self.provider  # ทั้งคู่จำเป็น — ไม่overwrite ด้วย provider ครึ่งๆ
            # ca_bundle_path ติดมากับ provider; ถ้า provider ถูก skip (ครึ่งๆ) ไม่ต้องแตะของเดิม


def provider_choices() -> list[tuple[str, str]]:
    return [(pid, pid) for pid in known_provider_ids()]


# ----------------------------------------------------------------------
# Qt layer (บางโดยตั้งใจ — logic ทั้งหมดทดสอบได้จาก classes ข้างบน)
# ----------------------------------------------------------------------

PROVIDER_LABELS_TH = {
    "openwebui": "Open WebUI (หน่วยงาน)",
    "ollama": "Ollama (local)",
    "lmstudio": "LM Studio (local)",
    "openrouter": "OpenRouter (cloud — ต้อง opt-in)",
}


def build_wizard(parent=None):
    """สร้าง FirstRunWizard (import PySide6 ในฟังก์ชัน — โมดูลหลักใช้ logic ได้โดยไม่ต้องมี Qt)."""
    from PySide6 import QtCore, QtWidgets

    from ..core.errors import AppError
    from ..player.mpv_adapter import find_player

    class Wizard(QtWidgets.QWizard):
        def __init__(self):
            super().__init__(parent)
            self.setWindowTitle("ตั้งค่าเริ่มต้น — Video to Markdown AI")
            self.setWizardStyle(QtWidgets.QWizard.ModernStyle)
            cfg = AppConfig()

            # --- หน้า 1: welcome ---
            p1 = QtWidgets.QWizardPage()
            p1.setTitle("ยินดีต้อนรับ")
            lbl = QtWidgets.QLabel(WELCOME_TH)
            lbl.setWordWrap(True)
            v = QtWidgets.QVBoxLayout(p1)
            v.addWidget(lbl)
            self.addPage(p1)

            # --- หน้า 2: output + STT ---
            p2 = QtWidgets.QWizardPage()
            p2.setTitle("โฟลเดอร์ output และโมเดลถอดเสียง (STT)")
            form = QtWidgets.QFormLayout(p2)
            self.out_edit = QtWidgets.QLineEdit(cfg.output_dir)
            btn = QtWidgets.QPushButton("เลือกโฟลเดอร์…")
            btn.clicked.connect(self._pick_output)
            row = QtWidgets.QHBoxLayout()
            row.addWidget(self.out_edit)
            row.addWidget(btn)
            w = QtWidgets.QWidget()
            w.setLayout(row)
            form.addRow("โฟลเดอร์ output:", w)
            self.stt_combo = QtWidgets.QComboBox()
            # Round 2: เติมโมเดลที่ตรวจพบในเครื่องเข้าไปด้วย (ผู้ใช้เห็นของจริงที่มี)
            from ..transcription.whisper_engine import available_stt_models

            known = {value for value, _ in STT_CHOICES}
            extra = [(name, f"{name} — พบในเครื่อง")
                     for name in available_stt_models() if name not in known]
            for value, label in STT_CHOICES + extra:
                self.stt_combo.addItem(label, value)
            idx = self.stt_combo.findData(cfg.stt_model)
            if idx >= 0:
                self.stt_combo.setCurrentIndex(idx)
            form.addRow("โมเดล STT (ทำงานในเครื่อง):", self.stt_combo)
            self.addPage(p2)

            # --- หน้า 3: provider ---
            p3 = QtWidgets.QWizardPage()
            p3.setTitle("AI Provider สำหรับสรุป (ข้ามได้ — ตั้งภายหลังใน Settings ได้)")
            form3 = QtWidgets.QFormLayout(p3)
            self.prov_combo = QtWidgets.QComboBox()
            for pid in provider_choices():
                self.prov_combo.addItem(PROVIDER_LABELS_TH.get(pid[0], pid[0]), pid[0])
            form3.addRow("Provider:", self.prov_combo)
            self.base_edit = QtWidgets.QLineEdit()
            self.model_edit = QtWidgets.QLineEdit()
            self.key_edit = QtWidgets.QLineEdit()
            self.key_edit.setEchoMode(QtWidgets.QLineEdit.Password)
            self.key_edit.setPlaceholderText("เว้นว่างได้ — เก็บใน Credential Manager เมื่อผู้ใช้กด Finish")
            self.ca_edit = QtWidgets.QLineEdit(cfg.provider.ca_bundle_path)
            ca_btn = QtWidgets.QPushButton("เลือกไฟล์…")
            ca_btn.clicked.connect(self._pick_ca)
            ca_row = QtWidgets.QHBoxLayout()
            ca_row.addWidget(self.ca_edit)
            ca_row.addWidget(ca_btn)
            ca_w = QtWidgets.QWidget()
            ca_w.setLayout(ca_row)
            form3.addRow("CA bundle (TLS/cert):", ca_w)
            ca_hint = QtWidgets.QLabel(
                "เว้นว่างได้ — จำเป็นเมื่อ server ใช้ใบรับรองที่ลงนามเอง "
                "(เช่น Open WebUI Local CA); เลือกไฟล์ .pem ของ CA ที่ติดตั้งไว้")
            ca_hint.setWordWrap(True)
            form3.addRow(ca_hint)
            form3.addRow("Base URL:", self.base_edit)
            form3.addRow("Model ID:", self.model_edit)
            form3.addRow("API key:", self.key_edit)
            self.test_btn = QtWidgets.QPushButton("Test Connection")
            self.test_log = QtWidgets.QPlainTextEdit()
            self.test_log.setReadOnly(True)
            self.test_log.setMaximumHeight(90)
            form3.addRow("", self.test_btn)
            form3.addRow("", self.test_log)
            self.test_btn.clicked.connect(self._test_provider)
            self.addPage(p3)

            # --- หน้า 4: player ---
            p4 = QtWidgets.QWizardPage()
            p4.setTitle("Player สำหรับเปิดวิดีโอ (mpv / VLC)")
            v4 = QtWidgets.QVBoxLayout(p4)
            self.player_lbl = QtWidgets.QLabel()
            self.player_lbl.setWordWrap(True)
            v4.addWidget(self.player_lbl)
            try:
                kind, path = find_player(cfg.player_path)
                self.player_lbl.setText(f"พบ {kind}: {path}\n"
                                        "การเปิดจริงจะทดสอบเมื่อคลิก timestamp จากไฟล์ Markdown")
            except Exception as e:  # noqa: BLE001 — แสดงข้อความไทยให้ผู้ใช้
                self.player_lbl.setText(
                    f"ยังไม่พบ mpv/VLC: {e}\n"
                    "ติดตั้ง mpv แล้วติดตั้งใหม่ หรือตั้ง player_path ใน config")
            v4.addStretch(1)
            self.addPage(p4)

        @QtCore.Slot()
        def _pick_output(self):
            from PySide6 import QtWidgets as W
            d = W.QFileDialog.getExistingDirectory(self, "เลือกโฟลเดอร์ output")
            if d:
                self.out_edit.setText(d)

        @QtCore.Slot()
        def _pick_ca(self):
            from PySide6 import QtWidgets as W
            f, _ = W.QFileDialog.getOpenFileName(self, "เลือกไฟล์ CA (.pem)", "",
                                                 "CA certificates (*.pem *.crt);;ทุกไฟล์ (*)")
            if f:
                self.ca_edit.setText(f)

        @QtCore.Slot()
        def _test_provider(self):
            import asyncio

            from ..providers.manager import create_provider
            try:
                pc = self._provider_config()
                pc.validate_for_use()
                p = create_provider(pc)
                # บั๊ก #39: ใช้ diagnose() (ถ้ามี) เพื่อรายงานสาเหตุจริง
                diagnose = getattr(p, "diagnose", None)
                if diagnose is not None:
                    ok, detail = asyncio.run(diagnose())
                else:
                    ok = asyncio.run(p.health_check())
                    detail = ("provider ตอบไม่ใช่ 200 หรือเชื่อมต่อ/TLS ล้มเหลว "
                              "(ตรวจ base_url, cert/CA ของ server, key หรือ service)")
                self.test_log.appendPlainText(
                    f"Test Connection: {'สำเร็จ' if ok else 'ไม่สำเร็จ'} — {detail}")
            except AppError as e:
                self.test_log.appendPlainText(f"ล้มเหลว: {e.user_message_th} [{e.code}]")
            except Exception as e:  # noqa: BLE001 — network/SSL/etc: แสดงไทย ไม่ crash
                self.test_log.appendPlainText(f"ล้มเหลว: {type(e).__name__}: {e}")

        def _provider_config(self) -> ProviderConfig:
            return ProviderConfig(
                provider_id=self.prov_combo.currentData(),
                base_url=self.base_edit.text().strip(),
                model_id=self.model_edit.text().strip(),
                ca_bundle_path=self.ca_edit.text().strip(),
            )

        def wizard_result(self) -> WizardResult:
            return WizardResult(
                output_dir=self.out_edit.text().strip(),
                stt_model=self.stt_combo.currentData() or "small",
                provider=self._provider_config(),
                api_key=self.key_edit.text(),
            )

    return Wizard()


def run_first_run_wizard(parent=None) -> bool:
    """แสดง wizard ถ้า first run; return True ถ้าผู้ใช้กด Finish (บันทึกแล้ว).

    Cancel/ปิด = บันทึกค่าเริ่มต้นแล้วไม่แสดงซ้ำ (ผู้ใช้ตั้งภายหลังใน Settings ได้)
    — ไม่บล็อกการใช้งาน
    """
    if not is_first_run():
        return False
    from PySide6 import QtWidgets

    from ..storage import secrets

    wizard = build_wizard(parent)
    # PySide6 >= 6.12: inherited enum members (QDialog.Accepted) ไม่เข้าถึงผ่าน instance
    # ได้แล้ว — ต้องใช้ scoped enum (บั๊ก #22: manual check T503 พบวันแรกผู้ใช้กด Finish)
    if wizard.exec() != QtWidgets.QWizard.DialogCode.Accepted:
        # cancel: still create the default config so the wizard doesn't nag
        # every launch; user can configure later in Settings
        import contextlib

        # disk problem — wizard will simply show again next run
        with contextlib.suppress(OSError):
            AppConfig().save()
        return False
    res = wizard.wizard_result()
    cfg = AppConfig()
    res.apply(cfg)
    cfg.save()
    if res.api_key:
        secrets.set_api_key(res.provider.provider_id, res.api_key)
    QtWidgets.QMessageBox.information(
        None, "บันทึกแล้ว",
        "ตั้งค่าเริ่มต้นบันทึกแล้ว — เริ่มใช้งานได้ทันที (แก้ภายหลังใน Settings ได้)")
    return True
