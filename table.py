"""
table.py - Poker table management

This module manages a poker table including:
- Players and seating positions
- Button rotation and blinds
- Pot management (including side pots for all-ins)
- Dealing cards (hole cards and board)
- Betting round flow
- Showdown and winner determination

The Table class orchestrates an entire hand from deal to showdown.

Betting Round Flow:
    1. Pre-flop: Blinds posted, deal 2 cards to each player, betting starts left of BB
    2. Flop: Deal 3 community cards, betting starts left of button
    3. Turn: Deal 1 community card, betting continues
    4. River: Deal 1 community card, final betting round
    5. Showdown: Remaining players reveal hands, best hand wins

Position Names (9-max table):
    0: UTG (Under the Gun) - first to act pre-flop
    1: UTG+1
    2: MP (Middle Position)
    3: MP+1
    4: HJ (Hijack)
    5: CO (Cutoff)
    6: BTN (Button/Dealer) - best position, acts last post-flop
    7: SB (Small Blind)
    8: BB (Big Blind)
"""

from typing import List, Optional, Tuple, Dict
from enum import Enum
from dataclasses import dataclass

from deck import Deck, Card
from player import Player, Action
from hand_eval import best_hand_from_seven, compare_hands, get_hand_name, describe_hand


class Street(Enum):
    """The current betting round/street."""
    PREFLOP = "preflop"
    FLOP = "flop"
    TURN = "turn"
    RIVER = "river"
    SHOWDOWN = "showdown"


@dataclass
class SidePot:
    """
    A side pot created when a player goes all-in.

    When a player goes all-in for less than the current bet, a side pot
    is created. The all-in player can only win the main pot (what they
    contributed to), while remaining players compete for the side pot.

    Attributes:
        amount: Total chips in this pot
        eligible_players: Players who can win this pot
    """
    amount: int
    eligible_players: List[Player]


class Table:
    """
    Manages a poker table and hand progression.

    The table tracks:
    - All players and their positions
    - The button position (dealer)
    - Blind levels
    - The deck and community cards
    - Pot(s) including side pots
    - Current betting state

    Usage:
        table = Table(players, button_position=0, small_blind=5, big_blind=10)
        table.start_hand()
        # ... betting rounds happen ...
        winners = table.showdown()
    """

    def __init__(
        self,
        players: List[Player],
        button_position: int = 0,
        small_blind: int = 5,
        big_blind: int = 10
    ):
        """
        Create a poker table.

        Args:
            players: List of Player objects (2-9 players)
            button_position: Which seat has the dealer button (0-indexed)
            small_blind: Small blind amount
            big_blind: Big blind amount (usually 2x small blind)
        """
        if len(players) < 2:
            raise ValueError("Need at least 2 players")
        if len(players) > 9:
            raise ValueError("Maximum 9 players")

        self.players = players
        self.button_position = button_position % len(players)
        self.small_blind = small_blind
        self.big_blind = big_blind

        # Assign positions to players
        for i, player in enumerate(players):
            player.position = i

        # Game state
        self.deck = Deck()
        self.board: List[Card] = []
        self.pot = 0
        self.side_pots: List[SidePot] = []
        self.current_bet = 0
        self.min_raise = big_blind
        self.street = Street.PREFLOP

        # Track action for the current betting round
        self.last_raiser: Optional[Player] = None
        self.players_acted: set = set()

    def start_hand(self) -> None:
        """
        Start a new hand: shuffle, post blinds, deal hole cards.

        This prepares the table for pre-flop betting.
        """
        # Reset state
        self.deck.reset()
        self.board = []
        self.pot = 0
        self.side_pots = []
        self.current_bet = 0
        self.min_raise = self.big_blind
        self.street = Street.PREFLOP
        self.last_raiser = None
        self.players_acted = set()

        # Reset all players
        for player in self.players:
            player.reset_for_new_hand()

        # Post blinds
        self._post_blinds()

        # Deal 2 cards to each player
        for player in self.players:
            if player.stack > 0 or player.current_bet > 0:  # Player has chips or posted blind
                cards = self.deck.deal(2)
                player.receive_cards(cards)

    def _post_blinds(self) -> None:
        """Post small and big blinds."""
        num_players = len(self.players)

        # In heads-up, button posts SB, other player posts BB
        if num_players == 2:
            sb_position = self.button_position
            bb_position = (self.button_position + 1) % num_players
        else:
            sb_position = (self.button_position + 1) % num_players
            bb_position = (self.button_position + 2) % num_players

        # Post small blind
        sb_player = self.players[sb_position]
        sb_posted = sb_player.post_blind(self.small_blind)
        self.pot += sb_posted

        # Post big blind
        bb_player = self.players[bb_position]
        bb_posted = bb_player.post_blind(self.big_blind)
        self.pot += bb_posted

        # Set current bet to big blind
        self.current_bet = self.big_blind

    def get_sb_position(self) -> int:
        """Get the small blind position."""
        if len(self.players) == 2:
            return self.button_position
        return (self.button_position + 1) % len(self.players)

    def get_bb_position(self) -> int:
        """Get the big blind position."""
        if len(self.players) == 2:
            return (self.button_position + 1) % len(self.players)
        return (self.button_position + 2) % len(self.players)

    def deal_flop(self) -> List[Card]:
        """Deal the flop (3 community cards)."""
        self.deck.deal(1)  # Burn card
        flop = self.deck.deal(3)
        self.board.extend(flop)
        self.street = Street.FLOP
        self._reset_betting_round()
        return flop

    def deal_turn(self) -> Card:
        """Deal the turn (1 community card)."""
        self.deck.deal(1)  # Burn card
        turn = self.deck.deal_one()
        self.board.append(turn)
        self.street = Street.TURN
        self._reset_betting_round()
        return turn

    def deal_river(self) -> Card:
        """Deal the river (1 community card)."""
        self.deck.deal(1)  # Burn card
        river = self.deck.deal_one()
        self.board.append(river)
        self.street = Street.RIVER
        self._reset_betting_round()
        return river

    def _reset_betting_round(self) -> None:
        """Reset state for a new betting round."""
        self.current_bet = 0
        self.min_raise = self.big_blind
        self.last_raiser = None
        self.players_acted = set()

        for player in self.players:
            player.reset_for_new_round()

    def get_acting_order(self) -> List[Player]:
        """
        Get players in order of action for current street.

        Pre-flop: Start left of big blind
        Post-flop: Start left of button

        Returns:
            List of active players in acting order
        """
        num_players = len(self.players)

        if self.street == Street.PREFLOP:
            # Pre-flop: start left of big blind
            if num_players == 2:
                # Heads-up: button (SB) acts first pre-flop
                start = self.button_position
            else:
                start = (self.button_position + 3) % num_players
        else:
            # Post-flop: start left of button
            start = (self.button_position + 1) % num_players

        # Build ordered list of active players
        order = []
        for i in range(num_players):
            pos = (start + i) % num_players
            player = self.players[pos]
            if player.is_active and not player.is_all_in:
                order.append(player)

        return order

    def get_active_players(self) -> List[Player]:
        """Get all players still in the hand (not folded)."""
        return [p for p in self.players if p.is_active]

    def get_valid_actions(self, player: Player) -> List[Action]:
        """
        Determine which actions are valid for a player.

        Args:
            player: The player to check

        Returns:
            List of valid Action values
        """
        valid = []

        # Can always fold (unless no bet to call and can check)
        to_call = self.current_bet - player.current_bet

        if to_call > 0:
            valid.append(Action.FOLD)
            valid.append(Action.CALL)

            # Can raise if we have enough chips and there's room to raise
            if player.stack > to_call:
                valid.append(Action.RAISE)
        else:
            # No bet to call
            valid.append(Action.CHECK)
            if player.stack > 0:
                valid.append(Action.BET)

        # Can always go all-in if we have chips
        if player.stack > 0:
            valid.append(Action.ALL_IN)

        return valid

    def process_action(self, player: Player, action: Action, amount: int) -> int:
        """
        Process a player's action.

        Args:
            player: The acting player
            action: The action taken
            amount: The bet/raise amount (if applicable)

        Returns:
            The amount added to the pot
        """
        chips_added = 0

        if action == Action.FOLD:
            player.fold()

        elif action == Action.CHECK:
            player.check()

        elif action == Action.CALL:
            chips_added = player.call(self.current_bet)

        elif action == Action.BET:
            chips_added = player.bet(amount)
            self.current_bet = amount
            self.min_raise = amount  # Min raise is the bet size
            self.last_raiser = player

        elif action == Action.RAISE:
            # Calculate the raise amount (how much more than current bet)
            raise_amount = amount - self.current_bet
            chips_added = player.bet(amount)
            self.min_raise = max(self.min_raise, raise_amount)
            self.current_bet = amount
            self.last_raiser = player

        elif action == Action.ALL_IN:
            chips_added = player.bet(player.stack + player.current_bet)
            if player.current_bet > self.current_bet:
                raise_amount = player.current_bet - self.current_bet
                if raise_amount >= self.min_raise:
                    self.min_raise = raise_amount
                self.current_bet = player.current_bet
                self.last_raiser = player

        self.pot += chips_added
        self.players_acted.add(player)

        return chips_added

    def is_betting_complete(self) -> bool:
        """
        Check if the current betting round is complete.

        Betting is complete when:
        1. Only one player remains (everyone else folded)
        2. All active players have acted and matched the current bet
        """
        active = self.get_active_players()

        # Only one player left
        if len(active) <= 1:
            return True

        # All non-all-in players have matched the bet
        for player in active:
            if player.is_all_in:
                continue

            # Player hasn't acted yet
            if player not in self.players_acted:
                return False

            # Player hasn't matched the current bet
            if player.current_bet < self.current_bet:
                return False

        # Check if action has gone around since last raise
        if self.last_raiser:
            # If someone raised, all others must have acted after
            for player in active:
                if player == self.last_raiser or player.is_all_in:
                    continue
                if player not in self.players_acted:
                    return False

        return True

    def is_hand_over(self) -> bool:
        """Check if the hand is over (one player left or showdown reached)."""
        active = self.get_active_players()
        return len(active) <= 1 or self.street == Street.SHOWDOWN

    def showdown(self) -> List[Tuple[Player, int, str]]:
        """
        Determine winner(s) and distribute pot.

        Returns:
            List of (player, amount_won, hand_description) tuples
        """
        self.street = Street.SHOWDOWN
        active = self.get_active_players()
        results = []

        if len(active) == 1:
            # Everyone else folded - winner takes pot
            winner = active[0]
            winner.add_chips(self.pot)
            results.append((winner, self.pot, "Everyone folded"))
            self.pot = 0
            return results

        # Multiple players - compare hands
        # Build side pots if necessary (for all-in situations)
        pots_to_award = self._build_pots()

        for pot_amount, eligible in pots_to_award:
            if pot_amount == 0:
                continue

            # Find best hand among eligible players
            best_ranking = None
            pot_winners = []

            for player in eligible:
                if not player.is_active:
                    continue

                all_cards = player.hole_cards + self.board
                if len(all_cards) >= 5:
                    _, ranking = best_hand_from_seven(all_cards[:7])

                    if best_ranking is None or ranking > best_ranking:
                        best_ranking = ranking
                        pot_winners = [player]
                    elif ranking == best_ranking:
                        pot_winners.append(player)

            # Split pot among winners
            if pot_winners:
                split_amount = pot_amount // len(pot_winners)
                remainder = pot_amount % len(pot_winners)

                for i, winner in enumerate(pot_winners):
                    # First winner gets remainder (odd chips)
                    award = split_amount + (remainder if i == 0 else 0)
                    winner.add_chips(award)

                    # Get hand description
                    all_cards = winner.hole_cards + self.board
                    if len(all_cards) >= 5:
                        best_cards, _ = best_hand_from_seven(all_cards[:7])
                        hand_desc = describe_hand(best_cards)
                    else:
                        hand_desc = "Unknown"

                    results.append((winner, award, hand_desc))

        self.pot = 0
        return results

    def _build_pots(self) -> List[Tuple[int, List[Player]]]:
        """
        Build main pot and side pots based on player contributions.

        Returns:
            List of (pot_amount, eligible_players) tuples
        """
        # For simplicity, we'll handle the main pot only for now
        # Full side pot logic is complex and can be added later
        active = self.get_active_players()
        return [(self.pot, active)]

    def move_button(self) -> None:
        """Move the button to the next player for the next hand."""
        self.button_position = (self.button_position + 1) % len(self.players)

    def board_str(self) -> str:
        """Get string representation of the board."""
        if not self.board:
            return "[  ] [  ] [  ] [  ] [  ]"

        cards = [f"[{c}]" for c in self.board]
        # Pad to 5 cards
        while len(cards) < 5:
            cards.append("[  ]")

        return " ".join(cards)

    def get_player_display(self, player: Player, show_cards: bool = False) -> str:
        """
        Get a display string for a player.

        Args:
            player: The player to display
            show_cards: Whether to show hole cards

        Returns:
            Formatted string like "Seat 1 (CPU): $500 - Bet $20"
        """
        status_parts = [f"${player.stack}"]

        if not player.is_active:
            status_parts.append("Folded")
        elif player.is_all_in:
            status_parts.append("All-in")
        elif player.current_bet > 0:
            status_parts.append(f"Bet ${player.current_bet}")

        status = " - ".join(status_parts)

        # Position indicator
        pos_name = ""
        if player.position == self.button_position:
            pos_name = " (BTN)"
        elif player.position == self.get_sb_position():
            pos_name = " (SB)"
        elif player.position == self.get_bb_position():
            pos_name = " (BB)"

        display = f"Seat {player.position + 1}{pos_name} ({player.name}): {status}"

        if show_cards and player.hole_cards:
            display += f" [{player.hole_cards_str()}]"

        return display
