import datetime
import json
import os
import random
import time

import pandas as pd
import streamlit as st

STATE_FILE = "dashboard_state.json"

st.set_page_config(
    page_title="AI Gold Trading Bot - Dashboard",
    page_icon="🪙",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
        .stApp {
            background: #05070a;
            color: #e0e6ed;
        }
        .kpi-card {
            background: rgba(16, 20, 30, 0.85);
            border: 1px solid rgba(255, 255, 255, 0.08);
            border-radius: 14px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.75rem;
        }
        .kpi-label {
            font-size: 0.78rem;
            color: #8892b0;
            letter-spacing: 0.05em;
            text-transform: uppercase;
        }
        .kpi-value {
            font-size: 1.75rem;
            font-weight: 700;
            color: #ffffff;
            margin-top: 0.25rem;
        }
        .badge {
            display: inline-block;
            padding: 4px 10px;
            border-radius: 6px;
            font-size: 0.8rem;
            font-weight: 600;
            margin-right: 8px;
        }
        .bullish {
            background: rgba(0, 255, 136, 0.16);
            color: #00ff88;
            border: 1px solid rgba(0, 255, 136, 0.45);
        }
        .bearish {
            background: rgba(255, 62, 62, 0.16);
            color: #ff3e3e;
            border: 1px solid rgba(255, 62, 62, 0.45);
        }
        .neutral {
            background: rgba(255, 255, 255, 0.08);
            color: #e0e6ed;
            border: 1px solid rgba(255, 255, 255, 0.2);
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def init_sim_state():
    if "sim_price" not in st.session_state:
        base_price = 2650.00
        st.session_state.sim_price = base_price
        st.session_state.sim_balance = 10000.00
        st.session_state.sim_prices = [
            round(base_price + random.uniform(-2.0, 2.0), 2) for _ in range(40)
        ]
        st.session_state.sim_ticket = 104200
        st.session_state.sim_positions = []
        st.session_state.sim_history = [
            {"ticket": 104197, "type": "BUY", "volume": 0.10, "profit": 42.50},
            {"ticket": 104198, "type": "SELL", "volume": 0.10, "profit": -18.20},
            {"ticket": 104199, "type": "BUY", "volume": 0.10, "profit": 65.80},
        ]


def step_simulation():
    init_sim_state()
    delta = random.uniform(-1.8, 1.85)
    bid = round(st.session_state.sim_price + delta, 2)
    ask = round(bid + 0.25, 2)
    st.session_state.sim_price = bid
    st.session_state.sim_prices.append(bid)
    if len(st.session_state.sim_prices) > 60:
        st.session_state.sim_prices = st.session_state.sim_prices[-60:]

    recent = st.session_state.sim_prices
    sma_fast = sum(recent[-5:]) / min(len(recent), 5)
    sma_slow = sum(recent[-15:]) / min(len(recent), 15)
    d1_trend = "BULLISH" if bid >= recent[0] else "BEARISH"
    h1_trend = "BULLISH" if sma_fast >= sma_slow else "BEARISH"
    m15_trend = "BULLISH" if delta >= 0 else "BEARISH"

    rsi_m15 = round(min(max(50 + (sma_fast - sma_slow) * 8, 18), 84), 1)
    rsi_h1 = round(min(max(50 + (bid - recent[0]) * 3, 22), 80), 1)
    atr = round(max(abs(recent[-1] - recent[max(0, len(recent) - 10)]) * 0.6, 1.25), 3)

    if d1_trend == "BULLISH" and h1_trend == "BULLISH":
        signal = "BUY"
    elif d1_trend == "BEARISH" and h1_trend == "BEARISH":
        signal = "SELL"
    else:
        signal = "HOLD"

    conf = 0
    if d1_trend == ("BULLISH" if signal == "BUY" else "BEARISH"):
        conf += 40
    if h1_trend == ("BULLISH" if signal == "BUY" else "BEARISH"):
        conf += 30
    if m15_trend == ("BULLISH" if signal == "BUY" else "BEARISH"):
        conf += 20
    if abs(rsi_m15 - 50) > 10:
        conf += 10
    if signal == "HOLD":
        conf = 0

    # Paper-trade management
    for pos in list(st.session_state.sim_positions):
        diff = (bid - pos["price_open"]) if pos["type"] == "BUY" else (pos["price_open"] - ask)
        pos["profit"] = round(diff * 100 * pos["volume"], 2)
        if (signal != "HOLD" and signal != pos["type"]) or abs(pos["profit"]) >= 80:
            st.session_state.sim_balance = round(st.session_state.sim_balance + pos["profit"], 2)
            st.session_state.sim_history.insert(
                0,
                {
                    "ticket": pos["ticket"],
                    "type": pos["type"],
                    "volume": pos["volume"],
                    "profit": pos["profit"],
                },
            )
            st.session_state.sim_history = st.session_state.sim_history[:20]
            st.session_state.sim_positions.remove(pos)

    if len(st.session_state.sim_positions) == 0 and signal in ("BUY", "SELL"):
        st.session_state.sim_ticket += 1
        entry = ask if signal == "BUY" else bid
        st.session_state.sim_positions.append(
            {
                "ticket": st.session_state.sim_ticket,
                "type": signal,
                "volume": 0.10,
                "profit": 0.00,
                "price_open": entry,
            }
        )

    floating_pnl = sum(p["profit"] for p in st.session_state.sim_positions)
    equity = round(st.session_state.sim_balance + floating_pnl, 2)
    used_margin = 265.00 * len(st.session_state.sim_positions)
    margin_free = round(equity - used_margin, 2)
    margin_level = round((equity / used_margin) * 100, 2) if used_margin > 0 else 0.00

    return {
        "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "price": f"{bid:.2f}/{ask:.2f}",
        "signal": signal,
        "signal_prob": conf,
        "open_count": len(st.session_state.sim_positions),
        "d1_trend": d1_trend,
        "h1_trend": h1_trend,
        "m15_trend": m15_trend,
        "rsi": rsi_m15,
        "h1_rsi": rsi_h1,
        "atr": atr,
        "balance": st.session_state.sim_balance,
        "equity": equity,
        "margin_free": margin_free,
        "margin_level": margin_level,
        "login": "DEMO-SIM",
        "name": "Simulated Paper Account (XAUUSD)",
        "news_paused": False,
        "positions": st.session_state.sim_positions,
        "history": st.session_state.sim_history,
        "prices": st.session_state.sim_prices,
    }


def load_live_state():
    if not os.path.exists(STATE_FILE):
        return None
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return None


def trend_badge(label: str, trend: str) -> str:
    cls = "bullish" if trend == "BULLISH" else ("bearish" if trend == "BEARISH" else "neutral")
    return f'<span class="badge {cls}">{label}: {trend}</span>'


# Sidebar controls
st.sidebar.title("Bot Controls")
has_live_file = os.path.exists(STATE_FILE)
default_mode = 0 if has_live_file else 1
mode = st.sidebar.radio(
    "Data Source",
    ["Live MT5 State (dashboard_state.json)", "Simulated Paper Mode"],
    index=default_mode,
)

is_sim = mode == "Simulated Paper Mode"
if not is_sim and not has_live_file:
    st.sidebar.warning("`dashboard_state.json` not found. Switch to Simulated Paper Mode or run `main.py` on Windows.")

auto_refresh = st.sidebar.checkbox("Auto-refresh", value=False)
refresh_sec = st.sidebar.slider("Refresh interval (s)", 1, 10, 2)
if is_sim and st.sidebar.button("Simulate Next Tick", use_container_width=True):
    st.session_state["last_sim_data"] = step_simulation()

# Fetch data
if is_sim:
    if "last_sim_data" not in st.session_state or auto_refresh:
        st.session_state["last_sim_data"] = step_simulation()
    data = st.session_state["last_sim_data"]
else:
    data = load_live_state()

# Header
head_left, head_right = st.columns([3, 1])
with head_left:
    st.markdown("# AI Gold Trading **Bot**")
with head_right:
    if data:
        st.caption(f"Last Sync: {data.get('timestamp', '-')}")
    else:
        st.caption("Syncing...")

if is_sim:
    st.info("Running in **Simulated Paper Mode** (no live MT5 connection). Native `MetaTrader5` execution requires Windows.")

if not data:
    st.warning("Waiting for `dashboard_state.json` from `main.py`...")
    st.stop()

# Account Overview
st.subheader("Account Overview")
st.caption(f"Account: **{data.get('login', 'N/A')}** | {data.get('name', 'Unknown')}")
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Balance</div><div class="kpi-value">${data.get("balance", 0):,.2f}</div></div>',
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Equity</div><div class="kpi-value">${data.get("equity", 0):,.2f}</div></div>',
        unsafe_allow_html=True,
    )
with c3:
    st.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Free Margin</div><div class="kpi-value">${data.get("margin_free", 0):,.2f}</div></div>',
        unsafe_allow_html=True,
    )
with c4:
    st.markdown(
        f'<div class="kpi-card"><div class="kpi-label">Margin Level</div><div class="kpi-value">{data.get("margin_level", 0):,.2f}%</div></div>',
        unsafe_allow_html=True,
    )

# Technicals & Signal Confidence
left_col, right_col = st.columns([3, 1])
with left_col:
    st.subheader("Market Technicals (XAUUSD)")
    t1, t2, t3 = st.columns(3)
    bid_price = str(data.get("price", "0.00")).split("/")[0]
    with t1:
        st.markdown(
            f'<div class="kpi-card"><div class="kpi-label">Price Action (Bid)</div>'
            f'<div class="kpi-value">{bid_price}</div>'
            f'<div class="kpi-label" style="margin-top:6px;">ATR (1H): {data.get("atr", 0):.3f}</div></div>',
            unsafe_allow_html=True,
        )
    with t2:
        badges = (
            trend_badge("D1", data.get("d1_trend", "N/A"))
            + trend_badge("H1", data.get("h1_trend", "N/A"))
            + trend_badge("M15", data.get("m15_trend", "N/A"))
        )
        st.markdown(
            f'<div class="kpi-card"><div class="kpi-label">Trend Heatmap</div>'
            f'<div style="margin-top:12px;">{badges}</div></div>',
            unsafe_allow_html=True,
        )
    with t3:
        st.markdown(
            f'<div class="kpi-card"><div class="kpi-label">Momentum (RSI)</div>'
            f'<div style="display:flex;justify-content:space-between;margin-top:8px;">'
            f'<div><div class="kpi-label">1H</div><div style="font-size:1.4rem;font-weight:700;">{data.get("h1_rsi", 0)}</div></div>'
            f'<div><div class="kpi-label">15M</div><div style="font-size:1.4rem;font-weight:700;">{data.get("rsi", 0)}</div></div>'
            f'</div></div>',
            unsafe_allow_html=True,
        )

    prices = data.get("prices")
    if prices:
        st.line_chart(pd.DataFrame({"XAUUSD Bid": prices}), height=220)

with right_col:
    st.subheader("Signal Confidence")
    signal = data.get("signal", "HOLD")
    prob = int(data.get("signal_prob", 0))
    sig_color = "#00ff88" if signal == "BUY" else ("#ff3e3e" if signal == "SELL" else "#e0e6ed")
    st.markdown(
        f'<div class="kpi-card" style="text-align:center;padding:2rem 1rem;">'
        f'<div class="kpi-label">Current Signal</div>'
        f'<div style="font-size:2.8rem;font-weight:800;color:{sig_color};margin:0.5rem 0;">{signal}</div>'
        f'<div style="font-size:1.4rem;font-weight:600;">{prob}%</div>'
        f'</div>',
        unsafe_allow_html=True,
    )
    st.progress(min(max(prob, 0), 100) / 100)
    if data.get("news_paused"):
        st.warning("News filter active — trading paused")
    else:
        st.caption("News filter: clear")

# Positions & History
pos_col, hist_col = st.columns(2)
with pos_col:
    st.subheader("Open Positions")
    positions = data.get("positions", [])
    if positions:
        st.dataframe(pd.DataFrame(positions), use_container_width=True, hide_index=True)
    else:
        st.caption("No open positions.")

with hist_col:
    st.subheader("Closed Trades")
    history = data.get("history", [])
    if history:
        st.dataframe(pd.DataFrame(history), use_container_width=True, hide_index=True)
    else:
        st.caption("No closed trades yet.")

# Capabilities section
st.divider()
st.subheader("Bot Intelligence & Capabilities")
b1, b2, b3, b4 = st.columns(4)
with b1:
    st.markdown("**Capabilities**\n- 200ms tick cycle\n- Direct MT5 hooks (Windows)\n- Dynamic equity risk scaling\n- Multi-timeframe confluence")
with b2:
    st.markdown("**Core Strategies**\n- Trend following (D1/H1)\n- Auto-breakeven & trailing stop\n- Partial profit scaling\n- Responsive signal flipping")
with b3:
    st.markdown("**Safety Characteristics**\n- 2% daily loss limit\n- Spread filter\n- High-impact USD news filter\n- Local-only credentials")
with b4:
    st.markdown("**Key Advantages**\n- Emotionless execution\n- 24/5 monitoring\n- Low overhead\n- Async Python architecture")

if auto_refresh:
    time.sleep(refresh_sec)
    st.rerun()
