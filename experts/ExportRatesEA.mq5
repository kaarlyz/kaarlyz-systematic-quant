#property strict

input string InpOutFile = "export_rates_m1.csv";

int OnInit()
{
   return INIT_SUCCEEDED;
}

void OnTick()
{
}

void OnDeinit(const int reason)
{
   MqlRates rates[];
   int total = Bars(_Symbol, PERIOD_M1);
   int copied = CopyRates(_Symbol, PERIOD_M1, 0, total, rates);
   Print("Export ", _Symbol, " total=", total, " copied=", copied, " Point=", _Point);
   if(copied <= 0) return;

   int h = FileOpen(InpOutFile, FILE_WRITE|FILE_CSV|FILE_COMMON|FILE_ANSI, ',');
   if(h == INVALID_HANDLE)
   {
      Print("FileOpen error: ", GetLastError());
      return;
   }
   FileWrite(h, "time", "open", "high", "low", "close", "spread_pts", "tick_vol");
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   for(int i = 0; i < copied; i++)
   {
      FileWrite(
         h,
         TimeToString(rates[i].time, TIME_DATE|TIME_MINUTES),
         DoubleToString(rates[i].open, digits),
         DoubleToString(rates[i].high, digits),
         DoubleToString(rates[i].low, digits),
         DoubleToString(rates[i].close, digits),
         IntegerToString(rates[i].spread),
         IntegerToString(rates[i].tick_volume)
      );
   }
   FileClose(h);
   Print("Saved ", copied, " bars to Common/Files/", InpOutFile);
}
