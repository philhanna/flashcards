# flashcards.adapter.ui.card_panel

from __future__ import annotations

from typing import TYPE_CHECKING, Mapping

from PyQt6.QtWidgets import QVBoxLayout, QWidget

from flashcards.adapter.ui.markdown_view import MarkdownView
from flashcards.adapter.ui.session_state import SessionState
from flashcards.domain.card_history import CardHistory
from flashcards.domain.deck_asset import DeckAsset

if TYPE_CHECKING:
    from flashcards.adapter.ui.session_panel import SessionPanel
    from flashcards.domain.session.session_card import SessionCard


class CardPanel(QWidget):

    def __init__(self, session_panel: SessionPanel, assets: Mapping[str, DeckAsset]) -> None:
        super().__init__(session_panel)

        layout = QVBoxLayout(self)

        self._question = MarkdownView(assets.get)
        layout.addWidget(self._question, stretch=1)

        self._answer = MarkdownView(assets.get)
        layout.addWidget(self._answer, stretch=1)

        session_panel.session_state_changed.connect(self._on_state_changed)
        session_panel.card_changed.connect(self._on_card_changed)

    def _on_card_changed(self, card: SessionCard | None) -> None:
        if card is None:
            return
        history = card.statistics.history
        color = None
        if history == CardHistory.ANSWERED_RIGHT:
            color = "#00AA00"
        elif history == CardHistory.ANSWERED_WRONG:
            color = "#FF0000"
        self._question.set_markdown(card.question, color)
        self._answer.set_markdown(card.answer)

    def _on_state_changed(self, state: SessionState) -> None:
        self._question.setVisible(state != SessionState.SESSION_COMPLETE)
        self._answer.setVisible(
            state in (SessionState.SHOWING_ANSWER, SessionState.REVIEW_MODE)
        )
