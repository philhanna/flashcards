# flashcards.domain.deck_asset

from dataclasses import dataclass


@dataclass(frozen=True)
class DeckAsset:
    mime_type: str
    data: bytes
