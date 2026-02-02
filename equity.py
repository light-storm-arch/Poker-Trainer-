"""
equity.py - Monte Carlo equity calculator for poker hands

This module estimates hand equity (win probability) using Monte Carlo simulation.
It's the core of the training system - showing you how likely you are to win
helps build intuition for hand strength in different situations.

How Monte Carlo Equity Works:
    1. You have hole cards and possibly some board cards
    2. We "run out" the remaining board cards randomly many times
    3. For each simulation, we also give opponents random hands
    4. We count how often you win, tie, or lose
    5. Equity = (wins + ties/2) / total_simulations

Why Monte Carlo instead of exact calculation?
    - Exact calculation requires evaluating all possible opponent hands
      and all possible board runouts - combinatorial explosion
    - With 2 unknown opponent cards and 5 board cards to come,
      there are C(45,2) * C(43,5) = 990 * 962,598 ≈ 953 million combinations
    - Monte Carlo gives accurate estimates (±1-2%) with just 10,000 samples

Performance Notes:
    - 10,000 simulations takes ~0.5-1 second in Python
    - Results are accurate to within ~2% at 95% confidence
    - More opponents = slightly more variance, but still fast
"""

import random
from typing import List, Tuple, Optional, Set
from collections import Counter

from deck import Card, Deck
from hand_eval import best_hand_from_seven, compare_hands


def calculate_equity(
    hole_cards: List[Card],
    board: List[Card] = None,
    num_opponents: int = 1,
    num_simulations: int = 10000,
    dead_cards: List[Card] = None
) -> float:
    """
    Calculate hand equity using Monte Carlo simulation.

    Equity represents your probability of winning the pot, expressed as
    a percentage. It accounts for wins and splits (ties).

    Args:
        hole_cards: Your 2 hole cards
        board: Known community cards (0-5 cards). None or [] for pre-flop.
        num_opponents: Number of opponents still in the hand (1-8)
        num_simulations: How many random runouts to simulate (default 10,000)
        dead_cards: Cards known to be out of play (mucked, etc.)

    Returns:
        Equity as a percentage (0-100). Example: 65.5 means 65.5% to win.

    Examples:
        # Pre-flop: AA vs 1 opponent
        equity = calculate_equity([Ah, As], board=[], num_opponents=1)
        # Returns ~85% (pocket aces win ~85% vs random hand)

        # Post-flop: Top pair on flop vs 1 opponent
        equity = calculate_equity([Ah, Kd], board=[Kc, 7h, 2s], num_opponents=1)
        # Returns ~75-80% depending on opponent range
    """
    if len(hole_cards) != 2:
        raise ValueError("Must provide exactly 2 hole cards")

    board = board or []
    dead_cards = dead_cards or []

    if len(board) > 5:
        raise ValueError("Board cannot have more than 5 cards")

    # Build the deck of remaining cards
    used_cards = set(hole_cards) | set(board) | set(dead_cards)
    remaining_deck = _build_remaining_deck(used_cards)

    # Run simulations
    wins = 0
    ties = 0

    for _ in range(num_simulations):
        # Shuffle remaining cards for this simulation
        random.shuffle(remaining_deck)
        deck_index = 0

        # Deal remaining board cards
        cards_needed = 5 - len(board)
        sim_board = list(board) + remaining_deck[deck_index:deck_index + cards_needed]
        deck_index += cards_needed

        # Deal opponent hands
        opponent_hands = []
        for _ in range(num_opponents):
            opp_hand = remaining_deck[deck_index:deck_index + 2]
            deck_index += 2
            opponent_hands.append(opp_hand)

        # Evaluate all hands
        my_cards = hole_cards + sim_board
        my_best, my_ranking = best_hand_from_seven(my_cards)

        # Compare against all opponents
        i_win = True
        tie_count = 0

        for opp_hand in opponent_hands:
            opp_cards = opp_hand + sim_board
            _, opp_ranking = best_hand_from_seven(opp_cards)

            if opp_ranking > my_ranking:
                i_win = False
                break
            elif opp_ranking == my_ranking:
                tie_count += 1

        if i_win:
            if tie_count > 0:
                # Split pot - count as partial win
                # With N-way tie, we get 1/N of the pot
                ties += 1
            else:
                wins += 1

    # Calculate equity: wins + half of ties (on average, ties split the pot)
    equity = (wins + ties * 0.5) / num_simulations * 100
    return equity


def calculate_equity_vs_range(
    hole_cards: List[Card],
    opponent_range: List[List[Card]],
    board: List[Card] = None,
    num_simulations: int = 5000
) -> float:
    """
    Calculate equity against a specific range of opponent hands.

    Instead of assuming opponents have random hands, you can specify
    a range of likely hands they might hold (e.g., "top 20% of hands").

    Args:
        hole_cards: Your 2 hole cards
        opponent_range: List of possible 2-card hands the opponent might have
        board: Known community cards
        num_simulations: Simulations to run

    Returns:
        Equity as a percentage

    Example:
        # Calculate equity vs a tight range (QQ+, AK)
        tight_range = [
            [Qh, Qd], [Qs, Qc], ...  # All QQ combos
            [Kh, Kd], [Ks, Kc], ...  # All KK combos
            [Ah, Ad], [As, Ac], ...  # All AA combos
            [Ah, Kh], [Ah, Kd], ...  # All AK combos
        ]
        equity = calculate_equity_vs_range([Jh, Jd], tight_range)
    """
    if not opponent_range:
        raise ValueError("Opponent range cannot be empty")

    board = board or []
    used_cards = set(hole_cards) | set(board)

    # Filter out hands that conflict with known cards
    valid_range = [
        hand for hand in opponent_range
        if not (set(hand) & used_cards)
    ]

    if not valid_range:
        raise ValueError("No valid opponent hands after removing conflicts")

    remaining_deck = _build_remaining_deck(used_cards)

    wins = 0
    ties = 0

    for _ in range(num_simulations):
        # Pick a random hand from opponent's range
        opp_hand = random.choice(valid_range)

        # Build deck without opponent's cards
        sim_deck = [c for c in remaining_deck if c not in opp_hand]
        random.shuffle(sim_deck)

        # Deal remaining board
        cards_needed = 5 - len(board)
        sim_board = list(board) + sim_deck[:cards_needed]

        # Evaluate hands
        my_cards = hole_cards + sim_board
        opp_cards = opp_hand + sim_board

        _, my_ranking = best_hand_from_seven(my_cards)
        _, opp_ranking = best_hand_from_seven(opp_cards)

        if my_ranking > opp_ranking:
            wins += 1
        elif my_ranking == opp_ranking:
            ties += 1

    equity = (wins + ties * 0.5) / num_simulations * 100
    return equity


def _build_remaining_deck(used_cards: Set[Card]) -> List[Card]:
    """
    Build a list of cards not in the used set.

    Args:
        used_cards: Set of cards already in play

    Returns:
        List of remaining cards
    """
    remaining = []
    for suit in ['h', 'd', 'c', 's']:
        for rank in range(2, 15):
            card = Card(rank, suit)
            if card not in used_cards:
                remaining.append(card)
    return remaining


def get_preflop_equity_estimate(hole_cards: List[Card], num_opponents: int) -> float:
    """
    Get a quick pre-flop equity estimate using lookup tables.

    This is faster than Monte Carlo for common pre-flop situations.
    Values are approximate but useful for quick decisions.

    Args:
        hole_cards: Your 2 hole cards
        num_opponents: Number of opponents (1-8)

    Returns:
        Estimated equity percentage

    Note:
        These are estimates against random hands. Against tight ranges,
        your equity will be lower. Against loose ranges, higher.
    """
    card1, card2 = hole_cards
    rank1, rank2 = max(card1.rank, card2.rank), min(card1.rank, card2.rank)
    suited = card1.suit == card2.suit
    pair = rank1 == rank2

    # Base equity vs 1 random opponent
    if pair:
        # Pairs: 22=50%, up to AA=85%
        base_equity = 50 + (rank1 - 2) * 2.9
    elif rank1 == 14:  # Ace-x
        if suited:
            base_equity = 55 + (rank2 - 2) * 1.5
        else:
            base_equity = 52 + (rank2 - 2) * 1.5
    elif rank1 == 13:  # King-x
        if suited:
            base_equity = 50 + (rank2 - 2) * 1.2
        else:
            base_equity = 47 + (rank2 - 2) * 1.2
    else:
        # Connected/gapped cards
        gap = rank1 - rank2
        if suited:
            base_equity = 42 + (rank1 - 6) * 0.8 - gap * 2
        else:
            base_equity = 38 + (rank1 - 6) * 0.8 - gap * 2

    # Adjust for number of opponents
    # More opponents = lower equity (roughly -5% per opponent after the first)
    if num_opponents > 1:
        adjustment = (num_opponents - 1) * 5
        base_equity = base_equity - adjustment

    # Clamp to reasonable range
    return max(15.0, min(90.0, base_equity))


def calculate_outs(
    hole_cards: List[Card],
    board: List[Card],
    target_hands: List[str] = None
) -> Tuple[int, List[Card]]:
    """
    Calculate the number of outs to improve your hand.

    An "out" is a card that improves your hand. Common draws:
    - Flush draw: 9 outs (13 suited cards - 4 you see)
    - Open-ended straight draw: 8 outs
    - Gutshot straight draw: 4 outs
    - Two overcards: 6 outs (3 of each)

    Args:
        hole_cards: Your 2 hole cards
        board: Current board cards (3-4 cards typically)
        target_hands: Optional list of hand types to count as improvements
                     Default: anything better than current hand

    Returns:
        Tuple of (num_outs, list_of_out_cards)

    Example:
        # Flush draw on flop
        hole = [Ah, Kh]
        board = [7h, 2h, 9c]
        outs, cards = calculate_outs(hole, board)
        # Returns (9, [3h, 4h, 5h, 6h, 8h, Th, Jh, Qh]) - all remaining hearts
    """
    if len(board) < 3 or len(board) > 4:
        raise ValueError("Board must have 3 or 4 cards for outs calculation")

    # Get current hand strength
    current_cards = hole_cards + board
    # Pad to 7 cards if needed for evaluation
    if len(current_cards) == 5:
        _, current_ranking = best_hand_from_seven(current_cards + [Card(2, 'h'), Card(2, 'd')])
    else:
        _, current_ranking = best_hand_from_seven(current_cards + [Card(2, 'h')])

    # Find all cards that improve the hand
    used_cards = set(hole_cards) | set(board)
    remaining_deck = _build_remaining_deck(used_cards)

    outs = []
    for card in remaining_deck:
        # Simulate this card hitting
        new_board = board + [card]
        test_cards = hole_cards + new_board

        if len(test_cards) == 6:
            # Add a dummy 7th card for evaluation
            _, new_ranking = best_hand_from_seven(test_cards + [Card(2, 'h') if Card(2, 'h') not in used_cards else Card(3, 'h')])
        else:
            _, new_ranking = best_hand_from_seven(test_cards)

        if new_ranking > current_ranking:
            outs.append(card)

    return len(outs), outs


def outs_to_equity(outs: int, streets_remaining: int) -> float:
    """
    Convert number of outs to approximate equity.

    The "Rule of 2 and 4":
    - With 2 cards to come (flop): multiply outs by 4
    - With 1 card to come (turn): multiply outs by 2

    This is a quick approximation. More accurate would be:
    - 1 card: outs/47 (or outs/46)
    - 2 cards: 1 - (miss_turn * miss_river)

    Args:
        outs: Number of outs
        streets_remaining: 1 (turn only) or 2 (turn and river)

    Returns:
        Approximate equity percentage

    Examples:
        outs_to_equity(9, 2)   # Flush draw on flop -> ~35%
        outs_to_equity(9, 1)   # Flush draw on turn -> ~19%
        outs_to_equity(8, 2)   # OESD on flop -> ~31%
    """
    if streets_remaining == 2:
        # Rule of 4 (with slight adjustment for accuracy)
        return min(outs * 4 - (outs * 0.1), 100)
    else:
        # Rule of 2
        return min(outs * 2.2, 100)
