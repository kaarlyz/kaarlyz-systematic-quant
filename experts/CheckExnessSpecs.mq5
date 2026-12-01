int OnInit()
{
   string syms[] = {"USTECc", "XAUUSDc", "XAUUSDb", "EURUSDc"};
   Print("ACCOUNT_CURRENCY=", AccountInfoString(ACCOUNT_CURRENCY), " LEVERAGE=", AccountInfoInteger(ACCOUNT_LEVERAGE), " BALANCE=", AccountInfoDouble(ACCOUNT_BALANCE));
   for(int i=0; i<ArraySize(syms); i++)
   {
      string s = syms[i];
      if(SymbolSelect(s, true))
      {
         double ask = SymbolInfoDouble(s, SYMBOL_ASK);
         double minLot = SymbolInfoDouble(s, SYMBOL_VOLUME_MIN);
         double maxLot = SymbolInfoDouble(s, SYMBOL_VOLUME_MAX);
         double stepLot = SymbolInfoDouble(s, SYMBOL_VOLUME_STEP);
         double contract = SymbolInfoDouble(s, SYMBOL_TRADE_CONTRACT_SIZE);
         double tickSize = SymbolInfoDouble(s, SYMBOL_TRADE_TICK_SIZE);
         double tickVal  = SymbolInfoDouble(s, SYMBOL_TRADE_TICK_VALUE);
         long spread = SymbolInfoInteger(s, SYMBOL_SPREAD);
         int digits = (int)SymbolInfoInteger(s, SYMBOL_DIGITS);
         double margin = 0;
         OrderCalcMargin(ORDER_TYPE_BUY, s, minLot, ask, margin);
         Print("SPEC ", s,
               " Digits=", digits,
               " Ask=", ask,
               " SpreadPts=", spread,
               " MinLot=", minLot,
               " StepLot=", stepLot,
               " MaxLot=", maxLot,
               " Contract=", contract,
               " TickSize=", tickSize,
               " TickVal=", tickVal,
               " MarginMinLot=", margin);
      }
   }
   return INIT_SUCCEEDED;
}
void OnTick() {}
