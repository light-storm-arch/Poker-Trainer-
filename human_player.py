"""
human_player.py - Human player with terminal input

This module defines the HumanPlayer class that prompts the user for
decisions via terminal input. It displays the current situation and
available options, then reads and validates user input.

The display shows:
- Your hole cards
- The current board
- Pot size and amount to call
- Available actions with keyboard shortcuts
"""

from typing import List, Tuple, Optional

from deck import Card
from player import Player, Action


class HumanPlayer(Player):
    """
    A human-controlled player that gets decisions from terminal input.

    Inherits all the betting mechanics from Player and implements
    get_action() to prompt the user for their decision.

    The input system uses single-letter shortcuts:
        F = Fold
        C = Check or Call (context-dependent)
        R = Raise (prompts for amount)
        A = All-in

    Usage:
        player = HumanPlayer("You", 1000, position=2)
        # When it's their turn:
        action, amount = player.get_action(min_bet, current_bet, pot, board, valid_actions)
    """

    def __init__(self, name: str = "You", stack: int = 1000, position: int = 0):
        """
        Create a human player.

        Args:
            name: Display name (default "You")
            stack: Starting chip count
            position: Seat number at the table
        """
        super().__init__(name, stack, position)

    def get_action(
        self,
        min_bet: int,
        current_bet: int,
        pot: int,
        board: List[Card],
        valid_actions: List[Action],
        equity: Optional[float] = None
    ) -> Tuple[Action, int]:
        """
        Prompt the user for their action.

        Displays the current game state and available options, then
        reads and validates user input.

        Args:
            min_bet: Minimum bet/raise amount
            current_bet: The current bet to call
            pot: Total chips in the pot
            board: Community cards on the table
            valid_actions: List of actions currently allowed
            equity: Optional equity percentage to display (training mode)

        Returns:
            Tuple of (Action, amount)
        """
        # Calculate the amount to call (difference between current bet and our bet)
        to_call = current_bet - self.current_bet

        # Display the situation
        self._display_situation(pot, to_call, board, equity)

        # Get and validate input
        while True:
            action, amount = self._get_input(valid_actions, to_call, min_bet, current_bet)
            if action is not None:
                return action, amount

    def _display_situation(
        self,
        pot: int,
        to_call: int,
        board: List[Card],
        equity: Optional[float]
    ) -> None:
        """
        Display the current game state to the user.

        Args:
            pot: Total chips in the pot
            to_call: Amount needed to call
            board: Community cards
            equity: Optional equity percentage
        """
        print()
        print(f"  Your cards: [{self.hole_cards_str()}]")

        if equity is not None:
            print(f"  Equity: {equity:.1f}%")

        print()
        print(f"  Pot: ${pot}", end="")
        if to_call > 0:
            print(f" | To call: ${to_call}")
        else:
            print()
        print()

    def _get_input(
        self,
        valid_actions: List[Action],
        to_call: int,
        min_bet: int,
        current_bet: int
    ) -> Tuple[Optional[Action], int]:
        """
        Get and validate user input.

        Args:
            valid_actions: Actions the player can take
            to_call: Amount needed to call
            min_bet: Minimum bet/raise
            current_bet: Current bet to call

        Returns:
            Tuple of (Action, amount) or (None, 0) if invalid input
        """
        # Build the prompt showing available options
        options = []

        if Action.FOLD in valid_actions:
            options.append("[F]old")

        if Action.CHECK in valid_actions:
            options.append("[C]heck")
        elif Action.CALL in valid_actions:
            options.append(f"[C]all ${to_call}")

        if Action.BET in valid_actions:
            options.append(f"[B]et (min ${min_bet})")
        elif Action.RAISE in valid_actions:
            min_raise_to = current_bet + min_bet
            options.append(f"[R]aise (min ${min_raise_to})")

        if Action.ALL_IN in valid_actions:
            options.append(f"[A]ll-in ${self.stack}")

        prompt = " | ".join(options) + " ? "

        try:
            user_input = input(prompt).strip().upper()
        except EOFError:
            # Handle non-interactive mode (testing)
            return Action.FOLD, 0

        if not user_input:
            print("  Please enter an action.")
            return None, 0

        first_char = user_input[0]

        # Parse the action
        if first_char == 'F' and Action.FOLD in valid_actions:
            return Action.FOLD, 0

        elif first_char == 'C':
            if Action.CHECK in valid_actions:
                return Action.CHECK, 0
            elif Action.CALL in valid_actions:
                return Action.CALL, current_bet

        elif first_char == 'B' and Action.BET in valid_actions:
            return self._get_bet_amount(min_bet, "Bet")

        elif first_char == 'R' and Action.RAISE in valid_actions:
            min_raise_to = current_bet + min_bet
            return self._get_raise_amount(min_raise_to, current_bet)

        elif first_char == 'A' and Action.ALL_IN in valid_actions:
            return Action.ALL_IN, self.stack + self.current_bet

        else:
            print("  Invalid action. Please try again.")
            return None, 0

    def _get_bet_amount(
        self,
        min_bet: int,
        action_name: str
    ) -> Tuple[Optional[Action], int]:
        """
        Prompt for a bet amount.

        Args:
            min_bet: Minimum bet allowed
            action_name: "Bet" or "Raise" for display

        Returns:
            Tuple of (Action.BET, amount) or (None, 0) if invalid
        """
        try:
            amount_str = input(f"  {action_name} amount: $").strip()
            amount = int(amount_str)

            if amount < min_bet:
                print(f"  Minimum bet is ${min_bet}")
                return None, 0

            if amount > self.stack + self.current_bet:
                print(f"  You only have ${self.stack} remaining")
                return None, 0

            if amount == self.stack + self.current_bet:
                return Action.ALL_IN, amount

            return Action.BET, amount

        except ValueError:
            print("  Please enter a valid number.")
            return None, 0

    def _get_raise_amount(
        self,
        min_raise_to: int,
        current_bet: int
    ) -> Tuple[Optional[Action], int]:
        """
        Prompt for a raise amount.

        Args:
            min_raise_to: Minimum total raise amount
            current_bet: Current bet being raised

        Returns:
            Tuple of (Action.RAISE, amount) or (None, 0) if invalid
        """
        try:
            amount_str = input(f"  Raise to: $").strip()
            amount = int(amount_str)

            if amount < min_raise_to:
                print(f"  Minimum raise is to ${min_raise_to}")
                return None, 0

            max_amount = self.stack + self.current_bet
            if amount > max_amount:
                print(f"  Maximum raise is ${max_amount} (all-in)")
                return None, 0

            if amount == max_amount:
                return Action.ALL_IN, amount

            return Action.RAISE, amount

        except ValueError:
            print("  Please enter a valid number.")
            return None, 0


class AutoPlayer(Player):
    """
    A player that executes pre-programmed actions (for testing).

    This is useful for testing the game flow without manual input.
    You provide a list of actions and the player executes them in order.

    Usage:
        actions = [(Action.CALL, 10), (Action.CHECK, 0), (Action.FOLD, 0)]
        player = AutoPlayer("Test", 1000, actions=actions)
    """

    def __init__(
        self,
        name: str,
        stack: int,
        position: int = 0,
        actions: List[Tuple[Action, int]] = None
    ):
        """
        Create an auto-player with pre-programmed actions.

        Args:
            name: Display name
            stack: Starting chips
            position: Seat number
            actions: List of (Action, amount) tuples to execute in order
        """
        super().__init__(name, stack, position)
        self.programmed_actions = actions or []
        self.action_index = 0

    def get_action(
        self,
        min_bet: int,
        current_bet: int,
        pot: int,
        board: List[Card],
        valid_actions: List[Action]
    ) -> Tuple[Action, int]:
        """
        Return the next pre-programmed action.

        If no actions remain, defaults to folding.
        """
        if self.action_index < len(self.programmed_actions):
            action, amount = self.programmed_actions[self.action_index]
            self.action_index += 1
            return action, amount
        else:
            # Default to folding if we run out of actions
            return Action.FOLD, 0

    def reset_for_new_hand(self) -> None:
        """Reset state and action index for new hand."""
        super().reset_for_new_hand()
        self.action_index = 0
