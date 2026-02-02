"""
main.py - Poker Trainer game loop

This is the entry point for the poker trainer. It ties together all the
modules into a playable game:

1. Welcome screen and configuration (table size, starting stack, mode)
2. Main game loop that runs hand after hand
3. Post-hand coaching review after each hand
4. Session summary when the player quits or busts out

Two Modes:
    Training mode: Shows your equity percentage before each decision,
                   so you can see how strong your hand really is.
    Test mode:     Hides equity during play, then reveals it in the
                   post-hand review so you can self-assess.

How a Hand Plays Out:
    1. Post blinds, deal hole cards
    2. Pre-flop betting round
    3. Deal flop, betting round
    4. Deal turn, betting round
    5. Deal river, betting round
    6. Showdown (or everyone folds)
    7. Coach reviews your decisions
    8. Move the button, repeat
"""

import sys
from typing import List, Optional

from deck import Card
from player import Player, Action
from human_player import HumanPlayer
from computer_player import ComputerPlayer
from table import Table, Street
from equity import calculate_equity
from coach import Coach


# ─── Display helpers ────────────────────────────────────────────────

def clear_screen() -> None:
    """Print some blank lines to visually separate hands."""
    print("\n" * 2)


def print_banner() -> None:
    """Print the welcome banner."""
    print("=" * 60)
    print("        TEXAS HOLD'EM POKER TRAINER")
    print("=" * 60)
    print()
    print("  Practice your poker skills against computer opponents.")
    print("  Get real-time equity and post-hand coaching feedback.")
    print()


def print_table_state(table: Table, human: HumanPlayer, hand_number: int,
                      show_all_cards: bool = False) -> None:
    """
    Display the current table state.

    Shows the board, each player's status, and the pot.

    Args:
        table: The Table object
        human: The human player (to highlight)
        hand_number: Current hand number
        show_all_cards: Whether to reveal all hole cards (showdown)
    """
    print()
    print(f"=== HAND #{hand_number} | Button: Seat {table.button_position + 1} "
          f"| Pot: ${table.pot} ===")
    print()
    print(f"  Board: {table.board_str()}")
    print()

    for player in table.players:
        is_human = player is human
        show = is_human or show_all_cards

        # Build status line
        prefix = "  >> " if is_human else "     "
        label = "YOU" if is_human else player.name

        # Position tag
        pos_tag = ""
        if player.position == table.button_position:
            pos_tag = " (BTN)"
        elif player.position == table.get_sb_position():
            pos_tag = " (SB)"
        elif player.position == table.get_bb_position():
            pos_tag = " (BB)"

        status = f"${player.stack}"
        if not player.is_active:
            status += " - Folded"
        elif player.is_all_in:
            status += " - All-in"
        elif player.current_bet > 0:
            status += f" - Bet ${player.current_bet}"

        cards_str = ""
        if show and player.hole_cards:
            cards_str = f"  [{player.hole_cards_str()}]"
        elif player.hole_cards and not is_human:
            cards_str = "  [?? ??]"

        print(f"{prefix}Seat {player.position + 1}{pos_tag} ({label}): {status}{cards_str}")

    print()


# ─── Configuration ──────────────────────────────────────────────────

def get_table_size() -> int:
    """Prompt user for number of players (2-9)."""
    while True:
        try:
            n = input("Number of players (2-9) [default 6]: ").strip()
            if not n:
                return 6
            n = int(n)
            if 2 <= n <= 9:
                return n
            print("  Please enter a number between 2 and 9.")
        except ValueError:
            print("  Please enter a valid number.")


def get_starting_stack() -> int:
    """Prompt user for starting stack size."""
    while True:
        try:
            s = input("Starting stack (chips) [default 1000]: ").strip()
            if not s:
                return 1000
            s = int(s)
            if s >= 100:
                return s
            print("  Minimum stack is 100.")
        except ValueError:
            print("  Please enter a valid number.")


def get_blind_level(stack: int) -> tuple:
    """Prompt user for blind level."""
    while True:
        try:
            b = input("Big blind amount [default 10]: ").strip()
            if not b:
                return 5, 10
            b = int(b)
            if b >= 2 and b <= stack // 5:
                return b // 2, b
            print(f"  Big blind must be between 2 and {stack // 5}.")
        except ValueError:
            print("  Please enter a valid number.")


def get_game_mode() -> bool:
    """
    Prompt user for game mode.

    Returns:
        True for training mode (shows equity), False for test mode
    """
    print()
    print("  Game Modes:")
    print("    [T] Training - Shows equity before each decision")
    print("    [E] Exam     - Hides equity, reviews after each hand")
    print()
    while True:
        choice = input("Choose mode (T/E) [default T]: ").strip().upper()
        if choice in ("", "T"):
            return True
        elif choice == "E":
            return False
        print("  Please enter T or E.")


def setup_game() -> tuple:
    """
    Run the setup flow and return game configuration.

    Returns:
        Tuple of (players, small_blind, big_blind, training_mode)
    """
    print_banner()

    num_players = get_table_size()
    stack = get_starting_stack()
    sb, bb = get_blind_level(stack)
    training_mode = get_game_mode()

    # Create players: human is always seat 0
    players: List[Player] = [HumanPlayer("You", stack, position=0)]

    # Create computer opponents with varied personalities
    personalities = [
        ("Alice", 0.6, 0.15, 0.4),   # Loose-aggressive
        ("Bob",   0.3, 0.05, 0.7),    # Tight-passive
        ("Carol", 0.5, 0.10, 0.5),    # Balanced
        ("Dave",  0.7, 0.20, 0.3),    # Maniac
        ("Eve",   0.4, 0.08, 0.6),    # Tight-aggressive
        ("Frank", 0.5, 0.12, 0.5),    # Balanced
        ("Grace", 0.6, 0.10, 0.4),    # Loose-aggressive
        ("Hank",  0.3, 0.05, 0.8),    # Nit
    ]

    for i in range(num_players - 1):
        name, agg, bluff, tight = personalities[i % len(personalities)]
        players.append(ComputerPlayer(
            name=name, stack=stack, position=i + 1,
            aggression=agg, bluff_frequency=bluff, tightness=tight
        ))

    print()
    print(f"  Table: {num_players} players | Blinds: ${sb}/${bb} | Stack: ${stack}")
    mode_name = "Training (equity shown)" if training_mode else "Exam (equity hidden)"
    print(f"  Mode:  {mode_name}")
    print()

    return players, sb, bb, training_mode


# ─── Betting round logic ───────────────────────────────────────────

def run_betting_round(table: Table, human: HumanPlayer, coach: Coach,
                      hand_number: int, training_mode: bool) -> bool:
    """
    Run a single betting round (preflop, flop, turn, or river).

    Gets actions from each player in order until betting is complete.

    Args:
        table: The Table object
        human: The human player
        coach: The Coach tracking decisions
        hand_number: Current hand number (for display)
        training_mode: Whether to show equity

    Returns:
        True if hand should continue, False if only one player remains
    """
    # Keep going until betting is complete
    max_orbits = 10  # Safety limit to prevent infinite loops
    orbit = 0

    while not table.is_betting_complete() and orbit < max_orbits:
        orbit += 1
        acting_order = table.get_acting_order()

        for player in acting_order:
            if table.is_betting_complete():
                break

            # Skip players who already acted this orbit (unless reopened)
            valid_actions = table.get_valid_actions(player)
            if not valid_actions:
                continue

            if player is human:
                # Human player's turn
                print_table_state(table, human, hand_number)

                # Calculate equity for this decision
                num_opponents = len([p for p in table.get_active_players()
                                     if p is not human])
                equity = None
                if num_opponents > 0:
                    equity_val = calculate_equity(
                        human.hole_cards,
                        board=table.board,
                        num_opponents=num_opponents,
                        num_simulations=5000
                    )

                    # Record the decision with the coach (before the action)
                    # We'll update with the actual action after input

                    if training_mode:
                        equity = equity_val

                action, amount = human.get_action(
                    min_bet=table.min_raise,
                    current_bet=table.current_bet,
                    pot=table.pot,
                    board=table.board,
                    valid_actions=valid_actions,
                    equity=equity
                )

                # Record this decision with the coach
                if num_opponents > 0:
                    to_call = table.current_bet - human.current_bet
                    position_name = _get_position_name(human, table)
                    coach.record_decision(
                        street=table.street.value,
                        board=list(table.board),
                        pot=table.pot,
                        to_call=to_call,
                        action=action,
                        bet_amount=amount,
                        num_opponents=num_opponents,
                        position=position_name
                    )

            else:
                # Computer player's turn
                action, amount = player.get_action(
                    min_bet=table.min_raise,
                    current_bet=table.current_bet,
                    pot=table.pot,
                    board=table.board,
                    valid_actions=valid_actions
                )

            # Process the action
            table.process_action(player, action, amount)

            # Display what happened (for non-human players)
            if player is not human:
                action_str = _format_action(action, amount, table.current_bet)
                print(f"  {player.name} {action_str}")

            # Check if hand is over (everyone folded)
            active = table.get_active_players()
            if len(active) <= 1:
                return False

    return True


def _get_position_name(player: Player, table: Table) -> str:
    """Get human-readable position name for a player."""
    if player.position == table.button_position:
        return "BTN"
    elif player.position == table.get_sb_position():
        return "SB"
    elif player.position == table.get_bb_position():
        return "BB"

    num_players = len(table.players)
    if num_players <= 3:
        return "UTG"

    # Calculate position relative to button
    seats_from_bb = (player.position - table.get_bb_position()) % num_players
    position_names = {
        1: "UTG", 2: "UTG+1", 3: "MP", 4: "MP+1",
        5: "HJ", 6: "CO"
    }
    return position_names.get(seats_from_bb, "MP")


def _format_action(action: Action, amount: int, current_bet: int) -> str:
    """Format an action for display."""
    if action == Action.FOLD:
        return "folds"
    elif action == Action.CHECK:
        return "checks"
    elif action == Action.CALL:
        return f"calls ${amount}"
    elif action == Action.BET:
        return f"bets ${amount}"
    elif action == Action.RAISE:
        return f"raises to ${amount}"
    elif action == Action.ALL_IN:
        return f"goes ALL-IN for ${amount}"
    return str(action)


# ─── Hand management ───────────────────────────────────────────────

def play_hand(table: Table, human: HumanPlayer, coach: Coach,
              hand_number: int, training_mode: bool) -> None:
    """
    Play a complete hand from deal to showdown.

    Steps:
        1. Start hand (shuffle, blinds, deal)
        2. Pre-flop betting
        3. Flop + betting
        4. Turn + betting
        5. River + betting
        6. Showdown
        7. Coach review

    Args:
        table: The Table object
        human: The human player
        coach: The Coach
        hand_number: Current hand number
        training_mode: Whether to show equity
    """
    # Track starting stack for result calculation
    starting_stack = human.stack

    # Start the hand
    table.start_hand()
    coach.start_hand(hand_number, human.hole_cards)

    clear_screen()
    print(f"--- Hand #{hand_number} ---")

    # Pre-flop
    print("\n  === PRE-FLOP ===")
    hand_continues = run_betting_round(table, human, coach, hand_number, training_mode)

    # Flop
    if hand_continues and len(table.get_active_players()) > 1:
        table.deal_flop()
        print(f"\n  === FLOP: {table.board_str()} ===")
        hand_continues = run_betting_round(table, human, coach, hand_number, training_mode)

    # Turn
    if hand_continues and len(table.get_active_players()) > 1:
        table.deal_turn()
        print(f"\n  === TURN: {table.board_str()} ===")
        hand_continues = run_betting_round(table, human, coach, hand_number, training_mode)

    # River
    if hand_continues and len(table.get_active_players()) > 1:
        table.deal_river()
        print(f"\n  === RIVER: {table.board_str()} ===")
        hand_continues = run_betting_round(table, human, coach, hand_number, training_mode)

    # Showdown or last player standing
    results = table.showdown()

    # Display results
    print()
    print("=" * 50)

    if len(results) == 1 and results[0][2] == "Everyone folded":
        winner, amount, desc = results[0]
        print(f"  {winner.name} wins ${amount} (everyone folded)")
    else:
        print("  === SHOWDOWN ===")
        print()
        # Show all remaining players' cards
        print_table_state(table, human, hand_number, show_all_cards=True)

        for winner, amount, hand_desc in results:
            print(f"  {winner.name} wins ${amount} with {hand_desc}")

    print("=" * 50)

    # Calculate result for the human
    net_result = human.stack - starting_stack
    if net_result > 0:
        result_str = f"Won ${net_result}"
    elif net_result < 0:
        result_str = f"Lost ${abs(net_result)}"
    else:
        result_str = "Broke even"

    # End hand with coach and show review
    review = coach.end_hand(
        final_board=list(table.board),
        result=result_str,
        amount_won=net_result
    )

    # Always show the review
    coach.print_review(review)

    # Move button for next hand
    table.move_button()


# ─── Game over / session summary ────────────────────────────────────

def print_session_summary(coach: Coach, human: HumanPlayer,
                          starting_stack: int) -> None:
    """
    Print end-of-session statistics.

    Shows:
    - Hands played
    - Decision quality breakdown
    - Net chip result
    """
    stats = coach.get_session_stats()

    print()
    print("=" * 60)
    print("              SESSION SUMMARY")
    print("=" * 60)
    print()
    print(f"  Hands played:      {stats['hands_played']}")
    print(f"  Total decisions:   {stats['total_decisions']}")
    print()

    if stats['total_decisions'] > 0:
        print(f"  Correct decisions: {stats['correct_pct']:.1f}%")
        print(f"  Mistakes:          {stats['mistake_pct']:.1f}%")
        print(f"  Marginal:          {100 - stats['correct_pct'] - stats['mistake_pct']:.1f}%")
        print()

    net = human.stack - starting_stack
    if net >= 0:
        print(f"  Net result:        +${net}")
    else:
        print(f"  Net result:        -${abs(net)}")

    print(f"  Final stack:       ${human.stack}")
    print()
    print("  Thanks for practicing! Keep grinding.")
    print("=" * 60)
    print()


def remove_busted_players(table: Table, human: HumanPlayer) -> Table:
    """
    Remove players with no chips and rebuild the table if needed.

    Players who bust out are removed. If only the human remains,
    the game is over.

    Args:
        table: Current table
        human: The human player

    Returns:
        Updated Table (or same table if no one busted)
    """
    remaining = [p for p in table.players if p.stack > 0 or p is human]

    if len(remaining) == len(table.players):
        return table  # No one busted

    busted = [p for p in table.players if p.stack <= 0 and p is not human]
    for p in busted:
        print(f"  {p.name} has busted out!")

    if len(remaining) < 2:
        return table  # Will be caught by game over check

    # Rebuild table with remaining players, adjusting button position
    new_button = table.button_position % len(remaining)
    new_table = Table(
        remaining,
        button_position=new_button,
        small_blind=table.small_blind,
        big_blind=table.big_blind
    )
    return new_table


# ─── Main entry point ──────────────────────────────────────────────

def main() -> None:
    """
    Main entry point for the poker trainer.

    Runs setup, then loops hands until the player quits or busts out.
    """
    try:
        players, sb, bb, training_mode = setup_game()
    except (EOFError, KeyboardInterrupt):
        print("\n  Goodbye!")
        return

    human = players[0]  # Human is always seat 0
    starting_stack = human.stack

    table = Table(players, button_position=0, small_blind=sb, big_blind=bb)
    coach = Coach(training_mode=training_mode)

    hand_number = 0

    print("\n  Type 'Q' at any action prompt to quit.\n")
    input("  Press Enter to start playing...")

    while True:
        hand_number += 1

        # Check if human is busted
        if human.stack <= 0:
            print("\n  You're out of chips! Game over.")
            break

        # Check if only one player left
        active_players = [p for p in table.players if p.stack > 0]
        if len(active_players) < 2:
            if human.stack > 0:
                print("\n  You've eliminated all opponents! Congratulations!")
            break

        try:
            play_hand(table, human, coach, hand_number, training_mode)
        except (EOFError, KeyboardInterrupt):
            print("\n\n  Quitting...")
            break

        # Remove busted players
        table = remove_busted_players(table, human)

        # Prompt to continue
        try:
            cont = input("\n  Press Enter for next hand (Q to quit): ").strip().upper()
            if cont == "Q":
                break
        except (EOFError, KeyboardInterrupt):
            break

    # Session summary
    print_session_summary(coach, human, starting_stack)


if __name__ == "__main__":
    main()
