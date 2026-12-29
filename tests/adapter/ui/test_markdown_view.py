# tests.adapter.ui.test_markdown_view

import sqlite3
from contextlib import closing

import pytest
from PyQt6.QtCore import QBuffer, QIODevice, QUrl
from PyQt6.QtGui import QColor, QImage, QTextDocument

from flashcards.adapter.ui.configuration import Configuration
from flashcards.adapter.ui.main_window import MainWindow
from flashcards.adapter.ui.markdown_view import MarkdownView
from flashcards.adapter.ui.session_panel import SessionPanel
from flashcards.adapter.ui.summary_panel import SummaryPanel
from flashcards.domain.deck_asset import DeckAsset


def _png(color):
    image = QImage(32, 24, QImage.Format.Format_RGB32)
    image.fill(QColor(color))
    buffer = QBuffer()
    buffer.open(QIODevice.OpenModeFlag.WriteOnly)
    assert image.save(buffer, "PNG")
    return bytes(buffer.data())


def _image(view, url):
    return view.document().resource(QTextDocument.ResourceType.ImageResource.value, QUrl(url))


def test_deck_images_on_both_sides(monkeypatch, tmp_path, qtbot):
    path = tmp_path / "colors.db"
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("CREATE TABLE deck (title TEXT)")
        conn.execute("INSERT INTO deck VALUES ('Colors')")
        conn.execute("CREATE TABLE card (id INTEGER, question TEXT, answer TEXT, position INTEGER)")
        conn.execute("INSERT INTO card VALUES (1, ?, ?, 0)", (
            "## Compare\n\n![first](asset:front.png)", "![second](asset:back.png)"
        ))
        conn.execute("CREATE TABLE asset (name TEXT PRIMARY KEY, mime_type TEXT, data BLOB)")
        conn.executemany("INSERT INTO asset VALUES (?, 'image/png', ?)", [
            ("front.png", _png("red")), ("back.png", _png("blue")),
        ])

    monkeypatch.setattr(
        Configuration, "_user_config_path", staticmethod(lambda: tmp_path / "config.ini")
    )
    window = MainWindow()
    qtbot.addWidget(window)
    window.set_file(path)
    window.show()
    panel = window.centralWidget()
    assert isinstance(panel, SessionPanel)
    question, answer = panel.findChildren(MarkdownView)
    assert question.isVisible() and not answer.isVisible()
    assert question.toPlainText() == "Compare\n\ufffc"
    assert _image(question, "asset:front.png").pixelColor(0, 0) == QColor("red")

    panel.flip()
    assert answer.isVisible()
    assert answer.toPlainText() == "\ufffc"
    assert _image(answer, "asset:back.png").pixelColor(0, 0) == QColor("blue")
    panel.mark_wrong()
    assert not answer.isVisible()
    assert question.textCursor().charFormat().foreground().color() == QColor("#FF0000")
    panel.set_review_mode(True)
    assert answer.isVisible()
    panel.next_card()
    assert isinstance(window.centralWidget(), SummaryPanel)


def test_non_deck_images_are_not_loaded(qtbot, tmp_path, monkeypatch):
    local = tmp_path / "external.png"
    local.write_bytes(_png("red"))
    monkeypatch.chdir(tmp_path)

    def unexpected_lookup(name):
        pytest.fail(f"Unexpected asset lookup for {name}")

    view = MarkdownView(unexpected_lookup)
    qtbot.addWidget(view)
    for url in (local.as_uri(), "https://example.com/external.png", "external.png"):
        view.set_markdown(f"![external]({url})")
        placeholder = _image(view, url)
        assert not placeholder.isNull()
        assert placeholder != QImage(str(local))
    view.set_markdown(f'<img src="{local.as_uri()}">')
    assert "\ufffc" not in view.toPlainText()
    assert view.isReadOnly()
    assert not view.openLinks()
    assert not view.openExternalLinks()


@pytest.mark.parametrize("asset", [None, DeckAsset("image/png", b"invalid")])
def test_missing_or_invalid_image_preserves_text(qtbot, asset):
    view = MarkdownView(lambda name: asset)
    qtbot.addWidget(view)
    view.set_markdown("**Hint** ![image](asset:missing.png)")
    assert "Hint" in view.toPlainText()
    assert not _image(view, "asset:missing.png").isNull()


def test_history_color_does_not_carry_over(qtbot):
    view = MarkdownView({}.get)
    qtbot.addWidget(view)
    view.set_markdown("**Correct**", "#00AA00")
    assert view.textCursor().charFormat().foreground().color() == QColor("#00AA00")
    view.set_markdown("Next question")
    assert view.textCursor().charFormat().foreground().color() != QColor("#00AA00")
