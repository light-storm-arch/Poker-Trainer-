"""
coach.py - Post-hand coaching and decision analysis

This module tracks your decisions during a hand and provides feedback
after the hand completes. It helps you learn by:

1. Recording each decision point (what you did, pot size, equity)
2. Calculating pot odds at each decision
3. Comparing pot odds to equity to determine +EV plays
4. Generating human-readable feedback explaining optimal play

Key Concepts:

Pot Odds:
    The ratio of what you need to call vs what you can win.
    If pot is $100 and you need to call $20, pot odds are 20/(100+20) = 16.7%
    You need at least 16.7% equity to break even on a call.

Expected Value (EV):
    EV = (Equity * Pot) - ((1 - Equity) * Bet)
    Positive EV (+EV) means profitable in the long run.
    Negative EV (-EV) means losing money over time.

The coaching feedback explains whether each decision was:
    ✓ Correct: Your action matched the mathematically optimal play
    ✗ Mistake: You made an error (folded with odds, called without odds, etc.)
    ~ Marginal: Close decision, either play is reasonable
"""

from dataclasses import dataclass, field
from typing import List, Optional, Tuple
from enum import Enum

from deck import Card
from player import Action
from equity import calculate_equity


class DecisionQuality(Enum):
    """Rating for a decision's quality."""
    CORRECT = "correct"
    MISTAKE = "mistake"
    MARGINAL = "marginal"


@dataclass
class DecisionPoint:
    """
    Records a single decision point during a hand.

    A decision point captures everything about one action:
    - What street (pre-flop, flop, etc.)
    - What cards were showing
    - What the pot/bet sizes were
    - What you did
    - What your equity was at the time

    This data is used after the hand to analyze the decision.
    """
    street: str                    # "preflop", "flop", "turn", "river"
    hole_cards: List[Card]         # Your hole cards
    board: List[Card]              # Community cards at time of decision
    pot_before_action: int         # Pot size before your action
    amount_to_call: int            # How much you needed to call (0 if check)
    action_taken: Action           # What you did
    bet_amount: int                # Amount you bet/raised to (if applicable)
    equity: float                  # Your equity % at time of decision
    num_opponents: int             # Players still in the hand
    position: str                  # Your position (BTN, SB, BB, etc.)

    # Calculated after creation
    pot_odds: float = 0.0          # Pot odds as percentage
    ev: float = 0.0                # Expected value of the action
    quality: DecisionQuality = DecisionQuality.MARGINAL


@dataclass
class HandReview:
    """
    Complete review of a hand with all decisions analyzed.

    After a hand completes, this contains:
    - All decision points with analysis
    - Summary of correct/incorrect plays
    - Overall assessment and key lessons
    """
    hand_number: int
    hole_cards: List[Card]
    final_board: List[Card]
    decisions: List[DecisionPoint] = field(default_factory=list)
    result: str = ""               # "Won $X", "Lost", etc.
    amount_won: int = 0            # Net chips won/lost
    lessons: List[str] = field(default_factory=list)


class Coach:
    """
    Tracks decisions and provides post-hand coaching.

    The Coach observes the game and records each decision you make.
    After the hand, it analyzes your play and provides feedback.

    Usage:
        coach = Coach()
        coach.start_hand(hand_num=1, hole_cards=[Ah, Kd])

        # During the hand, record each decision:
        coach.record_decision(
            street="flop",
            board=[Kh, 7c, 2s],
            pot=30,
            to_call=15,
            action=Action.CALL,
            bet_amount=15,
            num_opponents=1,
            position="BTN"
        )

        # After hand completes:
        review = coach.end_hand(result="Won", amount=45)
        coach.print_review(review)
    """

    def __init__(self, training_mode: bool = True):
        """
        Create a coach.

        Args:
            training_mode: If True, show equity during play.
                          If False, only show in post-hand review.
        """
        self.training_mode = training_mode
        self.current_hand: Optional[HandReview] = None
        self.hand_history: List[HandReview] = []

    def start_hand(self, hand_number: int, hole_cards: List[Card]) -> None:
        """
        Start tracking a new hand.

        Args:
            hand_number: The hand number for reference
            hole_cards: Your 2 hole cards
        """
        self.current_hand = HandReview(
            hand_number=hand_number,
            hole_cards=list(hole_cards),
            final_board=[]
        )

    def record_decision(
        self,
        street: str,
        board: List[Card],
        pot: int,
        to_call: int,
        action: Action,
        bet_amount: int,
        num_opponents: int,
        position: str
    ) -> float:
        """
        Record a decision point and calculate equity.

        Call this each time you make a decision during the hand.

        Args:
            street: "preflop", "flop", "turn", or "river"
            board: Current community cards
            pot: Pot size before your action
            to_call: Amount you need to call (0 if no bet)
            action: The action you took
            bet_amount: Amount you bet/raised (0 for check/fold)
            num_opponents: Number of opponents still in
            position: Your position name

        Returns:
            Your equity at this decision point (for display in training mode)
        """
        if not self.current_hand:
            raise ValueError("No hand in progress. Call start_hand() first.")

        # Calculate equity for this spot
        equity = calculate_equity(
            self.current_hand.hole_cards,
            board=board,
            num_opponents=num_opponents,
            num_simulations=5000  # Fewer for speed during play
        )

        # Create decision point
        decision = DecisionPoint(
            street=street,
            hole_cards=list(self.current_hand.hole_cards),
            board=list(board),
            pot_before_action=pot,
            amount_to_call=to_call,
            action_taken=action,
            bet_amount=bet_amount,
            equity=equity,
            num_opponents=num_opponents,
            position=position
        )

        # Calculate pot odds if facing a bet
        if to_call > 0:
            decision.pot_odds = (to_call / (pot + to_call)) * 100

        self.current_hand.decisions.append(decision)
        return equity

    def end_hand(
        self,
        final_board: List[Card],
        result: str,
        amount_won: int
    ) -> HandReview:
        """
        End the current hand and analyze all decisions.

        Args:
            final_board: The complete 5-card board
            result: Description like "Won $50" or "Lost"
            amount_won: Net chips won (negative if lost)

        Returns:
            Complete HandReview with analysis
        """
        if not self.current_hand:
            raise ValueError("No hand in progress")

        self.current_hand.final_board = list(final_board)
        self.current_hand.result = result
        self.current_hand.amount_won = amount_won

        # Analyze each decision
        for decision in self.current_hand.decisions:
            self._analyze_decision(decision)

        # Generate lessons learned
        self.current_hand.lessons = self._generate_lessons()

        # Save to history
        review = self.current_hand
        self.hand_history.append(review)
        self.current_hand = None

        return review

    def _analyze_decision(self, decision: DecisionPoint) -> None:
        """
        Analyze a single decision for correctness.

        This determines if the action was +EV, -EV, or marginal.
        """
        equity = decision.equity
        pot_odds = decision.pot_odds
        action = decision.action_taken
        to_call = decision.amount_to_call

        # Facing a bet
        if to_call > 0:
            # Calculate EV of calling
            # EV = (equity * pot) - (1 - equity) * call_amount
            # When you win, you profit the pot. When you lose, you lose your call.
            ev_call = (equity / 100 * decision.pot_before_action) - ((1 - equity / 100) * to_call)
            decision.ev = ev_call

            if action == Action.FOLD:
                # Folded - was it correct?
                if equity < pot_odds - 5:
                    # Clear fold - equity way below pot odds
                    decision.quality = DecisionQuality.CORRECT
                elif equity < pot_odds:
                    # Marginal fold
                    decision.quality = DecisionQuality.MARGINAL
                else:
                    # Folded with equity to call - mistake
                    decision.quality = DecisionQuality.MISTAKE

            elif action in [Action.CALL, Action.ALL_IN]:
                # Called - was it correct?
                if equity > pot_odds + 5:
                    # Clear call - equity well above pot odds
                    decision.quality = DecisionQuality.CORRECT
                elif equity > pot_odds:
                    # Marginal call
                    decision.quality = DecisionQuality.MARGINAL
                else:
                    # Called without odds - mistake
                    decision.quality = DecisionQuality.MISTAKE

            elif action in [Action.RAISE]:
                # Raised - generally need good equity or fold equity
                if equity > 50:
                    decision.quality = DecisionQuality.CORRECT
                elif equity > 35:
                    decision.quality = DecisionQuality.MARGINAL
                else:
                    decision.quality = DecisionQuality.MISTAKE

        else:
            # No bet to call (check or bet opportunity)
            if action == Action.CHECK:
                # Checking is rarely wrong, but betting for value might be better
                if equity > 70:
                    decision.quality = DecisionQuality.MARGINAL  # Could bet for value
                else:
                    decision.quality = DecisionQuality.CORRECT

            elif action == Action.BET:
                # Betting - need some equity or bluff equity
                if equity > 50:
                    decision.quality = DecisionQuality.CORRECT  # Value bet
                elif equity > 25:
                    decision.quality = DecisionQuality.MARGINAL
                else:
                    # Bluffing with low equity
                    decision.quality = DecisionQuality.MARGINAL

    def _generate_lessons(self) -> List[str]:
        """Generate key lessons from the hand."""
        lessons = []
        if not self.current_hand:
            return lessons

        mistakes = [d for d in self.current_hand.decisions
                   if d.quality == DecisionQuality.MISTAKE]

        for mistake in mistakes:
            if mistake.action_taken == Action.FOLD:
                lessons.append(
                    f"On the {mistake.street}, you folded with {mistake.equity:.1f}% equity. "
                    f"Pot odds were {mistake.pot_odds:.1f}%. Since {mistake.equity:.1f}% > "
                    f"{mistake.pot_odds:.1f}%, calling was +EV."
                )
            elif mistake.action_taken in [Action.CALL, Action.ALL_IN]:
                lessons.append(
                    f"On the {mistake.street}, you called with {mistake.equity:.1f}% equity. "
                    f"Pot odds were {mistake.pot_odds:.1f}%. Since {mistake.equity:.1f}% < "
                    f"{mistake.pot_odds:.1f}%, folding was correct."
                )

        if not mistakes:
            lessons.append("All decisions were mathematically sound!")

        return lessons

    def print_review(self, review: HandReview) -> None:
        """
        Print a formatted hand review to the console.

        Args:
            review: The HandReview to display
        """
        print("\n" + "=" * 60)
        print(f"HAND #{review.hand_number} REVIEW")
        print("=" * 60)
        print()

        # Show hole cards
        cards_str = " ".join(str(c) for c in review.hole_cards)
        print(f"Your hand: [{cards_str}]")

        if review.final_board:
            board_str = " ".join(str(c) for c in review.final_board)
            print(f"Final board: [{board_str}]")

        print(f"Result: {review.result}")
        print()

        # Review each decision
        for i, decision in enumerate(review.decisions, 1):
            self._print_decision(i, decision)

        # Print lessons
        if review.lessons:
            print("-" * 60)
            print("KEY TAKEAWAYS:")
            for lesson in review.lessons:
                print(f"  • {lesson}")

        print("=" * 60 + "\n")

    def _print_decision(self, num: int, decision: DecisionPoint) -> None:
        """Print a single decision analysis."""
        print(f"Decision {num}: {decision.street.capitalize()}")
        print("-" * 40)

        if decision.board:
            board_str = " ".join(str(c) for c in decision.board)
            print(f"  Board: [{board_str}]")

        print(f"  Position: {decision.position}")
        print(f"  Pot: ${decision.pot_before_action}", end="")

        if decision.amount_to_call > 0:
            print(f" | To call: ${decision.amount_to_call}")
            print(f"  Pot odds: {decision.pot_odds:.1f}%")
        else:
            print()

        print(f"  Your equity: {decision.equity:.1f}%")
        print(f"  Action: {decision.action_taken.value.upper()}", end="")

        if decision.bet_amount > 0:
            print(f" ${decision.bet_amount}")
        else:
            print()

        # Quality indicator
        if decision.quality == DecisionQuality.CORRECT:
            symbol = "✓"
            assessment = "Good play"
        elif decision.quality == DecisionQuality.MISTAKE:
            symbol = "✗"
            assessment = "Mistake"
        else:
            symbol = "~"
            assessment = "Marginal"

        print(f"  Analysis: {symbol} {assessment}")

        # Detailed explanation for mistakes
        if decision.quality == DecisionQuality.MISTAKE:
            if decision.amount_to_call > 0:
                if decision.action_taken == Action.FOLD:
                    print(f"    You had {decision.equity:.1f}% equity but only needed "
                          f"{decision.pot_odds:.1f}% to call profitably.")
                else:
                    print(f"    You needed {decision.pot_odds:.1f}% equity but only had "
                          f"{decision.equity:.1f}%.")

        print()

    def get_session_stats(self) -> dict:
        """
        Get statistics for the current session.

        Returns:
            Dictionary with session statistics
        """
        if not self.hand_history:
            return {
                "hands_played": 0,
                "total_decisions": 0,
                "correct_pct": 0,
                "mistake_pct": 0,
                "net_result": 0
            }

        total_decisions = sum(len(h.decisions) for h in self.hand_history)
        correct = sum(1 for h in self.hand_history for d in h.decisions
                     if d.quality == DecisionQuality.CORRECT)
        mistakes = sum(1 for h in self.hand_history for d in h.decisions
                      if d.quality == DecisionQuality.MISTAKE)

        return {
            "hands_played": len(self.hand_history),
            "total_decisions": total_decisions,
            "correct_pct": (correct / total_decisions * 100) if total_decisions > 0 else 0,
            "mistake_pct": (mistakes / total_decisions * 100) if total_decisions > 0 else 0,
            "net_result": sum(h.amount_won for h in self.hand_history)
        }


def calculate_pot_odds(pot: int, to_call: int) -> float:
    """
    Calculate pot odds as a percentage.

    Pot odds represent the equity you need to break even on a call.

    Args:
        pot: Current pot size
        to_call: Amount you need to call

    Returns:
        Required equity as a percentage

    Examples:
        calculate_pot_odds(100, 50)  -> 33.3% (need 33.3% equity)
        calculate_pot_odds(100, 25)  -> 20.0% (need 20% equity)
        calculate_pot_odds(100, 100) -> 50.0% (need 50% equity)
    """
    if to_call <= 0:
        return 0.0
    return (to_call / (pot + to_call)) * 100


def calculate_ev(equity: float, pot: int, to_call: int) -> float:
    """
    Calculate expected value of a call.

    EV = (Equity * Pot) - ((1 - Equity) * Call_Amount)

    When you call and win, you profit the pot (not including your call).
    When you call and lose, you lose your call amount.

    Args:
        equity: Your win probability as a percentage (0-100)
        pot: Current pot size (before your call)
        to_call: Amount you need to call

    Returns:
        Expected value in chips (positive = profitable)

    Examples:
        # 60% equity, pot 100, call 50
        calculate_ev(60, 100, 50) -> 40.0
        # You win 60% of 100 (60) and lose 40% of 50 (20) = +40 EV

        # 20% equity, pot 100, call 50
        calculate_ev(20, 100, 50) -> -20.0
        # You win 20% of 100 (20) and lose 80% of 50 (40) = -20 EV

        # 33.33% equity, pot 100, call 50 -> breakeven (EV ≈ 0)
        # Pot odds = 50/(100+50) = 33.33%
    """
    equity_decimal = equity / 100
    ev = (equity_decimal * pot) - ((1 - equity_decimal) * to_call)
    return ev
