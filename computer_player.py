"""
computer_player.py - AI-controlled poker player

This module defines the ComputerPlayer class that makes decisions using
simple heuristics. It's not trying to be a GTO solver - just realistic
enough to provide good practice.

The AI uses these principles:
1. Pre-flop: Play tight ranges, raise premium hands, fold junk
2. Post-flop: Bet with strong hands, check/fold with weak ones
3. Add randomization to avoid being too predictable

Hand Strength Categories (pre-flop):
    Premium: AA, KK, QQ, AKs, AKo
    Strong: JJ, TT, AQs, AQo, AJs, KQs
    Playable: 99-22, suited connectors, Ax suited
    Weak: Everything else (mostly fold)
"""

import random
from itertools import combinations
from typing import List, Tuple, Optional, Set

from deck import Card
from player import Player, Action
from hand_eval import evaluate_hand, best_hand_from_seven, HAND_NAMES


class ComputerPlayer(Player):
    """
    An AI-controlled poker player with simple but reasonable strategy.

    The AI adapts its play based on:
    - Hand strength (pre-flop and post-flop)
    - Position (plays tighter early, looser on button)
    - Pot odds (calls with decent equity)
    - Randomization (occasional bluffs and traps)

    Attributes:
        aggression: 0.0-1.0, how often to bet/raise vs call/check
        bluff_frequency: 0.0-1.0, how often to bluff with weak hands
        tightness: 0.0-1.0, how selective with starting hands
    """

    def __init__(
        self,
        name: str,
        stack: int,
        position: int = 0,
        aggression: float = 0.5,
        bluff_frequency: float = 0.1,
        tightness: float = 0.5
    ):
        """
        Create a computer player.

        Args:
            name: Display name (e.g., "CPU 1")
            stack: Starting chip count
            position: Seat number
            aggression: How aggressive (0=passive, 1=aggressive)
            bluff_frequency: How often to bluff (0=never, 1=always)
            tightness: How tight preflop (0=loose, 1=tight)
        """
        super().__init__(name, stack, position)
        self.aggression = max(0.0, min(1.0, aggression))
        self.bluff_frequency = max(0.0, min(1.0, bluff_frequency))
        self.tightness = max(0.0, min(1.0, tightness))

    def get_action(
        self,
        min_bet: int,
        current_bet: int,
        pot: int,
        board: List[Card],
        valid_actions: List[Action]
    ) -> Tuple[Action, int]:
        """
        Decide what action to take using AI logic.

        The decision process:
        1. Evaluate hand strength (pre-flop or post-flop)
        2. Consider pot odds if facing a bet
        3. Apply aggression and randomization
        4. Return the chosen action

        Args:
            min_bet: Minimum bet/raise amount
            current_bet: The current bet to call
            pot: Total chips in the pot
            board: Community cards on the table
            valid_actions: List of valid actions

        Returns:
            Tuple of (Action, amount)
        """
        to_call = current_bet - self.current_bet

        # Pre-flop or post-flop logic
        if not board:
            return self._preflop_action(min_bet, current_bet, to_call, pot, valid_actions)
        else:
            return self._postflop_action(min_bet, current_bet, to_call, pot, board, valid_actions)

    def _preflop_action(
        self,
        min_bet: int,
        current_bet: int,
        to_call: int,
        pot: int,
        valid_actions: List[Action]
    ) -> Tuple[Action, int]:
        """
        Make a pre-flop decision based on starting hand strength.

        Pre-flop hand categories:
        - Premium (top ~3%): Always raise/re-raise
        - Strong (top ~10%): Raise or call a raise
        - Playable (top ~25%): Call small bets, fold to raises
        - Weak: Mostly fold, occasional blind defense
        """
        hand_tier = self._evaluate_preflop_hand()

        # Premium hands: AA, KK, QQ, AKs, AKo
        if hand_tier == 1:
            return self._aggressive_action(min_bet, current_bet, pot, valid_actions)

        # Strong hands: JJ, TT, AQs, AQo, AJs, KQs
        elif hand_tier == 2:
            if to_call <= min_bet * 3:  # Call up to 3x raise
                if random.random() < self.aggression:
                    return self._aggressive_action(min_bet, current_bet, pot, valid_actions)
                else:
                    return self._passive_action(current_bet, valid_actions)
            else:
                # Facing big raise, sometimes fold
                if random.random() < 0.3:
                    return Action.FOLD, 0
                return self._passive_action(current_bet, valid_actions)

        # Playable hands: medium pairs, suited connectors, etc.
        elif hand_tier == 3:
            if to_call <= min_bet * 2:  # Call up to 2x raise
                return self._passive_action(current_bet, valid_actions)
            else:
                return Action.FOLD, 0

        # Weak hands: mostly fold
        else:
            # Occasionally defend blinds or limp
            if to_call == 0 and Action.CHECK in valid_actions:
                return Action.CHECK, 0
            elif to_call <= min_bet and random.random() < 0.2:
                return self._passive_action(current_bet, valid_actions)
            else:
                return Action.FOLD, 0

    def _postflop_action(
        self,
        min_bet: int,
        current_bet: int,
        to_call: int,
        pot: int,
        board: List[Card],
        valid_actions: List[Action]
    ) -> Tuple[Action, int]:
        """
        Make a post-flop decision based on made hand strength.

        Post-flop categories:
        - Monster (two pair+): Bet/raise for value
        - Strong (top pair good kicker): Bet/call
        - Medium (middle pair, weak top pair): Check/call small
        - Weak (no pair, low pair): Check/fold
        - Draw (flush/straight draw): Call with odds
        """
        hand_strength = self._evaluate_postflop_hand(board)

        # Monster hands: two pair or better
        if hand_strength >= 0.8:
            return self._aggressive_action(min_bet, current_bet, pot, valid_actions)

        # Strong hands: top pair good kicker
        elif hand_strength >= 0.6:
            if to_call == 0:
                # No bet to call - bet for value
                if random.random() < self.aggression:
                    return self._aggressive_action(min_bet, current_bet, pot, valid_actions)
                return Action.CHECK, 0
            elif to_call <= pot * 0.5:
                # Reasonable bet - call
                return self._passive_action(current_bet, valid_actions)
            else:
                # Big bet - sometimes fold
                if random.random() < 0.4:
                    return Action.FOLD, 0
                return self._passive_action(current_bet, valid_actions)

        # Medium hands: some showdown value
        elif hand_strength >= 0.4:
            if to_call == 0:
                return Action.CHECK, 0
            elif to_call <= pot * 0.3:
                return self._passive_action(current_bet, valid_actions)
            else:
                return Action.FOLD, 0

        # Weak hands: check/fold, occasional bluff
        else:
            if to_call == 0:
                # Bluff sometimes
                if random.random() < self.bluff_frequency:
                    return self._aggressive_action(min_bet, current_bet, pot, valid_actions)
                return Action.CHECK, 0
            else:
                return Action.FOLD, 0

    def _evaluate_preflop_hand(self) -> int:
        """
        Categorize the pre-flop hand into tiers.

        Returns:
            1 = Premium (top ~3%)
            2 = Strong (top ~10%)
            3 = Playable (top ~25%)
            4 = Weak (everything else)
        """
        if len(self.hole_cards) != 2:
            return 4

        card1, card2 = self.hole_cards
        rank1, rank2 = card1.rank, card2.rank
        suited = card1.suit == card2.suit

        # Ensure rank1 >= rank2 for easier comparison
        if rank1 < rank2:
            rank1, rank2 = rank2, rank1

        # Pairs
        if rank1 == rank2:
            if rank1 >= 12:  # QQ+
                return 1
            elif rank1 >= 10:  # TT, JJ
                return 2
            elif rank1 >= 6:  # 66-99
                return 3
            else:  # 22-55
                return 3

        # Ace-high hands
        if rank1 == 14:  # Ace
            if rank2 >= 13:  # AK
                return 1
            elif rank2 >= 12:  # AQ
                return 2
            elif rank2 >= 10 and suited:  # ATs+
                return 2
            elif rank2 >= 10:  # AT
                return 3
            elif suited:  # Ax suited
                return 3
            else:
                return 4

        # King-high hands
        if rank1 == 13:  # King
            if rank2 >= 12 and suited:  # KQs
                return 2
            elif rank2 >= 12:  # KQ
                return 3
            elif rank2 >= 10 and suited:  # KTs+
                return 3
            else:
                return 4

        # Suited connectors and one-gappers
        if suited and rank1 - rank2 <= 2 and rank2 >= 6:
            return 3

        # Broadway cards
        if rank1 >= 10 and rank2 >= 10:
            return 3

        # Everything else
        return 4

    def _evaluate_postflop_hand(self, board: List[Card]) -> float:
        """
        Evaluate post-flop hand strength as a 0-1 value.

        This is a simplified evaluation that considers:
        - Made hand rank
        - Kicker strength
        - Board texture (paired, flush possible, etc.)

        Returns:
            Float from 0.0 (trash) to 1.0 (nuts)
        """
        if len(board) < 3:
            return 0.5

        # Get our best hand
        all_cards = self.hole_cards + board
        if len(all_cards) >= 5:
            # Use actual hand evaluation for 5+ cards
            if len(all_cards) == 5:
                ranking = evaluate_hand(all_cards)
            elif len(all_cards) == 6:
                # Turn: 6 cards, check all C(6,5)=6 combinations
                ranking = max(evaluate_hand(list(c)) for c in combinations(all_cards, 5))
            else:
                _, ranking = best_hand_from_seven(all_cards[:7])

            hand_type = ranking[0]

            # Map hand types to strength values
            # 1=high card, 2=pair, 3=two pair, 4=trips, 5=straight
            # 6=flush, 7=full house, 8=quads, 9=straight flush, 10=royal
            if hand_type >= 7:  # Full house+
                return 0.95
            elif hand_type == 6:  # Flush
                return 0.85
            elif hand_type == 5:  # Straight
                return 0.80
            elif hand_type == 4:  # Three of a kind
                return 0.75
            elif hand_type == 3:  # Two pair
                return 0.65
            elif hand_type == 2:  # One pair
                # Check if it's top pair
                pair_rank = ranking[1]
                board_ranks = [c.rank for c in board]
                top_board_rank = max(board_ranks)

                if pair_rank > top_board_rank:
                    # Overpair
                    return 0.70
                elif pair_rank == top_board_rank:
                    # Top pair - check kicker
                    kicker = max(c.rank for c in self.hole_cards if c.rank != pair_rank) if any(c.rank != pair_rank for c in self.hole_cards) else 0
                    if kicker >= 12:  # Good kicker
                        return 0.60
                    else:
                        return 0.50
                else:
                    # Middle or bottom pair
                    return 0.35
            else:  # High card
                high_card = max(c.rank for c in self.hole_cards)
                if high_card == 14:
                    return 0.25
                else:
                    return 0.15

        return 0.3

    def _aggressive_action(
        self,
        min_bet: int,
        current_bet: int,
        pot: int,
        valid_actions: List[Action]
    ) -> Tuple[Action, int]:
        """
        Take an aggressive action (bet or raise).

        Bet sizing:
        - Standard: 50-75% of pot
        - Strong hand: 75-100% of pot
        - Randomize to be unpredictable
        """
        # Calculate bet size (50-100% of pot)
        bet_fraction = 0.5 + (random.random() * 0.5 * self.aggression)
        bet_size = int(pot * bet_fraction)

        # Round to nearest 5 for nicer numbers
        bet_size = max(min_bet, (bet_size // 5) * 5)

        if Action.RAISE in valid_actions:
            raise_to = current_bet + max(min_bet, bet_size)
            # Cap at our stack
            raise_to = min(raise_to, self.stack + self.current_bet)
            if raise_to >= self.stack + self.current_bet:
                return Action.ALL_IN, self.stack + self.current_bet
            return Action.RAISE, raise_to

        elif Action.BET in valid_actions:
            bet_amount = max(min_bet, bet_size)
            bet_amount = min(bet_amount, self.stack)
            if bet_amount >= self.stack:
                return Action.ALL_IN, self.stack
            return Action.BET, bet_amount

        elif Action.CALL in valid_actions:
            return Action.CALL, current_bet

        elif Action.CHECK in valid_actions:
            return Action.CHECK, 0

        return Action.FOLD, 0

    def _passive_action(
        self,
        current_bet: int,
        valid_actions: List[Action]
    ) -> Tuple[Action, int]:
        """Take a passive action (check or call)."""
        if Action.CHECK in valid_actions:
            return Action.CHECK, 0
        elif Action.CALL in valid_actions:
            call_amount = current_bet
            if call_amount >= self.stack + self.current_bet:
                return Action.ALL_IN, self.stack + self.current_bet
            return Action.CALL, call_amount
        return Action.FOLD, 0
