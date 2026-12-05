// Draw a chart spec on the panes: node draw.mjs spec.json
// spec: {end: unix, now: unix, panes: {"0": [item,...]}}; items:
// ["line",price,text,colour,style,width,align] ["rect",time,hi,lo,text,colour,alpha]
// ["seg",t1,p1,t2,p2,text,colour,extend] ["text",time,price,text]
import fs from 'node:fs';
const S = process.env.TV_MCP_SRC || (process.env.HOME + '/mcp/tradingview-mcp/src');
const d = await import(S + '/core/drawing.js');
const pane = await import(S + '/core/pane.js');
const { disconnect } = await import(S + '/connection.js');
const C = { orange: '#ff9800', teal: '#26a69a', blue: '#2962ff', light: '#d1d4dc', dark: '#787b86', white: '#ffffff' };
const RGB = { orange: '255,152,0', teal: '38,166,154', dark: '120,123,134' };
const spec = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const W = C.white;
let n = 0, fail = 0;
for (const [index, items] of Object.entries(spec.panes)) {
  await pane.focus({ index: Number(index) });
  await new Promise((r) => setTimeout(r, 1500));   // let the pane switch take effect before clearing
  await d.clearAll();
  for (const [kind, ...a] of items) {
    let o;
    if (kind === 'line') {
      const [price, text, colour, style = 0, width = 1, align = 'right'] = a;
      o = { shape: 'horizontal_line', point: { time: spec.now, price }, text, overrides: { linecolor: C[colour], linestyle: style, linewidth: width, showLabel: true, textcolor: W, horzLabelsAlign: align, vertLabelsAlign: 'top', fontsize: 11 } };
    } else if (kind === 'rect') {
      const [time, hi, lo, text, colour, alpha = 0.2] = a;
      o = { shape: 'rectangle', point: { time, price: hi }, point2: { time: spec.end, price: lo }, text, overrides: { color: C[colour], backgroundColor: `rgba(${RGB[colour]},${alpha})`, fillBackground: true, showLabel: true, textColor: W, fontSize: 11, horzLabelsAlign: 'right' } };
    } else if (kind === 'seg') {
      const [t1, p1, t2, p2, text, colour, extend = false] = a;
      o = { shape: 'trend_line', point: { time: t1, price: p1 }, point2: { time: t2, price: p2 }, text, overrides: { linecolor: C[colour], linewidth: 2, showLabel: true, textcolor: W, extendRight: extend, fontsize: 11 } };
    } else {
      const [time, price, text, size = 11] = a;
      o = { shape: 'text', point: { time, price }, text, overrides: { color: W, fontsize: size, bold: size > 11 } };
    }
    try { await d.drawShape(o); n++; } catch (e) { fail++; console.log('fail', index, a, e.message); }
  }
}
console.log('drawn', n, 'failed', fail);
await disconnect();
process.exit(0);
