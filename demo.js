// The live version of the null test. One bar at a time: buy at the open, trail a stop, see what each reader books.
(() => {
  const $ = id => document.getElementById(id), NS = "http://www.w3.org/2000/svg", N = 400;
  const RULES = {
    high: (o, h, l, c, d) => h - l >= d ? h - d : c,
    near: (o, h, l, c, d) => h - o <= o - l ? RULES.high(o, h, l, c, d) : RULES.low(o, h, l, c, d),
    low: (o, h, l, c, d) => o - l >= d ? o - d : h - c >= d ? h - d : c,
    done: (o, h, l, c, d) => o - l >= d ? o - d : c,
    middle: (o, h, l, c, d) => h - l >= d ? (h + l) / 2 : c,
  };
  let sum, sq, tsum, tsq, lsum, n, trace, timer = null, spare = null;
  const normal = () => {
    if (spare !== null) { const v = spare; spare = null; return v; }
    const r = Math.sqrt(-2 * Math.log(1 - Math.random())), a = 2 * Math.PI * Math.random();
    spare = r * Math.sin(a);
    return r * Math.cos(a);
  };
  const vol = () => +$("vol").value, width = () => +$("width").value, rule = () => $("rule").value;

  function bar(keep) {
    const s = vol() / Math.sqrt(N), d = width(), path = keep ? [0] : null;
    let x = 0, h = 0, l = 0, real = null;
    for (let i = 0; i < N; i++) {
      x += s * normal();
      if (x > h) h = x;
      if (x < l) l = x;
      if (real === null && x <= h - d) { real = x; if (keep) path.sold = i + 1; }
      if (keep) path.push(x);
    }
    const booked = RULES[rule()](0, h, l, x, d);
    sum += booked; sq += booked * booked; n++;
    if (h - l >= d) lsum += (h - l) / 2 - d; // the law, from the bar alone
    const r = real === null ? x : real;
    tsum += r; tsq += r * r;
    return { path, h, l, c: x, booked, real: r, sold: real !== null, d };
  }
  const el = (tag, at, text) => {
    const e = document.createElementNS(NS, tag);
    for (const k in at) e.setAttribute(k, at[k]);
    if (text !== undefined) e.textContent = text;
    return e;
  };
  const pct = (v, p = 2) => (v > 0 ? "+" : v < 0 ? "\u2212" : "") + Math.abs(v).toFixed(p) + "%";

  function drawBar(b) {
    const svg = $("day"), W = 330, H = 230;
    svg.replaceChildren();
    const lo = Math.min(b.l, b.booked) - 0.3, hi = b.h + 0.3, X = i => 8 + i / N * 230, Y = v => 12 + (hi - v) / (hi - lo) * (H - 40);
    svg.append(el("line", { x1: 8, x2: W - 40, y1: Y(0), y2: Y(0), stroke: "#e4e4e4" }));
    svg.append(el("polyline", { points: b.path.map((v, i) => `${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join(" "), fill: "none", stroke: "#8a8a8a", "stroke-width": 1.4, "stroke-linejoin": "round" }));
    svg.append(el("line", { x1: 264, x2: 264, y1: Y(b.h), y2: Y(b.l), stroke: "#1a1a1a", "stroke-width": 2 }));
    svg.append(el("line", { x1: 256, x2: 264, y1: Y(0), y2: Y(0), stroke: "#1a1a1a", "stroke-width": 2 }));
    svg.append(el("line", { x1: 264, x2: 272, y1: Y(b.c), y2: Y(b.c), stroke: "#1a1a1a", "stroke-width": 2 }));
    svg.append(el("circle", { cx: 264, cy: Y(b.booked), r: 5, fill: "#257de0", stroke: "#fff", "stroke-width": 2 }));
    svg.append(el("circle", { cx: b.sold ? X(b.path.sold) : X(N), cy: Y(b.real), r: 5, fill: "#00b894", stroke: "#fff", "stroke-width": 2 }));
    svg.append(el("text", { x: 8, y: H - 6 }, "What happened"));
    svg.append(el("text", { x: 264, y: H - 6, "text-anchor": "middle" }, "The bar"));
    $("said").textContent = `The bar reader books ${pct(b.booked)}. The ticks say ${pct(b.real)}${b.sold ? "" : ", and no stop was hit"}.`;
  }

  function drawRun() {
    const svg = $("run"), W = 330, H = 230, L = 46, R = 8;
    svg.replaceChildren();
    if (!trace.length) return;
    const want = rule() === "high" ? lsum / n : rule() === "middle" ? 0 : null;
    const last = trace.slice(Math.floor(trace.length * 0.05)), top = Math.max(0.1, ...last.flatMap(p => [Math.abs(p[1]), Math.abs(p[2])]), Math.abs(want || 0) * 1.15);
    const X = v => L + v / trace[trace.length - 1][0] * (W - L - R), Y = v => 12 + (top - v) / (2 * top) * (H - 40);
    for (const g of [-top, 0, top]) {
      svg.append(el("line", { x1: L, x2: W - R, y1: Y(g), y2: Y(g), stroke: g ? "#e4e4e4" : "#8a8a8a" }));
      svg.append(el("text", { x: L - 6, y: Y(g) + 4, "text-anchor": "end" }, g ? pct(g) : "0"));
    }
    if (want !== null) svg.append(el("line", { x1: L, x2: W - R, y1: Y(want), y2: Y(want), stroke: "#666", "stroke-width": 1.5, "stroke-dasharray": "6 4" }));
    const clamp = v => Math.max(-top, Math.min(top, v));
    for (const [k, color] of [[2, "#00b894"], [1, "#257de0"]])
      svg.append(el("polyline", { points: trace.map(p => `${X(p[0]).toFixed(1)},${Y(clamp(p[k])).toFixed(1)}`).join(" "), fill: "none", stroke: color, "stroke-width": 2, "stroke-linejoin": "round" }));
    svg.append(el("text", { x: L, y: H - 6 }, "Average per trade so far"));
    const err = (s, q) => Math.sqrt(Math.max(0, q / n - (s / n) ** 2) / n);
    $("score").textContent = `${n.toLocaleString("en-US")} trades. Bar reader ${pct(sum / n, 3)} (error ${err(sum, sq).toFixed(3)}). Ticks ${pct(tsum / n, 3)} (error ${err(tsum, tsq).toFixed(3)}).`
      + (want === null ? "" : rule() === "high" ? ` The law, from the bars alone: ${pct(want, 3)}.` : " The law says zero.");
  }
  function clear() {
    sum = sq = tsum = tsq = lsum = n = 0; trace = [];
    $("volOut").textContent = vol().toFixed(1) + "%"; $("widthOut").textContent = width().toFixed(1) + "%";
  }
  function step() {
    let b;
    for (let i = 0; i < 400; i++) b = bar(i === 399);
    trace.push([n, sum / n, tsum / n]);
    if (trace.length > 400) trace = trace.filter((_, i) => i % 2);
    drawBar(b); drawRun();
    if (n >= 400000) stop();
  }
  function stop() { clearInterval(timer); timer = null; $("go").textContent = "Run"; }
  function start() { if (!timer) { timer = setInterval(step, 60); $("go").textContent = "Pause"; } }
  $("go").onclick = () => { if (timer) return stop(); if (n >= 400000) clear(); start(); };
  $("one").onclick = () => { stop(); const b = bar(true); trace.push([n, sum / n, tsum / n]); drawBar(b); drawRun(); };
  for (const id of ["vol", "width", "rule"]) $(id).oninput = () => { clear(); const b = bar(true); trace.push([n, sum / n, tsum / n]); drawBar(b); drawRun(); };
  clear(); drawBar(bar(true)); trace.push([n, sum / n, tsum / n]); drawRun();
})();
