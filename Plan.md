# Poker Trainer - Project Plan

## Overview
A terminal-based Texas Hold'em poker trainer that lets the user play against computer opponents at configurable table sizes (2-9 players). The trainer displays real-time equity calculations and provides post-hand coaching to help develop intuitive understanding of hand strength and optimal decision-making.

## Goals
- Learn poker equity intuition through practice
- Understand position-based play at different table sizes
- Get feedback on decisions (fold/call/raise) based on pot odds vs. hand equity
- Build a realistic-feeling game with computer opponents that make reasonable decisions

## Game Features
- **Table size selection**: User chooses 2-9 players at start
- **Position tracking**: Button rotates, blinds posted correctly
- **Betting rounds**: Pre-flop, flop, turn, river with proper action order
- **Two modes**:
  - Training mode: Shows equity percentage before each decision
  - Test mode: Hides equity, reviews decisions after hand completes
- **Post-hand review**: Analyzes each decision point and explains optimal play

## Technical Architecture

### Module Breakdown (Build Order)

#### Phase 1: Card Foundations
1. **deck.py**
   - Card class (rank, suit, string representation)
   - Deck class (shuffle, deal, reset)
   
2. **hand_eval.py**
   - Evaluate 5-card hand (pair, flush, straight, etc.)
   - Find best 5-card hand from 7 cards (2 hole + 5 board)
   - Compare hands to determine winner

#### Phase 2: Game Structure
3. **player.py**
   - Base Player class
   - Attributes: name, stack, hole_cards, position, is_active, current_bet
   - Methods: post_blind, bet, fold, reset_for_new_hand

4. **human_player.py**
   - Inherits from Player
   - get_action() prompts user for input (fold/check/call/raise)
   - Display formatting for showing cards and options

5. **computer_player.py**
   - Inherits from Player
   - Simple decision logic based on hand strength ranges
   - Some randomization to avoid being predictable
   - Not trying to be GTO - just realistic enough to practice against

6. **table.py**
   - Manages list of players and seating positions
   - Tracks button position, small blind, big blind
   - Handles pot (main pot and side pots if needed)
   - Deals cards to players
   - Manages board cards (flop, turn, river)
   - Controls betting round flow
   - Determines winner(s) at showdown

#### Phase 3: Intelligence
7. **equity.py**
   - Monte Carlo simulation to estimate hand equity
   - Inputs: your hole cards, known board cards, number of opponents
   - Runs N simulations (maybe 10,000) to estimate win percentage
   - Should be reasonably fast (under 1-2 seconds)

8. **coach.py**
   - Tracks decision points during hand (what you did, pot size, equity at that moment)
   - Calculates pot odds at each decision
   - Compares pot odds to equity to determine +EV play
   - Generates human-readable feedback after hand
   - Example: "On the flop you folded with 42% equity. Pot was $30, call was $10. Pot odds = 25%. Since 42% > 25%, calling was +EV."

#### Phase 4: Game Loop
9. **main.py**
   - Welcome screen, table size selection, starting stack configuration
   - Mode selection (training vs. test)
   - Main game loop:
     - Deal new hand
     - Run betting rounds
     - Show equity (if training mode)
     - Get human action
     - Process computer actions
     - Showdown and pot distribution
     - Post-hand coaching review
     - Check if game over (human busted or quit)
   - Session summary stats at end

## Data Structures

### Card Representation
- Ranks: 2-10, J, Q, K, A (might store as 2-14 integers for comparison)
- Suits: hearts, diamonds, clubs, spades (or h, d, c, s)
- Example: Card(14, 'h') = Ace of hearts

### Hand Rankings (lowest to highest)
1. High card
2. One pair
3. Two pair
4. Three of a kind
5. Straight
6. Flush
7. Full house
8. Four of a kind
9. Straight flush
10. Royal flush

### Game State to Track
- Players list with positions
- Button index
- Current betting round (preflop/flop/turn/river)
- Board cards
- Pot size
- Current bet to call
- Minimum raise amount

## Computer Player Logic (Simple)

Pre-flop ranges (approximate):
- Strong hands (AA, KK, QQ, AK): Raise/re-raise
- Playable hands (pairs, suited connectors, Ax suited): Call or small raise
- Weak hands: Mostly fold, occasional bluff

Post-flop:
- Made hand strength vs. board texture
- Continuation betting on favorable boards
- Folding to pressure with weak holdings
- Basic pot-sized betting with strong hands

## User Interface (Terminal)

Example display:
```
=== HAND #5 | Button: Seat 3 | Pot: $45 ===

Board: [Kh] [7d] [2c] [  ] [  ]

Seat 1 (Computer): $485 - Bet $15
Seat 2 (Computer): $520 - Folded
Seat 3 (YOU): $380 - Your turn
  Your cards: [Ah] [Kd]
  Equity: 78% (vs 1 opponent)

Pot: $45 | To call: $15

[F]old | [C]all $15 | [R]aise to $___ ?
```

## Coaching Output Example

```
=== HAND REVIEW ===

Decision 1: Pre-flop
- Your hand: Ah Kd
- Position: Button
- Action: Raised to $6
- Equity vs. 2 callers: 48%
- Analysis: ✓ Good raise. AK plays well heads-up and has blockers.

Decision 2: Flop (Kh 7d 2c)
- Pot: $18 | Opponent bet: $15
- Your equity: 78%
- Pot odds needed: 45%
- Your action: Called
- Analysis: ✓ Easy call. Top pair top kicker with 78% equity.

Decision 3: Turn (Kh 7d 2c 9s)
- Pot: $48 | Opponent bet: $30
- Your equity: 82%
- Pot odds needed: 38%
- Your action: Raised to $75
- Analysis: ✓ Good value raise. Charging draws and getting value from worse kings.

Hand result: Won $153
```

## Current Status

### Phase 1: Card Foundations
- [ ] deck.py
- [ ] hand_eval.py
- [ ] test_cards.py (verify Phase 1 works)

### Phase 2: Game Structure  
- [ ] player.py
- [ ] human_player.py
- [ ] computer_player.py
- [ ] table.py
- [ ] test_game.py (verify basic dealing and betting works)

### Phase 3: Intelligence
- [ ] equity.py
- [ ] coach.py
- [ ] test_equity.py (verify calculations are reasonable)

### Phase 4: Integration
- [ ] main.py
- [ ] Full playtesting
- [ ] Bug fixes and polish

## Future Enhancements (Not in Initial Build)
- Hand history logging to file
- Session statistics tracking over time
- Adjustable computer opponent difficulty
- Specific scenario practice (e.g., always deal you pocket pairs)
- Preflop range charts display
- ICM calculations for tournament situations

## Notes & Learnings
(Add notes here as you build and learn)

- 
- 
- 

## Questions to Resolve
- What starting stack size? (Suggest 100 big blinds, so $1000 with $5/$10 blinds)
- How fast should equity calculations be? (Target under 1 second)
- Should computer players have visible "personalities" (tight, loose, aggressive)?