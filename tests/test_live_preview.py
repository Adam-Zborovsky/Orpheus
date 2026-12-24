import os

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from orpheus.ui.pill import PillOverlay

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture
def pill():
    app = QApplication.instance() or QApplication([])
    overlay = PillOverlay(reduced_motion=True)
    yield overlay
    overlay.close()
    app.processEvents()


def test_preview_is_plain_text_and_nonactivating(pill):
    pill.set_state("listening")
    text = "שלום עולם <b>English</b>"
    pill.set_live_preview(text)
    preview = pill._preview
    assert preview.isVisible()
    # White lettering must remain readable over a light destination window.
    surface = preview.grab().toImage().pixelColor(5, 5)
    assert surface.alpha() == 255 and surface.lightness() < 80
    assert preview.text() == text
    assert preview.textFormat() == Qt.TextFormat.PlainText
    assert preview.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus
    assert preview.windowFlags() & Qt.WindowType.WindowTransparentForInput
    assert preview.focusPolicy() == Qt.FocusPolicy.NoFocus
    assert preview.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)


def test_preview_keeps_latest_words_and_fits_above_pill(pill):
    pill.set_state("listening")
    pill.set_live_preview("שלום עולם " * 100 + "מילים אחרונות")
    preview = pill._preview
    assert "מילים אחרונות" in preview.text()
    assert "…" in preview.text()
    assert preview.geometry().bottom() < pill.y()
    assert QGuiApplication.primaryScreen().availableGeometry().contains(
        preview.geometry()
    )


def test_preview_clears_at_session_boundaries(pill):
    pill.set_state("listening")
    pill.set_live_preview("First preview")
    pill.set_live_preview("")
    assert not pill._preview.isVisible()
    pill.set_live_preview("Last preview")
    pill.set_state("transcribing")
    assert not pill._preview.isVisible()
    assert pill._preview.text() == ""
    assert pill._preview.accessibleDescription() == ""
    pill.set_live_preview("Late update")
    pill.set_state("listening")
    assert not pill._preview.isVisible()
