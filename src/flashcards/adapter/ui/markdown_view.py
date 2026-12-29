# flashcards.adapter.ui.markdown_view

from collections.abc import Callable

from PyQt6.QtCore import QUrl
from PyQt6.QtGui import QColor, QImage, QTextCharFormat, QTextCursor, QTextDocument
from PyQt6.QtWidgets import QFrame, QStyle, QTextBrowser

from flashcards.domain.deck_asset import DeckAsset


class MarkdownView(QTextBrowser):
    """Read-only card content with images supplied exclusively by the deck."""

    def __init__(self, get_asset: Callable[[str], DeckAsset | None]) -> None:
        super().__init__()
        self._get_asset = get_asset
        self.setReadOnly(True)
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.setFrameShape(QFrame.Shape.Box)
        font = self.font()
        font.setPointSize(14)
        self.setFont(font)

    def loadResource(self, resource_type: int, url: QUrl) -> QImage | None:
        if resource_type != QTextDocument.ResourceType.ImageResource.value:
            return None
        if url.scheme() == "asset" and not url.authority():
            asset = self._get_asset(url.path())
            if asset is not None and isinstance(asset.data, bytes):
                image = QImage.fromData(asset.data)
                if not image.isNull():
                    return image

        # A null image lets Qt try the original name as a local file.
        style = self.style()
        assert style is not None
        icon = style.standardIcon(QStyle.StandardPixmap.SP_FileIcon)
        return icon.pixmap(16, 16).toImage()

    def set_markdown(self, text: str, color: str | None = None) -> None:
        features = QTextDocument.MarkdownFeature
        document = self.document()
        assert document is not None
        document.setMarkdown(text, features.MarkdownDialectGitHub | features.MarkdownNoHTML)
        if color:
            cursor = QTextCursor(document)
            cursor.select(QTextCursor.SelectionType.Document)
            fmt = QTextCharFormat()
            fmt.setForeground(QColor(color))
            cursor.mergeCharFormat(fmt)
