# flashcards.adapter.ui.status_bar

from __future__ import annotations

from typing import TYPE_CHECKING

from PyQt6.QtWidgets import QFrame, QHBoxLayout

from flashcards.adapter.ui.card_progress_panel import CardProgressPanel
from flashcards.adapter.ui.card_stats_panel import CardStatsPanel
from flashcards.adapter.ui.review_mode_checkbox import ReviewModeCheckbox

if TYPE_CHECKING:
    from flashcards.adapter.ui.session_panel import SessionPanel


class StatusBar(QFrame):

    def __init__(self, session_panel: SessionPanel) -> None:
        super().__init__(session_panel)
        self.setFrameShape(QFrame.Shape.Panel)
        self.setFrameShadow(QFrame.Shadow.Sunken)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(CardProgressPanel(session_panel))
        layout.addWidget(CardStatsPanel(session_panel), stretch=1)
        layout.addWidget(ReviewModeCheckbox(session_panel))
