"""Queue view — ตาราง job, progress, actions (start/pause/cancel/retry/open)."""
from __future__ import annotations

from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets

from ..core.config import AppConfig
from ..storage.db import Database
from ..storage.job_repository import JobRepository
from ..storage.video_repository import VideoRepository
from .theme import ROW_ACTIVE, STATE_COLORS, TEXT

STATE_TH = {
    "queued": "รอทำงาน", "probing": "กำลังตรวจไฟล์", "extracting": "กำลังดึงเสียง",
    "transcribing": "กำลังถอดเสียง", "summarizing": "กำลังสรุป", "rendering": "กำลังสร้าง Markdown",
    "completed": "เสร็จ", "failed": "ล้มเหลว", "cancelled": "ยกเลิก", "paused": "หยุดชั่วคราว",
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
        self._job_ids = []
        self._job_states = []
        self._row_snapshots = {}
        self._search_texts = []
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
        self.summary = QtWidgets.QLabel()
        self.summary.setObjectName("summary")
        self.summary.setWordWrap(True)
        lay.addWidget(self.summary)
        filters = QtWidgets.QHBoxLayout()
        self.search = QtWidgets.QLineEdit()
        self.search.setPlaceholderText("ค้นหาชื่อไฟล์ / โมเดล / ข้อผิดพลาด…")
        self.search.setAccessibleName("ค้นหาคิวงาน")
        self.search.setClearButtonEnabled(True)
        self.state_filter = QtWidgets.QComboBox()
        self.state_filter.setAccessibleName("กรองสถานะงาน")
        self.state_filter.addItem("ทุกสถานะ", "")
        self.state_filter.addItem("กำลังทำงาน", "running")
        for state in ("queued", "completed", "failed", "cancelled", "paused"):
            self.state_filter.addItem(STATE_TH[state], state)
        filters.addWidget(self.search, 1)
        filters.addWidget(self.state_filter)
        lay.addLayout(filters)
        self.table = QtWidgets.QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(
            ["รหัสงาน", "ไฟล์ต้นฉบับ", "สถานะ", "ความคืบหน้า", "AI / โมเดล", "รายละเอียด", "ไฟล์ผลลัพธ์"])
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setObjectName("queueTable")
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QtWidgets.QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setHighlightSections(False)
        for i, w in enumerate((85, 230, 140, 125, 180, 220, 200)):
            self.table.setColumnWidth(i, w)
        self.table.verticalHeader().setDefaultSectionSize(42)
        self.table.itemSelectionChanged.connect(self._update_buttons)
        lay.addWidget(self.table, 1)
        self.empty_hint = QtWidgets.QLabel()
        self.empty_hint.setObjectName("hint")
        self.empty_hint.setWordWrap(True)
        lay.addWidget(self.empty_hint)
        self.search.textChanged.connect(self._apply_filters)
        self.state_filter.currentIndexChanged.connect(self._apply_filters)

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
        for b in (self.btn_start, self.btn_retry, self.btn_refresh):
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)
        actions = QtWidgets.QGridLayout()
        for i, b in enumerate((self.btn_open, self.btn_open_video, self.btn_rerun,
                                self.btn_cancel, self.btn_delete)):
            actions.addWidget(b, i // 3, i % 3)
        lay.addLayout(actions)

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
        selected = self._selected_job()
        scroll = self.table.verticalScrollBar().value()
        jobs = self.jobs.list_all()
        videos = {v.video_id: v for v in self.videos.all()}
        ids = [j.job_id for j in jobs]
        changed_structure = ids != self._job_ids
        blocker = QtCore.QSignalBlocker(self.table)
        self.table.setUpdatesEnabled(False)
        if changed_structure:
            self.table.clearContents()
            self.table.setRowCount(len(jobs))
            self._row_snapshots.clear()
        self._job_ids = ids
        self._job_states = [j.state for j in jobs]
        self._search_texts = []
        running: tuple[str, str, int] | None = None  # (fname, state, pct)
        for r, j in enumerate(jobs):
            v = videos.get(j.video_id)
            fname = Path(v.file_path).name if v else j.video_id
            is_running = j.state in RUN_STATES
            pct = max(0, min(100, int(round(j.progress * 100))))
            # บั๊ก #33: job เก่าจากคิว GUI ไม่มี provider/model (NULL) →
            # เดิมแสดงแค่ "/" ชวนเข้าใจผิด → แสดง "ไม่ระบุ" แทน
            prov_model = "/".join(x for x in (j.provider_id, j.model_id) if x) or "ไม่ระบุ"
            error = " ".join(x for x in (j.error_code, j.error_message) if x)
            cells = [
                j.job_id[-8:], fname, STATE_TH.get(j.state, j.state), "",
                prov_model, error[:80], Path(j.output_path).name if j.output_path else "",
            ]
            tooltips = [j.job_id, v.file_path if v else fname, cells[2], "",
                        prov_model, error, j.output_path or ""]
            self._search_texts.append(" ".join(tooltips).casefold())
            snapshot = (tuple(cells), tuple(tooltips), j.state, pct)
            if self._row_snapshots.get(j.job_id) != snapshot:
                for c, text in enumerate(cells):
                    item = self.table.item(r, c)
                    if item is None:
                        item = QtWidgets.QTableWidgetItem()
                        self.table.setItem(r, c, item)
                    item.setText(str(text))
                    item.setToolTip(tooltips[c])
                    if c == 2:
                        item.setForeground(QtGui.QBrush(QtGui.QColor(STATE_COLORS.get(j.state, TEXT))))
                    item.setBackground(QtGui.QBrush(QtGui.QColor(ROW_ACTIVE)) if is_running else QtGui.QBrush())
                bar = self.table.cellWidget(r, 3)
                if bar is None:
                    bar = QtWidgets.QProgressBar()
                    bar.setRange(0, 100)
                    self.table.setCellWidget(r, 3, bar)
                bar.setValue(pct)
                bar.setFormat(f"{pct}%")
                self._row_snapshots[j.job_id] = snapshot
            if is_running and running is None:
                running = (fname, j.state, pct)
        if running:
            self.status_line.setText(
                f"กำลังทำงาน: {running[0]} — {STATE_TH.get(running[1], running[1])} {running[2]}%")
        else:
            self.status_line.setText(_DEFAULT_HINT)
        self.summary.setText(
            f"ทั้งหมด {len(jobs)}  ·  รอ {self._job_states.count('queued')}  ·  "
            f"กำลังทำ {sum(s in RUN_STATES for s in self._job_states)}  ·  "
            f"เสร็จ {self._job_states.count('completed')}  ·  ล้มเหลว {self._job_states.count('failed')}")
        if changed_structure:
            self.table.clearSelection()
            self.table.setCurrentCell(-1, -1)
            if selected in ids:
                self.table.setCurrentCell(ids.index(selected), 0)
        del blocker
        self._apply_filters()
        self.table.verticalScrollBar().setValue(scroll)
        self.table.setUpdatesEnabled(True)
        self._update_buttons()

    def _apply_filters(self, *_):
        query = self.search.text().strip().casefold()
        state = self.state_filter.currentData()
        visible = 0
        for row, job_state in enumerate(self._job_states):
            matches_state = not state or job_state == state or (state == "running" and job_state in RUN_STATES)
            show = matches_state and query in self._search_texts[row]
            self.table.setRowHidden(row, not show)
            visible += bool(show)
        if self.table.currentRow() >= 0 and self.table.isRowHidden(self.table.currentRow()):
            self.table.clearSelection()
            self.table.setCurrentCell(-1, -1)
        self.empty_hint.setText(
            "ยังไม่มีงาน — ไปที่ นำเข้า เลือกไฟล์ แล้วกดเพิ่มเข้า Queue" if not self._job_ids
            else "ไม่พบงานที่ตรงกัน — ล้างคำค้นหรือเลือกทุกสถานะ" if not visible
            else f"แสดง {visible} จาก {len(self._job_ids)} งาน · เลือกแถวก่อนใช้ปุ่มด้านล่าง")
        self._update_buttons()

    def _update_buttons(self):
        """ปิด/เปิดปุ่มตามบริบท — feedback ผู้ใช้ 2026-12-14:
        'ปุ่มยัง Active อยู่ กดซ้ำได้อีก' → ปิด Start/Retry ระหว่างมี worker รัน,
        ปุ่มเปิด output/วิดีโอ/ยกเลิก ต้องเลือกแถวก่อนจึงใช้ได้."""
        running = any(not w.wait_finished(0) for w in self._active_workers)
        self.btn_start.setEnabled(not running)
        self.btn_retry.setEnabled(not running)
        sel = self._selected_job() is not None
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
        if (self.table.selectionModel().hasSelection() and not self.table.isRowHidden(r)
                and 0 <= r < len(getattr(self, "_job_ids", []))):
            return self._job_ids[r]
        return None

    def _start_pending(self):
        from ..licensing import ui_require_active

        if not ui_require_active(self):
            return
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
        from ..licensing import ui_require_active

        if not ui_require_active(self):
            return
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
        from ..licensing import ui_require_active

        if not ui_require_active(self):
            return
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
