//+------------------------------------------------------------------+
//|                                     The5ers_SpreadMonitor.mq5    |
//|  EA Pemantau Spread Realtime The 5ers & Integrasi Langsung MT5   |
//+------------------------------------------------------------------+
#property copyright "Antigravity Quant Lab"
#property version   "1.00"
#property strict

input int InpRefreshSeconds = 5; // Interval refresh scan (detik)

datetime g_lastScan = 0;

int OnInit()
{
   Print("[The5ers Monitor] Diaktifkan di ", _Symbol);
   ScanAndExport();
   EventSetTimer(InpRefreshSeconds);
   return INIT_SUCCEEDED;
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   Comment("");
}

void OnTimer()
{
   ScanAndExport();
}

void OnTick()
{
   if(TimeCurrent() - g_lastScan >= InpRefreshSeconds)
   {
      ScanAndExport();
   }
}

void ScanAndExport()
{
   g_lastScan = TimeCurrent();
   string filename = "the5ers_all_spreads.csv";
   int h = FileOpen(filename, FILE_WRITE|FILE_CSV|FILE_COMMON, ',');
   if(h == INVALID_HANDLE) return;

   FileWrite(h, "symbol", "path", "bid", "ask", "spread_pts", "spread_pips", "digits", "point", "tick_val", "min_lot", "max_lot");

   int total = SymbolsTotal(false);
   string dashboard = "=== THE 5ERS REALTIME SPREAD RANKING (M1-M15) ===\n";
   dashboard += "Waktu: " + TimeToString(TimeCurrent(), TIME_SECONDS) + " | Total Simbol: " + IntegerToString(total) + "\n\n";

   // Scan
   int written = 0;
   for(int i = 0; i < total; i++)
   {
      string sym = SymbolName(i, false);
      SymbolSelect(sym, true);

      MqlTick tick;
      if(!SymbolInfoTick(sym, tick)) continue;

      long sp_pts = SymbolInfoInteger(sym, SYMBOL_SPREAD);
      double point = SymbolInfoDouble(sym, SYMBOL_POINT);
      int digits = (int)SymbolInfoInteger(sym, SYMBOL_DIGITS);
      double tick_val = SymbolInfoDouble(sym, SYMBOL_TRADE_TICK_VALUE);
      double min_lot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MIN);
      double max_lot = SymbolInfoDouble(sym, SYMBOL_VOLUME_MAX);
      string path = SymbolInfoString(sym, SYMBOL_PATH);

      double pip_divider = (digits == 3 || digits == 5) ? 10.0 : 1.0;
      double sp_pips = (double)sp_pts / pip_divider;

      FileWrite(h,
         sym, path,
         DoubleToString(tick.bid, digits),
         DoubleToString(tick.ask, digits),
         IntegerToString(sp_pts),
         DoubleToString(sp_pips, 2),
         IntegerToString(digits),
         DoubleToString(point, digits),
         DoubleToString(tick_val, 2),
         DoubleToString(min_lot, 2),
         DoubleToString(max_lot, 2)
      );
      written++;
   }
   FileClose(h);

   // Tampilkan komentar di chart MT5
   dashboard += "Data live diekspor ke: the5ers_all_spreads.csv\n";
   dashboard += "Python engine otomatis membaca data ini secara realtime.\n";
   Comment(dashboard);
}
