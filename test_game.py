"""
test_game.py - Test suite for game structure modules

Run with: python -m pytest test_game.py -v

These tests verify:
1. Player class handles betting, folding, and state correctly
2. Computer player makes reasonable decisions
3. Table manages hands, betting rounds, and showdowns correctly
"""

import pytest
from deck import Card, Deck
from player import Player, Action
from human_player import AutoPlayer
from computer_player import ComputerPlayer
from table import Table, Street


# =============================================================================
# Helper Functions
# =============================================================================

def make_hand(card_strings: list) -> list:
    """Create a list of Card objects from short string notation."""
    return [Card.from_string(s) for s in card_strings]


def create_test_players(num_players: int = 3, stack: int = 1000) -> list:
    """Create a list of AutoPlayers for testing."""
    return [AutoPlayer(f"Player {i+1}", stack, position=i) for i in range(num_players)]


# =============================================================================
# Player Tests
# =============================================================================

class TestPlayer:
    """Tests for the base Player class."""

    def test_player_creation(self):
        """Players are created with correct initial state."""
        player = Player("Test", 1000, position=2)

        assert player.name == "Test"
        assert player.stack == 1000
        assert player.position == 2
        assert player.is_active == True
        assert player.current_bet == 0
        assert player.hole_cards == []

    def test_post_blind(self):
        """Posting a blind deducts from stack and sets current bet."""
        player = Player("Test", 1000)
        posted = player.post_blind(10)

        assert posted == 10
        assert player.stack == 990
        assert player.current_bet == 10

    def test_post_blind_all_in(self):
        """Short-stacked player goes all-in when posting blind."""
        player = Player("Test", 5)  # Less than big blind
        posted = player.post_blind(10)

        assert posted == 5  # Can only post what they have
        assert player.stack == 0
        assert player.is_all_in == True

    def test_bet(self):
        """Betting deducts chips and updates current bet."""
        player = Player("Test", 1000)
        added = player.bet(50)

        assert added == 50
        assert player.stack == 950
        assert player.current_bet == 50

    def test_raise(self):
        """Raising from existing bet adds the difference."""
        player = Player("Test", 1000)
        player.bet(20)  # Initial bet

        added = player.bet(60)  # Raise to 60

        assert added == 40  # Only added 40 more
        assert player.stack == 940  # 1000 - 20 - 40
        assert player.current_bet == 60

    def test_call(self):
        """Calling matches the current bet."""
        player = Player("Test", 1000)
        player.call(30)

        assert player.stack == 970
        assert player.current_bet == 30

    def test_fold(self):
        """Folding sets player as inactive."""
        player = Player("Test", 1000)
        player.fold()

        assert player.is_active == False

    def test_reset_for_new_hand(self):
        """Resetting clears all hand-specific state."""
        player = Player("Test", 1000)
        player.receive_cards(make_hand(['Ah', 'Kd']))
        player.bet(50)
        player.fold()

        player.reset_for_new_hand()

        assert player.is_active == True
        assert player.current_bet == 0
        assert player.hole_cards == []
        assert player.is_all_in == False

    def test_receive_cards(self):
        """Players can receive hole cards."""
        player = Player("Test", 1000)
        cards = make_hand(['Ah', 'Kd'])
        player.receive_cards(cards)

        assert len(player.hole_cards) == 2
        assert player.hole_cards_str() == "Ah Kd"


# =============================================================================
# AutoPlayer Tests
# =============================================================================

class TestAutoPlayer:
    """Tests for the AutoPlayer (pre-programmed actions)."""

    def test_auto_player_executes_actions(self):
        """AutoPlayer executes programmed actions in order."""
        actions = [
            (Action.CALL, 10),
            (Action.CHECK, 0),
            (Action.FOLD, 0)
        ]
        player = AutoPlayer("Test", 1000, actions=actions)

        action1, amt1 = player.get_action(10, 10, 100, [], [Action.CALL, Action.FOLD])
        assert action1 == Action.CALL
        assert amt1 == 10

        action2, amt2 = player.get_action(10, 0, 100, [], [Action.CHECK, Action.BET])
        assert action2 == Action.CHECK

        action3, amt3 = player.get_action(10, 20, 100, [], [Action.CALL, Action.FOLD])
        assert action3 == Action.FOLD

    def test_auto_player_defaults_to_fold(self):
        """AutoPlayer folds when it runs out of programmed actions."""
        player = AutoPlayer("Test", 1000, actions=[])

        action, _ = player.get_action(10, 10, 100, [], [Action.CALL, Action.FOLD])
        assert action == Action.FOLD


# =============================================================================
# ComputerPlayer Tests
# =============================================================================

class TestComputerPlayer:
    """Tests for the ComputerPlayer AI logic."""

    def test_computer_player_creation(self):
        """Computer players are created with personality settings."""
        cpu = ComputerPlayer("CPU", 1000, aggression=0.7, bluff_frequency=0.2)

        assert cpu.name == "CPU"
        assert cpu.aggression == 0.7
        assert cpu.bluff_frequency == 0.2

    def test_preflop_premium_hand(self):
        """Computer raises with premium hands (AA, KK, etc.)."""
        cpu = ComputerPlayer("CPU", 1000, aggression=0.8)
        cpu.receive_cards(make_hand(['Ah', 'As']))  # Pocket aces

        action, amount = cpu.get_action(
            min_bet=10,
            current_bet=10,
            pot=15,
            board=[],
            valid_actions=[Action.FOLD, Action.CALL, Action.RAISE, Action.ALL_IN]
        )

        # Should raise with aces
        assert action in [Action.RAISE, Action.ALL_IN]

    def test_preflop_weak_hand_folds(self):
        """Computer folds weak hands when facing a raise."""
        cpu = ComputerPlayer("CPU", 1000, aggression=0.3)
        cpu.receive_cards(make_hand(['2h', '7d']))  # Junk hand

        action, _ = cpu.get_action(
            min_bet=10,
            current_bet=30,  # Facing a 3x raise
            pot=45,
            board=[],
            valid_actions=[Action.FOLD, Action.CALL, Action.RAISE, Action.ALL_IN]
        )

        # Should fold junk
        assert action == Action.FOLD

    def test_postflop_strong_hand_bets(self):
        """Computer bets with strong post-flop hands."""
        cpu = ComputerPlayer("CPU", 1000, aggression=0.8)
        cpu.receive_cards(make_hand(['Ah', 'Kh']))
        board = make_hand(['Kd', '7c', '2s'])  # Top pair top kicker

        action, _ = cpu.get_action(
            min_bet=10,
            current_bet=0,
            pot=30,
            board=board,
            valid_actions=[Action.CHECK, Action.BET, Action.ALL_IN]
        )

        # Should bet for value with TPTK
        assert action in [Action.BET, Action.CHECK]  # May check to trap

    def test_postflop_weak_hand_checks(self):
        """Computer checks with weak post-flop hands."""
        cpu = ComputerPlayer("CPU", 1000, aggression=0.3, bluff_frequency=0.0)
        cpu.receive_cards(make_hand(['2h', '3d']))
        board = make_hand(['Ah', 'Kc', 'Qs'])  # Completely missed

        action, _ = cpu.get_action(
            min_bet=10,
            current_bet=0,
            pot=30,
            board=board,
            valid_actions=[Action.CHECK, Action.BET, Action.ALL_IN]
        )

        # Should check with nothing (no bluff)
        assert action == Action.CHECK


# =============================================================================
# Table Tests
# =============================================================================

class TestTable:
    """Tests for the Table class."""

    def test_table_creation(self):
        """Table is created with correct initial state."""
        players = create_test_players(3)
        table = Table(players, button_position=0, small_blind=5, big_blind=10)

        assert len(table.players) == 3
        assert table.button_position == 0
        assert table.small_blind == 5
        assert table.big_blind == 10

    def test_start_hand_deals_cards(self):
        """Starting a hand deals 2 cards to each player."""
        players = create_test_players(3)
        table = Table(players, small_blind=5, big_blind=10)

        table.start_hand()

        for player in players:
            assert len(player.hole_cards) == 2

    def test_start_hand_posts_blinds(self):
        """Starting a hand posts small and big blinds."""
        players = create_test_players(3, stack=1000)
        table = Table(players, button_position=0, small_blind=5, big_blind=10)

        table.start_hand()

        # Button at seat 0, so SB at seat 1, BB at seat 2
        assert players[1].stack == 995  # Posted SB
        assert players[1].current_bet == 5
        assert players[2].stack == 990  # Posted BB
        assert players[2].current_bet == 10
        assert table.pot == 15

    def test_heads_up_blinds(self):
        """In heads-up, button posts SB."""
        players = create_test_players(2, stack=1000)
        table = Table(players, button_position=0, small_blind=5, big_blind=10)

        table.start_hand()

        # Button (seat 0) posts SB, other player posts BB
        assert players[0].stack == 995  # Button posted SB
        assert players[1].stack == 990  # Posted BB

    def test_deal_flop(self):
        """Dealing flop adds 3 cards to board."""
        players = create_test_players(2)
        table = Table(players)
        table.start_hand()

        flop = table.deal_flop()

        assert len(flop) == 3
        assert len(table.board) == 3
        assert table.street == Street.FLOP

    def test_deal_turn(self):
        """Dealing turn adds 1 card to board."""
        players = create_test_players(2)
        table = Table(players)
        table.start_hand()
        table.deal_flop()

        turn = table.deal_turn()

        assert isinstance(turn, Card)
        assert len(table.board) == 4
        assert table.street == Street.TURN

    def test_deal_river(self):
        """Dealing river adds 1 card to board."""
        players = create_test_players(2)
        table = Table(players)
        table.start_hand()
        table.deal_flop()
        table.deal_turn()

        river = table.deal_river()

        assert isinstance(river, Card)
        assert len(table.board) == 5
        assert table.street == Street.RIVER

    def test_valid_actions_facing_bet(self):
        """Correct actions available when facing a bet."""
        players = create_test_players(2)
        table = Table(players, small_blind=5, big_blind=10)
        table.start_hand()
        table.current_bet = 20

        valid = table.get_valid_actions(players[0])

        assert Action.FOLD in valid
        assert Action.CALL in valid
        assert Action.RAISE in valid
        assert Action.CHECK not in valid

    def test_valid_actions_no_bet(self):
        """Correct actions available when no bet to call."""
        players = create_test_players(2)
        table = Table(players)
        table.start_hand()
        table.deal_flop()

        valid = table.get_valid_actions(players[0])

        assert Action.CHECK in valid
        assert Action.BET in valid
        assert Action.FOLD not in valid  # No need to fold if can check

    def test_process_fold(self):
        """Processing a fold marks player inactive."""
        players = create_test_players(2)
        table = Table(players)
        table.start_hand()

        table.process_action(players[0], Action.FOLD, 0)

        assert players[0].is_active == False

    def test_process_call(self):
        """Processing a call adds chips to pot."""
        players = create_test_players(2, stack=1000)
        table = Table(players, small_blind=5, big_blind=10)
        table.start_hand()

        initial_pot = table.pot
        table.process_action(players[0], Action.CALL, 10)

        assert table.pot == initial_pot + 5  # Only 5 more (already posted 5 SB)

    def test_process_raise(self):
        """Processing a raise updates current bet and pot."""
        players = create_test_players(2, stack=1000)
        table = Table(players, small_blind=5, big_blind=10)
        table.start_hand()

        table.process_action(players[0], Action.RAISE, 30)

        assert table.current_bet == 30
        assert players[0].current_bet == 30

    def test_betting_complete_all_called(self):
        """Betting is complete when all players have called."""
        players = create_test_players(2)
        table = Table(players, small_blind=5, big_blind=10)
        table.start_hand()

        # SB calls the BB
        table.process_action(players[0], Action.CALL, 10)
        # BB checks
        table.process_action(players[1], Action.CHECK, 0)

        assert table.is_betting_complete()

    def test_betting_not_complete_pending_action(self):
        """Betting is not complete when action is pending."""
        players = create_test_players(3)
        table = Table(players, small_blind=5, big_blind=10)
        table.start_hand()

        # UTG raises
        table.process_action(players[0], Action.RAISE, 30)
        # SB hasn't acted yet

        assert not table.is_betting_complete()

    def test_hand_over_all_fold(self):
        """Hand is over when all but one player folds."""
        players = create_test_players(3)
        table = Table(players)
        table.start_hand()

        players[0].fold()
        players[1].fold()

        assert table.is_hand_over()

    def test_showdown_single_winner(self):
        """Showdown awards pot to best hand."""
        players = create_test_players(2, stack=1000)
        table = Table(players, small_blind=5, big_blind=10)
        table.start_hand()

        # Give players specific hands
        players[0].hole_cards = make_hand(['Ah', 'Kh'])  # Will make flush
        players[1].hole_cards = make_hand(['2c', '3c'])  # Weak

        # Set up board for flush
        table.board = make_hand(['Qh', 'Jh', 'Th', '2d', '3d'])
        table.pot = 100

        results = table.showdown()

        assert len(results) >= 1
        winner, amount, _ = results[0]
        assert winner == players[0]
        assert amount == 100

    def test_showdown_everyone_folded(self):
        """When everyone folds, remaining player wins."""
        players = create_test_players(3, stack=1000)
        table = Table(players)
        table.start_hand()

        players[0].fold()
        players[1].fold()
        table.pot = 50

        results = table.showdown()

        winner, amount, desc = results[0]
        assert winner == players[2]
        assert amount == 50
        assert "folded" in desc.lower()

    def test_move_button(self):
        """Button moves clockwise after each hand."""
        players = create_test_players(3)
        table = Table(players, button_position=0)

        table.move_button()
        assert table.button_position == 1

        table.move_button()
        assert table.button_position == 2

        table.move_button()
        assert table.button_position == 0  # Wraps around


# =============================================================================
# Integration Tests
# =============================================================================

class TestGameIntegration:
    """Integration tests for a complete hand."""

    def test_complete_hand_with_fold(self):
        """Play a complete hand where one player folds."""
        # Create players with programmed actions
        player1 = AutoPlayer("P1", 1000, 0, actions=[(Action.RAISE, 30)])
        player2 = AutoPlayer("P2", 1000, 1, actions=[(Action.FOLD, 0)])

        table = Table([player1, player2], small_blind=5, big_blind=10)
        table.start_hand()

        # Pre-flop betting
        # In heads-up, button (P1) acts first pre-flop
        action1, amt1 = player1.get_action(10, 10, 15, [], table.get_valid_actions(player1))
        table.process_action(player1, action1, amt1)

        action2, amt2 = player2.get_action(10, 30, 45, [], table.get_valid_actions(player2))
        table.process_action(player2, action2, amt2)

        # P2 folded, hand should be over
        assert table.is_hand_over()

        # Award pot
        results = table.showdown()
        assert results[0][0] == player1  # P1 wins

    def test_complete_hand_to_showdown(self):
        """Play a complete hand to showdown."""
        # Create players that always call/check
        player1 = AutoPlayer("P1", 1000, 0, actions=[
            (Action.CALL, 10),   # Pre-flop
            (Action.CHECK, 0),  # Flop
            (Action.CHECK, 0),  # Turn
            (Action.CHECK, 0),  # River
        ])
        player2 = AutoPlayer("P2", 1000, 1, actions=[
            (Action.CHECK, 0),  # Pre-flop (BB option)
            (Action.CHECK, 0),  # Flop
            (Action.CHECK, 0),  # Turn
            (Action.CHECK, 0),  # River
        ])

        table = Table([player1, player2], small_blind=5, big_blind=10)
        table.start_hand()

        # Pre-flop
        action1, amt1 = player1.get_action(10, 10, 15, [], table.get_valid_actions(player1))
        table.process_action(player1, action1, amt1)
        action2, amt2 = player2.get_action(10, 10, 20, [], table.get_valid_actions(player2))
        table.process_action(player2, action2, amt2)

        assert table.is_betting_complete()

        # Flop
        table.deal_flop()
        for player in [player1, player2]:
            action, amt = player.get_action(10, 0, 20, table.board, table.get_valid_actions(player))
            table.process_action(player, action, amt)

        # Turn
        table.deal_turn()
        for player in [player1, player2]:
            action, amt = player.get_action(10, 0, 20, table.board, table.get_valid_actions(player))
            table.process_action(player, action, amt)

        # River
        table.deal_river()
        for player in [player1, player2]:
            action, amt = player.get_action(10, 0, 20, table.board, table.get_valid_actions(player))
            table.process_action(player, action, amt)

        # Showdown
        assert len(table.board) == 5
        results = table.showdown()
        assert len(results) >= 1

        # Winner should have received chips
        total_won = sum(r[1] for r in results)
        assert total_won == 20  # Initial pot from blinds


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
