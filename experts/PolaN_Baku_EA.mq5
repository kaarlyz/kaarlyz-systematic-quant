//+------------------------------------------------------------------+
//|                                              PolaN_Baku_EA.mq5   |
//|         Pola N Baku + Expired Rule — Engine M1 Agresif (k=2)     |
//|         100% Selaras Blueprint SOP & Riset Kuantitatif Python    |
//|         RR 1:1.5 · Single Position · OCO Robust · Anti-Repaint   |
//+------------------------------------------------------------------+
#property copyright "Hermes Quant Lab"
#property version   "2.00"
#property strict

#include <Trade\Trade.mqh>

CTrade trade;

//===================== INPUT PARAMETER =====================
input group  "=== Strategi Inti ==="
input int    InpSwingK           = 2;     // Swing lookback k (2 = agresif M1)
input double InpTargetRR         = 1.5;   // Target Risk:Reward (1.5)
input bool   InpAutoDetectPair   = true;  // Otomatis kalibrasi Span & Buffer per pair

input group  "=== Pengaturan Manual Span & Buffer (Jika Auto=False) ==="
input double InpMinSpanPrice     = 1.0;   // Span minimum (harga/points)
input double InpMaxSpanPrice     = 25.0;  // Span maksimum (harga/points)
input double InpBufferPrice      = 0.20;  // Buffer trigger di luar atap/lantai

input group  "=== Mode Eksekusi ==="
input bool   InpAllowStraddle    = true;  // Izinkan straddle di tengah kotak (35% - 65%)
input bool   InpAllowSingleZone  = true;  // Izinkan single order di pinggir (>65% / <35%)

input group  "=== Manajemen Risiko ==="
input double InpRiskPercent      = 1.0;   // Risiko per trade (% balance)
input int    InpMagic            = 20261111; // Magic number identitas EA
input int    InpMaxDailyLossTrades = 3;   // Max SL beruntun per hari (guard harian)

input group  "=== Filter Waktu ==="
input bool   InpUseHourFilter    = false; // Aktifkan filter jam (False = 24h identik backtest Python)
input int    InpStartHour        = 7;     // Jam mulai trade (server time)
input int    InpEndHour          = 23;    // Jam akhir trade (server time)
input bool   InpBlockRollover    = true;  // Blokir jam rollover spread lebar (23:00 - 01:00)

input group  "=== Expired Rule (SOP Baku) ==="
input int    InpExpiryBars       = 15;    // Batas umur pending order (12-15 bars)
input bool   InpCancelOnNewSwing = true;  // Batalkan order jika swing baru terbentuk

//===================== STATE =====================
double   g_atap              = 0;         // Swing High (hb)
double   g_lantai            = 0;         // Swing Low (lc)
datetime g_atapTime          = 0;
datetime g_lantaiTime        = 0;
datetime g_lastBoxHighTime   = 0;         // Kunci kotak: 1 konfirmasi swing = 1 setup (identik Python)
datetime g_lastBoxLowTime    = 0;
datetime g_orderPlacedTime   = 0;
int      g_orderBar          = -1;
bool     g_hasBox            = false;
int      g_consecLoss        = 0;
int      g_lastDay           = -1;
string   g_lastReason        = "";

//===================== UTILITAS INSTRUMEN =====================
double Pts() { return SymbolInfoDouble(_Symbol, SYMBOL_POINT); }

double GetMinSpan()
{
   if(!InpAutoDetectPair) return InpMinSpanPrice;
   string s = _Symbol;
   if(StringFind(s, "XAU") >= 0 || StringFind(s, "GOLD") >= 0) return 1.0;
   if(StringFind(s, "NAS") >= 0 || StringFind(s, "NQ") >= 0 || StringFind(s, "USTEC") >= 0) return 10.0;
   if(StringFind(s, "BTC") >= 0) return 30.0;
   return InpMinSpanPrice;
}

double GetMaxSpan()
{
   if(!InpAutoDetectPair) return InpMaxSpanPrice;
   string s = _Symbol;
   if(StringFind(s, "XAU") >= 0 || StringFind(s, "GOLD") >= 0) return 25.0;
   if(StringFind(s, "NAS") >= 0 || StringFind(s, "NQ") >= 0 || StringFind(s, "USTEC") >= 0) return 150.0;
   if(StringFind(s, "BTC") >= 0) return 500.0;
   return InpMaxSpanPrice;
}

double GetBuffer()
{
   if(!InpAutoDetectPair) return InpBufferPrice;
   string s = _Symbol;
   if(StringFind(s, "XAU") >= 0 || StringFind(s, "GOLD") >= 0) return 0.20;
   if(StringFind(s, "NAS") >= 0 || StringFind(s, "NQ") >= 0 || StringFind(s, "USTEC") >= 0) return 1.0;
   if(StringFind(s, "BTC") >= 0) return 5.0;
   return InpBufferPrice;
}

bool HourOK()
{
   if(!InpUseHourFilter) return true;
   MqlDateTime t; TimeToStruct(TimeCurrent(), t);
   if(InpBlockRollover && (t.hour >= 23 || t.hour < 1)) return false; // Jam rollover
   if(t.hour >= InpStartHour && t.hour < InpEndHour) return true;
   return false;
}

double CalcLot(double slDistancePrice)
{
   double riskMoney = AccountInfoDouble(ACCOUNT_BALANCE) * InpRiskPercent / 100.0;
   double tickVal   = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double tickSize  = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tickSize <= 0 || tickVal <= 0 || slDistancePrice <= 0) return 0.01;
   
   double slPoints = slDistancePrice / Pts();
   double pointVal = tickVal * (Pts() / tickSize);
   if(pointVal <= 0 || slPoints <= 0) return 0.01;

   double lot = riskMoney / (slPoints * pointVal);
   double minLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double step   = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   lot = MathFloor(lot / step) * step;
   if(lot < minLot) lot = minLot;
   if(lot > maxLot) lot = maxLot;
   return lot;
}

bool HasOpenPosition()
{
   for(int i = PositionsTotal()-1; i >= 0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket > 0 && PositionGetInteger(POSITION_MAGIC) == InpMagic
         && PositionGetString(POSITION_SYMBOL) == _Symbol) return true;
   }
   return false;
}

bool HasPendingOrder()
{
   for(int i = OrdersTotal()-1; i >= 0; i--)
   {
      ulong ticket = OrderGetTicket(i);
      if(ticket > 0 && OrderGetInteger(ORDER_MAGIC) == InpMagic
         && OrderGetString(ORDER_SYMBOL) == _Symbol) return true;
   }
   return false;
}

void DeleteMyPendings(string reason)
{
   for(int i = OrdersTotal()-1; i >= 0; i--)
   {
      ulong ticket = OrderGetTicket(i);
      if(ticket > 0 && OrderGetInteger(ORDER_MAGIC) == InpMagic
         && OrderGetString(ORDER_SYMBOL) == _Symbol)
      {
         if(trade.OrderDelete(ticket))
         {
            g_lastReason = reason;
            Print("[EXPIRED RULE] Pending dihapus: ", reason, " (Ticket: ", ticket, ")");
         }
      }
   }
}

//===================== OCO ROBUST (ONE CANCELS THE OTHER) =====================
// Menghapus pending order lawan detik itu juga saat salah satu posisi aktif
void CheckOCO()
{
   if(HasOpenPosition())
   {
      for(int i = OrdersTotal()-1; i >= 0; i--)
      {
         ulong ticket = OrderGetTicket(i);
         if(ticket > 0 && OrderGetInteger(ORDER_MAGIC) == InpMagic
            && OrderGetString(ORDER_SYMBOL) == _Symbol)
         {
            trade.OrderDelete(ticket);
            g_lastReason = "OCO: Posisi terisi, pending pasangan dibatalkan";
            Print("[OCO RULE] Posisi aktif terbuka. Pending lawan ", ticket, " dibatalkan.");
         }
      }
   }
}

//===================== DETEKSI FRAKTAL ANTI-REPAINT =====================
// Dihitung murni pada candle yang SUDAH TERTUTUP (Closed Bars)
// Bar 0 = live bar, Bar 1 = latest closed bar.
// Candidate = Bar (1 + k). Dikelilingi closed bars [1, 2k + 1]. 100% konsisten.
void UpdateSwings()
{
   int k = InpSwingK;
   int bars = Bars(_Symbol, PERIOD_CURRENT);
   if(bars < 2 * k + 10) return;

   int cand = 1 + k; // Index candle yang diuji (misal k=2 => bar 3)
   double hi = iHigh(_Symbol, PERIOD_CURRENT, cand);
   double lo = iLow(_Symbol, PERIOD_CURRENT, cand);
   bool isHigh = true, isLow = true;

   for(int j = 1; j <= 2 * k + 1; j++)
   {
      if(j == cand) continue;
      if(iHigh(_Symbol, PERIOD_CURRENT, j) >= hi) isHigh = false;
      if(iLow(_Symbol, PERIOD_CURRENT, j)  <= lo) isLow  = false;
   }

   datetime t = iTime(_Symbol, PERIOD_CURRENT, cand);

   if(isHigh && t > g_atapTime)
   {
      g_atap = hi; g_atapTime = t;
      // EXPIRED RULE: Swing baru terbentuk => batalkan pending lama
      if(InpCancelOnNewSwing && HasPendingOrder() && !HasOpenPosition())
         DeleteMyPendings("Swing High baru terbentuk");
   }
   if(isLow && t > g_lantaiTime)
   {
      g_lantai = lo; g_lantaiTime = t;
      if(InpCancelOnNewSwing && HasPendingOrder() && !HasOpenPosition())
         DeleteMyPendings("Swing Low baru terbentuk");
   }

   if(g_atap > 0 && g_lantai > 0 && g_atap > g_lantai) g_hasBox = true;
}

//===================== MANAJEMEN LOSS HARIAN =====================
void TrackDailyLosses()
{
   MqlDateTime t; TimeToStruct(TimeCurrent(), t);
   if(t.day != g_lastDay) { g_lastDay = t.day; g_consecLoss = 0; }

   static datetime lastDealTime = 0;
   if(HistorySelect(lastDealTime, TimeCurrent()))
   {
      int deals = HistoryDealsTotal();
      for(int i = 0; i < deals; i++)
      {
         ulong tk = HistoryDealGetTicket(i);
         if(tk > 0 && HistoryDealGetInteger(tk, DEAL_MAGIC) == InpMagic
            && HistoryDealGetString(tk, DEAL_SYMBOL) == _Symbol
            && HistoryDealGetInteger(tk, DEAL_ENTRY) == DEAL_ENTRY_OUT)
         {
            double pnl = HistoryDealGetDouble(tk, DEAL_PROFIT);
            if(pnl < 0) g_consecLoss++;
            else if(pnl > 0) g_consecLoss = 0;
            lastDealTime = (datetime)HistoryDealGetInteger(tk, DEAL_TIME);
         }
      }
   }
}

//===================== EKSEKUSI ORDER POLA N BAKU =====================
void TryPlaceOrder()
{
   if(!g_hasBox) return;
   if(HasOpenPosition() || HasPendingOrder()) return; // Aturan Single Trade
   if(!HourOK()) return;

   // 1 Konfirmasi Box = Tepat 1 Kali Percobaan Setup (persis: i == max(idx_h, idx_l) + swing_k di Python)
   if(g_atapTime == g_lastBoxHighTime && g_lantaiTime == g_lastBoxLowTime) return;

   if(g_consecLoss >= InpMaxDailyLossTrades)
   {
      Comment("PAUSE HARIAN: ", g_consecLoss, " SL beruntun tercapai. Libur s/d besok.");
      return;
   }

   double span = g_atap - g_lantai;
   if(span < GetMinSpan() || span > GetMaxSpan()) return;

   double close_ = iClose(_Symbol, PERIOD_CURRENT, 1);
   double rel = (close_ - g_lantai) / span; // Posisi harga relatif dalam kotak
   if(rel <= 0.0 || rel >= 1.0) return;

   double buf = GetBuffer();
   double slDist = span + (2.0 * buf);
   double lot = CalcLot(slDist);
   if(lot <= 0) return;

   // Tandai bahwa box swing ini sudah dievaluasi untuk setup order
   g_lastBoxHighTime = g_atapTime;
   g_lastBoxLowTime  = g_lantaiTime;

   // Klasifikasi Zona SOP:
   bool buyZone  = (rel > 0.65);
   bool sellZone = (rel < 0.35);

   if(buyZone && InpAllowSingleZone)
   {
      double entry = g_atap + buf;
      double sl    = g_lantai - buf;
      double tp    = entry + (entry - sl) * InpTargetRR;
      if(trade.BuyStop(lot, entry, _Symbol, sl, tp, ORDER_TIME_GTC, 0, "PolaN BUY"))
      {
         g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
         g_orderPlacedTime = TimeCurrent();
         g_lastReason = "Buy Stop terpasang (>65%)";
         Print("[ORDER] BUY STOP @", entry, " SL:", sl, " TP:", tp, " Lot:", lot);
      }
   }
   else if(sellZone && InpAllowSingleZone)
   {
      double entry = g_lantai - buf;
      double sl    = g_atap + buf;
      double tp    = entry - (sl - entry) * InpTargetRR;
      if(trade.SellStop(lot, entry, _Symbol, sl, tp, ORDER_TIME_GTC, 0, "PolaN SELL"))
      {
         g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
         g_orderPlacedTime = TimeCurrent();
         g_lastReason = "Sell Stop terpasang (<35%)";
         Print("[ORDER] SELL STOP @", entry, " SL:", sl, " TP:", tp, " Lot:", lot);
      }
   }
   else if(InpAllowStraddle)
   {
      // Zona Tengah (35% - 65%): Pasang Straddle (Buy Stop & Sell Stop)
      double eB = g_atap + buf, slB = g_lantai - buf;
      double tpB = eB + (eB - slB) * InpTargetRR;

      double eS = g_lantai - buf, slS = g_atap + buf;
      double tpS = eS - (slS - eS) * InpTargetRR;

      bool okB = trade.BuyStop(lot, eB, _Symbol, slB, tpB, ORDER_TIME_GTC, 0, "PolaN Straddle B");
      bool okS = trade.SellStop(lot, eS, _Symbol, slS, tpS, ORDER_TIME_GTC, 0, "PolaN Straddle S");

      if(okB || okS)
      {
         g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
         g_orderPlacedTime = TimeCurrent();
         g_lastReason = "Straddle tengah terpasang (35%-65%)";
         Print("[ORDER] STRADDLE terpasang di tengah kotak (rel=", DoubleToString(rel, 2), ")");
      }
   }
}

//===================== EXPIRY ORDER UMUR (EXPIRED RULE) =====================
void CheckExpiry()
{
   if(HasOpenPosition()) return; // Posisi aktif tidak boleh di-expire
   if(!HasPendingOrder()) return;

   int barsNow = Bars(_Symbol, PERIOD_CURRENT);
   if(g_orderBar > 0 && (barsNow - g_orderBar) >= InpExpiryBars)
   {
      DeleteMyPendings("Batas umur order habis (" + IntegerToString(InpExpiryBars) + " bars)");
      g_orderBar = -1;
   }
}

//===================== SIKLUS EVENT UTAMA =====================
int OnInit()
{
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(20);
   Print("[PolaN EA v2.0] Aktif di ", _Symbol, " | k=", InpSwingK, " RR=1:", InpTargetRR,
         " | MinSpan=", GetMinSpan(), " MaxSpan=", GetMaxSpan(), " Buf=", GetBuffer());
   return INIT_SUCCEEDED;
}

void OnTick()
{
   CheckOCO();         // 1. Prioritas OCO: Segera hapus pending lawan jika 1 posisi aktif
   UpdateSwings();     // 2. Evaluasi swing pada closed bars & terapkan cancel rule
   TrackDailyLosses(); // 3. Hitung batasan loss harian
   CheckExpiry();      // 4. Batalkan order jika melewati batas 15 bars
   TryPlaceOrder();    // 5. Pasang order sesuai zona

   // Dashboard on-chart informatif
   string boxInfo = g_hasBox
      ? StringFormat("ATAP: %s  LANTAI: %s  SPAN: %.2f (%.0f pts)",
            DoubleToString(g_atap, _Digits), DoubleToString(g_lantai, _Digits),
            (g_atap - g_lantai), (g_atap - g_lantai)/Pts())
      : "Menunggu pembentukan kotak Pola N...";

   Comment("=== POLA N BAKU EA v2.0 (100% BLUEPRINT ALIGNED) ===\n",
      boxInfo,
      "\nStatus Jam Trade : ", HourOK() ? "AKTIF (OK)" : "NON-AKTIF (Filter Jam)",
      "\nLoss Harian      : ", g_consecLoss, "/", InpMaxDailyLossTrades,
      "\nMin / Max Span   : ", DoubleToString(GetMinSpan(), 2), " / ", DoubleToString(GetMaxSpan(), 2),
      "\nBuffer Trigger   : ", DoubleToString(GetBuffer(), 2),
      "\nStatus Terakhir  : ", g_lastReason == "" ? "Siaga / Mencari Setup" : g_lastReason);
}

void OnDeinit(const int reason)
{
   Comment("");
   Print("[PolaN EA v2.0] Dinonaktifkan. Reason: ", reason);
}
//+------------------------------------------------------------------+
