"""
Virtual Portfolio Module: Pola N Baku
Mengelola akun virtual (saldo, equity, margin), pending order OCO, expired rule, dan eksekusi posisi.
Mencerminkan kondisi akun Live VT Markets tanpa risiko deposit riil.
"""

import csv
import json
import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any
from config import DATA_DIR, REPORTS_DIR, INSTRUMENT_SPECS, BROKER_PROFILES

class VirtualPortfolio:
    def __init__(self, profile_name: str = "vt_markets_cent", symbol: str = "XAUUSD"):
        self.profile = BROKER_PROFILES.get(profile_name, BROKER_PROFILES["vt_markets_cent"])
        self.symbol = symbol
        self.spec = INSTRUMENT_SPECS.get(symbol, INSTRUMENT_SPECS["XAUUSD"])
        
        self.balance = float(self.profile["initial_balance"])
        self.initial_balance = self.balance
        self.equity = self.balance
        self.margin_used = 0.0
        self.free_margin = self.balance
        
        self.pending_orders: List[Dict[str, Any]] = []
        self.open_positions: List[Dict[str, Any]] = []
        self.closed_trades: List[Dict[str, Any]] = []
        
        self.trades_csv = DATA_DIR / f"trades_{self.symbol.lower()}.csv"
        self._init_csv_log()

    def _init_csv_log(self):
        if not self.trades_csv.exists():
            with open(self.trades_csv, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow([
                    "trade_id", "open_time", "close_time", "symbol", "side",
                    "lot", "entry_p", "exit_p", "sl", "tp", "slippage",
                    "spread_pts", "commission", "pnl", "r_mult", "exit_reason", "balance"
                ])

    def place_order(
        self,
        side: str,              # 'BUY' atau 'SELL'
        trigger_p: float,
        sl_p: float,
        tp_p: float,
        pair_id: Optional[str] = None,
        bar_idx: int = 0,
        bar_time: str = ""
    ) -> str:
        """Menempatkan Pending Stop Order (Buy Stop / Sell Stop)."""
        order_id = str(uuid.uuid4())[:8]
        order = {
            "order_id": order_id,
            "pair_id": pair_id or order_id,
            "symbol": self.symbol,
            "side": side,
            "order_type": f"{side}_STOP",
            "trigger_p": trigger_p,
            "sl_p": sl_p,
            "tp_p": tp_p,
            "lot_size": self.profile["default_lot"],
            "bar_idx": bar_idx,
            "bar_time": bar_time,
            "created_at": datetime.now().isoformat()
        }
        self.pending_orders.append(order)
        return order_id

    def cancel_order(self, order_id: str, reason: str = "EXPIRED") -> None:
        """Batalkan pending order tertentu."""
        self.pending_orders = [o for o in self.pending_orders if o["order_id"] != order_id]

    def cancel_pair_orders(self, pair_id: str, except_order_id: Optional[str] = None) -> None:
        """OCO (One Cancels the Other): Batalkan pasangan order jika salah satu terisi."""
        self.pending_orders = [
            o for o in self.pending_orders 
            if o["pair_id"] != pair_id or o["order_id"] == except_order_id
        ]

    def check_expired_rules(self, current_bar_idx: int, new_swing_detected: bool = False) -> List[str]:
        """
        SOP LANGKAH 4: EXPIRED RULE 🛡️
        1. Jika terbentuk swing baru yang lebih sempit sebelum order kena -> CANCEL DETIK ITU JUGA.
        2. Jika umur order sudah melewati batas candle (default 15 bars) -> CANCEL.
        """
        cancelled_ids = []
        keep_orders = []
        max_bars = self.profile.get("expired_bars", 15)

        for o in self.pending_orders:
            age = current_bar_idx - o["bar_idx"]
            if new_swing_detected:
                cancelled_ids.append((o["order_id"], f"NEW_SWING_FORMED (Age {age} bars)"))
            elif age >= max_bars:
                cancelled_ids.append((o["order_id"], f"TIMEOUT_MAX_{max_bars}_BARS"))
            else:
                keep_orders.append(o)

        self.pending_orders = keep_orders
        return cancelled_ids

    def process_tick(
        self,
        bid: float,
        ask: float,
        spread_price: float,
        slippage: float,
        commission: float,
        tick_time: str
    ) -> Dict[str, Any]:
        """
        Memproses setiap tick realtime dari MT5:
        1. Cek eksekusi pending orders (Buy Stop di Ask, Sell Stop di Bid).
        2. Terapkan OCO jika salah satu order terisi.
        3. Cek TP / SL untuk posisi terbuka.
        4. Update floating PnL & Equity.
        """
        events = {"filled": [], "closed": []}
        
        # 1. Cek Pending Orders
        remaining_pending = []
        for o in self.pending_orders:
            filled = False
            fill_price = 0.0

            if o["side"] == "BUY" and ask >= o["trigger_p"]:
                # Buy Stop terisi di ASK + Slippage
                fill_price = ask + slippage
                filled = True
            elif o["side"] == "SELL" and bid <= o["trigger_p"]:
                # Sell Stop terisi di BID - Slippage
                fill_price = bid - slippage
                filled = True

            if filled:
                pos_id = str(uuid.uuid4())[:8]
                # Hitung target 1.5R resmi dari selisih risiko entry ke SL
                risk_dist = abs(fill_price - o["sl_p"])
                position = {
                    "pos_id": pos_id,
                    "order_id": o["order_id"],
                    "symbol": self.symbol,
                    "side": o["side"],
                    "lot_size": o["lot_size"],
                    "entry_p": fill_price,
                    "sl_p": o["sl_p"],
                    "tp_p": o["tp_p"],
                    "risk_dist": risk_dist,
                    "slippage": slippage,
                    "spread": spread_price,
                    "commission": commission,
                    "open_time": tick_time or datetime.now().strftime("%Y.%m.%d %H:%M:%S")
                }
                self.open_positions.append(position)
                events["filled"].append(position)
                
                # OCO: Batalkan pasangan straddle-nya jika ada
                if o.get("pair_id"):
                    self.cancel_pair_orders(o["pair_id"], except_order_id=o["order_id"])
            else:
                remaining_pending.append(o)

        self.pending_orders = remaining_pending

        # 2. Cek Open Positions (Hit SL / TP)
        remaining_positions = []
        total_floating_pnl = 0.0

        for p in self.open_positions:
            is_closed = False
            exit_price = 0.0
            exit_reason = ""
            mult = self.spec["contract_size"] * p["lot_size"]

            if p["side"] == "BUY":
                if bid <= p["sl_p"]:
                    exit_price = p["sl_p"] - slippage
                    exit_reason = "SL"
                    is_closed = True
                elif bid >= p["tp_p"]:
                    exit_price = p["tp_p"]
                    exit_reason = "TP"
                    is_closed = True
                else:
                    floating = (bid - p["entry_p"]) * mult - p["commission"]
                    total_floating_pnl += floating
            elif p["side"] == "SELL":
                if ask >= p["sl_p"]:
                    exit_price = p["sl_p"] + slippage
                    exit_reason = "SL"
                    is_closed = True
                elif ask <= p["tp_p"]:
                    exit_price = p["tp_p"]
                    exit_reason = "TP"
                    is_closed = True
                else:
                    floating = (p["entry_p"] - ask) * mult - p["commission"]
                    total_floating_pnl += floating

            if is_closed:
                # Hitung Realized PnL & R-multiple
                if p["side"] == "BUY":
                    pnl = (exit_price - p["entry_p"]) * mult - p["commission"]
                else:
                    pnl = (p["entry_p"] - exit_price) * mult - p["commission"]

                r_mult = 1.5 if exit_reason == "TP" else -1.0
                self.balance += pnl
                
                closed_record = {
                    "trade_id": p["pos_id"],
                    "open_time": p["open_time"],
                    "close_time": tick_time or datetime.now().strftime("%Y.%m.%d %H:%M:%S"),
                    "symbol": self.symbol,
                    "side": p["side"],
                    "lot": p["lot_size"],
                    "entry_p": p["entry_p"],
                    "exit_p": exit_price,
                    "sl": p["sl_p"],
                    "tp": p["tp_p"],
                    "slippage": p["slippage"],
                    "spread_pts": round(spread_price / self.spec["point"]),
                    "commission": p["commission"],
                    "pnl": round(pnl, 2),
                    "r_mult": r_mult,
                    "exit_reason": exit_reason,
                    "balance": round(self.balance, 2)
                }
                self.closed_trades.append(closed_record)
                events["closed"].append(closed_record)
                self._log_trade_to_csv(closed_record)
            else:
                remaining_positions.append(p)

        self.open_positions = remaining_positions
        self.equity = self.balance + total_floating_pnl
        self.free_margin = self.equity - self.margin_used

        return events

    def _log_trade_to_csv(self, t: Dict[str, Any]):
        with open(self.trades_csv, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow([
                t["trade_id"], t["open_time"], t["close_time"], t["symbol"], t["side"],
                t["lot"], f"{t['entry_p']:.2f}", f"{t['exit_p']:.2f}",
                f"{t['sl']:.2f}", f"{t['tp']:.2f}", f"{t['slippage']:.3f}",
                t["spread_pts"], f"{t['commission']:.2f}", f"{t['pnl']:.2f}",
                t["r_mult"], t["exit_reason"], f"{t['balance']:.2f}"
            ])

    def get_summary_stats(self) -> Dict[str, Any]:
        """Statistik performa portofolio lengkap."""
        total_trades = len(self.closed_trades)
        wins = [t for t in self.closed_trades if t["pnl"] > 0]
        losses = [t for t in self.closed_trades if t["pnl"] <= 0]
        
        win_count = len(wins)
        loss_count = len(losses)
        win_rate = (win_count / total_trades * 100) if total_trades > 0 else 0.0

        total_profit = sum(t["pnl"] for t in wins)
        total_loss = abs(sum(t["pnl"] for t in losses))
        profit_factor = (total_profit / total_loss) if total_loss > 0 else (99.0 if total_profit > 0 else 1.0)
        net_pnl = self.balance - self.initial_balance
        total_r = sum(t["r_mult"] for t in self.closed_trades)

        return {
            "symbol": self.symbol,
            "profile": self.profile["title"],
            "currency": self.profile["currency"],
            "initial_balance": self.initial_balance,
            "balance": self.balance,
            "equity": self.equity,
            "net_pnl": net_pnl,
            "total_r": total_r,
            "total_trades": total_trades,
            "wins": win_count,
            "losses": loss_count,
            "win_rate": win_rate,
            "profit_factor": profit_factor,
            "active_pending": len(self.pending_orders),
            "open_positions": len(self.open_positions)
        }
