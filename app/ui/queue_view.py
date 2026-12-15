"""Queue view — ตาราง job, progress, actions (start/pause/cancel/retry/open)."""
from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from ..core.config import AppConfig
from ..storage.db import Database
from ..storage.job_repository import JobRepository
from ..storage.video_repository import VideoRepository

STATE_TH = {
    "queued": "รอทำงาน", "probing": "กำลังตรวจไฟล์", "extracting": "กำลังดึงเสียง",
    "transcribing": "กำลังถอดเสียง", "summarizing": "กำลังสรุป", "rendering": "กำลังสร้าง Markdown",
    "completed": "เสร็จ", "failed": "ล้มเหลว", "cancelled": "ยกเลิก", "paused": "หยุดชั่วคราว",
}

# สี pastel ตามสถานะ (คอลัมน์สถานะ) — เขียว=เสร็จ, แดง=ล้มเหลว, น้ำเงิน=กำลังรัน
STATE_COLORS = {
    "queued": "#6B5A96", "probing": "#3E6FB8", "extracting": "#3E6FB8",
    "transcribing": "#3E6FB8", "summarizing": "#3E6FB8", "rendering": "#3E6FB8",
    "completed": "#2E7D5F", "failed": "#B4485D", "cancelled": "#8A8194",
    "paused": "#A9762F",
}

# สถานะที่ถือว่า "กำลังรัน" — แถวนั้นจะ tint พื้น + ปุ่ม Start/Retry จะปิด
RUN_STATES = frozenset(STATE_COLORS) & frozenset(
    ("probing", "extracting", "transcribing", "summarizing", "rendering"))

_DEFAULT_HINT = "ตารางงานทั้งหมด — สถานะจะอัปเดตอัตโนมัติทุก 2 วินาที"


class _RefreshBridge(QtCore.QObject):
    """บั๊ก #31: worker thread ไม่ touch widget ตรง — refresh ต้องวิ่งบน GUI thread.

    bug #27 แก้ด้วย callback object แทน Signal ของ QRunnable แต่ callback ถูกเรียก
    จาก worker thread โดยตรง → refresh() สร้าง/แก้ widget ข้าม thread → Qt internal
    lock deadlock (ทั้งโปรเซส Not Responding, CPU 0, DB ไม่ขยับ — incident 2026-12-14)
    → bridge เป็น QObject (thread affinity = GUI) + Signal: emit จาก thread ไหนก็ได้
    Qt จะ queue การเรียก receiver ไปที่ thread ของ receiver อัตโนมัติ (queued connection)
    """

    refresh_now = QtCore.Signal()


class QueuePage(QtWidgets.QWidget):
    open_output = QtCore.Signal(str)
    open_video = QtCore.Signal(str)

    def __init__(self, cfg: AppConfig):
        super().__init__()
        self.cfg = cfg
        self.db = Database()
        self.jobs = JobRepository(self.db)
        self.videos = VideoRepository(self.db)
        self._worker = None
        # A2 (Re-run): job ที่ผู้ใช้ยืนยันให้เขียนทับ output เดิม —
        # set นี้ถูกแชร์กับ QueueWorker ตัวที่รันอยู่ (อ่านต่อ job)
        self._rerun_overwrite: set = set()
        # บั๊ก #31: bridge signal สำหรับเรียก refresh จาก worker thread ไปบน GUI thread
        self._refresh_bridge = _RefreshBridge(self)
        self._refresh_bridge.refresh_now.connect(self.refresh)

        lay = QtWidgets.QVBoxLayout(self)
        lay.setContentsMargins(28, 24, 28, 24)
        lay.setSpacing(14)
        h = QtWidgets.QLabel("Queue งาน")
        h.setObjectName("h2")
        self.status_line = QtWidgets.QLabel(_DEFAULT_HINT)
        self.status_line.setObjectName("hint")
        lay.addWidget(h)
        lay.addWidget(self.status_line)
        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setObjectName("queueTable")
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setHighlightSections(False)
        for i, w in enumerate((80, 240, 110, 130, 280, 300, 120)):
            self.table.setColumnWidth(i, w)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        lay.addWidget(self.table, 1)

        row = QtWidgets.QHBoxLayout()
        row.setSpacing(8)
        self.btn_refresh = QtWidgets.QPushButton("รีเฟรช")
        self.btn_start = QtWidgets.QPushButton("เริ่มงานที่รอ (Start)")
        self.btn_start.setObjectName("primary")
        self.btn_cancel = QtWidgets.QPushButton("ยกเลิกงานที่เลือก")
        self.btn_cancel.setObjectName("danger")
        self.btn_retry = QtWidgets.QPushButton("Retry งานที่ล้มเหลว")
        self.btn_rerun = QtWidgets.QPushButton("รันซ้ำ (Re-run)")
        self.btn_rerun.setToolTip(
            "รันงานที่เลือกใหม่ทั้งหมด (ถอดเสียง+สรุป) — Markdown เดิมจะถูกเขียนทับ "
            "(มี dialog ยืนยันก่อน)")
        self.btn_delete = QtWidgets.QPushButton("ลบงานที่เลือก")
        self.btn_delete.setObjectName("danger")
        self.btn_open = QtWidgets.QPushButton("เปิด output")
        self.btn_open_video = QtWidgets.QPushButton("เปิดวิดีโอ")
        for b in (self.btn_refresh, self.btn_start, self.btn_cancel, self.btn_retry,
                  self.btn_rerun, self.btn_delete, self.btn_open, self.btn_open_video):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)

        self.btn_refresh.clicked.connect(self.refresh)
        self.btn_start.clicked.connect(self._start_pending)
        self.btn_cancel.clicked.connect(self._cancel_selected)
        self.btn_retry.clicked.connect(self._retry_failed)
        self.btn_rerun.clicked.connect(self._rerun_selected)
        self.btn_delete.clicked.connect(self._delete_selected)
        self.btn_open.clicked.connect(self._open_output)
        self.btn_open_video.clicked.connect(self._open_video)

        self._timer = QtCore.QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(2000)
        self._active_workers = []
        self.refresh()

    # ------------------------------------------------------------------
    def refresh(self):
        jobs = self.jobs.list_all()
        videos = {v.video_id: v for v in self.videos.all()}
        self.table.setRowCount(len(jobs))
        self._job_ids = []
        self._job_states = []
        running: tuple[str, str, int] | None = None  # (fname, state, pct)
        for r, j in enumerate(jobs):
            v = videos.get(j.video_id)
            fname = Path(v.file_path).name if v else j.video_id
            is_running = j.state in RUN_STATES
            pct = int(round(j.progress * 100))
            # บั๊ก #33: job เก่าจากคิว GUI ไม่มี provider/model (NULL) →
            # เดิมแสดงแค่ "/" ชวนเข้าใจผิด → แสดง "ไม่ระบุ" แทน
            prov_model = "/".join(x for x in (j.provider_id, j.model_id) if x) or "ไม่ระบุ"
            cells = [
                j.job_id[-8:], fname, STATE_TH.get(j.state, j.state), "",
                prov_model,
                (j.error_code or "") + (f" {j.error_message or ''}"[:80]),
                "",
            ]
            for c, text in enumerate(cells):
                item = QtWidgets.QTableWidgetItem(str(text))
                if c == 2:  # สถานะ — ตัดสีตาม state
                    item.setForeground(QtGui.QBrush(QtGui.QColor(STATE_COLORS.get(j.state, "#3F3654"))))
                if is_running:  # แถวที่กำลังรัน — tint พื้นให้เห็นชัดจากไกล
                    item.setBackground(QtGui.QBrush(QtGui.QColor("#EFE9F8")))
                self.table.setItem(r, c, item)
            # คอลัมน์ Progress = progress bar จริง (ผู้ใช้ขอเห็น bar/% ระหว่างรัน)
            bar = QtWidgets.QProgressBar()
            bar.setRange(0, 100)
            bar.setValue(max(0, min(100, pct)))
            bar.setFormat(f"{pct}%")
            bar.setTextVisible(True)
            self.table.setCellWidget(r, 3, bar)
            self._job_ids.append(j.job_id)
            self._job_states.append(j.state)
            if is_running and running is None:
                running = (fname, j.state, pct)
        if running:
            self.status_line.setText(
                f"กำลังทำงาน: {running[0]} — {STATE_TH.get(running[1], running[1])} {running[2]}%")
        else:
            self.status_line.setText(_DEFAULT_HINT)
        self._update_buttons()

    def _update_buttons(self):
        """ปิด/เปิดปุ่มตามบริบท — feedback ผู้ใช้ 2026-12-14:
        'ปุ่มยัง Active อยู่ กดซ้ำได้อีก' → ปิด Start/Retry ระหว่างมี worker รัน,
        ปุ่มเปิด output/วิดีโอ/ยกเลิก ต้องเลือกแถวก่อนจึงใช้ได้."""
        running = any(not w.wait_finished(0) for w in self._active_workers)
        self.btn_start.setEnabled(not running)
        self.btn_retry.setEnabled(not running)
        sel = 0 <= self.table.currentRow() < len(getattr(self, "_job_ids", []))
        self.btn_cancel.setEnabled(sel)
        self.btn_delete.setEnabled(sel)
        self.btn_open.setEnabled(sel)
        self.btn_open_video.setEnabled(sel)
        # A2: รันซ้ำได้เฉพาะงานที่ไม่กำลังรัน (กันซ้ำซ้อนกับ worker ที่active อยู่)
        states = getattr(self, "_job_states", [])
        r = self.table.currentRow()
        state = states[r] if 0 <= r < len(states) else None
        self.btn_rerun.setEnabled(sel and state in ("completed", "failed", "cancelled"))

    def _selected_job(self) -> str | None:
        r = self.table.currentRow()
        if 0 <= r < len(getattr(self, "_job_ids", [])):
            return self._job_ids[r]
        return None

    def _start_pending(self):
        # บั๊ก #27: PySide6 6.12 — QRunnable instance ไม่มี .start/.isActive
        # (inherited QThread member ถูกเอาออก) + Signal บน QRunnable ใช้ไม่ได้
        # → schedule ผ่าน QThreadPool + track worker เองด้วย list
        if self._has_active_worker():
            QtWidgets.QMessageBox.information(self, "Queue", "มี worker ทำงานอยู่แล้ว")
            return
        self._spawn_worker()
        self._update_buttons()  # ปิด Start/Retry ทันที — ไม่ต้องรอ refresh รอบถัดไป

    def _has_active_worker(self) -> bool:
        self._active_workers = [w for w in self._active_workers if not w.wait_finished(0)]
        return bool(self._active_workers)

    def _spawn_worker(self):
        from ..core.jobs import QueueWorker

        self._worker = QueueWorker(self.cfg, self.db,
                                   overwrite_job_ids=self._rerun_overwrite)
        # บั๊ก #31: ห้ามต่อ callback ตรงเข้า self.refresh (worker thread จะ touch widget
        # ข้าม thread → deadlock) — ต่อผ่าน bridge signal ที่ Qt queue ไป GUI thread เอง
        self._worker.finished_all.connect(self._refresh_bridge.refresh_now.emit)
        self._active_workers.append(self._worker)
        QtCore.QThreadPool.globalInstance().start(self._worker)

    def _rerun_selected(self):
        """A2 (Meetily-style retranscribe): รันงานที่เลือกใหม่ — AC-18 confirm
        ก่อนเสมอเพราะ output .md เดิมจะถูกเขียนทับ."""
        jid = self._selected_job()
        if not jid:
            return
        states = getattr(self, "_job_states", [])
        r = self.table.currentRow()
        state = states[r] if 0 <= r < len(states) else None
        if state not in ("completed", "failed", "cancelled"):
            return
        reply = QtWidgets.QMessageBox.question(
            self, "รันซ้ำ",
            f"รันงาน {jid[-8:]} ใหม่ทั้งหมด (ถอดเสียง + สรุป)?\n"
            "ไฟล์ Markdown เดิมจะถูกเขียนทับเมื่อจบงาน (ยืนยันแล้วตาม AC-18)\n"
            "วิดีโอต้นฉบับไม่ถูกแตะ",
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
            QtWidgets.QMessageBox.StandardButton.No)
        if reply != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        self.jobs.set_state(jid, "queued", 0.0, error_code=None, error_message=None)
        self._rerun_overwrite.add(jid)
        if not self._has_active_worker():
            self._spawn_worker()
        self.refresh()

    def _cancel_selected(self):
        jid = self._selected_job()
        if jid:
            self.jobs.set_state(jid, "cancelled")
            self.refresh()

    def _retry_failed(self):
        for j in self.jobs.list_by_state("failed"):
            self.jobs.set_state(j.job_id, "queued", 0.0, error_code=None, error_message=None)
        self.refresh()

    def _delete_selected(self):
        """ลบงานที่เลือก + ไฟล์ที่เกี่ยวข้อง (ความขอผู้ใช้ 2026-12-14).

        AC-18 pattern: show the full plan in a confirm dialog before deciding —
        ผู้ใช้เห็นว่าจะถูกลบไฟล์อะไรบ้าง + ยืนยันว่าวิดีโอต้นฉบับจะไม่โดนแตะ.
        """
        from ..core.errors import AppError
        from ..storage.job_delete import delete_job_with_files, plan_job_delete

        jid = self._selected_job()
        if not jid:
            return
        try:
            plan = plan_job_delete(self.db, jid)
        except AppError as e:
            QtWidgets.QMessageBox.warning(self, "ลบงาน", e.user_message_th)
            return

        targets = plan.all_targets()
        lines = [f"งาน {jid[-8:]} พร้อมลบไฟล์ที่เกี่ยวข้อง:"]
        if targets:
            shown = targets[:12]
            lines.extend(f"  - {t}" for t in shown)
            if len(targets) > len(shown):
                lines.append(f"  ... และอีก {len(targets) - len(shown)} รายการ")
        else:
            lines.append("  (ไม่มีไฟล์เพิ่มเติม — ลบเฉพาะรายการในฐานข้อมูล)")
        if plan.video_path:
            lines.append("")
            lines.append(f"วิดีโอต้นฉบับจะยังคงอยู่: {plan.video_path}")
        lines.append("")
        lines.append("ยืนยันลบงานและไฟล์เหล่านี้? การกระทำนี้ยกเลิกไม่ได้")
        reply = QtWidgets.QMessageBox.question(
            self, "ลบงาน", "\n".join(lines),
            QtWidgets.QMessageBox.StandardButton.Yes | QtWidgets.QMessageBox.StandardButton.No,
            QtWidgets.QMessageBox.StandardButton.No)
        if reply != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        try:
            delete_job_with_files(self.db, jid)
        except AppError as e:
            QtWidgets.QMessageBox.warning(self, "ลบงาน", e.user_message_th)
        self.refresh()

    def _open_output(self):
        jid = self._selected_job()
        if not jid:
            return
        j = self.jobs.get(jid)
        if j and j.output_path and Path(j.output_path).exists():
            self.open_output.emit(j.output_path)

    def _open_video(self):
        jid = self._selected_job()
        if not jid:
            return
        j = self.jobs.get(jid)
        if j:
            self.open_video.emit(j.video_id)
