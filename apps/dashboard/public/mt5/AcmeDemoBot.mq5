#property strict
#property version   "1.00"
#property description "Demo-account-only strategy agent for Acme Market Desk"

#include <Trade/Trade.mqh>

input string BridgeBaseURL = "http://127.0.0.1:3000/api/mt5";
input string BridgeToken = "PASTE_TOKEN_FROM_BOT_DESK";
input int    PollSeconds = 3;

CTrade trade;
string instrument = "";
string botSymbol = "";
string server = "";
bool botEnabled = false;
double riskPercent = 0.25;
double maxDailyLossPercent = 1.0;
int maxTradesPerDay = 3;
int emaFast = INVALID_HANDLE;
int emaSlow = INVALID_HANDLE;
int emaExtra = INVALID_HANDLE;
int rsiHandle = INVALID_HANDLE;
int atrHandle = INVALID_HANDLE;
int adxHandle = INVALID_HANDLE;
datetime lastBarTime = 0;
datetime lastReport = 0;
int lastStatus = -1;
ulong botMagic = 76092601;
string lastSignal = "WAIT";
double lastAtrValue = 0;

string JsonField(string json, string key)
{
   string search = "\"" + key + "\":";
   int start = StringFind(json, search);
   if(start < 0) return "";
   start += StringLen(search);
   while(start < StringLen(json) && (StringGetCharacter(json, start) == ' ' || StringGetCharacter(json, start) == '\t')) start++;
   if(start < StringLen(json) && StringGetCharacter(json, start) == '"')
   {
      start++;
      int end = StringFind(json, "\"", start);
      if(end < 0) return "";
      return StringSubstr(json, start, end - start);
   }
   int end = StringFind(json, ",", start);
   if(end < 0) end = StringFind(json, "}", start);
   if(end < 0) end = StringLen(json);
   return StringSubstr(json, start, end - start);
}

bool JsonTrue(string value) { return value == "true"; }

bool Request(string method, string url, string body, string &response)
{
   char payload[];
   if(method == "POST")
   {
      int length = StringToCharArray(body, payload, 0, WHOLE_ARRAY, CP_UTF8);
      if(length > 0) ArrayResize(payload, length - 1);
   }
   else ArrayResize(payload, 0);
   char result[];
   string headers = "Content-Type: application/json\r\nX-Bridge-Token: " + BridgeToken + "\r\n";
   string responseHeaders;
   ResetLastError();
   int code = WebRequest(method, url, headers, 2500, payload, result, responseHeaders);
   if(code < 200 || code >= 300) return false;
   response = CharArrayToString(result, 0, -1, CP_UTF8);
   return true;
}

void PollControl()
{
   string response = "";
   string url = BridgeBaseURL + "/bot-control?instrument=" + instrument;
   if(!Request("GET", url, "", response)) { botEnabled = false; return; }
   botEnabled = JsonTrue(JsonField(response, "enabled"));
   riskPercent = MathMax(0.1, MathMin(0.25, StringToDouble(JsonField(response, "riskPercent"))));
   maxDailyLossPercent = MathMax(0.5, MathMin(1.0, StringToDouble(JsonField(response, "maxDailyLossPercent"))));
   maxTradesPerDay = (int)MathMax(1, MathMin(3, StringToInteger(JsonField(response, "maxTradesPerDay"))));
}

int CountOpenPositions()
{
   int count = 0;
   for(int i=PositionsTotal()-1; i>=0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket > 0 && PositionGetString(POSITION_SYMBOL) == botSymbol && (ulong)PositionGetInteger(POSITION_MAGIC) == botMagic) count++;
   }
   return count;
}

string BotPositionsJson()
{
   string rows = "["; bool first = true;
   for(int i=PositionsTotal()-1; i>=0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0 || PositionGetString(POSITION_SYMBOL) != botSymbol || (ulong)PositionGetInteger(POSITION_MAGIC) != botMagic) continue;
      if(!first) rows += ","; first = false;
      string side = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? "BUY" : "SELL";
      rows += StringFormat("{\"ticket\":%I64u,\"side\":\"%s\",\"lots\":%.3f,\"entry\":%.8f,\"stop\":%.8f,\"target\":%.8f,\"pnl\":%.2f,\"time\":%I64d}",
         ticket, side, PositionGetDouble(POSITION_VOLUME), PositionGetDouble(POSITION_PRICE_OPEN), PositionGetDouble(POSITION_SL), PositionGetDouble(POSITION_TP), PositionGetDouble(POSITION_PROFIT), (long)PositionGetInteger(POSITION_TIME));
   }
   return rows + "]";
}

string BotTradeHistoryJson()
{
   string rows = "["; bool first = true;
   datetime end = TimeCurrent();
   if(!HistorySelect(end - 30 * 86400, end)) return "[]";
   int emitted = 0;
   for(int i=HistoryDealsTotal()-1; i>=0 && emitted<40; i--)
   {
      ulong ticket = HistoryDealGetTicket(i);
      if(ticket == 0 || HistoryDealGetString(ticket, DEAL_SYMBOL) != botSymbol || (ulong)HistoryDealGetInteger(ticket, DEAL_MAGIC) != botMagic) continue;
      long dealType = HistoryDealGetInteger(ticket, DEAL_TYPE);
      if(dealType != DEAL_TYPE_BUY && dealType != DEAL_TYPE_SELL) continue;
      long entryType = HistoryDealGetInteger(ticket, DEAL_ENTRY);
      string side = dealType == DEAL_TYPE_BUY ? "BUY" : "SELL";
      string entry = entryType == DEAL_ENTRY_IN ? "OPEN" : entryType == DEAL_ENTRY_OUT ? "CLOSE" : entryType == DEAL_ENTRY_INOUT ? "REVERSE" : "OTHER";
      if(!first) rows += ","; first = false; emitted++;
      rows += StringFormat("{\"ticket\":%I64u,\"positionId\":%I64d,\"side\":\"%s\",\"entry\":\"%s\",\"lots\":%.3f,\"price\":%.8f,\"pnl\":%.2f,\"commission\":%.2f,\"swap\":%.2f,\"time\":%I64d}",
         ticket, (long)HistoryDealGetInteger(ticket, DEAL_POSITION_ID), side, entry, HistoryDealGetDouble(ticket, DEAL_VOLUME), HistoryDealGetDouble(ticket, DEAL_PRICE), HistoryDealGetDouble(ticket, DEAL_PROFIT), HistoryDealGetDouble(ticket, DEAL_COMMISSION), HistoryDealGetDouble(ticket, DEAL_SWAP), (long)HistoryDealGetInteger(ticket, DEAL_TIME));
   }
   return rows + "]";
}

string DemoPositionsJson()
{
   string rows = "["; bool first = true;
   for(int i=PositionsTotal()-1; i>=0; i--)
   {
      ulong ticket = PositionGetTicket(i);
      if(ticket == 0 || PositionGetString(POSITION_SYMBOL) != botSymbol) continue;
      long magic = PositionGetInteger(POSITION_MAGIC);
      string source = (ulong)magic == botMagic ? "BOT" : magic == 0 ? "MANUAL" : "OTHER_EA";
      if(!first) rows += ","; first = false;
      string side = PositionGetInteger(POSITION_TYPE) == POSITION_TYPE_BUY ? "BUY" : "SELL";
      rows += StringFormat("{\"ticket\":%I64u,\"source\":\"%s\",\"magic\":%I64d,\"side\":\"%s\",\"lots\":%.3f,\"entry\":%.8f,\"stop\":%.8f,\"target\":%.8f,\"pnl\":%.2f,\"time\":%I64d}",
         ticket, source, magic, side, PositionGetDouble(POSITION_VOLUME), PositionGetDouble(POSITION_PRICE_OPEN), PositionGetDouble(POSITION_SL), PositionGetDouble(POSITION_TP), PositionGetDouble(POSITION_PROFIT), (long)PositionGetInteger(POSITION_TIME));
   }
   return rows + "]";
}

string DemoTradeHistoryJson()
{
   string rows = "["; bool first = true;
   datetime end = TimeCurrent();
   if(!HistorySelect(end - 30 * 86400, end)) return "[]";
   int emitted = 0;
   for(int i=HistoryDealsTotal()-1; i>=0 && emitted<80; i--)
   {
      ulong ticket = HistoryDealGetTicket(i);
      if(ticket == 0 || HistoryDealGetString(ticket, DEAL_SYMBOL) != botSymbol) continue;
      long dealType = HistoryDealGetInteger(ticket, DEAL_TYPE);
      if(dealType != DEAL_TYPE_BUY && dealType != DEAL_TYPE_SELL) continue;
      long magic = HistoryDealGetInteger(ticket, DEAL_MAGIC);
      string source = (ulong)magic == botMagic ? "BOT" : magic == 0 ? "MANUAL" : "OTHER_EA";
      long entryType = HistoryDealGetInteger(ticket, DEAL_ENTRY);
      string side = dealType == DEAL_TYPE_BUY ? "BUY" : "SELL";
      string entry = entryType == DEAL_ENTRY_IN ? "OPEN" : entryType == DEAL_ENTRY_OUT ? "CLOSE" : entryType == DEAL_ENTRY_INOUT ? "REVERSE" : "OTHER";
      if(!first) rows += ","; first = false; emitted++;
      rows += StringFormat("{\"ticket\":%I64u,\"positionId\":%I64d,\"source\":\"%s\",\"magic\":%I64d,\"side\":\"%s\",\"entry\":\"%s\",\"lots\":%.3f,\"price\":%.8f,\"pnl\":%.2f,\"commission\":%.2f,\"swap\":%.2f,\"time\":%I64d}",
         ticket, (long)HistoryDealGetInteger(ticket, DEAL_POSITION_ID), source, magic, side, entry, HistoryDealGetDouble(ticket, DEAL_VOLUME), HistoryDealGetDouble(ticket, DEAL_PRICE), HistoryDealGetDouble(ticket, DEAL_PROFIT), HistoryDealGetDouble(ticket, DEAL_COMMISSION), HistoryDealGetDouble(ticket, DEAL_SWAP), (long)HistoryDealGetInteger(ticket, DEAL_TIME));
   }
   return rows + "]";
}

int CountTodayTrades()
{
   MqlDateTime now; TimeToStruct(TimeCurrent(), now); now.hour=0; now.min=0; now.sec=0;
   datetime start = StructToTime(now);
   if(!HistorySelect(start, TimeCurrent())) return 0;
   int count = 0;
   for(int i=HistoryDealsTotal()-1; i>=0; i--)
   {
      ulong ticket = HistoryDealGetTicket(i);
      if(ticket == 0) continue;
      if(HistoryDealGetString(ticket, DEAL_SYMBOL) != botSymbol || (ulong)HistoryDealGetInteger(ticket, DEAL_MAGIC) != botMagic) continue;
      long entry = HistoryDealGetInteger(ticket, DEAL_ENTRY);
      if(entry == DEAL_ENTRY_IN || entry == DEAL_ENTRY_INOUT) count++;
   }
   return count;
}

double DailyPnl()
{
   MqlDateTime now; TimeToStruct(TimeCurrent(), now); now.hour=0; now.min=0; now.sec=0;
   datetime start = StructToTime(now), end = TimeCurrent();
   double realized = 0;
   if(HistorySelect(start, end))
   {
      for(int i=HistoryDealsTotal()-1; i>=0; i--)
      {
         ulong ticket = HistoryDealGetTicket(i);
         if(ticket == 0) continue;
         long type = HistoryDealGetInteger(ticket, DEAL_TYPE);
         if(type != DEAL_TYPE_BUY && type != DEAL_TYPE_SELL) continue;
         realized += HistoryDealGetDouble(ticket, DEAL_PROFIT)
                   + HistoryDealGetDouble(ticket, DEAL_COMMISSION)
                   + HistoryDealGetDouble(ticket, DEAL_SWAP);
      }
   }
   return realized + AccountInfoDouble(ACCOUNT_PROFIT);
}

double DayStartEquity() { return MathMax(0.01, AccountInfoDouble(ACCOUNT_EQUITY) - DailyPnl()); }

double ReadBufferValue(int handle, int shift)
{
   double values[];
   ArraySetAsSeries(values, true);
   if(handle == INVALID_HANDLE || CopyBuffer(handle, 0, shift, 1, values) != 1) return EMPTY_VALUE;
   return values[0];
}

string GetSignal(double &atrValue, bool &newBar)
{
   newBar = false;
   datetime barTime = iTime(botSymbol, PERIOD_M15, 0);
   if(barTime <= 0) return lastSignal;
   if(barTime == lastBarTime) { atrValue = lastAtrValue; return lastSignal; }
   newBar = true;
   lastBarTime = barTime;
   atrValue = ReadBufferValue(atrHandle, 1);
   double fast = ReadBufferValue(emaFast, 1), slow = ReadBufferValue(emaSlow, 1);
   double previousFast = ReadBufferValue(emaFast, 2);
   double rsi = ReadBufferValue(rsiHandle, 1);
   if(atrValue == EMPTY_VALUE || fast == EMPTY_VALUE || slow == EMPTY_VALUE || rsi == EMPTY_VALUE) { lastSignal = "WAIT"; return lastSignal; }
   lastAtrValue = atrValue;

   if(instrument == "GOLD")
   {
      double close1 = iClose(botSymbol, PERIOD_M15, 1), close2 = iClose(botSymbol, PERIOD_M15, 2);
      if(fast > slow && close2 < previousFast && close1 > fast && rsi >= 45 && rsi <= 68) lastSignal = "LONG";
      else if(fast < slow && close2 > previousFast && close1 < fast && rsi >= 32 && rsi <= 55) lastSignal = "SHORT";
      else lastSignal = "WAIT";
      return lastSignal;
   }

   double adx = ReadBufferValue(adxHandle, 1);
   double trendFast = ReadBufferValue(emaExtra, 1);
   if(adx == EMPTY_VALUE || trendFast == EMPTY_VALUE || adx < 20) { lastSignal = "WAIT"; return lastSignal; }
   MqlRates rates[]; ArraySetAsSeries(rates, true);
   if(CopyRates(botSymbol, PERIOD_M15, 1, 22, rates) < 22) { lastSignal = "WAIT"; return lastSignal; }
   double priorHigh = rates[1].high, priorLow = rates[1].low;
   for(int i=2; i<=20; i++) { priorHigh=MathMax(priorHigh,rates[i].high); priorLow=MathMin(priorLow,rates[i].low); }
   if(rates[0].close > priorHigh && fast > slow && slow > trendFast && rsi < 75) lastSignal = "LONG";
   else if(rates[0].close < priorLow && fast < slow && slow < trendFast && rsi > 25) lastSignal = "SHORT";
   else lastSignal = "WAIT";
   return lastSignal;
}

double CalculateVolume(double stopDistance)
{
   double tickSize = SymbolInfoDouble(botSymbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(botSymbol, SYMBOL_TRADE_TICK_VALUE_LOSS);
   double volumeStep = SymbolInfoDouble(botSymbol, SYMBOL_VOLUME_STEP);
   double minVolume = SymbolInfoDouble(botSymbol, SYMBOL_VOLUME_MIN);
   double maxVolume = SymbolInfoDouble(botSymbol, SYMBOL_VOLUME_MAX);
   if(tickSize <= 0 || tickValue <= 0 || volumeStep <= 0 || stopDistance <= 0) return 0;
   double riskMoney = AccountInfoDouble(ACCOUNT_EQUITY) * riskPercent / 100.0;
   double rawVolume = riskMoney / ((stopDistance / tickSize) * tickValue);
   double volume = MathFloor(rawVolume / volumeStep) * volumeStep;
   volume = MathMin(volume, maxVolume);
   if(volume < minVolume) return 0; // Never round up beyond the configured risk.
   int digits = (int)MathMax(0, MathRound(-MathLog10(volumeStep)));
   return NormalizeDouble(volume, digits);
}

bool DemoAccount()
{
   if(AccountInfoInteger(ACCOUNT_TRADE_MODE) != ACCOUNT_TRADE_MODE_DEMO) return false;
   string accountServer = AccountInfoString(ACCOUNT_SERVER);
   string lower = accountServer; StringToLower(lower);
   return StringFind(lower, "demo") >= 0;
}

bool TryOpenTrade(string signal, double atrValue, string &eventMessage)
{
   if(signal == "WAIT" || CountOpenPositions() > 0) return false;
   int tradesToday = CountTodayTrades();
   if(tradesToday >= maxTradesPerDay) return false;
   double pnl = DailyPnl();
   double lossLimit = DayStartEquity() * maxDailyLossPercent / 100.0;
   if(pnl <= -lossLimit) return false;
   MqlTick tick; if(!SymbolInfoTick(botSymbol, tick)) return false;
   double spread = tick.ask - tick.bid;
   if(atrValue <= 0 || spread <= 0 || spread > atrValue * 0.15) return false;
   double stopDistance = atrValue * 1.5;
   double volume = CalculateVolume(stopDistance);
   if(volume <= 0) { eventMessage = "No order: broker minimum volume would exceed the risk cap."; return false; }
   double price = signal == "LONG" ? tick.ask : tick.bid;
   double stop = signal == "LONG" ? price - stopDistance : price + stopDistance;
   double target = signal == "LONG" ? price + stopDistance * 2.0 : price - stopDistance * 2.0;
   int digits = (int)SymbolInfoInteger(botSymbol, SYMBOL_DIGITS);
   stop = NormalizeDouble(stop, digits); target = NormalizeDouble(target, digits);
   trade.SetExpertMagicNumber(botMagic);
   trade.SetDeviationInPoints(30);
   bool ok = signal == "LONG" ? trade.Buy(volume, botSymbol, 0, stop, target, "Acme demo bot")
                               : trade.Sell(volume, botSymbol, 0, stop, target, "Acme demo bot");
   if(!ok) eventMessage = "Order rejected by MT5: " + trade.ResultRetcodeDescription();
   else eventMessage = signal + " demo order sent · volume " + DoubleToString(volume, 3) + " · SL/TP attached";
   return ok;
}

void Report(string accountMode, string state, string signal, string eventMessage="")
{
   double pnl = DailyPnl();
   string positions = BotPositionsJson();
   string tradeHistory = BotTradeHistoryJson();
   string demoPositions = DemoPositionsJson();
   string demoTradeHistory = DemoTradeHistoryJson();
   string event = eventMessage == "" ? "" : ",\"event\":{\"type\":\"agent\",\"message\":\"" + eventMessage + "\"}";
   string body = StringFormat("{\"reportVersion\":2,\"instrument\":\"%s\",\"symbol\":\"%s\",\"accountMode\":\"%s\",\"status\":\"%s\",\"enabled\":%s,\"equity\":%.2f,\"balance\":%.2f,\"floatingPnl\":%.2f,\"openPositions\":%d,\"dailyTrades\":%d,\"dailyPnl\":%.2f,\"signal\":\"%s\",\"positions\":%s,\"tradeHistory\":%s,\"demoPositions\":%s,\"demoTradeHistory\":%s%s}",
      instrument, botSymbol, accountMode, state, botEnabled ? "true" : "false", AccountInfoDouble(ACCOUNT_EQUITY), AccountInfoDouble(ACCOUNT_BALANCE), AccountInfoDouble(ACCOUNT_PROFIT), CountOpenPositions(), CountTodayTrades(), pnl, signal, positions, tradeHistory, demoPositions, demoTradeHistory, event);
   string response="";
   Request("POST", BridgeBaseURL + "/bot-report", body, response);
   lastReport = TimeCurrent();
   Comment("Acme ", instrument, " · ", accountMode, " · ", state, " · signal ", signal, "\n", botSymbol, " · risk ", DoubleToString(riskPercent,2), "% · daily P&L ", DoubleToString(pnl,2));
}

int OnInit()
{
   botSymbol = _Symbol;
   if(StringFind(botSymbol,"XAUUSD") == 0) instrument = "GOLD";
   else if(StringFind(botSymbol,"ZECUSD") == 0) instrument = "ZEC";
   else { Print("Attach only to Vantage XAUUSD or ZECUSD charts."); return INIT_FAILED; }
   if(StringFind(BridgeToken,"PASTE_TOKEN") >= 0 || StringLen(BridgeToken) < 24) { Print("Set the local bridge token in Inputs."); return INIT_PARAMETERS_INCORRECT; }
   emaFast = iMA(botSymbol, PERIOD_M15, instrument == "GOLD" ? 21 : 8, 0, MODE_EMA, PRICE_CLOSE);
   emaSlow = iMA(botSymbol, PERIOD_M15, instrument == "GOLD" ? 55 : 21, 0, MODE_EMA, PRICE_CLOSE);
   emaExtra = instrument == "ZEC" ? iMA(botSymbol, PERIOD_M15, 55, 0, MODE_EMA, PRICE_CLOSE) : INVALID_HANDLE;
   rsiHandle = iRSI(botSymbol, PERIOD_M15, 14, PRICE_CLOSE);
   atrHandle = iATR(botSymbol, PERIOD_M15, 14);
   adxHandle = instrument == "ZEC" ? iADX(botSymbol, PERIOD_M15, 14) : INVALID_HANDLE;
   if(emaFast == INVALID_HANDLE || emaSlow == INVALID_HANDLE || rsiHandle == INVALID_HANDLE || atrHandle == INVALID_HANDLE || (instrument == "ZEC" && (emaExtra == INVALID_HANDLE || adxHandle == INVALID_HANDLE))) return INIT_FAILED;
   server = AccountInfoString(ACCOUNT_SERVER);
   EventSetTimer(MathMax(2, MathMin(PollSeconds, 15)));
   PollControl();
   string mode = DemoAccount() ? "DEMO" : "BLOCKED";
   Report(mode, botEnabled && mode == "DEMO" ? "Running" : botEnabled ? "Blocked · demo account required" : "Paused", "WAIT", "Demo bot EA connected to " + botSymbol);
   return INIT_SUCCEEDED;
}

void OnTimer()
{
   PollControl();
   bool demo = DemoAccount();
   string mode = demo ? "DEMO" : "BLOCKED";
   double atrValue = 0;
   bool newBar = false;
   string signal = GetSignal(atrValue, newBar);
   string eventMessage = "";
   if(botEnabled && demo && newBar && signal != "WAIT") TryOpenTrade(signal, atrValue, eventMessage);
   string state = !demo ? "Blocked · demo account required" : botEnabled ? "Running" : "Paused";
   Report(mode, state, signal, eventMessage);
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   if(emaFast != INVALID_HANDLE) IndicatorRelease(emaFast);
   if(emaSlow != INVALID_HANDLE) IndicatorRelease(emaSlow);
   if(emaExtra != INVALID_HANDLE) IndicatorRelease(emaExtra);
   if(rsiHandle != INVALID_HANDLE) IndicatorRelease(rsiHandle);
   if(atrHandle != INVALID_HANDLE) IndicatorRelease(atrHandle);
   if(adxHandle != INVALID_HANDLE) IndicatorRelease(adxHandle);
   Comment("");
}
