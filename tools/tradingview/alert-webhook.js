// Receives TradingView alert webhooks and prints one line per alert to stdout.
// A Claude Code Monitor reads stdout, so each alert becomes a notification in the session.
//
// Run:   WEBHOOK_TOKEN=<secret> node tools/tradingview/alert-webhook.js
// URL:   POST http://localhost:8787/hook/<secret>   (expose with: ngrok http 8787)
// In the TradingView alert dialog, paste the public ngrok URL + /hook/<secret> into
// "Webhook URL". The alert message text becomes the body.

const http = require("http");
const fs = require("fs");
const path = require("path");

const PORT = Number(process.env.PORT || 8787);
const TOKEN = process.env.WEBHOOK_TOKEN;
if (!TOKEN || TOKEN.length < 16) {
  console.error("Set WEBHOOK_TOKEN to a random string of at least 16 characters");
  process.exit(1);
}
const LOG = path.join(__dirname, "alert-webhook.log");

http
  .createServer((req, res) => {
    if (req.method !== "POST" || req.url !== `/hook/${TOKEN}`) {
      res.writeHead(404).end();
      return;
    }
    let body = "";
    req.on("data", (c) => {
      body += c;
      if (body.length > 10000) req.destroy();
    });
    req.on("end", () => {
      const msg = body.replace(/\s+/g, " ").trim().slice(0, 500);
      const line = `${new Date().toISOString()} ALERT ${msg}`;
      fs.appendFile(LOG, line + "\n", () => {});
      console.log(line);
      res.writeHead(200).end("ok");
    });
  })
  .listen(PORT, "127.0.0.1", () => console.error(`listening on 127.0.0.1:${PORT}`));
