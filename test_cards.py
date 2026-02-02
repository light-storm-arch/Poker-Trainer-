"""
test_cards.py - Test suite for deck and hand evaluation modules

Run with: python -m pytest test_cards.py -v

These tests verify:
1. Deck creates 52 unique cards and deals correctly
2. Hand evaluator correctly identifies all hand types
3. Hand comparison works for winners, losers, and ties
"""

import pytest
from deck import Card, Deck
from hand_eval import (
    evaluate_hand, best_hand_from_seven, compare_hands,
    get_hand_name, describe_hand,
    HIGH_CARD, ONE_PAIR, TWO_PAIR, THREE_OF_KIND, STRAIGHT,
    FLUSH, FULL_HOUSE, FOUR_OF_KIND, STRAIGHT_FLUSH, ROYAL_FLUSH
)


# =============================================================================
# Helper Functions
# =============================================================================

def make_hand(card_strings: list) -> list:
    """
    Create a list of Card objects from short string notation.

    Example: make_hand(['Ah', 'Kd', 'Qc', 'Jh', 'Ts'])
    Returns 5 Card objects representing those cards.
    """
    return [Card.from_string(s) for s in card_strings]


# =============================================================================
# Card Tests
# =============================================================================

class TestCard:
    """Tests for the Card class."""

    def test_card_creation(self):
        """Cards can be created with valid rank and suit."""
        card = Card(14, 'h')
        assert card.rank == 14
        assert card.suit == 'h'

    def test_card_string_representation(self):
        """Cards display as 2-character strings like 'Ah' or 'Td'."""
        assert str(Card(14, 'h')) == 'Ah'  # Ace of hearts
        assert str(Card(13, 'd')) == 'Kd'  # King of diamonds
        assert str(Card(12, 'c')) == 'Qc'  # Queen of clubs
        assert str(Card(11, 's')) == 'Js'  # Jack of spades
        assert str(Card(10, 'h')) == 'Th'  # Ten of hearts (T not 10)
        assert str(Card(2, 'd')) == '2d'   # Two of diamonds

    def test_card_from_string(self):
        """Cards can be created from string notation."""
        card = Card.from_string('Ah')
        assert card.rank == 14
        assert card.suit == 'h'

        card = Card.from_string('Td')
        assert card.rank == 10
        assert card.suit == 'd'

    def test_card_equality(self):
        """Two cards with same rank and suit are equal."""
        card1 = Card(14, 'h')
        card2 = Card(14, 'h')
        card3 = Card(14, 'd')

        assert card1 == card2
        assert card1 != card3

    def test_card_comparison(self):
        """Cards can be compared by rank."""
        ace = Card(14, 'h')
        king = Card(13, 'h')
        two = Card(2, 's')

        assert king < ace
        assert two < king
        assert not ace < king

    def test_invalid_card_rank(self):
        """Creating a card with invalid rank raises ValueError."""
        with pytest.raises(ValueError):
            Card(1, 'h')  # Rank too low
        with pytest.raises(ValueError):
            Card(15, 'h')  # Rank too high

    def test_invalid_card_suit(self):
        """Creating a card with invalid suit raises ValueError."""
        with pytest.raises(ValueError):
            Card(14, 'x')  # Invalid suit


# =============================================================================
# Deck Tests
# =============================================================================

class TestDeck:
    """Tests for the Deck class."""

    def test_deck_has_52_cards(self):
        """A new deck has exactly 52 cards."""
        deck = Deck(shuffle=False)
        assert len(deck) == 52
        assert deck.cards_remaining() == 52

    def test_deck_all_cards_unique(self):
        """All 52 cards in a deck are unique."""
        deck = Deck(shuffle=False)
        cards = deck.deal(52)

        # Convert to set to check uniqueness
        card_set = set(cards)
        assert len(card_set) == 52, "Deck should have 52 unique cards"

    def test_deck_contains_all_ranks_and_suits(self):
        """Deck contains all combinations of 13 ranks and 4 suits."""
        deck = Deck(shuffle=False)
        cards = deck.deal(52)

        # Check we have each rank 4 times (once per suit)
        for rank in range(2, 15):
            rank_cards = [c for c in cards if c.rank == rank]
            assert len(rank_cards) == 4, f"Should have 4 cards of rank {rank}"

        # Check we have each suit 13 times (once per rank)
        for suit in ['h', 'd', 'c', 's']:
            suit_cards = [c for c in cards if c.suit == suit]
            assert len(suit_cards) == 13, f"Should have 13 cards of suit {suit}"

    def test_deal_one_card(self):
        """deal_one() returns a single Card object."""
        deck = Deck()
        card = deck.deal_one()

        assert isinstance(card, Card)
        assert deck.cards_remaining() == 51

    def test_deal_multiple_cards(self):
        """deal(n) returns a list of n cards."""
        deck = Deck()
        cards = deck.deal(5)

        assert len(cards) == 5
        assert all(isinstance(c, Card) for c in cards)
        assert deck.cards_remaining() == 47

    def test_deal_too_many_raises_error(self):
        """Dealing more cards than remain raises ValueError."""
        deck = Deck()
        deck.deal(50)

        with pytest.raises(ValueError):
            deck.deal(5)  # Only 2 cards left

    def test_reset_restores_deck(self):
        """reset() restores deck to 52 cards."""
        deck = Deck()
        deck.deal(30)
        assert deck.cards_remaining() == 22

        deck.reset()
        assert deck.cards_remaining() == 52

    def test_shuffle_changes_order(self):
        """Shuffling changes the card order (with very high probability)."""
        deck1 = Deck(shuffle=False)
        deck2 = Deck(shuffle=False)

        # Deal cards from unshuffled deck
        unshuffled = deck1.deal(52)

        # Shuffle and deal
        deck2.shuffle()
        shuffled = deck2.deal(52)

        # It's theoretically possible for shuffle to produce the same order,
        # but probability is 1/52! ≈ 0, so we check they're different
        assert unshuffled != shuffled, "Shuffled deck should be in different order"


# =============================================================================
# Hand Evaluation Tests
# =============================================================================

class TestHandEvaluation:
    """Tests for hand evaluation functions."""

    def test_royal_flush(self):
        """Royal flush is correctly identified."""
        hand = make_hand(['Ah', 'Kh', 'Qh', 'Jh', 'Th'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == ROYAL_FLUSH
        assert get_hand_name(ranking) == "Royal Flush"

    def test_straight_flush(self):
        """Straight flush is correctly identified."""
        hand = make_hand(['9h', '8h', '7h', '6h', '5h'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == STRAIGHT_FLUSH
        assert ranking[1] == 9  # 9-high straight flush

    def test_straight_flush_wheel(self):
        """A-2-3-4-5 suited is a 5-high straight flush (steel wheel)."""
        hand = make_hand(['5d', '4d', '3d', '2d', 'Ad'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == STRAIGHT_FLUSH
        assert ranking[1] == 5  # 5-high (ace plays low)

    def test_four_of_a_kind(self):
        """Four of a kind is correctly identified."""
        hand = make_hand(['Ks', 'Kh', 'Kd', 'Kc', '2h'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == FOUR_OF_KIND
        assert ranking[1] == 13  # Quad kings
        assert ranking[2] == 2   # 2 kicker

    def test_full_house(self):
        """Full house is correctly identified."""
        hand = make_hand(['Ah', 'Ad', 'Ac', 'Kh', 'Kd'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == FULL_HOUSE
        assert ranking[1] == 14  # Aces full
        assert ranking[2] == 13  # of kings

    def test_flush(self):
        """Flush is correctly identified."""
        hand = make_hand(['Ah', 'Jh', '8h', '5h', '2h'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == FLUSH
        assert ranking[1] == 14  # Ace-high flush

    def test_straight(self):
        """Straight is correctly identified."""
        hand = make_hand(['9h', '8d', '7c', '6h', '5s'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == STRAIGHT
        assert ranking[1] == 9  # 9-high straight

    def test_straight_broadway(self):
        """A-K-Q-J-T is correctly identified as ace-high straight."""
        hand = make_hand(['Ah', 'Kd', 'Qc', 'Jh', 'Ts'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == STRAIGHT
        assert ranking[1] == 14  # Ace-high straight

    def test_straight_wheel(self):
        """A-2-3-4-5 is correctly identified as 5-high straight (wheel)."""
        hand = make_hand(['5h', '4d', '3c', '2h', 'As'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == STRAIGHT
        assert ranking[1] == 5  # 5-high (ace plays low)

    def test_three_of_a_kind(self):
        """Three of a kind is correctly identified."""
        hand = make_hand(['Qh', 'Qd', 'Qc', 'Ah', '5s'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == THREE_OF_KIND
        assert ranking[1] == 12  # Trip queens

    def test_two_pair(self):
        """Two pair is correctly identified."""
        hand = make_hand(['Ah', 'Ad', 'Kh', 'Kd', '5s'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == TWO_PAIR
        assert ranking[1] == 14  # High pair: aces
        assert ranking[2] == 13  # Low pair: kings
        assert ranking[3] == 5   # Kicker

    def test_one_pair(self):
        """One pair is correctly identified."""
        hand = make_hand(['Kh', 'Kd', 'Ah', '7c', '2s'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == ONE_PAIR
        assert ranking[1] == 13  # Pair of kings

    def test_high_card(self):
        """High card hand is correctly identified."""
        hand = make_hand(['Ah', 'Jd', '8c', '5h', '2s'])
        ranking = evaluate_hand(hand)

        assert ranking[0] == HIGH_CARD
        assert ranking[1] == 14  # Ace high


# =============================================================================
# Hand Comparison Tests
# =============================================================================

class TestHandComparison:
    """Tests for hand comparison function."""

    def test_higher_hand_type_wins(self):
        """Higher hand types beat lower ones (flush beats straight)."""
        flush = make_hand(['Ah', 'Jh', '8h', '5h', '2h'])      # Flush
        straight = make_hand(['9h', '8d', '7c', '6h', '5s'])   # Straight

        assert compare_hands(flush, straight) == 1
        assert compare_hands(straight, flush) == -1

    def test_pair_of_kings_beats_pair_of_queens(self):
        """Higher pair beats lower pair."""
        kings = make_hand(['Kh', 'Kd', 'Ah', '7c', '2s'])
        queens = make_hand(['Qh', 'Qd', 'Ah', '7c', '2s'])

        assert compare_hands(kings, queens) == 1
        assert compare_hands(queens, kings) == -1

    def test_kicker_matters_for_pairs(self):
        """When pairs are equal, kicker determines winner."""
        kings_ace = make_hand(['Kh', 'Kd', 'Ah', '7c', '2s'])    # KK with A kicker
        kings_queen = make_hand(['Kc', 'Ks', 'Qh', '7d', '2c'])  # KK with Q kicker

        assert compare_hands(kings_ace, kings_queen) == 1

    def test_flush_high_card_comparison(self):
        """Flushes compare by highest card, then second highest, etc."""
        ace_flush = make_hand(['Ah', 'Jh', '8h', '5h', '2h'])
        king_flush = make_hand(['Kh', 'Jh', '8h', '5h', '2h'])

        assert compare_hands(ace_flush, king_flush) == 1

    def test_tie_with_identical_hands(self):
        """Hands with same strength tie (suits don't matter)."""
        # Same straight in different suits
        straight1 = make_hand(['9h', '8d', '7c', '6h', '5s'])
        straight2 = make_hand(['9d', '8c', '7h', '6s', '5h'])

        assert compare_hands(straight1, straight2) == 0

    def test_full_house_trips_comparison(self):
        """Full house compares by trips first, then pair."""
        aces_full_of_kings = make_hand(['Ah', 'Ad', 'Ac', 'Kh', 'Kd'])
        kings_full_of_aces = make_hand(['Kh', 'Kd', 'Kc', 'Ah', 'Ad'])

        assert compare_hands(aces_full_of_kings, kings_full_of_aces) == 1

    def test_two_pair_high_pair_comparison(self):
        """Two pair compares high pair first."""
        aces_and_twos = make_hand(['Ah', 'Ad', '2h', '2d', '5s'])
        kings_and_queens = make_hand(['Kh', 'Kd', 'Qh', 'Qd', '5s'])

        assert compare_hands(aces_and_twos, kings_and_queens) == 1

    def test_two_pair_kicker_matters(self):
        """When both pairs match, kicker decides."""
        aces_kings_queen = make_hand(['Ah', 'Ad', 'Kh', 'Kd', 'Qh'])
        aces_kings_jack = make_hand(['Ac', 'As', 'Kc', 'Ks', 'Jh'])

        assert compare_hands(aces_kings_queen, aces_kings_jack) == 1


# =============================================================================
# Best Hand from Seven Tests
# =============================================================================

class TestBestHandFromSeven:
    """Tests for finding best 5-card hand from 7 cards."""

    def test_finds_flush_from_seven(self):
        """Correctly finds flush when 5 of 7 cards make one."""
        # Hole cards: Ah, Kh
        # Board: Qh, Jh, 5h, 2c, 3d
        # Best hand should be the flush: Ah Kh Qh Jh 5h
        cards = make_hand(['Ah', 'Kh', 'Qh', 'Jh', '5h', '2c', '3d'])
        best_cards, ranking = best_hand_from_seven(cards)

        assert ranking[0] == FLUSH
        assert ranking[1] == 14  # Ace-high flush

    def test_finds_straight_from_seven(self):
        """Correctly finds straight when consecutive cards span 7."""
        # 9, 8, 7, 6, 5, 3, 2 - should find 9-high straight
        cards = make_hand(['9h', '8d', '7c', '6h', '5s', '3h', '2d'])
        best_cards, ranking = best_hand_from_seven(cards)

        assert ranking[0] == STRAIGHT
        assert ranking[1] == 9

    def test_finds_full_house_from_trips_and_two_pair(self):
        """When board has trips and two pair, finds the full house."""
        # Trips kings, pair of aces, pair of twos -> KKK AA
        cards = make_hand(['Kh', 'Kd', 'Kc', 'Ah', 'Ad', '2h', '2d'])
        best_cards, ranking = best_hand_from_seven(cards)

        assert ranking[0] == FULL_HOUSE
        assert ranking[1] == 13  # Kings full
        assert ranking[2] == 14  # of aces (highest pair)

    def test_uses_board_cards_when_better(self):
        """Sometimes the board makes a better hand than using hole cards."""
        # Hole: 2h, 3h (weak)
        # Board: Ah, Kh, Qh, Jh, Th (royal flush on board!)
        cards = make_hand(['2h', '3h', 'Ah', 'Kh', 'Qh', 'Jh', 'Th'])
        best_cards, ranking = best_hand_from_seven(cards)

        assert ranking[0] == ROYAL_FLUSH


# =============================================================================
# Hand Description Tests
# =============================================================================

class TestHandDescription:
    """Tests for human-readable hand descriptions."""

    def test_describe_royal_flush(self):
        """Royal flush description is correct."""
        hand = make_hand(['Ah', 'Kh', 'Qh', 'Jh', 'Th'])
        assert describe_hand(hand) == "Royal Flush"

    def test_describe_full_house(self):
        """Full house shows trips and pair."""
        hand = make_hand(['Ah', 'Ad', 'Ac', 'Kh', 'Kd'])
        assert describe_hand(hand) == "Full House (Aces full of Kings)"

    def test_describe_two_pair(self):
        """Two pair shows both pairs."""
        hand = make_hand(['Ah', 'Ad', 'Kh', 'Kd', '5s'])
        assert describe_hand(hand) == "Two Pair (Aces and Kings)"

    def test_describe_one_pair(self):
        """One pair shows the pair rank."""
        hand = make_hand(['Kh', 'Kd', 'Ah', '7c', '2s'])
        assert describe_hand(hand) == "One Pair (Kings)"


# =============================================================================
# Integration Tests
# =============================================================================

class TestIntegration:
    """Integration tests combining deck and hand evaluation."""

    def test_deal_and_evaluate_hands(self):
        """Can deal cards and evaluate resulting hands."""
        deck = Deck()

        # Deal two 5-card hands
        hand1 = deck.deal(5)
        hand2 = deck.deal(5)

        # Both should be evaluable
        ranking1 = evaluate_hand(hand1)
        ranking2 = evaluate_hand(hand2)

        # Rankings should be valid (type 1-10)
        assert 1 <= ranking1[0] <= 10
        assert 1 <= ranking2[0] <= 10

        # Comparison should work
        result = compare_hands(hand1, hand2)
        assert result in [-1, 0, 1]

    def test_deal_holdem_hands_and_find_winner(self):
        """Simulate dealing a Texas Hold'em hand and finding winner."""
        deck = Deck()

        # Deal hole cards to 2 players
        player1_hole = deck.deal(2)
        player2_hole = deck.deal(2)

        # Deal the board (flop + turn + river)
        board = deck.deal(5)

        # Find best hands
        player1_cards = player1_hole + board
        player2_cards = player2_hole + board

        _, ranking1 = best_hand_from_seven(player1_cards)
        _, ranking2 = best_hand_from_seven(player2_cards)

        # Should be able to determine winner
        result = compare_hands(player1_cards, player2_cards)
        assert result in [-1, 0, 1]


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
