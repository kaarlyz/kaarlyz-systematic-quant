//+------------------------------------------------------------------+
//|                                          PolaN_DataBridge.mq5    |
//|  Jembatan Data Live: Menulis tick & candle M1 ke file CSV        |
//|  agar Python bisa membaca data langsung dari server VT Markets   |
//+------------------------------------------------------------------+
#property copyright "Hermes Quant Lab"
#property version   "1.00"
#property strict

input int    InpSwingK       = 2;      // Swing lookback k
input string InpBridgeFile   = "polan_bridge.csv";   // Nama file bridge
input string InpTickFile     = "polan_tick.csv";      // Nama file tick realtime
input string InpAccountFile  = "polan_account.csv";   // Nama file info akun & spread

//===================== STATE =====================
datetime g_lastBarTime = 0;
int      g_barCount    = 0;

//===================== INIT =====================
int OnInit()
{
   // Tulis header file candle bridge
   int h = FileOpen(InpBridgeFile, FILE_WRITE|FILE_CSV|FILE_COMMON, ',');
   if(h != INVALID_HANDLE)
   {
      FileWrite(h, "time","open","high","low","close","volume","spread_pts","bid","ask");
      FileClose(h);
   }

   // Tulis header file tick
   int ht = FileOpen(InpTickFile, FILE_WRITE|FILE_CSV|FILE_COMMON, ',');
   if(ht != INVALID_HANDLE)
   {
      FileWrite(ht, "time","bid","ask","spread_price","last");
      FileClose(ht);
   }

   Print("[DataBridge] Aktif di ", _Symbol, " | Bridge: ", InpBridgeFile);
   WriteAccountInfo();
   WriteHistoricalBars(500); // Tulis 500 bar M1 terakhir sebagai seed awal
   return INIT_SUCCEEDED;
}

//===================== TULIS INFO AKUN & SPREAD =====================
void WriteAccountInfo()
{
   int h = FileOpen(InpAccountFile, FILE_WRITE|FILE_CSV|FILE_COMMON, ',');
   if(h == INVALID_HANDLE) return;

   FileWrite(h, "key", "value");
   FileWrite(h, "symbol",        _Symbol);
   FileWrite(h, "server",        AccountInfoString(ACCOUNT_SERVER));
   FileWrite(h, "account",       IntegerToString(AccountInfoInteger(ACCOUNT_LOGIN)));
   FileWrite(h, "company",       AccountInfoString(ACCOUNT_COMPANY));
   FileWrite(h, "currency",      AccountInfoString(ACCOUNT_CURRENCY));
   FileWrite(h, "balance",       DoubleToString(AccountInfoDouble(ACCOUNT_BALANCE), 2));
   FileWrite(h, "leverage",      IntegerToString(AccountInfoInteger(ACCOUNT_LEVERAGE)));
   FileWrite(h, "trade_mode",    IntegerToString(AccountInfoInteger(ACCOUNT_TRADE_MODE)));
   FileWrite(h, "point",         DoubleToString(SymbolInfoDouble(_Symbol, SYMBOL_POINT), 10));
   FileWrite(h, "digits",        IntegerToString(SymbolInfoInteger(_Symbol, SYMBOL_DIGITS)));
   FileWrite(h, "spread_current", IntegerToString(SymbolInfoInteger(_Symbol, SYMBOL_SPREAD)));
   FileWrite(h, "spread_float",  IntegerToString(SymbolInfoInteger(_Symbol, SYMBOL_SPREAD_FLOAT)));
   FileWrite(h, "tick_value",    DoubleToString(SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE), 6));
   FileWrite(h, "tick_size",     DoubleToString(SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE), 10));
   FileWrite(h, "min_lot",       DoubleToString(SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MIN), 4));
   FileWrite(h, "max_lot",       DoubleToString(SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_MAX), 2));
   FileWrite(h, "lot_step",      DoubleToString(SymbolInfoDouble(_Symbol, SYMBOL_VOLUME_STEP), 4));
   FileWrite(h, "commission",    "0.07"); // Komisi ECN VT Markets per oz round-trip (kustomisasi)
   FileWrite(h, "swap_long",     DoubleToString(SymbolInfoDouble(_Symbol, SYMBOL_SWAP_LONG), 4));
   FileWrite(h, "swap_short",    DoubleToString(SymbolInfoDouble(_Symbol, SYMBOL_SWAP_SHORT), 4));
   FileWrite(h, "server_time",   TimeToString(TimeCurrent(), TIME_DATE|TIME_SECONDS));
   FileWrite(h, "ping_ms",       IntegerToString(TerminalInfoInteger(TERMINAL_PING_LAST) / 1000));

   FileClose(h);
   Print("[DataBridge] Account info written: ", AccountInfoString(ACCOUNT_SERVER),
         " | Spread: ", SymbolInfoInteger(_Symbol, SYMBOL_SPREAD),
         " | Ping: ", TerminalInfoInteger(TERMINAL_PING_LAST)/1000, " ms");
}

//===================== TULIS BAR HISTORIS (SEED) =====================
void WriteHistoricalBars(int count)
{
   int h = FileOpen(InpBridgeFile, FILE_WRITE|FILE_CSV|FILE_COMMON, ',');
   if(h == INVALID_HANDLE) return;

   FileWrite(h, "time","open","high","low","close","volume","spread_pts","bid","ask");

   int bars = MathMin(count, Bars(_Symbol, PERIOD_M1));
   for(int i = bars - 1; i >= 1; i--) // Bar 0 = belum tutup, mulai dari 1
   {
      datetime t  = iTime(_Symbol, PERIOD_M1, i);
      double   o  = iOpen(_Symbol, PERIOD_M1, i);
      double   hi = iHigh(_Symbol, PERIOD_M1, i);
      double   lo = iLow(_Symbol, PERIOD_M1, i);
      double   cl = iClose(_Symbol, PERIOD_M1, i);
      long     v  = iVolume(_Symbol, PERIOD_M1, i);
      long     sp = iSpread(_Symbol, PERIOD_M1, i);

      FileWrite(h,
         TimeToString(t, TIME_DATE|TIME_SECONDS),
         DoubleToString(o, _Digits),
         DoubleToString(hi, _Digits),
         DoubleToString(lo, _Digits),
         DoubleToString(cl, _Digits),
         IntegerToString(v),
         IntegerToString(sp),
         DoubleToString(cl, _Digits),  // approx bid
         DoubleToString(cl + sp * SymbolInfoDouble(_Symbol, SYMBOL_POINT), _Digits) // approx ask
      );
   }
   FileClose(h);
   Print("[DataBridge] Wrote ", bars-1, " historical M1 bars");
   g_lastBarTime = iTime(_Symbol, PERIOD_M1, 0);
}

//===================== ON TICK: TULIS DATA BARU =====================
void OnTick()
{
   double bid = SymbolInfoDouble(_Symbol, SYMBOL_BID);
   double ask = SymbolInfoDouble(_Symbol, SYMBOL_ASK);
   double spread_price = ask - bid;
   long   spread_pts   = SymbolInfoInteger(_Symbol, SYMBOL_SPREAD);
   double last = SymbolInfoDouble(_Symbol, SYMBOL_LAST);

   // 1. Tulis tick realtime (overwrite — Python baca file ini untuk harga terkini)
   int ht = FileOpen(InpTickFile, FILE_WRITE|FILE_CSV|FILE_COMMON, ',');
   if(ht != INVALID_HANDLE)
   {
      FileWrite(ht, "time","bid","ask","spread_price","spread_pts","ping_ms","server_time");
      FileWrite(ht,
         TimeToString(TimeCurrent(), TIME_DATE|TIME_SECONDS),
         DoubleToString(bid, _Digits),
         DoubleToString(ask, _Digits),
         DoubleToString(spread_price, _Digits + 1),
         IntegerToString(spread_pts),
         IntegerToString(TerminalInfoInteger(TERMINAL_PING_LAST) / 1000),
         TimeToString(TimeTradeServer(), TIME_DATE|TIME_SECONDS)
      );
      FileClose(ht);
   }

   // 2. Deteksi bar M1 baru yang sudah TERTUTUP → append ke bridge CSV
   datetime currentBarTime = iTime(_Symbol, PERIOD_M1, 0);
   if(currentBarTime != g_lastBarTime && g_lastBarTime > 0)
   {
      // Bar sebelumnya (index 1) baru saja tertutup sempurna
      int hb = FileOpen(InpBridgeFile, FILE_READ|FILE_WRITE|FILE_CSV|FILE_COMMON, ',');
      if(hb != INVALID_HANDLE)
      {
         FileSeek(hb, 0, SEEK_END); // Pindah ke akhir file

         datetime t  = iTime(_Symbol, PERIOD_M1, 1);
         double   o  = iOpen(_Symbol, PERIOD_M1, 1);
         double   hi = iHigh(_Symbol, PERIOD_M1, 1);
         double   lo = iLow(_Symbol, PERIOD_M1, 1);
         double   cl = iClose(_Symbol, PERIOD_M1, 1);
         long     v  = iVolume(_Symbol, PERIOD_M1, 1);
         long     sp = iSpread(_Symbol, PERIOD_M1, 1);

         FileWrite(hb,
            TimeToString(t, TIME_DATE|TIME_SECONDS),
            DoubleToString(o, _Digits),
            DoubleToString(hi, _Digits),
            DoubleToString(lo, _Digits),
            DoubleToString(cl, _Digits),
            IntegerToString(v),
            IntegerToString(sp),
            DoubleToString(bid, _Digits),
            DoubleToString(ask, _Digits)
         );
         FileClose(hb);
         g_barCount++;

         if(g_barCount % 10 == 0)
            Print("[DataBridge] +", g_barCount, " bars | Bid:", bid, " Ask:", ask,
                  " Spread:", spread_pts, "pts | Ping:", TerminalInfoInteger(TERMINAL_PING_LAST)/1000, "ms");
      }
      g_lastBarTime = currentBarTime;
   }
   if(g_lastBarTime == 0) g_lastBarTime = currentBarTime;

   // 3. Update account info setiap 60 bar (~ 1 jam)
   if(g_barCount > 0 && g_barCount % 60 == 0)
      WriteAccountInfo();

   // Dashboard on-chart
   Comment("=== POLA N DATA BRIDGE (LIVE → PYTHON) ===\n",
      "Server    : ", AccountInfoString(ACCOUNT_SERVER), "\n",
      "Akun      : ", AccountInfoInteger(ACCOUNT_LOGIN), "\n",
      "Simbol    : ", _Symbol, "\n",
      "Bid       : ", DoubleToString(bid, _Digits), "\n",
      "Ask       : ", DoubleToString(ask, _Digits), "\n",
      "Spread    : ", spread_pts, " pts (", DoubleToString(spread_price, _Digits+1), ")\n",
      "Ping      : ", TerminalInfoInteger(TERMINAL_PING_LAST)/1000, " ms\n",
      "Bar Baru  : ", g_barCount, " sejak start\n",
      "Waktu     : ", TimeToString(TimeCurrent(), TIME_DATE|TIME_SECONDS));
}

void OnDeinit(const int reason)
{
   Comment("");
   Print("[DataBridge] Berhenti. Total bar ditulis: ", g_barCount);
}
//+------------------------------------------------------------------+
