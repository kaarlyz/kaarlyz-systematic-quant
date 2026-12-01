//+------------------------------------------------------------------+
//|                                       KAFX_PolaN_Pro70_Test.mq5  |
//|        KAFX Pola N - Blueprint Pro70 Data-Engineered Edition     |
//+------------------------------------------------------------------+
#property copyright "KAFX Quantitative Lab"
#property version   "8.00"
#property strict

#include <Trade\Trade.mqh>
#include <Trade\PositionInfo.mqh>
#include <Trade\OrderInfo.mqh>

CTrade         trade;
CPositionInfo  posInfo;
COrderInfo     orderInfo;

enum ENUM_ENGINE_MODE
{
   MODE_LOCK_DAN_TRAIL     = 0,
   MODE_SOP_BAKU_TARGET_RR = 1
};

input group  "=== 0. AUTO-DETECTION BLUEPRINT ==="
input bool             InpAutoDetect        = false;

input group  "=== 1. MODE & LOT ==="
input ENUM_ENGINE_MODE InpEngineMode        = MODE_SOP_BAKU_TARGET_RR;
input double           InpFixedLot          = 0.10;
input double           InpKursIDR           = 18000.0;
input bool             InpSingleTrade       = true;
input int              InpMaxOpenPositions  = 1;

input group  "=== 2. RISK, BE LOCK & TRAILING ==="
input double           InpTargetRR          = 1.2;
input bool             InpBlueprintBE_Trail = true;
input double           InpBP_BETriggerR     = 0.5;
input double           InpBP_BELockR        = 0.1;
input double           InpBP_TrailStartR    = 0.0;     // 0=mulai trail di BETriggerR, >0=Delayed Trail start
input double           InpBP_TrailDistR     = 0.25;

input group  "=== 3. STRATEGI POLA N KOTAK ==="
input int              InpSwingK            = 3;
input double           InpMinSpanUSD        = 25.0;
input double           InpMaxSpanUSD        = 80.0;
input double           InpBufferUSD         = 2.0;
input bool             InpBufOnEntry        = true;
input double           InpSLBufferExtra     = 0.0;

input group  "=== 4. PRO70 QUALITY FILTERS (DATA-ENGINEERED) ==="
input bool             InpAllowStraddle     = true;
input bool             InpStraddleOnly      = false;   // Hanya ambil Koil Tengah (35%-65%)
input int              InpTrendFilter       = 0;       // 0=Off, 1=TF EMA, 2=H1 EMA, 3=M15 EMA, 4=M15+H1 EMA
input bool             InpM1CloseConfirm    = false;   // Tunggu M1 Close tembus + Body filter
input double           InpMinBreakBody      = 0.35;    // Min rasio body/range M1 saat breakout
input double           InpMaxChaseFrac      = 0.50;    // Max kejaran entry (% dari span kotak)
input int              InpExpiryBars        = 15;
input bool             InpCancelNewSwing    = true;

input group  "=== 5. FILTER JAM BURSA & SPREAD ==="
input bool             InpUseHourFilter     = true;
input bool             InpBlockRollover     = true;
input int              InpStartHourUTC      = 11;
input int              InpEndHourUTC        = 14;
input int              InpMaxSpreadPoints   = 500;
input int              InpMagic             = 20261127;

// Global calibration
double   g_calcMinSpan     = 25.0;
double   g_calcMaxSpan     = 80.0;
double   g_calcBuffer      = 2.0;
int      g_calcK           = 3;

double   g_atap            = 0.0;
double   g_lantai          = 0.0;
datetime g_atapTime        = 0;
datetime g_lantaiTime      = 0;
datetime g_lastBoxHighTime = 0;
datetime g_lastBoxLowTime  = 0;
int      g_orderBar        = -1;
bool     g_hasBox          = false;

// Virtual pending state (for InpM1CloseConfirm)
bool     g_vpBuy           = false;
bool     g_vpSell          = false;
double   g_vpBuyTrig       = 0.0;
double   g_vpBuySL         = 0.0;
double   g_vpSellTrig      = 0.0;
double   g_vpSellSL        = 0.0;
double   g_vpSpan          = 0.0;
datetime g_lastM1BarTime   = 0;
int      g_prevPosCount    = 0;

// Trend EMA handles
int      g_hTF_Fast        = INVALID_HANDLE;
int      g_hTF_Slow        = INVALID_HANDLE;
int      g_hM15_Fast       = INVALID_HANDLE;
int      g_hM15_Slow       = INVALID_HANDLE;
int      g_hH1_Fast        = INVALID_HANDLE;
int      g_hH1_Slow        = INVALID_HANDLE;

void CalibrateBlueprint()
{
   if(!InpAutoDetect)
   {
      g_calcMinSpan = InpMinSpanUSD;
      g_calcMaxSpan = InpMaxSpanUSD;
      g_calcBuffer  = InpBufferUSD;
      g_calcK       = InpSwingK;
      return;
   }
   string sym = _Symbol;
   StringToUpper(sym);
   bool isGold   = (StringFind(sym, "XAU") >= 0 || StringFind(sym, "GOLD") >= 0);
   bool isNasdaq = (StringFind(sym, "NAS") >= 0 || StringFind(sym, "US100") >= 0 || StringFind(sym, "NDX") >= 0 || StringFind(sym, "USTEC") >= 0);
   ENUM_TIMEFRAMES p = Period();
   if(isGold)
   {
      if(p == PERIOD_M15)      { g_calcMinSpan = 4.0; g_calcMaxSpan = 32.0; g_calcBuffer = 0.50; g_calcK = 3; }
      else if(p == PERIOD_M30) { g_calcMinSpan = 8.0; g_calcMaxSpan = 50.0; g_calcBuffer = 0.50; g_calcK = 3; }
      else                     { g_calcMinSpan = 2.0; g_calcMaxSpan = 25.0; g_calcBuffer = 0.35; g_calcK = 2; }
   }
   else if(isNasdaq)
   {
      if(p == PERIOD_M15)      { g_calcMinSpan = 25.0; g_calcMaxSpan = 80.0; g_calcBuffer = 2.0; g_calcK = 3; }
      else if(p == PERIOD_M5)  { g_calcMinSpan = 15.0; g_calcMaxSpan = 60.0; g_calcBuffer = 1.5; g_calcK = 2; }
      else                     { g_calcMinSpan = 8.0;  g_calcMaxSpan = 35.0; g_calcBuffer = 1.0; g_calcK = 2; }
   }
   else
   {
      g_calcMinSpan = InpMinSpanUSD; g_calcMaxSpan = InpMaxSpanUSD; g_calcBuffer = InpBufferUSD; g_calcK = InpSwingK;
   }
}

double NormPrice(double price)
{
   double tickSize = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   if(tickSize > 0.0)
      price = MathRound(price / tickSize) * tickSize;
   return NormalizeDouble(price, _Digits);
}

double NormLot(double lot)
{
   double minLot  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN);
   double maxLot  = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX);
   double stepLot = SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP);
   if(stepLot > 0.0) lot = MathRound(lot / stepLot) * stepLot;
   if(lot < minLot) lot = minLot;
   if(lot > maxLot && maxLot > 0.0) lot = maxLot;
   return NormalizeDouble(lot, 2);
}

int CountOpenPositions()
{
   int cnt = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
      if(posInfo.SelectByIndex(i) && posInfo.Magic() == InpMagic && posInfo.Symbol() == _Symbol)
         cnt++;
   return cnt;
}

bool HasOpenPosition()
{
   return (CountOpenPositions() > 0);
}

bool HasPendingOrder()
{
   if(g_vpBuy || g_vpSell) return true;
   for(int i = OrdersTotal() - 1; i >= 0; i--)
      if(orderInfo.SelectByIndex(i) && orderInfo.Magic() == InpMagic && orderInfo.Symbol() == _Symbol)
         return true;
   return false;
}

void DeleteMyPendings(string reason)
{
   g_vpBuy  = false;
   g_vpSell = false;
   bool allDeleted = true;
   for(int i = OrdersTotal() - 1; i >= 0; i--)
   {
      if(orderInfo.SelectByIndex(i) && orderInfo.Magic() == InpMagic && orderInfo.Symbol() == _Symbol)
      {
         if(!trade.OrderDelete(orderInfo.Ticket())) allDeleted = false;
      }
   }
   if(allDeleted) g_orderBar = -1;
}

void CheckOCO()
{
   int maxPos = InpSingleTrade ? 1 : MathMax(1, InpMaxOpenPositions);
   int curPos = CountOpenPositions();
   if(((curPos > g_prevPosCount) || (maxPos == 1 && curPos > 0)) && HasPendingOrder())
      DeleteMyPendings("OCO");
   g_prevPosCount = curPos;
}

bool IsTimeAllowed()
{
   MqlDateTime dt;
   TimeToStruct(TimeCurrent(), dt);
   if(InpBlockRollover && (dt.hour >= 21 && dt.hour < 23))
      return false;
   if(!InpUseHourFilter) return true;
   if(InpStartHourUTC <= InpEndHourUTC)
      return (dt.hour >= InpStartHourUTC && dt.hour <= InpEndHourUTC);
   return (dt.hour >= InpStartHourUTC || dt.hour <= InpEndHourUTC);
}

bool IsTrendAligned(int side)
{
   if(InpTrendFilter == 0) return true;
   double f[1], s[1];
   if(InpTrendFilter == 1)
   {
      if(CopyBuffer(g_hTF_Fast, 0, 1, 1, f) != 1 || CopyBuffer(g_hTF_Slow, 0, 1, 1, s) != 1) return false;
      double c1 = iClose(_Symbol, PERIOD_CURRENT, 1);
      return (side == 1) ? (f[0] > s[0] && c1 > s[0]) : (f[0] < s[0] && c1 < s[0]);
   }
   if(InpTrendFilter == 2)
   {
      if(CopyBuffer(g_hH1_Fast, 0, 1, 1, f) != 1 || CopyBuffer(g_hH1_Slow, 0, 1, 1, s) != 1) return false;
      double h1c = iClose(_Symbol, PERIOD_H1, 1);
      return (side == 1) ? (f[0] > s[0] && h1c > f[0]) : (f[0] < s[0] && h1c < f[0]);
   }
   if(InpTrendFilter == 3)
   {
      if(CopyBuffer(g_hM15_Fast, 0, 1, 1, f) != 1 || CopyBuffer(g_hM15_Slow, 0, 1, 1, s) != 1) return false;
      double m15c = iClose(_Symbol, PERIOD_M15, 1);
      return (side == 1) ? (f[0] > s[0] && m15c > f[0]) : (f[0] < s[0] && m15c < f[0]);
   }
   if(InpTrendFilter == 4)
   {
      double mf[1], ms[1], hf[1], hs[1];
      if(CopyBuffer(g_hM15_Fast, 0, 1, 1, mf) != 1 || CopyBuffer(g_hM15_Slow, 0, 1, 1, ms) != 1) return false;
      if(CopyBuffer(g_hH1_Fast,  0, 1, 1, hf) != 1 || CopyBuffer(g_hH1_Slow,  0, 1, 1, hs) != 1) return false;
      double m15c = iClose(_Symbol, PERIOD_M15, 1);
      double h1c  = iClose(_Symbol, PERIOD_H1, 1);
      if(side == 1)
         return (mf[0] > ms[0] && m15c > mf[0] && hf[0] > hs[0] && h1c > hf[0]);
      else
         return (mf[0] < ms[0] && m15c < mf[0] && hf[0] < hs[0] && h1c < hf[0]);
   }
   return true;
}

void UpdateSwings()
{
   CalibrateBlueprint();
   int k = g_calcK;
   int bars = Bars(_Symbol, PERIOD_CURRENT);
   if(bars < 2 * k + 10) return;

   int cand = 1 + k;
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
      if(InpCancelNewSwing && HasPendingOrder() && !HasOpenPosition()) DeleteMyPendings("NewSH");
   }
   if(isLow && t > g_lantaiTime)
   {
      g_lantai = lo; g_lantaiTime = t;
      if(InpCancelNewSwing && HasPendingOrder() && !HasOpenPosition()) DeleteMyPendings("NewSL");
   }
   if(g_atap > 0 && g_lantai > 0 && g_atap > g_lantai) g_hasBox = true;
}

void CheckM1CloseEntry()
{
   int maxPos = InpSingleTrade ? 1 : MathMax(1, InpMaxOpenPositions);
   if(!InpM1CloseConfirm || (!g_vpBuy && !g_vpSell) || CountOpenPositions() >= maxPos) return;
   datetime m1t = iTime(_Symbol, PERIOD_M1, 0);
   if(m1t == g_lastM1BarTime) return;
   g_lastM1BarTime = m1t;

   double o1 = iOpen(_Symbol, PERIOD_M1, 1);
   double h1 = iHigh(_Symbol, PERIOD_M1, 1);
   double l1 = iLow(_Symbol, PERIOD_M1, 1);
   double c1 = iClose(_Symbol, PERIOD_M1, 1);
   double rng = MathMax(1e-9, h1 - l1);

   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double spr = MathMax(0.0, ask - bid);
   double lot = NormLot(InpFixedLot);

   if(g_vpBuy && (c1 + spr) > g_vpBuyTrig && (c1 - g_vpBuyTrig) <= InpMaxChaseFrac * g_vpSpan)
   {
      double bodyRatio = (c1 - o1) / rng;
      if(bodyRatio >= InpMinBreakBody && IsTrendAligned(1))
      {
         double risk = ask - g_vpBuySL;
         if(risk > 0.0)
         {
            double tp = NormPrice(ask + risk * InpTargetRR);
            if(trade.Buy(lot, _Symbol, ask, NormPrice(g_vpBuySL), tp, "Pro70 M1Close Buy"))
               DeleteMyPendings("Filled");
         }
         return;
      }
   }

   if(g_vpSell && c1 < g_vpSellTrig && (g_vpSellTrig - c1) <= InpMaxChaseFrac * g_vpSpan)
   {
      double bodyRatio = (o1 - c1) / rng;
      if(bodyRatio >= InpMinBreakBody && IsTrendAligned(-1))
      {
         double risk = g_vpSellSL - bid;
         if(risk > 0.0)
         {
            double tp = NormPrice(bid - risk * InpTargetRR);
            if(trade.Sell(lot, _Symbol, bid, NormPrice(g_vpSellSL), tp, "Pro70 M1Close Sell"))
               DeleteMyPendings("Filled");
         }
         return;
      }
   }
}

void TryPlaceOrder()
{
   if(!g_hasBox) return;
   int maxPos = InpSingleTrade ? 1 : MathMax(1, InpMaxOpenPositions);
   if(CountOpenPositions() >= maxPos || HasPendingOrder()) return;
   if(!IsTimeAllowed()) return;

   long curSpread = SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   if(curSpread > InpMaxSpreadPoints) return;

   if(g_atapTime == g_lastBoxHighTime && g_lantaiTime == g_lastBoxLowTime) return;

   CalibrateBlueprint();
   double span = g_atap - g_lantai;
   if(span < g_calcMinSpan || span > g_calcMaxSpan) return;

   double close1 = iClose(_Symbol, PERIOD_CURRENT, 1);
   double rel = (close1 - g_lantai) / span;
   if(rel <= 0.0 || rel >= 1.0) return;

   g_lastBoxHighTime = g_atapTime;
   g_lastBoxLowTime  = g_lantaiTime;

   double buf = g_calcBuffer;
   double entryBuf = InpBufOnEntry ? buf : 0.0;
   double slBuf    = buf + InpSLBufferExtra;
   double lot = NormLot(InpFixedLot);

   bool buyZone  = (!InpStraddleOnly) && (rel > 0.65);
   bool sellZone = (!InpStraddleOnly) && (rel < 0.35);
   bool midZone  = (rel >= 0.35 && rel <= 0.65);

   if(InpM1CloseConfirm)
   {
      g_lastM1BarTime = iTime(_Symbol, PERIOD_M1, 0);
      g_vpSpan = span;
      if(buyZone && IsTrendAligned(1))
      {
         g_vpBuy = true; g_vpBuyTrig = NormPrice(g_atap + entryBuf); g_vpBuySL = NormPrice(g_lantai - slBuf);
         g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
      }
      else if(sellZone && IsTrendAligned(-1))
      {
         g_vpSell = true; g_vpSellTrig = NormPrice(g_lantai - entryBuf); g_vpSellSL = NormPrice(g_atap + slBuf);
         g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
      }
      else if(midZone && InpAllowStraddle)
      {
         bool okB = IsTrendAligned(1);
         bool okS = IsTrendAligned(-1);
         if(okB) { g_vpBuy = true; g_vpBuyTrig = NormPrice(g_atap + entryBuf); g_vpBuySL = NormPrice(g_lantai - slBuf); }
         if(okS) { g_vpSell = true; g_vpSellTrig = NormPrice(g_lantai - entryBuf); g_vpSellSL = NormPrice(g_atap + slBuf); }
         if(okB || okS) g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
      }
      return;
   }

   if(buyZone && IsTrendAligned(1))
   {
      double entry = NormPrice(g_atap + entryBuf);
      double sl    = NormPrice(g_lantai - slBuf);
      double risk  = entry - sl;
      double tp    = NormPrice(entry + (risk * InpTargetRR));
      if(trade.BuyStop(lot, entry, _Symbol, sl, tp, ORDER_TIME_GTC, 0, "Pro70 Buy"))
         g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
   }
   else if(sellZone && IsTrendAligned(-1))
   {
      double entry = NormPrice(g_lantai - entryBuf);
      double sl    = NormPrice(g_atap + slBuf);
      double risk  = sl - entry;
      double tp    = NormPrice(entry - (risk * InpTargetRR));
      if(trade.SellStop(lot, entry, _Symbol, sl, tp, ORDER_TIME_GTC, 0, "Pro70 Sell"))
         g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
   }
   else if(midZone && InpAllowStraddle)
   {
      bool okPlaced = false;
      if(IsTrendAligned(1))
      {
         double eB = NormPrice(g_atap + entryBuf);
         double slB = NormPrice(g_lantai - slBuf);
         double tpB = NormPrice(eB + ((eB - slB) * InpTargetRR));
         if(trade.BuyStop(lot, eB, _Symbol, slB, tpB, ORDER_TIME_GTC, 0, "Pro70 Strad B")) okPlaced = true;
      }
      if(IsTrendAligned(-1))
      {
         double eS = NormPrice(g_lantai - entryBuf);
         double slS = NormPrice(g_atap + slBuf);
         double tpS = NormPrice(eS - ((slS - eS) * InpTargetRR));
         if(trade.SellStop(lot, eS, _Symbol, slS, tpS, ORDER_TIME_GTC, 0, "Pro70 Strad S")) okPlaced = true;
      }
      if(okPlaced) g_orderBar = Bars(_Symbol, PERIOD_CURRENT);
   }
}

void ManageActivePositions()
{
   if(!InpBlueprintBE_Trail || InpTargetRR <= 0.0) return;

   double stopLevel = SymbolInfoInteger(_Symbol, SYMBOL_TRADE_STOPS_LEVEL) * _Point;
   double tickSize  = MathMax(_Point, SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE));

   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      if(posInfo.SelectByIndex(i) && posInfo.Magic() == InpMagic && posInfo.Symbol() == _Symbol)
      {
         ulong ticket     = posInfo.Ticket();
         double openPrice = posInfo.PriceOpen();
         double curPrice  = posInfo.PriceCurrent();
         double curSL     = posInfo.StopLoss();
         double curTP     = posInfo.TakeProfit();
         if(curTP <= 0.0) continue;

         double riskDist = MathAbs(curTP - openPrice) / InpTargetRR;
         if(riskDist <= 0.0) continue;
         double minStep = MathMax(tickSize, riskDist * 0.05);
         ENUM_POSITION_TYPE type = posInfo.PositionType();

         double trStart = (InpBP_TrailStartR > 0.0) ? InpBP_TrailStartR : (InpBP_BETriggerR > 0.0 ? InpBP_BETriggerR : 0.8);

         if(type == POSITION_TYPE_BUY)
         {
            double floatDist = curPrice - openPrice;
            double targetSL = curSL;
            if(InpBP_BETriggerR > 0.0 && floatDist >= riskDist * InpBP_BETriggerR)
            {
               double beSL = NormPrice(openPrice + riskDist * InpBP_BELockR);
               if(beSL > targetSL) targetSL = beSL;
            }
            if(InpBP_TrailDistR > 0.0 && floatDist >= riskDist * trStart)
            {
               double trSL = NormPrice(curPrice - riskDist * InpBP_TrailDistR);
               if(trSL > targetSL) targetSL = trSL;
            }
            if(targetSL > curSL + minStep && (curPrice - targetSL) > stopLevel + tickSize)
               trade.PositionModify(ticket, targetSL, curTP);
         }
         else if(type == POSITION_TYPE_SELL)
         {
            double floatDist = openPrice - curPrice;
            double targetSL = curSL;
            if(InpBP_BETriggerR > 0.0 && floatDist >= riskDist * InpBP_BETriggerR)
            {
               double beSL = NormPrice(openPrice - riskDist * InpBP_BELockR);
               if(targetSL == 0.0 || beSL < targetSL) targetSL = beSL;
            }
            if(InpBP_TrailDistR > 0.0 && floatDist >= riskDist * trStart)
            {
               double trSL = NormPrice(curPrice + riskDist * InpBP_TrailDistR);
               if(targetSL == 0.0 || trSL < targetSL) targetSL = trSL;
            }
            if((curSL == 0.0 || targetSL < curSL - minStep) && (targetSL - curPrice) > stopLevel + tickSize)
               trade.PositionModify(ticket, targetSL, curTP);
         }
      }
   }
}

void CheckExpiry()
{
   if(!HasPendingOrder()) return;
   if(g_orderBar < 0)
   {
      if(HasPendingOrder()) DeleteMyPendings("Cleanup");
      return;
   }
   int currentBar = Bars(_Symbol, PERIOD_CURRENT);
   if(currentBar - g_orderBar >= InpExpiryBars)
      DeleteMyPendings("Expiry");
}

int OnInit()
{
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetMarginMode();
   trade.SetTypeFillingBySymbol(_Symbol);

   g_hTF_Fast  = iMA(_Symbol, PERIOD_CURRENT, 20, 0, MODE_EMA, PRICE_CLOSE);
   g_hTF_Slow  = iMA(_Symbol, PERIOD_CURRENT, 50, 0, MODE_EMA, PRICE_CLOSE);
   g_hM15_Fast = iMA(_Symbol, PERIOD_M15, 20, 0, MODE_EMA, PRICE_CLOSE);
   g_hM15_Slow = iMA(_Symbol, PERIOD_M15, 50, 0, MODE_EMA, PRICE_CLOSE);
   g_hH1_Fast  = iMA(_Symbol, PERIOD_H1, 20, 0, MODE_EMA, PRICE_CLOSE);
   g_hH1_Slow  = iMA(_Symbol, PERIOD_H1, 50, 0, MODE_EMA, PRICE_CLOSE);

   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   if(g_hTF_Fast  != INVALID_HANDLE) IndicatorRelease(g_hTF_Fast);
   if(g_hTF_Slow  != INVALID_HANDLE) IndicatorRelease(g_hTF_Slow);
   if(g_hM15_Fast != INVALID_HANDLE) IndicatorRelease(g_hM15_Fast);
   if(g_hM15_Slow != INVALID_HANDLE) IndicatorRelease(g_hM15_Slow);
   if(g_hH1_Fast  != INVALID_HANDLE) IndicatorRelease(g_hH1_Fast);
   if(g_hH1_Slow  != INVALID_HANDLE) IndicatorRelease(g_hH1_Slow);
}

void OnTick()
{
   CheckOCO();
   UpdateSwings();
   CheckExpiry();
   CheckM1CloseEntry();
   TryPlaceOrder();
   ManageActivePositions();
}
//+------------------------------------------------------------------+
