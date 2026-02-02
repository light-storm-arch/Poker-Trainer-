"""
app.py - Flask web server for the Poker Trainer

This replaces main.py's terminal interface with a browser-based UI.
The game logic is identical — same Table, Coach, equity calculations —
but instead of blocking on input(), the server pauses at the human's
turn and waits for an action via the /api/action endpoint.

Run:
    pip3 install flask
    python3 app.py

Then open http://localhost:5000 in your browser.
"""

from flask import Flask, render_template, request, jsonify

from deck import Card
from player import Player, Action
from computer_player import ComputerPlayer
from table import Table, Street
from equity import calculate_equity
from coach import Coach

app = Flask(__name__)

# ─── Global game state ─────────────────────────────────────────────
# Single-player session stored in module-level dict.

game = {
    "table": None,
    "coach": None,
    "human": None,
    "players": [],
    "hand_number": 0,
    "training_mode": True,
    "starting_stack": 1000,
    "phase": "setup",           # setup | waiting_for_action | hand_over | showdown | session_over
    "last_actions": [],         # Recent computer actions for the action log
    "equity": None,             # Current equity for the human (training mode)
    "valid_actions": [],        # Valid actions for the human
    "action_context": {},       # min_bet, current_bet, to_call, etc.
    "review": None,             # HandReview after hand ends
    "showdown_results": None,   # Showdown winner info
}


# ─── Serialization helpers ──────────────────────────────────────────

def _serialize_card(card):
    """Convert a Card to a JSON-friendly dict."""
    return {
        "rank": card.rank,
        "suit": card.suit,
        "display": str(card),
    }


def _get_position_name(player, table):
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

    seats_from_bb = (player.position - table.get_bb_position()) % num_players
    position_names = {1: "UTG", 2: "UTG+1", 3: "MP", 4: "MP+1", 5: "HJ", 6: "CO"}
    return position_names.get(seats_from_bb, "MP")


def _serialize_player(player, table, reveal_cards=False):
    """Convert a Player to a JSON-friendly dict."""
    is_human = player is game["human"]
    show_cards = is_human or reveal_cards

    return {
        "name": player.name,
        "stack": player.stack,
        "position": player.position,
        "is_human": is_human,
        "is_active": player.is_active,
        "is_all_in": player.is_all_in,
        "current_bet": player.current_bet,
        "hole_cards": [_serialize_card(c) for c in player.hole_cards] if show_cards and player.hole_cards else None,
        "has_cards": len(player.hole_cards) > 0,
        "position_label": _get_position_name(player, table),
    }


def _serialize_review(review):
    """Convert a HandReview to a JSON-friendly dict."""
    if review is None:
        return None

    decisions = []
    for d in review.decisions:
        decisions.append({
            "street": d.street,
            "board": [_serialize_card(c) for c in d.board] if d.board else [],
            "pot_before_action": d.pot_before_action,
            "amount_to_call": d.amount_to_call,
            "action": d.action_taken.value,
            "bet_amount": d.bet_amount,
            "equity": round(d.equity, 1),
            "pot_odds": round(d.pot_odds, 1),
            "ev": round(d.ev, 1),
            "quality": d.quality.value,
            "num_opponents": d.num_opponents,
            "position": d.position,
        })

    return {
        "hand_number": review.hand_number,
        "hole_cards": [_serialize_card(c) for c in review.hole_cards],
        "final_board": [_serialize_card(c) for c in review.final_board],
        "result": review.result,
        "amount_won": review.amount_won,
        "decisions": decisions,
        "lessons": review.lessons,
    }


def _get_state():
    """Build the full game state JSON for the frontend."""
    table = game["table"]
    human = game["human"]

    reveal = game["phase"] in ("hand_over", "showdown")

    state = {
        "phase": game["phase"],
        "hand_number": game["hand_number"],
        "street": table.street.value if table else "preflop",
        "pot": table.pot if table else 0,
        "board": [_serialize_card(c) for c in table.board] if table else [],
        "players": [_serialize_player(p, table, reveal_cards=reveal) for p in table.players] if table else [],
        "button_position": table.button_position if table else 0,
        "valid_actions": game["valid_actions"],
        "action_context": game["action_context"],
        "equity": game["equity"],
        "last_actions": game["last_actions"],
        "review": _serialize_review(game["review"]),
        "showdown_results": game["showdown_results"],
        "training_mode": game["training_mode"],
    }

    if human:
        state["human_stack"] = human.stack
        state["starting_stack"] = game["starting_stack"]

    return state


# ─── Game engine ────────────────────────────────────────────────────

def _advance_game():
    """
    Advance the game state until the human needs to act or the hand ends.

    This is the core state machine that replaces the synchronous
    run_betting_round() loop from main.py. It processes computer
    actions automatically and pauses when it's the human's turn.
    """
    table = game["table"]
    human = game["human"]

    max_iterations = 200  # Safety limit
    iteration = 0

    while iteration < max_iterations:
        iteration += 1

        # Check if only one player remains
        active = table.get_active_players()
        if len(active) <= 1:
            _finish_hand()
            return

        # Check if betting is complete for this street
        if table.is_betting_complete():
            if table.street == Street.PREFLOP:
                table.deal_flop()
                game["last_actions"] = []
            elif table.street == Street.FLOP:
                table.deal_turn()
                game["last_actions"] = []
            elif table.street == Street.TURN:
                table.deal_river()
                game["last_actions"] = []
            elif table.street == Street.RIVER:
                _finish_hand()
                return
            continue

        # Get acting order and process next player
        acting_order = table.get_acting_order()
        acted_someone = False

        for player in acting_order:
            if table.is_betting_complete():
                break

            # Skip players who already acted and matched the current bet.
            # They only need to act again if someone raised after them
            # (which would make their current_bet < table.current_bet).
            if (player in table.players_acted
                    and player.current_bet >= table.current_bet):
                continue

            valid_actions = table.get_valid_actions(player)
            if not valid_actions:
                continue

            if player is human:
                # Human's turn — pause and wait for browser input
                _prepare_human_turn(valid_actions)
                return
            else:
                # Computer acts immediately
                action, amount = player.get_action(
                    min_bet=table.min_raise,
                    current_bet=table.current_bet,
                    pot=table.pot,
                    board=table.board,
                    valid_actions=valid_actions,
                )
                table.process_action(player, action, amount)
                game["last_actions"].append({
                    "player": player.name,
                    "action": _format_action(action, amount),
                })
                acted_someone = True

        if not acted_someone:
            # No one could act — betting must be complete
            break


def _prepare_human_turn(valid_actions):
    """Set up the game state for the human's decision."""
    table = game["table"]
    human = game["human"]

    to_call = table.current_bet - human.current_bet
    min_raise_to = table.current_bet + table.min_raise

    # Calculate equity
    num_opponents = len([p for p in table.get_active_players() if p is not human])
    equity = None
    if num_opponents > 0 and game["training_mode"]:
        equity = round(calculate_equity(
            human.hole_cards,
            board=table.board,
            num_opponents=num_opponents,
            num_simulations=5000,
        ), 1)

    game["equity"] = equity
    game["valid_actions"] = [a.value for a in valid_actions]
    game["action_context"] = {
        "to_call": to_call,
        "min_bet": table.min_raise,
        "min_raise_to": min_raise_to,
        "current_bet": table.current_bet,
        "pot": table.pot,
        "max_bet": human.stack + human.current_bet,
    }
    game["phase"] = "waiting_for_action"


def _finish_hand():
    """Run showdown, coach review, and prepare for next hand."""
    table = game["table"]
    human = game["human"]
    coach = game["coach"]

    starting_stack = human.stack

    # Showdown
    results = table.showdown()

    # Serialize results
    showdown_results = []
    for winner, amount, desc in results:
        showdown_results.append({
            "player": winner.name,
            "amount": amount,
            "hand_description": desc,
        })
    game["showdown_results"] = showdown_results

    # Calculate net result for human
    # We need to figure out the net from before this hand started.
    # The coach tracks amount_won, but we need the per-hand delta.
    # We stored starting_stack at the beginning of the hand in new-hand.
    hand_start_stack = game.get("hand_start_stack", game["starting_stack"])
    net_result = human.stack - hand_start_stack

    if net_result > 0:
        result_str = f"Won ${net_result}"
    elif net_result < 0:
        result_str = f"Lost ${abs(net_result)}"
    else:
        result_str = "Broke even"

    # End hand with coach
    review = coach.end_hand(
        final_board=list(table.board),
        result=result_str,
        amount_won=net_result,
    )
    game["review"] = review

    # Move button
    table.move_button()

    # Remove busted players
    _remove_busted_players()

    # Check for session over
    remaining = [p for p in table.players if p.stack > 0]
    if human.stack <= 0:
        game["phase"] = "session_over"
    elif len(remaining) < 2:
        game["phase"] = "session_over"
    else:
        game["phase"] = "hand_over"


def _remove_busted_players():
    """Remove players with no chips (except human)."""
    table = game["table"]
    human = game["human"]

    remaining = [p for p in table.players if p.stack > 0 or p is human]

    if len(remaining) < len(table.players):
        busted = [p.name for p in table.players if p.stack <= 0 and p is not human]
        for name in busted:
            game["last_actions"].append({
                "player": name,
                "action": "busted out!",
            })

        if len(remaining) >= 2:
            new_button = table.button_position % len(remaining)
            new_table = Table(
                remaining,
                button_position=new_button,
                small_blind=table.small_blind,
                big_blind=table.big_blind,
            )
            game["table"] = new_table


def _format_action(action, amount):
    """Format an action for the action log."""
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
    return str(action.value)


# ─── Routes ─────────────────────────────────────────────────────────

@app.route("/")
def index():
    """Serve the main page."""
    return render_template("index.html")


@app.route("/api/new-game", methods=["POST"])
def new_game():
    """Start a new game session."""
    data = request.json
    num_players = data.get("num_players", 6)
    stack = data.get("stack", 1000)
    big_blind = data.get("big_blind", 10)
    training_mode = data.get("training_mode", True)

    num_players = max(2, min(9, num_players))
    stack = max(100, stack)
    big_blind = max(2, min(stack // 5, big_blind))
    small_blind = big_blind // 2

    # Create human player (plain Player — browser handles input)
    human = Player("You", stack, position=0)

    # Create computer opponents with varied personalities
    personalities = [
        ("Alice", 0.6, 0.15, 0.4),
        ("Bob",   0.3, 0.05, 0.7),
        ("Carol", 0.5, 0.10, 0.5),
        ("Dave",  0.7, 0.20, 0.3),
        ("Eve",   0.4, 0.08, 0.6),
        ("Frank", 0.5, 0.12, 0.5),
        ("Grace", 0.6, 0.10, 0.4),
        ("Hank",  0.3, 0.05, 0.8),
    ]

    players = [human]
    for i in range(num_players - 1):
        name, agg, bluff, tight = personalities[i % len(personalities)]
        players.append(ComputerPlayer(
            name=name, stack=stack, position=i + 1,
            aggression=agg, bluff_frequency=bluff, tightness=tight,
        ))

    table = Table(players, button_position=0, small_blind=small_blind, big_blind=big_blind)
    coach = Coach(training_mode=training_mode)

    game["table"] = table
    game["coach"] = coach
    game["human"] = human
    game["players"] = players
    game["hand_number"] = 0
    game["training_mode"] = training_mode
    game["starting_stack"] = stack
    game["phase"] = "setup"
    game["last_actions"] = []
    game["review"] = None
    game["showdown_results"] = None

    return jsonify({"ok": True})


@app.route("/api/new-hand", methods=["POST"])
def new_hand():
    """Start the next hand."""
    table = game["table"]
    human = game["human"]
    coach = game["coach"]

    if human.stack <= 0:
        game["phase"] = "session_over"
        return jsonify({"ok": True, "state": _get_state()})

    remaining = [p for p in table.players if p.stack > 0]
    if len(remaining) < 2:
        game["phase"] = "session_over"
        return jsonify({"ok": True, "state": _get_state()})

    game["hand_number"] += 1
    game["last_actions"] = []
    game["review"] = None
    game["showdown_results"] = None
    game["hand_start_stack"] = human.stack

    table.start_hand()
    coach.start_hand(game["hand_number"], human.hole_cards)

    # Advance through computer preflop actions until human's turn
    _advance_game()

    return jsonify({"ok": True, "state": _get_state()})


@app.route("/api/action", methods=["POST"])
def do_action():
    """Process the human player's action."""
    data = request.json
    action_str = data.get("action", "fold")
    amount = data.get("amount", 0)

    table = game["table"]
    human = game["human"]
    coach = game["coach"]

    action = Action(action_str)

    # Record with coach before processing
    num_opponents = len([p for p in table.get_active_players() if p is not human])
    if num_opponents > 0:
        to_call = table.current_bet - human.current_bet
        position_name = _get_position_name(human, table)

        # Calculate equity for coach (even in exam mode, coach needs it)
        coach.record_decision(
            street=table.street.value,
            board=list(table.board),
            pot=table.pot,
            to_call=to_call,
            action=action,
            bet_amount=amount,
            num_opponents=num_opponents,
            position=position_name,
        )

    # Add human action to the log
    game["last_actions"].append({
        "player": human.name,
        "action": _format_action(action, amount),
    })

    # Process the action
    table.process_action(human, action, amount)

    # Continue advancing
    _advance_game()

    return jsonify({"ok": True, "state": _get_state()})


@app.route("/api/state", methods=["GET"])
def get_state():
    """Get current game state."""
    return jsonify(_get_state())


@app.route("/api/stats", methods=["GET"])
def get_stats():
    """Get session statistics."""
    coach = game["coach"]
    if coach:
        return jsonify(coach.get_session_stats())
    return jsonify({"hands_played": 0, "total_decisions": 0,
                    "correct_pct": 0, "mistake_pct": 0, "net_result": 0})


# ─── Entry point ────────────────────────────────────────────────────

if __name__ == "__main__":
    print("\n  Poker Trainer - Web UI")
    print("  Open http://localhost:8080 in your browser\n")
    app.run(debug=True, port=8080)
