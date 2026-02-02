"""
player.py - Base Player class for poker

This module defines the base Player class that represents any player at the table.
Both human and computer players inherit from this class.

A player has:
- Identity: name and seat position
- Money: stack (chips) and current bet in the hand
- Cards: hole cards dealt to them
- State: whether they're still active in the hand or have folded

The base class handles the mechanics of betting and folding. Subclasses
(HumanPlayer, ComputerPlayer) implement get_action() to decide what to do.
"""

from typing import List, Optional, Tuple
from enum import Enum

from deck import Card


class Action(Enum):
    """
    Possible actions a player can take on their turn.

    FOLD: Give up the hand, forfeit any chips already bet
    CHECK: Pass the action (only valid if no bet to call)
    CALL: Match the current bet
    BET: Make the first bet in a round (when no one has bet yet)
    RAISE: Increase the current bet
    ALL_IN: Bet all remaining chips
    """
    FOLD = "fold"
    CHECK = "check"
    CALL = "call"
    BET = "bet"
    RAISE = "raise"
    ALL_IN = "all_in"


class Player:
    """
    Base class representing a poker player.

    This class handles the mechanics common to all players:
    - Tracking chips and bets
    - Posting blinds
    - Making bets and folds
    - Resetting between hands

    Subclasses must implement get_action() to decide what to do when
    it's their turn. HumanPlayer prompts for input, ComputerPlayer
    uses AI logic.

    Attributes:
        name: Display name for the player
        stack: Current chip count
        hole_cards: The 2 private cards dealt to this player
        position: Seat number at the table (0-indexed)
        is_active: True if still in the hand (hasn't folded)
        current_bet: Amount bet in the current betting round
        is_all_in: True if player has put all chips in
    """

    def __init__(self, name: str, stack: int, position: int = 0):
        """
        Create a new player.

        Args:
            name: Display name (e.g., "Player 1" or "You")
            stack: Starting chip count
            position: Seat number at the table (0-indexed)
        """
        self.name = name
        self.stack = stack
        self.position = position

        # State that resets each hand
        self.hole_cards: List[Card] = []
        self.is_active = True  # False once folded
        self.current_bet = 0   # Amount bet this betting round
        self.is_all_in = False

    def receive_cards(self, cards: List[Card]) -> None:
        """
        Receive hole cards at the start of a hand.

        Args:
            cards: List of 2 Card objects
        """
        self.hole_cards = cards

    def post_blind(self, amount: int) -> int:
        """
        Post a blind bet (small blind or big blind).

        Blinds are forced bets posted before cards are dealt.
        If player doesn't have enough chips, they go all-in.

        Args:
            amount: The blind amount to post

        Returns:
            The actual amount posted (may be less if short-stacked)

        Example:
            # Player with 1000 chips posts 10 chip small blind
            posted = player.post_blind(10)  # Returns 10, stack now 990
        """
        actual_amount = min(amount, self.stack)
        self.stack -= actual_amount
        self.current_bet = actual_amount

        if self.stack == 0:
            self.is_all_in = True

        return actual_amount

    def bet(self, amount: int) -> int:
        """
        Make a bet or raise.

        This handles both new bets and raises. The amount is the TOTAL
        the player wants to have bet this round, not the additional amount.

        For example, if player has bet 10 and wants to raise to 30:
            player.bet(30)  # Adds 20 more chips

        Args:
            amount: Total amount to have bet this round

        Returns:
            The additional chips added to the pot

        Raises:
            ValueError: If bet amount is less than current bet
        """
        if amount < self.current_bet:
            raise ValueError(
                f"Bet amount {amount} is less than current bet {self.current_bet}"
            )

        # Calculate how much more to add
        additional = amount - self.current_bet

        # Can't bet more than we have
        if additional >= self.stack:
            # All-in
            additional = self.stack
            self.is_all_in = True

        self.stack -= additional
        self.current_bet += additional

        return additional

    def call(self, amount_to_call: int) -> int:
        """
        Call the current bet.

        Args:
            amount_to_call: The total amount needed to call

        Returns:
            The additional chips added (may be less if going all-in)
        """
        return self.bet(amount_to_call)

    def fold(self) -> None:
        """
        Fold the hand, forfeiting any chips already bet.

        Once folded, the player is no longer active in the hand
        and won't be asked for actions.
        """
        self.is_active = False

    def check(self) -> None:
        """
        Check (pass the action without betting).

        Only valid when there's no bet to call (current_bet equals
        the table's current bet).
        """
        # Nothing to do mechanically - action just passes
        pass

    def reset_for_new_round(self) -> None:
        """
        Reset betting state for a new betting round.

        Called at the start of flop, turn, and river.
        Clears current_bet but preserves is_active and is_all_in.
        """
        self.current_bet = 0

    def reset_for_new_hand(self) -> None:
        """
        Reset all state for a new hand.

        Called at the start of each hand. Clears hole cards,
        resets active status, and clears bets.
        """
        self.hole_cards = []
        self.is_active = True
        self.is_all_in = False
        self.current_bet = 0

    def add_chips(self, amount: int) -> None:
        """
        Add chips to the player's stack (when winning a pot).

        Args:
            amount: Chips to add
        """
        self.stack += amount

    def get_action(
        self,
        min_bet: int,
        current_bet: int,
        pot: int,
        board: List[Card],
        valid_actions: List[Action]
    ) -> Tuple[Action, int]:
        """
        Decide what action to take. MUST be implemented by subclasses.

        Args:
            min_bet: Minimum bet/raise amount (usually big blind or min raise)
            current_bet: The current bet to call
            pot: Total chips in the pot
            board: Community cards on the table
            valid_actions: List of actions currently allowed

        Returns:
            Tuple of (Action, amount)
            - For FOLD, CHECK: amount is 0
            - For CALL: amount is the call amount
            - For BET, RAISE: amount is the total bet
            - For ALL_IN: amount is player's remaining stack

        Raises:
            NotImplementedError: Base class doesn't implement this
        """
        raise NotImplementedError("Subclasses must implement get_action()")

    def __str__(self) -> str:
        """String representation showing name and stack."""
        return f"{self.name} (${self.stack})"

    def __repr__(self) -> str:
        """Detailed representation for debugging."""
        status = "active" if self.is_active else "folded"
        return f"Player({self.name}, ${self.stack}, {status})"

    def hole_cards_str(self) -> str:
        """
        Get a string representation of hole cards.

        Returns:
            String like "Ah Kd" or "?? ??" if no cards
        """
        if not self.hole_cards:
            return "?? ??"
        return " ".join(str(card) for card in self.hole_cards)
