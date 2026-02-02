"""
deck.py - Card and Deck classes for poker

This module provides the foundational card representations for a poker game.
Cards use numeric ranks (2-14) where face cards are:
    11 = Jack, 12 = Queen, 13 = King, 14 = Ace

Suits are single characters: 'h' (hearts), 'd' (diamonds), 'c' (clubs), 's' (spades)
"""

import random
from typing import List, Optional


class Card:
    """
    Represents a single playing card.

    The rank is stored as an integer for easy comparison:
        2-10: pip cards (stored as-is)
        11: Jack
        12: Queen
        13: King
        14: Ace (high in most poker situations)

    The suit is stored as a single character:
        'h': hearts, 'd': diamonds, 'c': clubs, 's': spades

    Examples:
        Card(14, 'h') -> Ace of hearts, displays as "Ah"
        Card(10, 'd') -> Ten of diamonds, displays as "Td"
        Card(2, 's')  -> Two of spades, displays as "2s"
    """

    # Class-level constants for converting ranks to display characters
    # We use 'T' for 10 to keep all cards as 2-character strings
    RANK_DISPLAY = {
        2: '2', 3: '3', 4: '4', 5: '5', 6: '6', 7: '7', 8: '8', 9: '9',
        10: 'T', 11: 'J', 12: 'Q', 13: 'K', 14: 'A'
    }

    # Reverse mapping: convert display character back to numeric rank
    # Useful for parsing hand strings like "AhKd"
    DISPLAY_TO_RANK = {v: k for k, v in RANK_DISPLAY.items()}

    VALID_SUITS = {'h', 'd', 'c', 's'}

    def __init__(self, rank: int, suit: str):
        """
        Create a new card.

        Args:
            rank: Integer 2-14 (where 11=J, 12=Q, 13=K, 14=A)
            suit: Single character 'h', 'd', 'c', or 's'

        Raises:
            ValueError: If rank or suit is invalid
        """
        if rank < 2 or rank > 14:
            raise ValueError(f"Rank must be 2-14, got {rank}")
        if suit not in self.VALID_SUITS:
            raise ValueError(f"Suit must be one of {self.VALID_SUITS}, got '{suit}'")

        self.rank = rank
        self.suit = suit

    def __str__(self) -> str:
        """
        Return a 2-character string representation like 'Ah' or 'Td'.

        This format is standard in poker notation:
        - First char: rank (2-9, T, J, Q, K, A)
        - Second char: suit (h, d, c, s)
        """
        return f"{self.RANK_DISPLAY[self.rank]}{self.suit}"

    def __repr__(self) -> str:
        """Return a detailed representation for debugging."""
        return f"Card({self.rank}, '{self.suit}')"

    def __eq__(self, other) -> bool:
        """Two cards are equal if they have the same rank and suit."""
        if not isinstance(other, Card):
            return False
        return self.rank == other.rank and self.suit == other.suit

    def __hash__(self) -> int:
        """Make cards hashable so they can be used in sets and as dict keys."""
        return hash((self.rank, self.suit))

    def __lt__(self, other) -> bool:
        """
        Compare cards by rank (for sorting).

        Note: This only compares rank, not suit, since suits have no
        inherent ordering in poker (unlike bridge).
        """
        if not isinstance(other, Card):
            return NotImplemented
        return self.rank < other.rank

    @classmethod
    def from_string(cls, card_str: str) -> 'Card':
        """
        Create a Card from a 2-character string like 'Ah' or 'Td'.

        This is the inverse of __str__ and is useful for creating cards
        from text input or test cases.

        Args:
            card_str: A 2-character string like 'Ah', 'Td', '2s'

        Returns:
            A new Card object

        Raises:
            ValueError: If the string is not a valid card representation

        Examples:
            Card.from_string('Ah') -> Card(14, 'h')  # Ace of hearts
            Card.from_string('Td') -> Card(10, 'd')  # Ten of diamonds
        """
        if len(card_str) != 2:
            raise ValueError(f"Card string must be 2 characters, got '{card_str}'")

        rank_char, suit = card_str[0].upper(), card_str[1].lower()

        if rank_char not in cls.DISPLAY_TO_RANK:
            raise ValueError(f"Invalid rank character '{rank_char}'")
        if suit not in cls.VALID_SUITS:
            raise ValueError(f"Invalid suit character '{suit}'")

        return cls(cls.DISPLAY_TO_RANK[rank_char], suit)


class Deck:
    """
    Represents a standard 52-card deck.

    The deck maintains an internal list of cards. Cards are dealt from the
    end of the list (like dealing from the top of a physical deck).

    Usage:
        deck = Deck()           # Creates a new shuffled deck
        card = deck.deal()      # Deal one card
        cards = deck.deal(5)    # Deal five cards
        deck.reset()            # Put all cards back and shuffle

    The deck automatically shuffles when created. If you want an unshuffled
    deck (for testing), pass shuffle=False to the constructor.
    """

    def __init__(self, shuffle: bool = True):
        """
        Create a new 52-card deck.

        Args:
            shuffle: If True (default), shuffle the deck after creation.
                     If False, cards are in order (2-A of each suit).
        """
        self._cards: List[Card] = []
        self._dealt: List[Card] = []  # Track dealt cards for reset
        self._create_deck()

        if shuffle:
            self.shuffle()

    def _create_deck(self) -> None:
        """
        Create all 52 cards in a standard deck.

        Cards are created in order: all hearts, then diamonds, clubs, spades,
        with ranks 2-14 (2 through Ace) for each suit.
        """
        self._cards = []
        self._dealt = []

        for suit in ['h', 'd', 'c', 's']:
            for rank in range(2, 15):  # 2 through 14 (Ace)
                self._cards.append(Card(rank, suit))

    def shuffle(self) -> None:
        """
        Randomly shuffle the remaining cards in the deck.

        Uses Python's random.shuffle which implements the Fisher-Yates shuffle,
        providing a uniform random permutation.
        """
        random.shuffle(self._cards)

    def deal(self, count: int = 1) -> List[Card]:
        """
        Deal cards from the deck.

        Cards are removed from the deck and returned. They're tracked
        internally so reset() can restore them.

        Args:
            count: Number of cards to deal (default 1)

        Returns:
            A list of Card objects. If count=1, still returns a list
            with one card (use deal_one() for a single Card).

        Raises:
            ValueError: If trying to deal more cards than remain in deck

        Examples:
            deck.deal()      # Returns [Card] - a list with one card
            deck.deal(5)     # Returns [Card, Card, Card, Card, Card]
        """
        if count > len(self._cards):
            raise ValueError(
                f"Cannot deal {count} cards, only {len(self._cards)} remaining"
            )

        dealt = []
        for _ in range(count):
            card = self._cards.pop()
            self._dealt.append(card)
            dealt.append(card)

        return dealt

    def deal_one(self) -> Card:
        """
        Deal a single card from the deck.

        This is a convenience method that returns a Card directly
        instead of a list, which is more natural for dealing one card.

        Returns:
            A single Card object

        Raises:
            ValueError: If the deck is empty
        """
        if not self._cards:
            raise ValueError("Cannot deal from empty deck")

        cards = self.deal(1)
        return cards[0]

    def reset(self) -> None:
        """
        Reset the deck to a full 52 cards and shuffle.

        This restores all dealt cards back to the deck and shuffles.
        Use this between hands to start fresh.
        """
        self._create_deck()
        self.shuffle()

    def cards_remaining(self) -> int:
        """Return the number of cards left in the deck."""
        return len(self._cards)

    def __len__(self) -> int:
        """Return the number of cards remaining (allows len(deck))."""
        return len(self._cards)

    def peek(self, count: int = 1) -> List[Card]:
        """
        Look at the top cards without removing them (for debugging/testing).

        Args:
            count: Number of cards to peek at

        Returns:
            List of cards that would be dealt next
        """
        if count > len(self._cards):
            count = len(self._cards)

        # Cards are dealt from the end, so peek at the last 'count' cards
        return self._cards[-count:][::-1]
