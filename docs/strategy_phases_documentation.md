# 📊 Intraday Options Trading Strategy: Phase Documentation

This document provides a comprehensive, low-level technical explanation of the four execution phases implemented in the `intraday_options_algo.py` script. It serves as the master rulebook for the algorithmic logic.

---

## Phase 1: Morning Setup (9:15 AM)
**Objective:** Determine if the market environment is safe for trend-following intraday trades before the actual trading window opens.

**Algorithmic Rules:**
1.  **Time Trigger:** Exactly 09:15:00 AM.
2.  **VIX Verification:** Fetch the live India VIX value.
    *   **Condition:** VIX must be `> 18`.
    *   *Reasoning:* A VIX above 18 indicates high premium expansion and volatility, which is required for explosive intraday option moves.
3.  **Event Day Check:** Ensure today is not a scheduled Expiry Day (to avoid theta decay wipeouts) or a major macro event day (like RBI policy).
4.  **Action:** If all conditions are met, prime the script to wait for the 9:30 AM candle close. If conditions fail, halt execution for the rest of the day.

---

## Phase 2: Signal Generation (9:30 AM)
**Objective:** Identify high-probability breakouts using Price, Volume, and Trend Strength.

**Algorithmic Rules:**
1.  **Time Trigger:** Exactly 09:30:00 AM.
2.  **Data Fetch:** Retrieve the first 15-minute candle data (09:15 - 09:30) for the underlying index (Nifty/BankNifty).
3.  **Condition 1 (Price Breakout):** 
    *   The 9:30 AM close must break the previous day's high or a predefined resistance level.
4.  **Condition 2 (Volume Confirmation):** 
    *   Calculate the 5-day moving average of volume for that specific 15-minute time slot.
    *   *Rule:* Current 15-min Volume `> (1.5 * 5-Day Average Volume)`.
5.  **Condition 3 (Trend Strength - ADX):** 
    *   Calculate the 14-period ADX using `pandas-ta`.
    *   *Rule:* ADX(14) must be `> 25`. This confirms a strong directional trend, avoiding sideways chop.
6.  **Action:** If ALL three conditions are `True`, generate a `BUY` signal and immediately proceed to Phase 3.

---

## Phase 3: Order Execution & Risk Sizing
**Objective:** Mathematically determine the exact number of lots to buy based on the current Option ATR (Average True Range) to maintain a strict maximum Rupee risk per trade.

**Algorithmic Rules:**
1.  **Target Instrument:** Identify the ATM (At-The-Money) Call or Put option.
2.  **Volatility Measurement (ATR):**
    *   Fetch the 5-period ATR of the ATM Option price.
3.  **Risk Calculation:**
    *   `Risk Per Unit` = `0.75 * ATR`.
    *   `Maximum Allowed Risk` = Pre-defined Rupee amount (e.g., ₹5,000).
    *   `Calculated Quantity` = `Maximum Allowed Risk / Risk Per Unit`.
    *   *Note:* The quantity must be rounded down to the nearest valid lot size (e.g., multiples of 25 for Nifty, 15 for BankNifty).
4.  **Execution:** Place a Market `BUY` order for the calculated quantity.
5.  **Level Mapping:** Record the exact `Execution Price`.
    *   Set `Target` = `Execution Price + (1.5 * ATR)`.
    *   Set `Stop Loss` = `Execution Price - (0.75 * ATR)`.

---

## Phase 4: Live Trade Management
**Objective:** Continuously monitor the open position to lock in profits, execute trailing stop losses, or cut losses forcefully.

**Algorithmic Rules:**
1.  **Trigger:** Continuous loop running every 1 second while a position is open.
2.  **Condition A (Target Hit):** 
    *   If `Live Price >= Target Price` AND the position is fully open.
    *   *Action:* Sell exactly **50%** of the quantity at Market.
    *   *Action:* Immediately modify the Stop Loss for the remaining 50% to the initial `Execution Price` (Trailing SL to breakeven).
3.  **Condition B (Stop Loss Hit):** 
    *   If `Live Price <= Stop Loss Price`.
    *   *Action:* Sell **100%** of the remaining quantity at Market. Close the trade entirely.
4.  **Condition C (EOD Time Limit):** 
    *   If Time reaches `03:15:00 PM` and any quantity is still open.
    *   *Action:* Auto-Square off all remaining quantities at Market.
5.  **Action:** Once the trade is closed via Condition B or C, halt the script for the day and send a final Trade Summary via Telegram.
