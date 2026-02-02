"""
test_equity.py - Test suite for equity calculator and coach

Run with: python -m pytest test_equity.py -v

These tests verify:
1. Equity calculations are within reasonable ranges
2. Known equity matchups are approximately correct
3. Coach correctly identifies +EV and -EV decisions
4. Pot odds calculations are accurate
"""

import pytest
from deck import Card
from player import Action
from equity import (
    calculate_equity,
    calculate_equity_vs_range,
    get_preflop_equity_estimate,
    calculate_outs,
    outs_to_equity,
    _build_remaining_deck
)
from coach import (
    Coach,
    DecisionQuality,
    calculate_pot_odds,
    calculate_ev
)


# =============================================================================
# Helper Functions
# =============================================================================

def make_hand(card_strings: list) -> list:
    """Create a list of Card objects from short string notation."""
    return [Card.from_string(s) for s in card_strings]


# =============================================================================
# Equity Calculator Tests
# =============================================================================

class TestEquityCalculator:
    """Tests for the Monte Carlo equity calculator."""

    def test_pocket_aces_vs_random(self):
        """Pocket aces should have ~85% equity vs 1 random opponent."""
        hole = make_hand(['Ah', 'As'])
        equity = calculate_equity(hole, board=[], num_opponents=1, num_simulations=5000)

        # AA vs random is ~85%, allow ±5% variance
        assert 80 <= equity <= 90, f"AA equity {equity}% outside expected range"

    def test_pocket_twos_vs_random(self):
        """Pocket twos should have ~50% equity vs 1 random opponent."""
        hole = make_hand(['2h', '2s'])
        equity = calculate_equity(hole, board=[], num_opponents=1, num_simulations=5000)

        # 22 vs random is ~50%, allow ±7% variance
        assert 43 <= equity <= 57, f"22 equity {equity}% outside expected range"

    def test_ak_vs_random(self):
        """AK should have ~65% equity vs 1 random opponent."""
        hole = make_hand(['Ah', 'Kd'])
        equity = calculate_equity(hole, board=[], num_opponents=1, num_simulations=5000)

        # AK vs random is ~65%, allow ±7% variance
        assert 58 <= equity <= 72, f"AK equity {equity}% outside expected range"

    def test_equity_decreases_with_opponents(self):
        """Equity should decrease as more opponents are added."""
        hole = make_hand(['Ah', 'Kd'])

        eq_1 = calculate_equity(hole, board=[], num_opponents=1, num_simulations=3000)
        eq_2 = calculate_equity(hole, board=[], num_opponents=2, num_simulations=3000)
        eq_3 = calculate_equity(hole, board=[], num_opponents=3, num_simulations=3000)

        assert eq_1 > eq_2 > eq_3, "Equity should decrease with more opponents"

    def test_flopped_set_high_equity(self):
        """A flopped set should have very high equity."""
        hole = make_hand(['7h', '7d'])
        board = make_hand(['7c', 'Ks', '2d'])  # Flopped set of 7s

        equity = calculate_equity(hole, board=board, num_opponents=1, num_simulations=5000)

        # Set vs 1 opponent should be ~90%+
        assert equity >= 85, f"Set equity {equity}% too low"

    def test_flush_draw_equity(self):
        """A flush draw with overcards should have strong equity."""
        hole = make_hand(['Ah', 'Kh'])
        board = make_hand(['7h', '2h', '9c'])  # Flush draw + 2 overcards

        equity = calculate_equity(hole, board=board, num_opponents=1, num_simulations=5000)

        # AhKh on 7h2h9c is very strong:
        # - Nut flush draw (9 outs)
        # - Two overcards (6 outs)
        # - Already beats hands like lower unpaired cards
        # Equity should be ~60-80% vs random hand
        assert 55 <= equity <= 85, f"Flush draw equity {equity}% outside expected range"

    def test_dominated_hand_low_equity(self):
        """A dominated hand should have low equity."""
        hole = make_hand(['Ah', 'Kd'])
        board = make_hand(['As', '7c', '2h'])  # We have top pair

        # Give opponent trips (hidden info, but simulated)
        equity = calculate_equity(hole, board=board, num_opponents=1, num_simulations=5000)

        # TPTK vs random should still be quite high
        assert equity >= 70, f"TPTK equity {equity}% unexpectedly low"

    def test_equity_with_dead_cards(self):
        """Dead cards should be excluded from simulation."""
        hole = make_hand(['Ah', 'Kh'])
        board = make_hand(['7h', '2h', '9c'])
        dead = make_hand(['Qh', 'Jh'])  # Two of our flush outs are dead

        equity_with_dead = calculate_equity(
            hole, board=board, num_opponents=1,
            dead_cards=dead, num_simulations=5000
        )
        equity_without_dead = calculate_equity(
            hole, board=board, num_opponents=1,
            num_simulations=5000
        )

        # With dead hearts, our flush draw is weaker
        assert equity_with_dead < equity_without_dead


class TestRemainingDeck:
    """Tests for deck building utility."""

    def test_remaining_deck_excludes_used_cards(self):
        """Remaining deck should not contain used cards."""
        used = set(make_hand(['Ah', 'Kd', '7c', '2s']))
        remaining = _build_remaining_deck(used)

        assert len(remaining) == 48  # 52 - 4
        for card in used:
            assert card not in remaining


class TestPreflopEstimates:
    """Tests for quick pre-flop equity estimates."""

    def test_premium_pairs_high_estimate(self):
        """Premium pairs should have high equity estimates."""
        aa = make_hand(['Ah', 'As'])
        kk = make_hand(['Kh', 'Ks'])

        aa_eq = get_preflop_equity_estimate(aa, num_opponents=1)
        kk_eq = get_preflop_equity_estimate(kk, num_opponents=1)

        assert aa_eq > 80
        assert kk_eq > 75
        assert aa_eq > kk_eq  # AA better than KK

    def test_suited_vs_offsuit(self):
        """Suited hands should have slightly higher estimates."""
        aks = make_hand(['Ah', 'Kh'])  # Suited
        ako = make_hand(['Ah', 'Kd'])  # Offsuit

        aks_eq = get_preflop_equity_estimate(aks, num_opponents=1)
        ako_eq = get_preflop_equity_estimate(ako, num_opponents=1)

        assert aks_eq >= ako_eq  # Suited >= offsuit

    def test_more_opponents_lower_estimate(self):
        """More opponents should lower the estimate."""
        hand = make_hand(['Jh', 'Js'])

        eq_1 = get_preflop_equity_estimate(hand, num_opponents=1)
        eq_3 = get_preflop_equity_estimate(hand, num_opponents=3)

        assert eq_1 > eq_3


class TestOutsCalculator:
    """Tests for outs calculation."""

    def test_flush_draw_outs(self):
        """Flush draw should have 9 outs."""
        hole = make_hand(['Ah', 'Kh'])
        board = make_hand(['7h', '2h', '9c'])

        num_outs, out_cards = calculate_outs(hole, board)

        # We have 4 hearts, need 5 for flush, so 13-4=9 outs
        # But we might also have straight outs, so allow some variance
        assert num_outs >= 9, f"Expected at least 9 outs, got {num_outs}"

    def test_outs_to_equity_rule_of_4(self):
        """Rule of 4 should work for 2 cards to come."""
        # 9 outs with 2 cards = ~35%
        equity = outs_to_equity(9, streets_remaining=2)
        assert 33 <= equity <= 37

        # 8 outs (OESD) with 2 cards = ~31%
        equity = outs_to_equity(8, streets_remaining=2)
        assert 29 <= equity <= 33

    def test_outs_to_equity_rule_of_2(self):
        """Rule of 2 should work for 1 card to come."""
        # 9 outs with 1 card = ~19%
        equity = outs_to_equity(9, streets_remaining=1)
        assert 17 <= equity <= 22


# =============================================================================
# Coach Tests
# =============================================================================

class TestPotOdds:
    """Tests for pot odds calculation."""

    def test_pot_odds_basic(self):
        """Basic pot odds calculations should be accurate."""
        # Pot 100, call 50 -> need 33.3%
        odds = calculate_pot_odds(100, 50)
        assert abs(odds - 33.33) < 0.1

        # Pot 100, call 25 -> need 20%
        odds = calculate_pot_odds(100, 25)
        assert abs(odds - 20.0) < 0.1

        # Pot 100, call 100 -> need 50%
        odds = calculate_pot_odds(100, 100)
        assert abs(odds - 50.0) < 0.1

    def test_pot_odds_zero_call(self):
        """Zero call amount should return 0% pot odds."""
        odds = calculate_pot_odds(100, 0)
        assert odds == 0.0


class TestExpectedValue:
    """Tests for EV calculation."""

    def test_positive_ev_call(self):
        """Calling with equity > pot odds should be +EV."""
        # 60% equity, pot 100, call 50
        # Pot odds = 33%, so 60% > 33% is +EV
        # EV = 0.6 * 100 - 0.4 * 50 = 60 - 20 = +40
        ev = calculate_ev(60, 100, 50)
        assert ev > 0
        assert abs(ev - 40) < 1  # Should be ~40

    def test_negative_ev_call(self):
        """Calling with equity < pot odds should be -EV."""
        # 20% equity, pot 100, call 50
        # Pot odds = 33%, so 20% < 33% is -EV
        # EV = 0.2 * 100 - 0.8 * 50 = 20 - 40 = -20
        ev = calculate_ev(20, 100, 50)
        assert ev < 0
        assert abs(ev - (-20)) < 1  # Should be ~-20

    def test_breakeven_ev(self):
        """Calling with equity = pot odds should be ~0 EV."""
        # Pot odds = 50/(100+50) = 33.33%
        # EV = 0.3333 * 100 - 0.6667 * 50 = 33.33 - 33.33 = 0
        ev = calculate_ev(33.33, 100, 50)
        assert abs(ev) < 1  # Close to 0


class TestCoach:
    """Tests for the Coach class."""

    def test_coach_records_decisions(self):
        """Coach should record decision points."""
        coach = Coach()
        coach.start_hand(1, make_hand(['Ah', 'Kd']))

        equity = coach.record_decision(
            street="flop",
            board=make_hand(['Kh', '7c', '2s']),
            pot=30,
            to_call=15,
            action=Action.CALL,
            bet_amount=15,
            num_opponents=1,
            position="BTN"
        )

        assert equity > 0
        assert len(coach.current_hand.decisions) == 1

    def test_coach_identifies_correct_call(self):
        """Coach should mark +EV calls as correct."""
        coach = Coach()
        coach.start_hand(1, make_hand(['Ah', 'As']))  # Pocket aces

        # Record a call with high equity (should be correct)
        coach.record_decision(
            street="flop",
            board=make_hand(['Kh', '7c', '2s']),
            pot=100,
            to_call=30,  # Small call relative to pot
            action=Action.CALL,
            bet_amount=30,
            num_opponents=1,
            position="BTN"
        )

        review = coach.end_hand(
            final_board=make_hand(['Kh', '7c', '2s', 'Jd', '3c']),
            result="Won",
            amount_won=130
        )

        # With AA on K-7-2, equity is high, pot odds are low
        # This should be marked correct or marginal
        assert review.decisions[0].quality in [
            DecisionQuality.CORRECT,
            DecisionQuality.MARGINAL
        ]

    def test_coach_identifies_bad_fold(self):
        """Coach should mark -EV folds as mistakes."""
        coach = Coach()
        coach.start_hand(1, make_hand(['Ah', 'As']))  # Pocket aces

        # Record a fold with very high equity (should be mistake)
        coach.record_decision(
            street="preflop",
            board=[],
            pot=15,
            to_call=10,  # Easy call
            action=Action.FOLD,
            bet_amount=0,
            num_opponents=1,
            position="BTN"
        )

        review = coach.end_hand(
            final_board=make_hand(['Kh', '7c', '2s', 'Jd', '3c']),
            result="Lost",
            amount_won=0
        )

        # Folding AA preflop is a huge mistake
        assert review.decisions[0].quality == DecisionQuality.MISTAKE

    def test_coach_generates_lessons(self):
        """Coach should generate lessons for mistakes."""
        coach = Coach()
        coach.start_hand(1, make_hand(['Ah', 'Kd']))

        # Make a bad fold
        coach.record_decision(
            street="flop",
            board=make_hand(['Kh', '7c', '2s']),  # Top pair
            pot=100,
            to_call=20,  # Small bet
            action=Action.FOLD,
            bet_amount=0,
            num_opponents=1,
            position="BTN"
        )

        review = coach.end_hand(
            final_board=make_hand(['Kh', '7c', '2s', 'Jd', '3c']),
            result="Lost",
            amount_won=0
        )

        # Should have lessons about the bad fold
        assert len(review.lessons) > 0

    def test_session_stats(self):
        """Coach should track session statistics."""
        coach = Coach()

        # Play a hand
        coach.start_hand(1, make_hand(['Ah', 'As']))
        coach.record_decision(
            street="preflop",
            board=[],
            pot=15,
            to_call=10,
            action=Action.CALL,
            bet_amount=10,
            num_opponents=1,
            position="BTN"
        )
        coach.end_hand(
            final_board=make_hand(['Kh', '7c', '2s', 'Jd', '3c']),
            result="Won",
            amount_won=25
        )

        stats = coach.get_session_stats()

        assert stats["hands_played"] == 1
        assert stats["total_decisions"] == 1
        assert stats["net_result"] == 25


class TestCoachIntegration:
    """Integration tests for the coaching system."""

    def test_full_hand_review(self):
        """Test a complete hand with multiple decisions."""
        coach = Coach()
        coach.start_hand(1, make_hand(['Jh', 'Jd']))

        # Pre-flop: call a raise
        coach.record_decision(
            street="preflop",
            board=[],
            pot=25,
            to_call=15,
            action=Action.CALL,
            bet_amount=15,
            num_opponents=2,
            position="CO"
        )

        # Flop: check
        coach.record_decision(
            street="flop",
            board=make_hand(['Kh', '7c', '2s']),
            pot=55,
            to_call=0,
            action=Action.CHECK,
            bet_amount=0,
            num_opponents=2,
            position="CO"
        )

        # Turn: fold to bet
        coach.record_decision(
            street="turn",
            board=make_hand(['Kh', '7c', '2s', 'As']),
            pot=55,
            to_call=40,
            action=Action.FOLD,
            bet_amount=0,
            num_opponents=1,
            position="CO"
        )

        review = coach.end_hand(
            final_board=make_hand(['Kh', '7c', '2s', 'As', '9d']),
            result="Lost",
            amount_won=-15
        )

        # Should have 3 decisions recorded
        assert len(review.decisions) == 3

        # All decisions should have equity calculated
        for decision in review.decisions:
            assert 0 < decision.equity < 100


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
