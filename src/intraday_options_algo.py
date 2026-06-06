import os
import time
import datetime
import logging
import requests
import pandas as pd
# import pandas_ta as ta
from dotenv import load_dotenv
import schedule

# ==========================================
# 1. SETUP & CONFIGURATION
# ==========================================
# Load API keys from .env file (Security Best Practice)
ENV_PATH = os.path.join(os.path.dirname(__file__), '..', '.env')
load_dotenv(dotenv_path=ENV_PATH)

LOG_PATH = os.path.join(os.path.dirname(__file__), '..', 'logs', 'algo_trading.log')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    handlers=[
        logging.FileHandler(LOG_PATH),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

ENVIRONMENT = os.getenv("ENVIRONMENT", "PAPER_TRADE")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

# ==========================================
# 2. TELEGRAM ALERTS (Phase 1 Paper Trading)
# ==========================================
def send_telegram_alert(message: str):
    """Sends a trade alert or system status to your phone via Telegram."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.warning(f"[TELEGRAM NOT CONFIGURED] {message}")
        return
    
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}
    try:
        requests.post(url, json=payload, timeout=5)
        logger.info(f"[TELEGRAM SENT]: {message}")
    except Exception as e:
        logger.error(f"Failed to send Telegram message: {e}")

# ==========================================
# 3. BROKER INTERFACE (Mocked for Phase 1)
# ==========================================
class BrokerClient:
    """
    A generic interface for the Broker API. 
    (Will be replaced by Zerodha/Upstox specific SDK logic later)
    """
    def __init__(self):
        self.api_key = os.getenv("BROKER_API_KEY")
        # In a real scenario, login logic and WebSocket connection happens here.
        logger.info("BrokerClient Initialized.")

    def get_vix(self) -> float:
        # Placeholder: Fetch live India VIX
        return 19.5 # Simulating a valid environment

    def fetch_15m_candles(self, symbol: str) -> pd.DataFrame:
        """Fetches historical 15-minute data required for ADX and ATR calculation."""
        # Placeholder: returning dummy data structure
        logger.info(f"Fetching 15m data for {symbol}...")
        df = pd.DataFrame({
            'high': [100, 105, 102, 108, 110],
            'low': [98, 99, 100, 105, 107],
            'close': [99, 104, 101, 107, 109],
            'volume': [1000, 1500, 1200, 3000, 4500]
        })
        return df
        
    def get_live_price(self, symbol: str) -> float:
        return 109.0

    def place_order(self, symbol: str, qty: int, order_type: str, price: float = 0.0):
        action = "BOUGHT" if order_type == "BUY" else "SOLD"
        msg = f"🚨 <b>{action} {qty} qty of {symbol}</b> @ {price if price else 'MARKET'}"
        
        if ENVIRONMENT == "PAPER_TRADE":
            send_telegram_alert(f"[PAPER TRADE] {msg}")
        else:
            # REAL BROKER EXECUTION LOGIC GOES HERE
            send_telegram_alert(f"[LIVE TRADE] {msg}")
            
        return True

# ==========================================
# 4. TRADING STRATEGY LOGIC
# ==========================================
class TradingStrategy:
    def __init__(self, broker: BrokerClient):
        self.broker = broker
        self.is_in_trade = False
        self.current_symbol = None
        self.entry_price = 0.0
        self.qty = 0
        self.atr_value = 0.0
        
        self.target_price = 0.0
        self.sl_price = 0.0
        self.half_qty_sold = False

    def morning_setup(self):
        logger.info("Phase 1: Morning Setup (9:15 AM)")
        vix = self.broker.get_vix()
        if vix > 18:
            logger.info(f"VIX is {vix}. Environment valid. Waiting for 9:30 AM signals.")
        else:
            logger.warning(f"VIX is {vix} (Too Low). Halting trading for the day.")

    def run_signal_generation(self):
        logger.info("Phase 2: Signal Generation (9:30 AM)")
        if self.is_in_trade:
            return

        df = self.broker.fetch_15m_candles("NIFTY_ATM_CE")
        
        # Calculate Indicators using pandas_ta
        # df.ta.adx(length=14, append=True)
        # df.ta.atr(length=5, append=True)
        
        # Simulate current values
        current_vol = df['volume'].iloc[-1]
        avg_vol = df['volume'].mean()
        current_adx = 28.0 # Simulated
        current_atr = 15.0 # Simulated
        
        # Strategy Conditions
        breakout_valid = True # Simulated price logic
        vol_valid = current_vol > (1.5 * avg_vol)
        adx_valid = current_adx > 25
        
        if breakout_valid and vol_valid and adx_valid:
            logger.info("🔥 All Signals Valid! Executing Trade...")
            self.execute_trade("NIFTY_ATM_CE", current_atr)
        else:
            logger.info("Signals not aligned. No trade.")

    def execute_trade(self, symbol: str, atr: float):
        logger.info("Phase 3: Execution")
        self.current_symbol = symbol
        self.atr_value = atr
        self.entry_price = self.broker.get_live_price(symbol)
        
        # ATR-Based Risk Sizing: Higher ATR = Lower Qty
        max_risk = int(os.getenv("MAX_RISK_PER_TRADE_RS", 5000))
        risk_per_unit = atr * 0.75
        calculated_qty = int(max_risk / risk_per_unit)
        self.qty = calculated_qty if calculated_qty > 0 else 25 # Default 1 lot Nifty

        # Execute
        self.broker.place_order(self.current_symbol, self.qty, "BUY")
        
        self.target_price = self.entry_price + (1.5 * self.atr_value)
        self.sl_price = self.entry_price - (0.75 * self.atr_value)
        self.is_in_trade = True
        self.half_qty_sold = False
        
        send_telegram_alert(f"🎯 Target Set: {self.target_price} | 🛡️ SL Set: {self.sl_price}")

    def manage_live_trade(self):
        if not self.is_in_trade:
            return

        current_time = datetime.datetime.now().time()
        live_price = self.broker.get_live_price(self.current_symbol)
        
        # Condition A: Target Hit
        if live_price >= self.target_price and not self.half_qty_sold:
            sell_qty = self.qty // 2
            self.broker.place_order(self.current_symbol, sell_qty, "SELL", live_price)
            self.sl_price = self.entry_price # Trail SL to cost
            self.half_qty_sold = True
            send_telegram_alert("🎯 Target Hit! 50% Sold. SL trailed to entry cost.")
            
        # Condition B: Stop Loss Hit
        elif live_price <= self.sl_price:
            remaining_qty = self.qty // 2 if self.half_qty_sold else self.qty
            self.broker.place_order(self.current_symbol, remaining_qty, "SELL", live_price)
            self.is_in_trade = False
            send_telegram_alert("🛡️ Stop Loss Hit! Position closed.")

        # Condition C: 3:15 PM Square Off
        elif current_time.hour == 15 and current_time.minute >= 15:
            remaining_qty = self.qty // 2 if self.half_qty_sold else self.qty
            self.broker.place_order(self.current_symbol, remaining_qty, "SELL", live_price)
            self.is_in_trade = False
            send_telegram_alert("⏰ 3:15 PM EOD Auto Square Off executed.")

# ==========================================
# 5. SCHEDULER & MAIN LOOP
# ==========================================
def main():
    send_telegram_alert("🟢 Trading Bot Started successfully.")
    
    broker = BrokerClient()
    algo = TradingStrategy(broker)

    # Schedule standard daily tasks
    schedule.every().day.at("09:15").do(algo.morning_setup)
    schedule.every().day.at("09:30").do(algo.run_signal_generation)
    
    # === FORCED TEST RUN FOR DEMONSTRATION ===
    logger.info("--- INITIATING INSTANT TEST RUN ---")
    algo.morning_setup()
    time.sleep(2)
    algo.run_signal_generation()
    # =========================================
    
    logger.info("Scheduler running. Waiting for market events...")

    while True:
        schedule.run_pending()
        
        # If in a trade, constantly monitor prices for SL/Targets
        if algo.is_in_trade:
            algo.manage_live_trade()
            time.sleep(1) # Monitor every 1 second
        else:
            time.sleep(10) # Idle tick rate

if __name__ == "__main__":
    main()
