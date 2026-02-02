// ─── State ──────────────────────────────────────────────────────────

let gameState = null;

// ─── API helper ─────────────────────────────────────────────────────

async function api(endpoint, data = null) {
    const opts = data !== null
        ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) }
        : { method: "GET" };
    const res = await fetch("/api/" + endpoint, opts);
    return res.json();
}

// ─── Setup ──────────────────────────────────────────────────────────

document.getElementById("setup-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const config = {
        num_players: parseInt(document.getElementById("num-players").value),
        stack: parseInt(document.getElementById("stack").value),
        big_blind: parseInt(document.getElementById("big-blind").value),
        training_mode: document.getElementById("mode").value === "training",
    };
    await api("new-game", config);
    document.getElementById("setup-screen").style.display = "none";
    document.getElementById("game-screen").style.display = "block";
    startNewHand();
});

// ─── Game flow ──────────────────────────────────────────────────────

async function startNewHand() {
    document.getElementById("review-panel").style.display = "none";
    document.getElementById("game-over").style.display = "none";
    const resp = await api("new-hand", {});
    gameState = resp.state;
    // Clear the action log for the new hand
    document.getElementById("log-entries").innerHTML = "";
    render();
}

async function doAction(actionStr) {
    if (!gameState || gameState.phase !== "waiting_for_action") return;

    let amount = 0;
    if (actionStr === "call") {
        amount = gameState.action_context.current_bet;
    } else if (actionStr === "all_in") {
        const human = gameState.players.find(p => p.is_human);
        amount = human.stack + human.current_bet;
    }

    // Disable buttons while processing
    setActionsEnabled(false);

    const resp = await api("action", { action: actionStr, amount: amount });
    gameState = resp.state;
    render();
}

async function doRaise() {
    if (!gameState || gameState.phase !== "waiting_for_action") return;

    const amount = parseInt(document.getElementById("raise-amount").value);
    if (isNaN(amount)) return;

    // Determine if this is a "bet" or "raise"
    const action = gameState.valid_actions.includes("bet") ? "bet" : "raise";

    setActionsEnabled(false);
    const resp = await api("action", { action: action, amount: amount });
    gameState = resp.state;
    render();
}

function setActionsEnabled(enabled) {
    document.querySelectorAll(".action-btn").forEach(btn => {
        btn.disabled = !enabled;
    });
}

// ─── Stats ──────────────────────────────────────────────────────────

async function showStats() {
    const stats = await api("stats");
    const body = document.getElementById("stats-body");

    const netClass = stats.net_result >= 0 ? "positive" : "negative";
    const netStr = stats.net_result >= 0 ? `+$${stats.net_result}` : `-$${Math.abs(stats.net_result)}`;

    body.innerHTML = `
        <div class="stat-row"><span class="stat-label">Hands Played</span><span class="stat-value">${stats.hands_played}</span></div>
        <div class="stat-row"><span class="stat-label">Total Decisions</span><span class="stat-value">${stats.total_decisions}</span></div>
        <div class="stat-row"><span class="stat-label">Correct</span><span class="stat-value">${stats.correct_pct.toFixed(1)}%</span></div>
        <div class="stat-row"><span class="stat-label">Mistakes</span><span class="stat-value">${stats.mistake_pct.toFixed(1)}%</span></div>
        <div class="stat-row"><span class="stat-label">Net Result</span><span class="stat-value ${netClass}">${netStr}</span></div>
    `;
    document.getElementById("stats-modal").style.display = "flex";
}

function hideStats(e) {
    if (e && e.target !== document.getElementById("stats-modal")) return;
    document.getElementById("stats-modal").style.display = "none";
}

// ─── Rendering ──────────────────────────────────────────────────────

function render() {
    if (!gameState) return;

    renderHeader();
    renderPlayers();
    renderBoard();
    renderYourHand();
    renderActions();
    renderActionLog();

    if (gameState.phase === "hand_over") {
        renderReview();
    } else if (gameState.phase === "session_over") {
        renderGameOver();
    }
}

function renderHeader() {
    document.getElementById("hand-info").textContent = `Hand #${gameState.hand_number}`;

    const streetNames = {
        preflop: "Pre-flop", flop: "Flop", turn: "Turn",
        river: "River", showdown: "Showdown",
    };
    document.getElementById("street-info").textContent = streetNames[gameState.street] || gameState.street;

    const human = gameState.players.find(p => p.is_human);
    if (human) {
        document.getElementById("stack-display").textContent = `Stack: $${human.stack}`;
    }
}

// ─── Player seats ───────────────────────────────────────────────────

// Seat positions as [left%, top%] around the oval.
// Index 0 = human (bottom center), others spread around.
function getSeatPositions(numPlayers) {
    // Positions for 2-9 players, human always at bottom center
    const layouts = {
        2: [[50, 100], [50, 0]],
        3: [[50, 100], [10, 30], [90, 30]],
        4: [[50, 100], [5, 50], [50, 0], [95, 50]],
        5: [[50, 100], [5, 60], [20, 5], [80, 5], [95, 60]],
        6: [[50, 100], [3, 65], [10, 10], [50, 0], [90, 10], [97, 65]],
        7: [[50, 100], [3, 70], [5, 20], [30, 0], [70, 0], [95, 20], [97, 70]],
        8: [[50, 100], [3, 75], [3, 30], [25, 0], [50, 0], [75, 0], [97, 30], [97, 75]],
        9: [[50, 100], [3, 80], [3, 40], [15, 5], [40, 0], [60, 0], [85, 5], [97, 40], [97, 80]],
    };
    return layouts[numPlayers] || layouts[6];
}

function renderPlayers() {
    const container = document.getElementById("player-seats");
    container.innerHTML = "";

    const positions = getSeatPositions(gameState.players.length);
    const human = gameState.players.find(p => p.is_human);

    // Reorder: human first, then others by position
    const ordered = [human, ...gameState.players.filter(p => !p.is_human)];

    ordered.forEach((player, i) => {
        const [leftPct, topPct] = positions[i];

        const seat = document.createElement("div");
        seat.className = "player-seat";
        seat.style.left = leftPct + "%";
        seat.style.top = topPct + "%";

        let boxClass = "seat-box";
        if (player.is_human) boxClass += " is-human";
        if (!player.is_active) boxClass += " is-folded";
        if (player.is_human && gameState.phase === "waiting_for_action") boxClass += " is-active-turn";

        let statusHtml = "";
        if (!player.is_active) {
            statusHtml = '<div class="seat-status">Folded</div>';
        } else if (player.is_all_in) {
            statusHtml = '<div class="seat-status">All-In</div>';
        }

        // Cards for non-human players
        let cardsHtml = "";
        if (!player.is_human && player.has_cards) {
            if (player.hole_cards) {
                // Showdown — reveal cards
                cardsHtml = `<div class="seat-cards small-card">
                    ${renderCardHtml(player.hole_cards[0])}
                    ${renderCardHtml(player.hole_cards[1])}
                </div>`;
            } else if (player.is_active) {
                cardsHtml = `<div class="seat-cards small-card">
                    <div class="card-back"></div>
                    <div class="card-back"></div>
                </div>`;
            }
        }

        seat.innerHTML = `
            <div class="${boxClass}">
                <div class="seat-name">${player.is_human ? "You" : player.name}
                    <span class="pos-label">${player.position_label}</span>
                </div>
                <div class="seat-stack">$${player.stack}</div>
                ${statusHtml}
                ${cardsHtml}
            </div>
            ${player.current_bet > 0 ? `<div class="seat-bet">$${player.current_bet}</div>` : ""}
        `;

        container.appendChild(seat);
    });
}

// ─── Board ──────────────────────────────────────────────────────────

function renderBoard() {
    const container = document.getElementById("board-cards");
    let html = "";

    for (let i = 0; i < 5; i++) {
        if (i < gameState.board.length) {
            html += '<div class="big-card">' + renderCardHtml(gameState.board[i]) + "</div>";
        } else {
            html += '<div class="big-card"><div class="card-empty"></div></div>';
        }
    }

    container.innerHTML = html;
    document.getElementById("pot-display").textContent = `Pot: $${gameState.pot}`;
}

// ─── Your hand ──────────────────────────────────────────────────────

function renderYourHand() {
    const human = gameState.players.find(p => p.is_human);
    const container = document.getElementById("your-cards");
    const equityEl = document.getElementById("equity-display");

    if (human && human.hole_cards) {
        container.innerHTML = '<div class="big-card">' +
            renderCardHtml(human.hole_cards[0]) + "</div>" +
            '<div class="big-card">' + renderCardHtml(human.hole_cards[1]) + "</div>";
    } else {
        container.innerHTML = "";
    }

    if (gameState.equity !== null && gameState.equity !== undefined && gameState.phase === "waiting_for_action") {
        equityEl.textContent = `Equity: ${gameState.equity}%`;
    } else {
        equityEl.textContent = "";
    }
}

// ─── Actions ────────────────────────────────────────────────────────

function renderActions() {
    const panel = document.getElementById("action-panel");

    if (gameState.phase !== "waiting_for_action") {
        panel.style.display = "none";
        return;
    }

    panel.style.display = "block";

    const va = gameState.valid_actions;
    const ctx = gameState.action_context;

    // Info bar
    document.getElementById("pot-info").textContent = `Pot: $${ctx.pot}`;
    document.getElementById("call-info").textContent = ctx.to_call > 0 ? `To call: $${ctx.to_call}` : "";

    // Buttons
    const btnFold = document.getElementById("btn-fold");
    const btnCheck = document.getElementById("btn-check");
    const btnCall = document.getElementById("btn-call");
    const btnBet = document.getElementById("btn-bet");
    const btnAllin = document.getElementById("btn-allin");
    const raiseControls = document.getElementById("raise-controls");

    btnFold.style.display = va.includes("fold") ? "inline-block" : "none";
    btnFold.disabled = false;

    btnCheck.style.display = va.includes("check") ? "inline-block" : "none";
    btnCheck.disabled = false;

    btnCall.style.display = va.includes("call") ? "inline-block" : "none";
    btnCall.textContent = `Call $${ctx.to_call}`;
    btnCall.disabled = false;

    const canRaise = va.includes("raise") || va.includes("bet");
    raiseControls.style.display = canRaise ? "flex" : "none";
    if (canRaise) {
        const slider = document.getElementById("raise-slider");
        const input = document.getElementById("raise-amount");

        const minVal = va.includes("bet") ? ctx.min_bet : ctx.min_raise_to;
        const maxVal = ctx.max_bet;

        slider.min = minVal;
        slider.max = maxVal;
        slider.value = minVal;
        input.value = minVal;
        input.min = minVal;
        input.max = maxVal;

        btnBet.textContent = va.includes("bet") ? "Bet" : "Raise";
        btnBet.disabled = false;
    }

    btnAllin.style.display = va.includes("all_in") ? "inline-block" : "none";
    const human = gameState.players.find(p => p.is_human);
    btnAllin.textContent = `All-In $${human ? human.stack : 0}`;
    btnAllin.disabled = false;
}

// Keep slider and input in sync
document.getElementById("raise-slider").addEventListener("input", function () {
    document.getElementById("raise-amount").value = this.value;
});
document.getElementById("raise-amount").addEventListener("input", function () {
    document.getElementById("raise-slider").value = this.value;
});

// ─── Action log ─────────────────────────────────────────────────────

function renderActionLog() {
    const container = document.getElementById("log-entries");

    if (gameState.last_actions && gameState.last_actions.length > 0) {
        for (const a of gameState.last_actions) {
            const entry = document.createElement("div");
            entry.className = "log-entry";
            entry.innerHTML = `<span class="log-player">${a.player}</span> ${a.action}`;
            container.appendChild(entry);
        }
        // Auto-scroll to bottom
        container.scrollTop = container.scrollHeight;
    }
}

// ─── Review ─────────────────────────────────────────────────────────

function renderReview() {
    const panel = document.getElementById("review-panel");
    const content = document.getElementById("review-content");

    if (!gameState.review) {
        panel.style.display = "none";
        return;
    }

    const review = gameState.review;
    const panel_action = document.getElementById("action-panel");
    panel_action.style.display = "none";

    // Showdown results
    let showdownHtml = "";
    if (gameState.showdown_results) {
        showdownHtml = '<div class="showdown-results">';
        for (const r of gameState.showdown_results) {
            showdownHtml += `<div class="showdown-winner">
                <span class="winner-name">${r.player}</span> wins $${r.amount}
                ${r.hand_description !== "Everyone folded" ? " with " + r.hand_description : " (everyone folded)"}
            </div>`;
        }
        showdownHtml += "</div>";
    }

    // Result styling
    let resultClass = "even";
    if (review.amount_won > 0) resultClass = "won";
    else if (review.amount_won < 0) resultClass = "lost";

    // Decisions
    let decisionsHtml = "";
    for (const d of review.decisions) {
        const qualityClass = "quality-" + d.quality;
        const qualityLabel = d.quality === "correct" ? "Good" : d.quality === "mistake" ? "Mistake" : "Marginal";

        let detailsHtml = `<div>Position: <span>${d.position}</span></div>`;
        if (d.board && d.board.length > 0) {
            detailsHtml += `<div>Board: ${d.board.map(c => c.display).join(" ")}</div>`;
        }
        detailsHtml += `<div>Pot: <span>$${d.pot_before_action}</span>`;
        if (d.amount_to_call > 0) {
            detailsHtml += ` | To call: <span>$${d.amount_to_call}</span>`;
        }
        detailsHtml += `</div>`;
        detailsHtml += `<div>Equity: <span>${d.equity}%</span>`;
        if (d.pot_odds > 0) {
            detailsHtml += ` | Pot odds: <span>${d.pot_odds}%</span>`;
        }
        detailsHtml += `</div>`;
        detailsHtml += `<div>Action: <span>${d.action.toUpperCase()}</span>`;
        if (d.bet_amount > 0) {
            detailsHtml += ` <span>$${d.bet_amount}</span>`;
        }
        detailsHtml += `</div>`;

        decisionsHtml += `
            <div class="decision-card">
                <div class="decision-header">
                    <span class="decision-street">${d.street}</span>
                    <span class="decision-quality ${qualityClass}">${qualityLabel}</span>
                </div>
                <div class="decision-details">${detailsHtml}</div>
            </div>
        `;
    }

    // Lessons
    let lessonsHtml = "";
    if (review.lessons && review.lessons.length > 0) {
        lessonsHtml = `<div class="review-lessons"><h3>Key Takeaways</h3><ul>`;
        for (const lesson of review.lessons) {
            lessonsHtml += `<li>${lesson}</li>`;
        }
        lessonsHtml += `</ul></div>`;
    }

    // Your cards for review
    const yourCardsStr = review.hole_cards.map(c => c.display).join(" ");
    const boardStr = review.final_board.map(c => c.display).join(" ");

    content.innerHTML = `
        <div class="review-header">
            <h2>Hand #${review.hand_number} Review</h2>
            <div style="color: #8899aa; font-size: 13px; margin-top: 4px;">
                Your hand: ${yourCardsStr} | Board: ${boardStr || "N/A"}
            </div>
        </div>
        ${showdownHtml}
        <div class="review-result ${resultClass}">${review.result}</div>
        ${decisionsHtml}
        ${lessonsHtml}
    `;

    panel.style.display = "block";
}

// ─── Game Over ──────────────────────────────────────────────────────

async function renderGameOver() {
    const container = document.getElementById("game-over-content");
    document.getElementById("action-panel").style.display = "none";

    const stats = await api("stats");
    const human = gameState.players.find(p => p.is_human);
    const netResult = stats.net_result;
    const netClass = netResult >= 0 ? "positive" : "negative";
    const netStr = netResult >= 0 ? `+$${netResult}` : `-$${Math.abs(netResult)}`;

    // Also render the review if available
    if (gameState.review) {
        renderReview();
        document.getElementById("next-hand-btn").style.display = "none";
    }

    container.innerHTML = `
        <h2>Game Over</h2>
        <p>${human && human.stack <= 0 ? "You ran out of chips!" : "All opponents eliminated!"}</p>
        <br>
        <div class="stat-row"><span class="stat-label">Hands Played</span><span class="stat-value">${stats.hands_played}</span></div>
        <div class="stat-row"><span class="stat-label">Decisions</span><span class="stat-value">${stats.total_decisions}</span></div>
        <div class="stat-row"><span class="stat-label">Correct</span><span class="stat-value">${stats.correct_pct.toFixed(1)}%</span></div>
        <div class="stat-row"><span class="stat-label">Mistakes</span><span class="stat-value">${stats.mistake_pct.toFixed(1)}%</span></div>
        <div class="stat-row"><span class="stat-label">Net Result</span><span class="stat-value ${netClass}">${netStr}</span></div>
    `;

    document.getElementById("game-over").style.display = "block";
}

// ─── Card rendering ─────────────────────────────────────────────────

const SUIT_SYMBOLS = { h: "\u2665", d: "\u2666", c: "\u2663", s: "\u2660" };
const RANK_DISPLAY = {
    14: "A", 13: "K", 12: "Q", 11: "J", 10: "10",
    9: "9", 8: "8", 7: "7", 6: "6", 5: "5", 4: "4", 3: "3", 2: "2",
};

function renderCardHtml(card) {
    const isRed = card.suit === "h" || card.suit === "d";
    const colorClass = isRed ? "red" : "black";
    return `<div class="card ${colorClass}">
        <div class="card-rank">${RANK_DISPLAY[card.rank]}</div>
        <div class="card-suit">${SUIT_SYMBOLS[card.suit]}</div>
    </div>`;
}
