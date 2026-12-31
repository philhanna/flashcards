# flashcards.adapter.sqlite.sqlite_deck

import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Mapping, Sequence

from flashcards.domain.card import BasicCard, Card
from flashcards.domain.deck import Deck
from flashcards.domain.deck_asset import DeckAsset
from flashcards.domain.exceptions import ApplicationException, EmptyDeckException, InvalidCardException


class SqliteDeck(Deck):

    def __init__(self, path: Path) -> None:
        try:
            with closing(sqlite3.connect(path)) as conn:
                conn.row_factory = sqlite3.Row
                self._title = self._load_title(conn)
                self._cards = self._load_cards(conn, path.name)
                self._assets = self._load_assets(conn)
        except (ApplicationException, EmptyDeckException, InvalidCardException):
            raise
        except Exception as e:
            raise ApplicationException(f"Failed to read SQLite deck: {path.name}: {e}") from e

    @staticmethod
    def _load_title(conn: sqlite3.Connection) -> str:
        row = conn.execute("SELECT title FROM deck LIMIT 1").fetchone()
        return row["title"] if row else "Untitled"

    @staticmethod
    def _load_cards(conn: sqlite3.Connection, filename: str) -> list[Card]:
        rows = conn.execute(
            "SELECT question, answer FROM card ORDER BY position, id"
        ).fetchall()
        cards: list[Card] = []
        for index, row in enumerate(rows, start=1):
            question = row["question"]
            answer = row["answer"]
            if not question or not question.strip():
                raise InvalidCardException(f"No question found on card {index} in deck")
            if not answer or not answer.strip():
                raise InvalidCardException(f"No answer found on card {index} in deck")
            cards.append(BasicCard(question, answer))
        if not cards:
            raise EmptyDeckException("Empty deck - no cards found")
        return cards

    @staticmethod
    def _load_assets(conn: sqlite3.Connection) -> dict[str, DeckAsset]:
        table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'asset' COLLATE NOCASE"
        ).fetchone()
        if table is None:
            return {}
        return {
            row["name"]: DeckAsset(row["mime_type"], row["data"])
            for row in conn.execute("SELECT name, mime_type, data FROM asset")
        }

    @property
    def title(self) -> str:
        return self._title

    @property
    def cards(self) -> Sequence[Card]:
        return self._cards

    @property
    def assets(self) -> Mapping[str, DeckAsset]:
        return self._assets
