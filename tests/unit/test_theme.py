"""Theme — pastel stylesheet ถูกตั้งบน QApplication และมี selector สำคัญครบ.

UI refresh 2026-12-14 (ผู้ใช้: "ปรับให้สวยใช้สี Pastel"): theme เป็นจุดเดียวที่
นิยามสี/QSS — test นี้กัน case stylesheet หายเงียบ ๆ หรือ objectName ที่ page
ใช้ (#primary/#danger/#sidenav/#card/#h2) ถูกเปลี่ยนแล้ว QSS ตามไม่ทัน
"""
from __future__ import annotations

import pytest

pytest.importorskip("PySide6")


@pytest.fixture
def qapp():
    from PySide6 import QtWidgets

    app = QtWidgets.QApplication.instance()
    created = app is None
    app = app or QtWidgets.QApplication([])
    yield app
    if created:
        app.processEvents()


def test_apply_theme_sets_stylesheet_and_font(qapp):
    from app.ui.theme import ACCENT, FONT_FAMILY, app_stylesheet, apply_theme

    apply_theme(qapp)
    ss = qapp.styleSheet()
    assert "#primary" in ss and "#danger" in ss
    assert "#sidenav" in ss and "#card" in ss and "#h2" in ss
    assert ACCENT in ss  # สี accent ตัวจริงถูก render เข้า QSS
    assert qapp.font().family() == FONT_FAMILY
    assert app_stylesheet() == ss


def test_state_colors_cover_all_known_states():
    """ทุก state ที่ Queue แสดงต้องมีสี — สถานะใหม่ที่ไม่ได้ลงสี = bug เรียบร้อย."""
    from app.ui.queue_view import STATE_COLORS, STATE_TH

    missing = set(STATE_TH) - set(STATE_COLORS)
    assert not missing, f"state ยังไม่มีสี: {missing}"
