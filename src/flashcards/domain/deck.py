# flashcards.domain.deck

from abc import ABC, abstractmethod
from typing import Mapping, Sequence

from flashcards.domain.card import Card
from flashcards.domain.deck_asset import DeckAsset


class Deck(ABC):

    @property
    @abstractmethod
    def title(self) -> str: ...

    @property
    @abstractmethod
    def cards(self) -> Sequence[Card]: ...

    @property
    @abstractmethod
    def assets(self) -> Mapping[str, DeckAsset]:
        """Embedded assets keyed by the names used in card Markdown."""
