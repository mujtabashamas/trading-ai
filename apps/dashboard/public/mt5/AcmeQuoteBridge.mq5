#property strict
#property version   "1.00"
#property description "Read-only Vantage XAUUSD/ZECUSD quote and candle bridge for Acme Market Desk"

input string BridgeURL = "http://127.0.0.1:3000/api/mt5/ingest";
input string BridgeToken = "PASTE_TOKEN_FROM_DASHBOARD";
input int HistoryBars = 2000;
input int NativeHistoryBars = 5000;
input int UpdateSeconds = 1;
input int ServerUtcOffsetHours = 3;

struct SecondBar
{
   datetime time;
   double open;
   double high;
   double low;
   double close;
   long ticks;
};

SecondBar samples[];
datetime activeSecond = 0;
SecondBar activeBar;
datetime lastMinuteSent = 0;
bool historySent = false;
int serverUtcOffset = 0;

void UpdateServerUtcOffset()
{
   // TimeTradeServer can become stale while a CFD is closed, which makes a
   // calculated offset drift. Vantage demo currently uses UTC+3; expose this
   // as an input so it can be changed if the broker changes server time.
   serverUtcOffset = MathMax(-14, MathMin(ServerUtcOffsetHours, 14)) * 3600;
}

string Num(double value, int precision)
{
   return DoubleToString(value, precision);
}

void AddTickSample()
{
   MqlTick tick;
   if(!SymbolInfoTick(_Symbol, tick) || tick.bid <= 0 || tick.ask < tick.bid)
      return;
   datetime second = (datetime)(tick.time_msc / 1000);
   double price = (tick.bid + tick.ask) / 2.0;
   if(second != activeSecond)
   {
      if(activeSecond > 0)
      {
         int count = ArraySize(samples);
         ArrayResize(samples, count + 1);
         samples[count] = activeBar;
         if(count > 5000)
         {
            for(int i=1; i<count+1; i++) samples[i-1] = samples[i];
            ArrayResize(samples, count);
         }
      }
      activeSecond = second;
      activeBar.time = second;
      activeBar.open = price;
      activeBar.high = price;
      activeBar.low = price;
      activeBar.close = price;
      activeBar.ticks = 1;
   }
   else
   {
      activeBar.high = MathMax(activeBar.high, price);
      activeBar.low = MathMin(activeBar.low, price);
      activeBar.close = price;
      activeBar.ticks++;
   }
}

string MakeTimeframeBarsJson(ENUM_TIMEFRAMES timeframe, int requestedBars)
{
   MqlRates rates[];
   ArraySetAsSeries(rates, true);
   int copied = CopyRates(_Symbol, timeframe, 0, MathMax(2, MathMin(requestedBars, 5000)), rates);
   string json = "[";
   bool comma = false;
   if(copied > 0)
   {
      for(int i=copied-1; i>=0; i--)
      {
         if(comma) json += ",";
         json += StringFormat("{\"time\":%I64d,\"open\":%s,\"high\":%s,\"low\":%s,\"close\":%s,\"volume\":%I64d}",
            (long)rates[i].time, Num(rates[i].open, _Digits), Num(rates[i].high, _Digits), Num(rates[i].low, _Digits), Num(rates[i].close, _Digits), (long)rates[i].tick_volume);
         comma = true;
      }
   }
   return json + "]";
}

string MakeNativeHistoryJson()
{
   int count = MathMax(100, MathMin(NativeHistoryBars, 5000));
   return "{\"5m\":" + MakeTimeframeBarsJson(PERIOD_M5, MathMin(count, 2000))
      + ",\"15m\":" + MakeTimeframeBarsJson(PERIOD_M15, count)
      + ",\"1h\":" + MakeTimeframeBarsJson(PERIOD_H1, MathMin(count, 3000))
      + ",\"4h\":" + MakeTimeframeBarsJson(PERIOD_H4, MathMin(count, 1500))
      + ",\"1d\":" + MakeTimeframeBarsJson(PERIOD_D1, MathMin(count, 750)) + "}";
}

string MakeSecondsJson()
{
   string json = "[";
   bool comma = false;
   int count = ArraySize(samples);
   int start = MathMax(0, count - 30);
   for(int i=start; i<count; i++)
   {
      if(comma) json += ",";
      json += StringFormat("{\"time\":%I64d,\"open\":%s,\"high\":%s,\"low\":%s,\"close\":%s,\"volume\":%I64d}",
         (long)samples[i].time, Num(samples[i].open, _Digits), Num(samples[i].high, _Digits), Num(samples[i].low, _Digits), Num(samples[i].close, _Digits), samples[i].ticks);
      comma = true;
   }
   if(activeSecond > 0)
   {
      if(comma) json += ",";
      json += StringFormat("{\"time\":%I64d,\"open\":%s,\"high\":%s,\"low\":%s,\"close\":%s,\"volume\":%I64d}",
         (long)activeBar.time, Num(activeBar.open, _Digits), Num(activeBar.high, _Digits), Num(activeBar.low, _Digits), Num(activeBar.close, _Digits), activeBar.ticks);
   }
   return json + "]";
}

void SendSnapshot()
{
   MqlTick tick;
   if(!SymbolInfoTick(_Symbol, tick)) return;
   bool newMinute = iTime(_Symbol, PERIOD_M1, 0) != lastMinuteSent;
   bool sendHistory = !historySent;
   string bars = MakeTimeframeBarsJson(PERIOD_M1, sendHistory ? HistoryBars : (newMinute ? 2 : 1));
   string history = sendHistory ? MakeNativeHistoryJson() : "{}";
   string seconds = MakeSecondsJson();
   int digits = (int)SymbolInfoInteger(_Symbol, SYMBOL_DIGITS);
   double point = SymbolInfoDouble(_Symbol, SYMBOL_POINT);
   double tickSize = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_SIZE);
   double tickValue = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_TICK_VALUE);
   double contractSize = SymbolInfoDouble(_Symbol, SYMBOL_TRADE_CONTRACT_SIZE);
   string body = StringFormat("{\"symbol\":\"%s\",\"digits\":%d,\"point\":%s,\"tickSize\":%s,\"tickValue\":%s,\"contractSize\":%s,\"utcOffsetSeconds\":%d,\"quote\":{\"time\":%I64d,\"bid\":%s,\"ask\":%s,\"last\":0},\"bars\":%s,\"history\":%s,\"seconds\":%s}",
      _Symbol, digits, Num(point, digits), Num(tickSize, digits), Num(tickValue, 8), Num(contractSize, 4), serverUtcOffset, (long)tick.time, Num(tick.bid, digits), Num(tick.ask, digits), bars, history, seconds);
   char data[];
   char result[];
   string headers = "Content-Type: application/json\r\nX-Bridge-Token: " + BridgeToken + "\r\n";
   int length = StringToCharArray(body, data, 0, WHOLE_ARRAY, CP_UTF8);
   if(length > 0) ArrayResize(data, length - 1);
   string resultHeaders;
   ResetLastError();
   int status = WebRequest("POST", BridgeURL, headers, 10000, data, result, resultHeaders);
   if(status == 200)
   {
      historySent = true;
      lastMinuteSent = iTime(_Symbol, PERIOD_M1, 0);
      Comment("Acme MT5 bridge connected · ", _Symbol, " · read-only");
   }
   else
   {
      Comment("Acme bridge waiting · HTTP ", status, " · error ", GetLastError(), " · allow 127.0.0.1:3000 in Expert Advisors");
   }
}

int OnInit()
{
   if(StringFind(_Symbol, "XAUUSD") != 0 && StringFind(_Symbol, "ZECUSD") != 0)
   {
      Print("Attach AcmeQuoteBridge to Vantage XAUUSD or ZECUSD. Current chart: ", _Symbol);
      return INIT_FAILED;
   }
   if(StringFind(BridgeToken, "PASTE_TOKEN") >= 0 || StringLen(BridgeToken) < 24)
   {
      Print("Set BridgeToken to the local token shown on the Acme Simulations page.");
      return INIT_PARAMETERS_INCORRECT;
   }
   ArrayResize(samples, 0);
   UpdateServerUtcOffset();
   EventSetTimer(MathMax(1, MathMin(UpdateSeconds, 10)));
   AddTickSample();
   SendSnapshot();
   return INIT_SUCCEEDED;
}

void OnTick()
{
   AddTickSample();
}

void OnTimer()
{
   UpdateServerUtcOffset();
   AddTickSample();
   SendSnapshot();
}

void OnDeinit(const int reason)
{
   EventKillTimer();
   Comment("");
}
