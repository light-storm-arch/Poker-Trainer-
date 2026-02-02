"""
hand_eval.py - Poker hand evaluation and comparison

This module evaluates poker hands and determines winners. It handles:
1. Classifying 5-card hands (high card through royal flush)
2. Finding the best 5-card hand from 7 cards (Texas Hold'em style)
3. Comparing hands to determine winners and handle ties

Hand Rankings (lowest to highest):
    1. High Card      - No matching cards (e.g., A-K-8-5-2 unsuited)
    2. One Pair       - Two cards of same rank (e.g., K-K-7-5-2)
    3. Two Pair       - Two different pairs (e.g., K-K-7-7-2)
    4. Three of Kind  - Three cards of same rank (e.g., K-K-K-7-2)
    5. Straight       - Five consecutive ranks (e.g., 5-6-7-8-9)
    6. Flush          - Five cards of same suit (e.g., all hearts)
    7. Full House     - Three of a kind + a pair (e.g., K-K-K-7-7)
    8. Four of Kind   - Four cards of same rank (e.g., K-K-K-K-2)
    9. Straight Flush - Straight + flush combined (e.g., 5-6-7-8-9 all hearts)
   10. Royal Flush    - A-K-Q-J-T all same suit (best possible hand)

The evaluation returns a tuple where:
    - First element: hand rank (1-10)
    - Remaining elements: tiebreaker values (highest ranks first)

This tuple format allows simple comparison: hand_a > hand_b works correctly.
"""

from collections import Counter
from itertools import combinations
from typing import List, Tuple, Optional

from deck import Card


# Hand type constants for clarity in code
HIGH_CARD = 1
ONE_PAIR = 2
TWO_PAIR = 3
THREE_OF_KIND = 4
STRAIGHT = 5
FLUSH = 6
FULL_HOUSE = 7
FOUR_OF_KIND = 8
STRAIGHT_FLUSH = 9
ROYAL_FLUSH = 10

# Human-readable names for display
HAND_NAMES = {
    HIGH_CARD: "High Card",
    ONE_PAIR: "One Pair",
    TWO_PAIR: "Two Pair",
    THREE_OF_KIND: "Three of a Kind",
    STRAIGHT: "Straight",
    FLUSH: "Flush",
    FULL_HOUSE: "Full House",
    FOUR_OF_KIND: "Four of a Kind",
    STRAIGHT_FLUSH: "Straight Flush",
    ROYAL_FLUSH: "Royal Flush"
}


def evaluate_hand(cards: List[Card]) -> Tuple[int, ...]:
    """
    Evaluate a 5-card poker hand and return its ranking.

    The returned tuple can be compared directly with other hand tuples:
    a higher tuple means a better hand.

    Args:
        cards: Exactly 5 Card objects

    Returns:
        A tuple where:
            - First element is hand type (1-10, where 10 is royal flush)
            - Remaining elements are tiebreaker values in order of importance

    Raises:
        ValueError: If not exactly 5 cards provided

    Examples:
        # Pair of kings with A-7-2 kickers
        evaluate_hand([Kh, Kd, Ah, 7c, 2s]) -> (2, 13, 14, 7, 2)
        #              ^hand_type  ^pair ^kickers in order

        # Ace-high straight
        evaluate_hand([Ah, Kd, Qc, Jh, Ts]) -> (5, 14)
        #              ^straight    ^high card

    How the ranking tuple works:
        Python compares tuples element by element, so:
        - (2, 13, 14, 7, 2) beats (2, 12, 14, 7, 2) because pair of K > pair of Q
        - (3, 10, 5, 14) beats (2, 14, 13, 12, 11) because two pair > one pair
    """
    if len(cards) != 5:
        raise ValueError(f"Hand must have exactly 5 cards, got {len(cards)}")

    # Extract ranks and suits for analysis
    ranks = sorted([c.rank for c in cards], reverse=True)
    suits = [c.suit for c in cards]

    # Count how many of each rank we have
    # Counter gives us {rank: count}, e.g., {13: 2, 14: 1, 7: 1, 2: 1} for pair of kings
    rank_counts = Counter(ranks)

    # Check for flush (all same suit)
    is_flush = len(set(suits)) == 1

    # Check for straight (5 consecutive ranks)
    # Special case: A-2-3-4-5 (wheel) - ace plays low
    is_straight, straight_high = _check_straight(ranks)

    # Determine hand type and build ranking tuple
    # We check from best to worst, returning as soon as we find a match

    # Straight flush or royal flush (flush + straight)
    if is_flush and is_straight:
        if straight_high == 14:
            # A-K-Q-J-T of same suit = Royal Flush
            return (ROYAL_FLUSH,)
        else:
            # Any other straight flush - high card determines winner
            return (STRAIGHT_FLUSH, straight_high)

    # Four of a kind
    # rank_counts.values() would be [4, 1] for quads
    if 4 in rank_counts.values():
        quad_rank = _get_ranks_with_count(rank_counts, 4)[0]
        kicker = _get_ranks_with_count(rank_counts, 1)[0]
        return (FOUR_OF_KIND, quad_rank, kicker)

    # Full house (three of a kind + pair)
    if 3 in rank_counts.values() and 2 in rank_counts.values():
        trips_rank = _get_ranks_with_count(rank_counts, 3)[0]
        pair_rank = _get_ranks_with_count(rank_counts, 2)[0]
        return (FULL_HOUSE, trips_rank, pair_rank)

    # Flush (all same suit, but not a straight)
    if is_flush:
        # All 5 cards matter for flush comparison
        return (FLUSH,) + tuple(ranks)

    # Straight (consecutive ranks, but not all same suit)
    if is_straight:
        return (STRAIGHT, straight_high)

    # Three of a kind (no pair, so not full house)
    if 3 in rank_counts.values():
        trips_rank = _get_ranks_with_count(rank_counts, 3)[0]
        kickers = sorted(_get_ranks_with_count(rank_counts, 1), reverse=True)
        return (THREE_OF_KIND, trips_rank) + tuple(kickers)

    # Two pair
    pairs = _get_ranks_with_count(rank_counts, 2)
    if len(pairs) == 2:
        high_pair, low_pair = sorted(pairs, reverse=True)
        kicker = _get_ranks_with_count(rank_counts, 1)[0]
        return (TWO_PAIR, high_pair, low_pair, kicker)

    # One pair
    if len(pairs) == 1:
        pair_rank = pairs[0]
        kickers = sorted(_get_ranks_with_count(rank_counts, 1), reverse=True)
        return (ONE_PAIR, pair_rank) + tuple(kickers)

    # High card (nothing else matched)
    # All 5 cards matter, highest first
    return (HIGH_CARD,) + tuple(ranks)


def _check_straight(ranks: List[int]) -> Tuple[bool, int]:
    """
    Check if sorted ranks form a straight.

    Args:
        ranks: List of 5 ranks, sorted high to low

    Returns:
        Tuple of (is_straight, high_card)
        For the wheel (A-2-3-4-5), high_card is 5 (ace plays low)

    Examples:
        [14, 13, 12, 11, 10] -> (True, 14)  # Broadway straight
        [6, 5, 4, 3, 2]      -> (True, 6)   # Six-high straight
        [14, 5, 4, 3, 2]     -> (True, 5)   # Wheel (A-5 straight)
        [14, 13, 12, 11, 9]  -> (False, 0)  # Gap, not a straight
    """
    # Standard straight: each card is exactly 1 less than the previous
    # ranks is sorted high to low, so ranks[0] - ranks[4] should be 4
    if ranks[0] - ranks[4] == 4 and len(set(ranks)) == 5:
        return (True, ranks[0])

    # Special case: wheel (A-2-3-4-5)
    # When sorted: [14, 5, 4, 3, 2] - ace is high but plays low
    if ranks == [14, 5, 4, 3, 2]:
        return (True, 5)  # 5-high straight (ace plays as 1)

    return (False, 0)


def _get_ranks_with_count(rank_counts: Counter, count: int) -> List[int]:
    """
    Get all ranks that appear exactly 'count' times.

    Args:
        rank_counts: Counter mapping rank -> frequency
        count: The frequency to filter by

    Returns:
        List of ranks that appear exactly 'count' times

    Example:
        For hand K-K-7-7-2 (two pair):
        rank_counts = {13: 2, 7: 2, 2: 1}
        _get_ranks_with_count(rank_counts, 2) -> [13, 7]
        _get_ranks_with_count(rank_counts, 1) -> [2]
    """
    return [rank for rank, cnt in rank_counts.items() if cnt == count]


def best_hand_from_seven(cards: List[Card]) -> Tuple[List[Card], Tuple[int, ...]]:
    """
    Find the best 5-card hand from 7 cards (Texas Hold'em style).

    In Texas Hold'em, you have 2 hole cards + 5 board cards = 7 total.
    You must use exactly 5 of these 7 cards to make your best hand.
    There are C(7,5) = 21 possible 5-card combinations.

    Args:
        cards: Exactly 7 Card objects (2 hole cards + 5 board cards)

    Returns:
        Tuple of (best_5_cards, hand_ranking)
        - best_5_cards: The 5 cards that make the best hand
        - hand_ranking: The evaluation tuple for that hand

    Raises:
        ValueError: If not exactly 7 cards provided

    Example:
        hole = [Ah, Kh]
        board = [Qh, Jh, Th, 5c, 2d]
        # Best hand is the royal flush: Ah-Kh-Qh-Jh-Th
        best_cards, ranking = best_hand_from_seven(hole + board)
        # ranking would be (10,) for royal flush
    """
    if len(cards) != 7:
        raise ValueError(f"Must provide exactly 7 cards, got {len(cards)}")

    best_hand = None
    best_ranking = None

    # Try all 21 combinations of 5 cards from 7
    for combo in combinations(cards, 5):
        hand = list(combo)
        ranking = evaluate_hand(hand)

        # Keep track of the best hand found
        # Tuple comparison: (10,) > (9, 14) > (9, 13) etc.
        if best_ranking is None or ranking > best_ranking:
            best_hand = hand
            best_ranking = ranking

    return (best_hand, best_ranking)


def compare_hands(
    hand1_cards: List[Card],
    hand2_cards: List[Card]
) -> int:
    """
    Compare two hands and determine the winner.

    Both hands can be either 5 cards (pre-evaluated) or 7 cards
    (will find best 5-card hand automatically).

    Args:
        hand1_cards: 5 or 7 cards for player 1
        hand2_cards: 5 or 7 cards for player 2

    Returns:
        1 if hand1 wins
        -1 if hand2 wins
        0 if tie (exact same hand strength)

    Raises:
        ValueError: If hands don't have 5 or 7 cards

    Examples:
        # Pair of kings vs pair of queens -> hand1 wins
        compare_hands([Kh, Kd, Ah, 7c, 2s], [Qh, Qd, Ah, 7c, 2s]) -> 1

        # Same hand -> tie
        compare_hands([Ah, Kh, Qh, Jh, 9h], [Ad, Kd, Qd, Jd, 9d]) -> 0
        # Both are ace-high flushes with same kickers (suit doesn't matter)
    """
    # Get rankings for both hands
    ranking1 = _get_ranking(hand1_cards)
    ranking2 = _get_ranking(hand2_cards)

    # Compare the ranking tuples
    if ranking1 > ranking2:
        return 1
    elif ranking1 < ranking2:
        return -1
    else:
        return 0


def _get_ranking(cards: List[Card]) -> Tuple[int, ...]:
    """
    Get the hand ranking, handling both 5 and 7 card hands.

    Args:
        cards: 5 or 7 cards

    Returns:
        The hand ranking tuple

    Raises:
        ValueError: If not 5 or 7 cards
    """
    if len(cards) == 5:
        return evaluate_hand(cards)
    elif len(cards) == 7:
        _, ranking = best_hand_from_seven(cards)
        return ranking
    else:
        raise ValueError(f"Hand must have 5 or 7 cards, got {len(cards)}")


def get_hand_name(ranking: Tuple[int, ...]) -> str:
    """
    Get a human-readable name for a hand ranking.

    Args:
        ranking: A hand ranking tuple from evaluate_hand()

    Returns:
        String like "One Pair" or "Royal Flush"

    Example:
        get_hand_name((2, 13, 14, 7, 2)) -> "One Pair"
        get_hand_name((10,)) -> "Royal Flush"
    """
    return HAND_NAMES.get(ranking[0], "Unknown")


def describe_hand(cards: List[Card]) -> str:
    """
    Get a detailed description of a hand for display.

    Args:
        cards: 5 cards to describe

    Returns:
        String like "One Pair (Kings)" or "Straight (Ace-high)"

    Examples:
        describe_hand([Kh, Kd, Ah, 7c, 2s]) -> "One Pair (Kings)"
        describe_hand([Ah, Kd, Qc, Jh, Ts]) -> "Straight (Ace-high)"
    """
    if len(cards) != 5:
        return "Invalid hand"

    ranking = evaluate_hand(cards)
    hand_type = ranking[0]
    base_name = HAND_NAMES[hand_type]

    # Add details based on hand type
    rank_names = {14: 'Ace', 13: 'King', 12: 'Queen', 11: 'Jack', 10: 'Ten',
                  9: 'Nine', 8: 'Eight', 7: 'Seven', 6: 'Six', 5: 'Five',
                  4: 'Four', 3: 'Three', 2: 'Two'}

    if hand_type == ROYAL_FLUSH:
        return "Royal Flush"
    elif hand_type == STRAIGHT_FLUSH:
        return f"Straight Flush ({rank_names[ranking[1]]}-high)"
    elif hand_type == FOUR_OF_KIND:
        return f"Four of a Kind ({rank_names[ranking[1]]}s)"
    elif hand_type == FULL_HOUSE:
        return f"Full House ({rank_names[ranking[1]]}s full of {rank_names[ranking[2]]}s)"
    elif hand_type == FLUSH:
        return f"Flush ({rank_names[ranking[1]]}-high)"
    elif hand_type == STRAIGHT:
        return f"Straight ({rank_names[ranking[1]]}-high)"
    elif hand_type == THREE_OF_KIND:
        return f"Three of a Kind ({rank_names[ranking[1]]}s)"
    elif hand_type == TWO_PAIR:
        return f"Two Pair ({rank_names[ranking[1]]}s and {rank_names[ranking[2]]}s)"
    elif hand_type == ONE_PAIR:
        return f"One Pair ({rank_names[ranking[1]]}s)"
    else:  # HIGH_CARD
        return f"High Card ({rank_names[ranking[1]]})"
