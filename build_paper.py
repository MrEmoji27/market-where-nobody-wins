"""Builds index.html from the result files. paper.pdf is that page, printed from a browser.

Every measured number in the text comes out of a json file made by a script here.
Nothing is typed in by hand, so the words cannot disagree with the data. The
claims are checked first. If one stops being true, there is no paper.

Run first: null_test.py, law.py, exploit.py, and libraries.py.
"""

import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
load = lambda name: json.load(open(os.path.join(HERE, name), encoding="utf-8"))
R, LAW, X, LIB, C, DAYS = (load(n + ".json") for n in ("results", "law", "exploit", "libraries", "checks", "days"))

BLUE, ORANGE, AQUA, INK, SOFT, GRID = "#257de0", "#f47230", "#00b894", "#1a1a1a", "#666", "#e4e4e4"
MAIN, WILD = R["main"], R["volatility 4.0%"]
E = MAIN["engines"]
VOLS = ["volatility 0.5%", "volatility 1.0%", "main", "volatility 2.0%", "volatility 2.5%", "volatility 3.0%", "volatility 4.0%"]
OLD, CAREFUL, TRUE = (X["search"][k] for k in ("old", "careful", "truth"))


def num(v, places=2, unit="%"):
    v = round(v, places)
    return ("+" if v > 0 else "\u2212" if v < 0 else "") + f"{abs(v):.{places}f}{unit}"


bp = lambda v, places=2: num(v / 100, places)
lib = lambda name, ratio: LIB[name]["ratios"][ratio]
stop_pct = lambda name, ratio: num(100 * lib(name, ratio)["mean"], 0)

# --- the claims, checked before a word is written -----------------------------------------------
truth_z = max(abs(r["engines"]["truth"]["bp_per_trade"] / r["engines"]["truth"]["bp_error"]) for r in R.values())
assert truth_z < 2, "the tick engine is not at zero"
for r in R.values():
    parts = r["old_stops"]["ghost_bp_per_trade"] + r["old_stops"]["real_bp_per_trade"]
    assert abs(parts - r["engines"]["old"]["bp_per_trade"]) < 2 * r["engines"]["old"]["bp_error"], "the two errors do not add up"
assert WILD["engines"]["old"]["markets_in_profit_pct"] == 100 and E["old"]["markets_in_profit_pct"] == 0
miss = {k: max(abs(d / e) for d, e in zip(m["difference"]["mean"], m["difference"]["error"]) if e) for k, m in LAW["markets"].items()}
assert max(miss[k] for k in miss if k != "lopsided") < 2 and miss["lopsided"] > 20, "the law"
assert max(abs(v["measured"] / v["predicted"] - 1) for v in LAW["overshoot"].values()) < 0.02
assert all(abs(v["bp"] - v["predicted"]) < 2 * v["error"] for v in LAW["careful"].values())
assert OLD["passed"] == X["markets"] == OLD["strongly_passed"] == OLD["favourite_count"] and OLD["smallest_t"] > 4
assert abs(OLD["real_pct"][0]) < 2 * OLD["real_pct"][1] and TRUE["strongly_passed"] == CAREFUL["strongly_passed"] == 0
assert max(abs(v["mean"] / v["error"]) for v in LIB["ticks"]["ratios"].values()) < 2
for ratio, v in LIB["freqtrade"]["ratios"].items():
    assert abs(v["mean"] - lib("old-stop-first", ratio)["mean"]) < 0.02, "freqtrade and its rule disagree"
for name in ("vectorbt", "backtrader", "backtesting"):
    for ratio, v in LIB[name]["ratios"].items():
        assert abs(v["mean"] - lib("finished-bars", ratio)["mean"]) < 3 * math.hypot(v["error"], lib("finished-bars", ratio)["error"])


# --- figures ------------------------------------------------------------------------------------
def line(x1, y1, x2, y2, color=GRID, width=1.0, extra=""):
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}" {extra}/>'


def text(x, y, words, anchor="start", cls=""):
    return f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" class="{cls}">{words}</text>'


def path(points, color, width=2.0, extra=""):
    return (f'<polyline fill="none" stroke="{color}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round" {extra} points="'
            + " ".join(f"{a:.1f},{b:.1f}" for a, b in points) + '"/>')


def dot(x, y, color, r=4.0, tip=""):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{color}" stroke="#fff" stroke-width="1.5"><title>{tip}</title></circle>'


def svg(w, h, label, *parts):
    return f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{label}">' + "".join(parts) + "</svg>"


def fig_days():
    out, lo, hi = [], 98.2, 103.7
    y = lambda v: 34 + (hi - v) / (hi - lo) * 190
    for k, (name, title) in enumerate((("ghost", "A ghost sale"), ("hindsight", "A hindsight sale"))):
        d, x0 = DAYS[name], 6 + k * 344
        p, x = d["path"], lambda i: x0 + i / 100 * 200
        top, low, i_low = max(p), min(p), p.index(min(p))
        out += [text(x0, 16, title, cls="head"), path([(x(i), y(v)) for i, v in enumerate(p)], "#8a8a8a", 1.5),
                line(x0, y(d["booked"]), x0 + 246, y(d["booked"]), SOFT, 1.5, 'stroke-dasharray="6 4"')]
        bx = x0 + 228
        out += [line(bx, y(top), bx, y(low), INK, 2.5), line(bx - 8, y(p[0]), bx, y(p[0]), INK, 2.5), line(bx, y(p[-1]), bx + 8, y(p[-1]), INK, 2.5)]
        if d["real"] is not None:
            at = min(range(len(p)), key=lambda i: abs(p[i] - d["real"]))
            out += [dot(x(at), y(d["real"]), AQUA, 5.5), text(x(at) + 8, y(d["real"]) + 13, f"really sold, {d['real']:.1f}", cls="end")]
        else:
            out += [dot(x(100), y(p[-1]), AQUA, 5.5), text(x(100) + 4, y(top) - 8, f"never sold, {p[-1]:.1f}", "end", "end")]
        out += [dot(bx, y(d["booked"]), BLUE, 5.5), text(x0 + 252, y(d["booked"]) + 4, f"booked {d['booked']:.1f}", cls="end")]
        out += [text(x0 + 100, 242, "the day, tick by tick", "middle"), text(bx, 242, "its bar", "middle")]
    return svg(678, 250, "Two invented days, tick by tick, with the bar each one leaves behind", *out)


def fig_flip():
    L, T, PW, PH, lo, hi = 52, 14, 430, 214, -50, 125
    x, y = (lambda v: L + 14 + (v - 0.5) / 3.5 * (PW - 14)), (lambda b: T + (hi - b) / (hi - lo) * PH)
    out = []
    for g in (-50, 0, 50, 100):
        out += [line(L, y(g), L + PW, y(g), GRID if g else "#8a8a8a"), text(L - 8, y(g) + 3.5, num(g / 100, 1) if g else "0", "end")]
    out += [text(x(v), T + PH + 16, f"{v:g}%", "middle") for v in (0.5, 1, 1.5, 2, 2.5, 3, 4)]
    out.append(text(L + PW / 2, T + PH + 34, "How much the price moves in a day (volatility)", "middle"))
    for eng, color, name, dy in (("careful", ORANGE, "Careful", -2), ("truth", AQUA, "Ticks", 5), ("old", BLUE, "Old engine", 3.5)):
        pts = [(x(R[k]["sigma"] * 100), y(R[k]["engines"][eng]["bp_per_trade"])) for k in VOLS]
        out.append(path(pts, color))
        out += [dot(a, b, color, tip=f"{name}, {R[k]['sigma']:.1%}: {bp(R[k]['engines'][eng]['bp_per_trade'])}") for (a, b), k in zip(pts, VOLS)]
        out.append(text(pts[-1][0] + 12, pts[-1][1] + dy, f"{name} {bp(R[VOLS[-1]]['engines'][eng]['bp_per_trade'])}", cls="end"))
    return svg(640, 266, "Average result per trade by daily volatility", *out)


def fig_law():
    L, T, PW, PH, lo, hi = 52, 14, 400, 230, -0.35, 1.25
    x, y = (lambda u: L + u / 2.9 * PW), (lambda b: T + (hi - b) / (hi - lo) * PH)
    flip = LAW["flip"]["ratio"]
    out = []
    for g in (-0.25, 0, 0.25, 0.5, 0.75, 1.0):
        out += [line(L, y(g), L + PW, y(g), GRID if g else "#8a8a8a"), text(L - 8, y(g) + 3.5, num(g * 100, 0) if g else "0", "end")]
    out += [text(x(v), T + PH + 16, f"{v:g}", "middle") for v in (0, 0.5, 1, 1.5, 2, 2.5)]
    out += [text(L + PW / 2, T + PH + 34, "How much a bar moves, in stop widths", "middle"),
            line(x(flip), T, x(flip), T + PH, SOFT, 1.5, 'stroke-dasharray="6 4"'), text(x(flip) - 6, T + 10, f"flips at {flip:.3f}", "end")]
    names = {"normal": ("Ordinary noise", BLUE), "fat tails": ("Violent ticks", ORANGE), "calm and wild days": ("Calm and wild days", AQUA)}
    for kind, (name, color) in names.items():
        m = LAW["markets"][kind]
        curve = LAW["curve"] if kind == "normal" else list(zip(LAW["ratios"], m["law"]["mean"]))
        out.append(path([(x(u), y(b)) for u, b in curve if b < hi], color, 2))
        out += [dot(x(u), y(b), color, tip=f"{name}, {u:g}: measured {b:+.3f}, law {w:+.3f}")
                for u, b, w in zip(LAW["ratios"], m["measured"]["mean"], m["law"]["mean"]) if b < hi]
    for i, (name, color) in enumerate(names.values()):
        out += [dot(L + PW + 22, T + 24 + i * 20, color, 5), text(L + PW + 33, T + 28 + i * 20, name, cls="end")]
    out += [text(L + PW + 17, T + 98, "Lines: the law"), text(L + PW + 17, T + 114, "Dots: measured")]
    return svg(640, 282, "The lie per bar against bar volatility, law and measurement", *out)


def shade(v, top=200):
    """Blue for a reported gain, red for a reported loss, gray for zero."""
    t = max(-1, min(1, v / top))
    t = math.copysign(abs(t) ** 0.6, t)
    a, b = (239, 239, 239), ((37, 125, 224) if t > 0 else (220, 60, 61))
    return "#" + "".join(f"{round(p + (q - p) * abs(t)):02x}" for p, q in zip(a, b))


def fig_map():
    out, cw, ch, T = [], 27, 22, 34
    for k, (name, title) in enumerate((("old", "What my simulator reports"), ("truth", "The truth, from ticks"))):
        x0 = 44 + k * 306
        out.append(text(x0, 16, title, cls="head"))
        for i, v in enumerate(reversed(X["vols"])):
            row = X["map"][name][len(X["vols"]) - 1 - i]
            if k == 0:
                out.append(text(x0 - 6, T + i * ch + 15, f"{v:.2%}".replace("0%", "%").replace(".%", "%"), "end"))
            for j, b in enumerate(row):
                out.append(f'<rect x="{x0 + j*cw + 1}" y="{T + i*ch + 1}" width="{cw-2}" height="{ch-2}" rx="2" fill="{shade(b)}">'
                           f'<title>stop {X["trails"][j]:.2%}, volatility {v:.2%}: {bp(b)}</title></rect>')
        for j, t in enumerate(X["trails"]):
            out.append(text(x0 + j * cw + cw / 2, T + 8 * ch + 14, f"{t*100:g}", "middle", "tiny"))
        out.append(text(x0 + 4.5 * cw, T + 8 * ch + 31, "Width of the trailing stop, %", "middle"))
    for i, b in enumerate((-50, -20, -5, 0, 20, 70, 200)):
        out += [f'<rect x="{44 + i*42}" y="258" width="40" height="10" fill="{shade(b)}"/>', text(64 + i * 42, 282, num(b / 100, 2) if b else "0", "middle", "tiny")]
    out.append(text(350, 268, "average reported per trade"))
    return svg(600, 288, "Two maps of the same strategy over stop width and volatility", *out)


def fig_search():
    out, T, H, lo, hi = [], 34, 196, -10, 40
    y = lambda v: T + (hi - v) / (hi - lo) * H
    x = lambda day: 44 + day / 750 * 480
    for g in (-10, 0, 10, 20, 30, 40):
        out += [line(44, y(g), 524, y(g), GRID if g else "#8a8a8a"), text(38, y(g) + 3.5, num(g, 0) if g else "0", "end")]
    out += [line(x(500), T - 12, x(500), T + H, INK, 1), text(x(500) - 8, T - 4, "500 days it learned from", "end", "end"),
            text(x(500) + 8, T - 4, "250 days it never saw", cls="end")]
    for c in X["curves"]["old"]:
        out.append(path([(x(i), y(v)) for i, v in enumerate(c["seen"]) if i % 4 == 0], BLUE, 1, 'opacity=".55"'))
    for key, color in (("real", AQUA), ("later", BLUE)):
        for c in X["curves"]["old"]:
            out.append(path([(x(500 + i), y(v)) for i, v in enumerate(c[key]) if i % 4 == 0], color, 1.2, 'opacity=".75"'))
    mean = lambda key: sum(c[key][-1] for c in X["curves"]["old"]) / len(X["curves"]["old"])
    out += [dot(538, y(mean("later")), BLUE, 5), text(548, y(mean("later")) + 0, "What the", cls="end"), text(548, y(mean("later")) + 14, "simulator says", cls="end"),
            dot(538, y(mean("real")), AQUA, 5), text(548, y(mean("real")) + 4, "What the ticks say", cls="end")]
    out += [text(x(v), T + H + 16, str(v), "middle") for v in (0, 250, 500, 750)] + [text(x(375), T + H + 33, "Day", "middle")]
    return svg(660, 268, "Account value of the optimizer's favourite strategy, twelve markets", *out)


# --- tables -------------------------------------------------------------------------------------
NAMES = {"old": "Old", "gap": "Gap", "careful": "Careful", "truth": "Ticks"}
rows = lambda items: "".join("<tr><th>" + r[0] + "</th>" + "".join(f"<td>{c}</td>" for c in r[1:]) + "</tr>" for r in items)
table1 = rows([NAMES[k], bp(v["bp_per_trade"]), f"&plusmn;{v['bp_error']/100:.3f}%", f"{v['win_rate_pct']:.1f}%", num(v["return_pct"]),
               f"{v['markets_in_profit_pct']:.1f}%"] for k, v in E.items() if k in NAMES)
table2 = rows([f"{R[k]['sigma']*100:.1f}%", f"{s['ghost_pct']:.1f}%", bp(s["ghost_bp_per_trade"]), bp(s["real_bp_per_trade"]),
               bp(s["ghost_bp_per_trade"] + s["real_bp_per_trade"]), bp(R[k]["engines"]["old"]["bp_per_trade"])]
              for k in VOLS for s in [R[k]["old_stops"]])
table3 = rows([name, num(s["seen_pct"][0], 1), num(s["later_pct"][0], 1), num(s["real_pct"][0], 1), f"{s['passed']} of {X['markets']}", f"{s['strongly_passed']} of {X['markets']}"]
              for name, s in (("Old", OLD), ("Careful", CAREFUL), ("Ticks", TRUE)))
ver = lambda n: LIB[n]["version"]
table4 = "".join(f"<tr><th>{a}{b and '<span>' + b + '</span>'}</th>" + "".join(f"<td>{stop_pct(k, r)}</td>" for r in ("0.8", "1.5", "3.0")) + "</tr>" for a, b, k in (
    ("High first", "my old bot", "high-first"),
    ("Old stop, then the high, then the low again", f"freqtrade&nbsp;{ver('freqtrade')}, the real program", "freqtrade"),
    ("Nearest extreme first", "the default TradingView describes [10]. I tested the rule, not the site", "nearest-first"),
    ("Low first", "the guess that sounds careful", "low-first"),
    ("Finished bars only", f"vectorbt&nbsp;{ver('vectorbt')}. backtrader&nbsp;{ver('backtrader')} and backtesting.py&nbsp;{ver('backtesting')} come out alike", "vectorbt"),
    ("Ticks, the truth", "", "ticks")))
w = C["walk_forward"]
table5 = "".join(f"<tr><th>{a}</th><td class=l>{b}</td></tr>" for a, b in [
    ("Tested on data it had already seen",
     f"A walk-forward test should only count trades made after the training period. {w['early']} of {w['trades']} were made before it. "
     f"The total then counted the same trades again and again: {w['trades']} trades, {w['distinct']} different ones."),
    ("A strategy that could not trade",
     f"The moving average strategy asked for 10 days of prices and needed 23. The backtester gave it exactly 10. In {C['ema']['crossings']} real "
     f"crossings it made {C['ema']['trades']} trades. No error. Just a zero that looked like a result."),
    ("Drawdown from the wrong peak",
     f"An account went from 100 to 50, then to 1,000. That is a {C['drawdown']['true']}% fall. It reported {C['drawdown']['reported']}%, because it divided by the "
     f"highest point ever reached, including points that came later."),
    ("Time in the market", f"An account that held something on {C['exposure']['held']} of {C['exposure']['bars']} days was reported as {C['exposure']['reported']}% invested."),
    ("Two stocks, two calendars",
     f"Stocks were lined up by row number, not by date. Give one a shorter history and the same step was {C['align']['days']} days apart for the two. One of them was trading in the future."),
    ("One name, two formulas",
     f"The code had two RSI indicators, both called RSI. They were {C['rsi']['mean_gap']} points apart on average and disagreed about \u201cbelow 45, buy\u201d on {C['rsi']['disagree_pct']}% of days."),
    ("Stops that switched themselves off",
     "\u201cMay I open another trade?\u201d was asked before the stops were checked, and a no ended the scan. Hold the maximum number of positions and no stop was looked at again."),
])

FORMULA = """<math display="block"><mfrac><mrow><mtext>lie per bar</mtext></mrow><mi>d</mi></mfrac><mo>=</mo><mn>4</mn><mi>u</mi>
<munderover><mo>&#x2211;</mo><mrow><mi>k</mi><mo>=</mo><mn>1</mn></mrow><mi>&#x221E;</mi></munderover><msup><mrow><mo>(</mo><mn>&#x2212;1</mn><mo>)</mo></mrow><mrow><mi>k</mi><mo>&#x2212;</mo><mn>1</mn></mrow></msup>
<mi>&#x3C6;</mi><mrow><mo>(</mo><mi>k</mi><mo>/</mo><mi>u</mi><mo>)</mo></mrow><mo>&#x2212;</mo><mn>8</mn>
<munderover><mo>&#x2211;</mo><mrow><mi>k</mi><mo>=</mo><mn>1</mn></mrow><mi>&#x221E;</mi></munderover><msup><mrow><mo>(</mo><mn>&#x2212;1</mn><mo>)</mo></mrow><mrow><mi>k</mi><mo>&#x2212;</mo><mn>1</mn></mrow></msup>
<mi>k</mi><mspace width="0.15em"/><mi>Q</mi><mrow><mo>(</mo><mi>k</mi><mo>/</mo><mi>u</mi><mo>)</mo></mrow></math>"""

total_markets = sum(r["markets"] for r in R.values())
shoot, tiny = LAW["overshoot"], LAW["careful"]
docs, fine = lib("freqtrade-docs", "1.5"), lib("freqtrade-fine", "1.5")
small = math.ceil(100 * max(abs(lib(k, r)["mean"] - lib("ticks", r)["mean"]) for r in ("0.2", "0.25", "0.3")
                            for k in ("high-first", "low-first", "nearest-first", "old-stop-first")))
assert small <= 2
miles, grain = lib("freqtrade-miles", "10.0"), lib("vectorbt-fine", "3.0")
assert all(v["mean"] < 0 for v in LIB["freqtrade-miles"]["ratios"].values())
mid_cut = 1 - E["middle"]["bp_per_trade"] / E["gap"]["bp_per_trade"]

DEMO = f"""<section class="live"><h2>Try it</h2>
<p>This runs in your browser, on prices it invents as you watch. Every trade buys at the open, trails a stop, and is out by the close. Blue is what the bar reader books. Green is what the ticks did. The dashed line is the law.</p>
<div class="controls"><label>Volatility <output id="volOut"></output><input id="vol" type="range" min="0.5" max="5" step="0.1" value="1.5"></label>
<label>Stop width <output id="widthOut"></output><input id="width" type="range" min="0.5" max="4" step="0.1" value="1.5"></label>
<label>Reads the bar<select id="rule"><option value="high">High first</option><option value="near">Nearest extreme first</option><option value="low">Low first</option><option value="done">Finished bars only</option><option value="middle">High first, sold at the middle</option></select></label>
<button id="go">Run</button><button id="one">One day</button></div>
<div class="panes"><svg id="day" viewBox="0 0 330 230" role="img" aria-label="One day and its bar"></svg><svg id="run" viewBox="0 0 330 230" role="img" aria-label="Running average per trade"></svg></div>
<p class="cap" id="said"></p><p class="cap" id="score" aria-live="off"></p></section>
<script>{open(os.path.join(HERE, 'demo.js'), encoding='utf-8').read()}</script>"""

HTML = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>The Market Where Nobody Wins</title>
<style>
@page {{ size: A4; margin: 20mm 21mm 19mm; }}
* {{ box-sizing: border-box; }}
:root {{ color-scheme: light; }}
body {{ font: 10.6pt/1.47 Charter, "Bitstream Charter", Cambria, Georgia, serif; color: {INK}; background: #fff; margin: 0 auto; max-width: 168mm; }}
@media screen {{ body {{ font-size: 17px; max-width: 720px; padding: 40px 20px 80px; }} }}
h1 {{ font-size: 2.15em; line-height: 1.12; margin: 0 0 3pt; letter-spacing: -.01em; text-wrap: balance; }}
.sub {{ font-size: 1.18em; line-height: 1.35; color: #444; margin: 0 0 9pt; text-wrap: balance; }}
.by {{ font-size: .94em; color: #555; margin: 0 0 14pt; }}
h2 {{ font-size: 1.28em; margin: 17pt 0 5pt; break-after: avoid; }}
p {{ margin: 0 0 7.5pt; orphans: 3; widows: 3; }}
.abs {{ border-top: 1px solid #bbb; border-bottom: 1px solid #bbb; padding: 9pt 0 2pt; margin-bottom: 4pt; }}
.law {{ text-align: center; font-size: 1.2em; margin: 10pt 0 11pt; break-inside: avoid; }}
.proof {{ border-left: 1px solid #bbb; padding-left: 12pt; break-inside: avoid; }}
math {{ font-family: "Cambria Math", "STIX Two Math", "Latin Modern Math", math; margin: 8pt 0 10pt; }}
ul, ol {{ margin: 0 0 8pt; padding-left: 17pt; }} li {{ margin-bottom: 4pt; }}
figure {{ margin: 10pt 0 12pt; break-inside: avoid; }}
figcaption, .cap {{ font-size: .87em; line-height: 1.38; color: #444; margin: 0 0 5pt; break-after: avoid; }}
svg {{ width: 100%; height: auto; display: block; }}
svg text {{ font: 11px "Segoe UI", Arial, sans-serif; fill: {SOFT}; }} svg text.end {{ fill: {INK}; }} svg text.head {{ fill: {INK}; font-weight: 600; font-size: 12px; }} svg text.tiny {{ font-size: 9.5px; }}
table {{ border-collapse: collapse; width: 100%; font-size: .89em; line-height: 1.36; font-variant-numeric: lining-nums tabular-nums; margin: 0 0 11pt; }}
thead {{ display: table-header-group; }}
thead th {{ font-weight: 600; border-bottom: 1px solid {INK}; text-align: right; vertical-align: bottom; padding: 3pt 0 3pt 9pt; }}
tbody th {{ font-weight: 600; text-align: left; vertical-align: top; padding: 3.5pt 0; }}
tbody th span {{ display: block; font-weight: 400; color: #555; }}
thead th:first-child {{ text-align: left; padding-left: 0; }}
td {{ text-align: right; padding: 3.5pt 0 3.5pt 9pt; vertical-align: top; }} td.l {{ text-align: left; }}
tbody tr {{ border-bottom: 1px solid #dedede; break-inside: avoid; }}
.wide tbody th {{ width: 31%; padding-right: 6pt; }}
code, pre {{ font: .86em/1.45 Consolas, "Cascadia Mono", monospace; }} pre {{ background: #f4f4f2; padding: 7pt 9pt; margin: 0 0 9pt; overflow-x: auto; break-inside: avoid; }}
.refs {{ font-size: .89em; }} a {{ color: inherit; overflow-wrap: anywhere; }}
.live {{ border-top: 1px solid #bbb; border-bottom: 1px solid #bbb; margin: 22px 0; padding-bottom: 8px; }}
.controls {{ display: flex; flex-wrap: wrap; gap: 12px 20px; align-items: end; font: 14px "Segoe UI", Arial, sans-serif; margin: 4px 0 14px; }}
.controls label {{ display: grid; gap: 4px; }} .controls input, .controls select {{ width: 150px; accent-color: {INK}; }}
.controls button, .controls select {{ font: inherit; min-height: 34px; padding: 4px 14px; border: 1px solid #888; border-radius: 4px; background: #fff; color: {INK}; }}
.controls button:hover {{ background: #f1f1ef; }} .controls :focus-visible {{ outline: 2px solid {BLUE}; outline-offset: 2px; }}
.panes {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(270px, 1fr)); gap: 16px; margin-bottom: 8px; }}
@media screen and (max-width: 600px) {{ .scroll, figure {{ overflow-x: auto; }} .scroll table {{ min-width: 520px; }} .scroll table.fits {{ min-width: 0; }}
  figure svg {{ width: 580px; }} figcaption {{ position: sticky; left: 0; }} math {{ overflow-x: auto; }} }}
@media print {{ .live {{ display: none; }} }}
</style></head><body>

<h1>The Market Where Nobody Wins</h1>
<p class="sub">How a trading simulator lies, by exactly how much, and why the usual check misses it</p>
<p class="by">Zemo &middot; 26 December 2026</p>

<div class="abs"><p><b>Summary.</b> I built a trading bot with a simulator to test it. Then I gave the simulator a market with no way to win: invented prices, fair by construction.
An honest simulator has to report zero. Mine reported a loss of {abs(E['old']['bp_per_trade'])/100:.2f}% a trade in ordinary markets and a gain of {WILD['engines']['old']['bp_per_trade']/100:.2f}% a trade in wild ones.
One guess did it: that each day's high came before its low. I work out what that guess costs. On average each sale it makes is wrong by <b>half the day's range, minus the width of the stop</b>.
Then I let an optimizer loose on it. It found a strategy that made {OLD['later_pct'][0]:.0f}% on {X['check_days']} days it had never seen, and it did that in {OLD['passed']} markets out of {X['markets']}. The true figure was zero.
Testing on unseen data did not catch it, because the bug is there on the unseen days too. Other tools make guesses like it.</p></div>

<h2>1. The test</h2>
<p>You cannot check a simulator with real prices. If it says you made 6%, was that the strategy or the simulator? Nobody knows the right answer, so nobody can mark the work. Weyuker called programs like that non-testable [1].</p>
<p>So use a market where the right answer is known. Make every price up. At each step, the average of all the places the price could go next is exactly where it is now.
Such a price is called a martingale, and there is a theorem about it: no rule that only looks backward can expect to gain or lose [2]. Buy when you like. Sell when you like. The average is zero, before costs.</p>
<p>That gives a test with a pass mark. <b>Run the simulator on fair prices, charge no fees, and see if the average is zero.</b> If it is not, the number you see belongs to the simulator.</p>
<p>Testing against pure chance is an old idea. White used it to ask whether the best of many strategies was only luck [3], and Bailey and others showed how easily luck passes for skill [4].
They were testing strategies. I am pointing it at the machine. I am not the first to do that either: this month a Go library checked its own stops on a random walk [11].</p>

<h2>2. The setup</h2>
<p>Each market has 10 stocks and 300 days. The first 50 days are only for warming up. An ordinary day moves {MAIN['sigma']*100:.1f}%, and a quarter of that movement (measured as variance) happens overnight, as a gap.
Inside the day the price takes {MAIN['ticks']} small steps, called ticks. From the ticks I make the usual daily bar: open, high, low, close.</p>
<p>The strategy is the one my bot shipped with. It buys at the close after a dip (RSI under 45 and the price up on the day). It sells when RSI passes 60, when the price is 2% under the entry, or by a trailing stop:
once the price has been 1% up, sell if it falls 1.5% from its highest point. At most three positions, each 5% of the account. The strategy does not matter here. On fair prices they are all worth zero.</p>
<p>Four engines trade the same prices by the same rules. They differ only in what they believe about a bar.</p>
<ul>
<li><b>Old.</b> What my bot did. It takes the day's high first, moves the trailing stop up, and then looks at the low. A stop always fills at exactly the stop price.</li>
<li><b>Gap.</b> The same, but if the day opens under a stop that was already there, it fills at the open.</li>
<li><b>Careful.</b> As Gap, and today's trailing stop only knows the highs of finished days.</li>
<li><b>Ticks.</b> No bars at all. It walks the steps the bars were made from. This is the truth, because it is the market itself.</li>
</ul>
<p>I rewrote the old engine to be small and fast. To be sure it was the same machine, I ran the real one next to it on {C['match']['markets']} markets. All {C['match']['trades']:,} trades were identical: same stock, same days, same prices, same size.</p>

<h2>3. The result</h2>
<p class="cap"><b>Table 1.</b> {MAIN['markets']:,} fair markets, ordinary volatility. The right answer in the first column is zero. Error is one standard error. The account column is the average change over 250 days, with at most 15% of the account in the market.</p>
<div class="scroll"><table><thead><tr><th>Engine</th><th>Average per trade</th><th>Error</th><th>Trades won</th><th>Account</th><th>Markets in profit</th></tr></thead><tbody>{table1}</tbody></table></div>
<p>The tick engine passes. In all {len(R)} setups I tried, its average stayed within {math.ceil(truth_z * 10) / 10:.1f} standard errors of zero. The old engine fails, and not by a little. It turned {MAIN['markets']:,} fair markets into {MAIN['markets']:,} losses.</p>
<p>That is backwards. The usual warning is that backtests flatter you. So I changed one thing, how much the price moves in a day, and the error changed sign.</p>
<figure><figcaption><b>Figure 1.</b> Average result per trade on fair prices. Every point should sit on the zero line. {WILD['markets']} markets per point, {MAIN['markets']:,} at 1.5%.</figcaption>{fig_flip()}</figure>
<p>At {WILD['sigma']*100:.0f}% a day, the old engine wins {WILD['engines']['old']['win_rate_pct']:.0f}% of its trades and grows the account by {WILD['engines']['old']['return_pct']:.0f}% in 250 days.
It shows a profit in every one of {WILD['markets']} markets, out of nothing.</p>
<p>This is worse than an engine that always flatters. An engine like that is wrong in one direction, and you could learn to distrust it. This one ranks. Give it a list of stocks and it will tell you, with great confidence, to trade the wild ones and leave the ordinary ones alone. The market said nothing of the kind.</p>

<h2>4. Two errors</h2>
<p>A daily bar tells you the high and the low. It does not tell you which came first [5]. My engine assumed the high did, every day. That one guess makes two errors, and they pull opposite ways.</p>
<figure><figcaption><b>Figure 2.</b> Two invented days, both bought at 100. The dashed line is the stop my engine worked out from the day's high. Blue is the sale it booked. Green is what really happened.</figcaption>{fig_days()}</figure>
<p><b>Ghost sales.</b> The price dips first and climbs after. The engine sees the high, lifts the stop, sees the earlier low under the new stop, and sells. No tick ever hit that stop. At ordinary volatility {MAIN['old_stops']['ghost_pct']:.0f}% of all the stops it booked were ghosts.
On average each one sold {abs(MAIN['old_stops']['ghost_bp_each'])/100:.1f}% below where the day ended.</p>
<p><b>Hindsight sales.</b> The stop was really hit, but early, on the way to the day's high. The engine sells 1.5% under the day's <i>final</i> high instead. In a calm market the two are close. In a wild one the final high is far away, and that is a gift of {WILD['old_stops']['real_bp_each']/100:.2f}% a stop.</p>
<p>An explanation should add up. On fair prices, the fair value of a ghost is the closing price, and the fair value of a real stop is the tick that hit it. So I can price both errors and add them.</p>
<p class="cap"><b>Table 2.</b> The two errors, per trade, against what the old engine reported.</p>
<div class="scroll"><table><thead><tr><th>Volatility</th><th>Stops that were ghosts</th><th>Ghost sales</th><th>Hindsight sales</th><th>Sum</th><th>Reported</th></tr></thead><tbody>{table2}</tbody></table></div>
<p>They add up, within the noise, in all {len(R)} setups. If there is a third error, it is too small to see. Filling at the stop when the market opened far below it is a separate lie, and the one most people know. Here it was worth only {(E['old']['bp_per_trade']-E['gap']['bp_per_trade'])/100:.2f}% a trade.</p>

<h2>5. The law</h2>
<p>I wanted to know why the sign flips, and where. It turns out you can work it out on paper, in a few lines.</p>
<p>Take one bar. The price is fair, and the path inside the bar is as likely upside down as the right way up. Call the range <i>R</i>, the high minus the low. A stop trails the price by a width <i>d</i>. An engine that puts the high first sells at the high minus <i>d</i>, on every bar where <i>R</i> is at least <i>d</i>. On average, for bars of range <i>R</i>, that sale is wrong by</p>
<p class="law"><b><i>R</i> / 2 &minus; <i>d</i></b></p>
<p class="proof"><b>Proof.</b> Turn every path upside down. The high becomes minus the low, the low becomes minus the high, the close becomes minus the close, and the range stays the same. The flipped market is just as likely as the original.
So for any given range, the average distance from the high down to the close equals the average distance from the close down to the low. The two distances add up to <i>R</i>. Each one is <i>R</i>/2.
The price is fair, so a position is worth what it closes at, whether or not a stop took you out on the way. Selling at the high minus <i>d</i> beats the close by <i>R</i>/2 &minus; <i>d</i>. That is all of it.</p>
<p><b>Range under two stops: it robs you. Range over two stops: it pays you.</b> That is why the line in Figure 1 crosses zero. Nothing about trading is in there. It is geometry.</p>
<p>It needs no ticks. The range is in the bar you already have. And it does not care what kind of noise the market makes, as long as the noise has no favourite direction.</p>
<figure><figcaption><b>Figure 3.</b> The lie per bar, as a share of the stop width, in three kinds of fair market. {LAW['bars']:,} bars each. Nothing was fitted.</figcaption>{fig_law()}</figure>
<p>If the ticks are endless and tiny, the range has a known distribution, due to Feller [6]. Put it in and you get the average over all bars. Here <i>u</i> is how much a bar moves, in stop widths, &phi; is the bell curve and <i>Q</i> is its upper tail.</p>
{FORMULA}
<p>It crosses zero at <i>u</i> = {LAW['flip']['ratio']:.4f}, where the average range is {LAW['flip']['mean_range_in_trails']:.2f} stop widths. The worst loss is {abs(LAW['worst']['lie'])*100:.0f}% of the stop, at <i>u</i> = {LAW['worst']['ratio']:.2f}. The gain has no ceiling.</p>
<p>In all three markets of Figure 3, over {len(LAW['ratios'])} ratios each, the law never missed by more than {math.ceil(max(miss[k] for k in miss if k != 'lopsided') * 10) / 10:.1f} standard errors. Then I tried to break it, with a market that rises slowly and falls suddenly. It is still fair, but upside down it is a different market. The law missed by {miss['lopsided']:.0f} standard errors. Good. The proof needs that condition, and the test can see when it is gone.</p>
<p>My bot is not one bar. It carries its highest price from day to day and has other ways to sell. So for the bot the law is a guide and not an equation. Its sign flips between 2% and 2.5% a day. The law says {LAW['flip']['ratio'] * 1.5 / math.sqrt(0.75):.1f}%.</p>
<p><b>The last crumb.</b> The careful engine is nearly honest, but it reads {bp(E['careful']['bp_per_trade'])}. It fills exactly at the stop, and real ticks jump a little past it. How far is also known: 0.5826 of a tick's usual size, a constant used to price barrier options [7].
For {100} ticks a bar that predicts {shoot['100']['predicted']:.4f} of the bar's volatility. I measured {shoot['100']['measured']:.4f}. For the bot it predicts {bp(tiny['25']['predicted'])} at 25 ticks a day and {bp(tiny['400']['predicted'])} at 400. I measured {bp(tiny['25']['bp'])} and {bp(tiny['400']['bp'])}, give or take {tiny['400']['error']/100:.2f}%. So that error has a name too, and it goes away as ticks get finer.</p>

<h2>6. The check everybody trusts</h2>
<p>There is a standard defence against fooling yourself. Tune the strategy on one stretch of history. Then test it on a later stretch it has never seen. If it only got lucky, the luck runs out there.</p>
<p>I did that, properly, inside the lying engine. {X['versions']} versions of the strategy, {X['pick_days']} days to choose the best one, {X['check_days']} later days to check it. {X['markets']} fair markets at ordinary volatility, where my engine is supposed to be the pessimist.</p>
<figure><figcaption><b>Figure 4.</b> The optimizer's favourite in twelve of the {X['markets']} markets. Change in the account, in percent. Both sets of lines on the right are the same strategy on the same days.</figcaption>{fig_search()}</figure>
<p class="cap"><b>Table 3.</b> The same procedure run inside three engines. Account change, average of {X['markets']} markets. \u201cStrong pass\u201d means a t-statistic over 4 on the unseen days, a level chance should reach about once in 30,000 tries.</p>
<div class="scroll"><table><thead><tr><th>Engine</th><th>Days it learned from</th><th>Unseen days</th><th>Unseen days, on ticks</th><th>Passed</th><th>Strong pass</th></tr></thead><tbody>{table3}</tbody></table></div>
<p>Inside an honest engine the defence works. The favourite looks good on the days it learned from, and on the unseen days it falls back to about zero. That is what the check is for.</p>
<p>Inside the lying engine it passes every time. {num(OLD['later_pct'][0], 1)} on days it had never seen. {OLD['later_wins_pct']:.0f}% of trades won. The weakest of the {X['markets']} markets had a t-statistic of {OLD['smallest_t']}. The average trade made {OLD['later_trade_bp'][0]/100:.2f}%, so it would survive ordinary fees too. On ticks, the same strategy on the same days made {num(OLD['real_pct'][0], 1)}, give or take {OLD['real_pct'][1]:.1f}. That is zero.</p>
<p><b>Testing on unseen data answers one question: was this luck? It was not luck.</b> The bug is there on the unseen days as well. It is the steadiest edge you will ever find, and it pays nothing.</p>
<p>Look at what the optimizer chose. In all {X['markets']} markets it picked a {OLD['favourite_trail_pct']:.1f}% trailing stop, the narrowest one I let it have. It had no idea there was a bug. It just went to where the range is many stops wide, because the law pays best there. An optimizer is a machine for finding the holes in your simulator.</p>
<figure><figcaption><b>Figure 5.</b> Every stop width against every volatility. Blue is a reported gain, red a reported loss, gray is zero. Vertical: how much the price moves in a day.</figcaption>{fig_map()}</figure>
<p>The left map has hills and valleys. You could write a book about it: use tight stops in fast markets, avoid medium ones. The right map is the same strategy on the same prices. There is nothing there.</p>

<h2>7. It is not only me</h2>
<p>I took one plain trade, always in, one trailing stop, no fees, and gave it to every way of reading a bar I could find. Where a public library does it, I ran the library itself on the same kind of invented prices.</p>
<p class="cap"><b>Table 4.</b> What each one reports per trade, as a percentage of the stop width. The right answer is zero. Columns: how much a bar moves, in stop widths. With a 2% stop, 1.5 means a bar that moves 3%.</p>
<div class="scroll"><table class="fits"><thead><tr><th>How it reads the bar</th><th>0.8</th><th>1.5</th><th>3</th></tr></thead><tbody>{table4}</tbody></table></div>
<p><b>There is no safe guess.</b> High first robs you or pays you. Nearest first pays you. Even low first, the one that sounds careful, pays you, because it only sells at the stop on days it already knows ended below it.</p>
<p><b>freqtrade</b> is a popular open source trading bot. It writes its rule down in the open: \u201cHigh happens first\u201d [9]. But it tests the low against the old stop before it moves the new one, so it keeps the ghosts and loses the gifts. It errs on the side of loss, which is the better side. It is still a big error.
With the trailing stop example from its own documentation, on daily bars that move 3%, it reports {num(docs['mean'] * 2)} a trade in a market where the truth is zero. In 2021 Brook Miles showed the same rule going the other way, with very tight stops turning $2,500 into $65,150 in 11 days on paper [8]. I ran that strategy through today's version, on fair prices with bars that move 1%. It no longer flatters: {num(miles['mean'] * 0.1)} a trade.</p>
<p>It also ships the cure. Give it one-hour bars inside the daily ones and the same run reads {num(fine['mean'] * 2)}, give or take {fine['error'] * 2:.2f}. The error is still there, but now it is the error of a small bar.</p>
<p><b>vectorbt, backtrader and backtesting.py</b> only trail from bars that are finished. They come out nearly honest. What is left is the crumb from section 5. With 16 times as many ticks, vectorbt's {stop_pct('vectorbt', '3.0')} became {stop_pct('vectorbt-fine', '3.0')}, give or take {grain['error'] * 100:.0f}.</p>
<p><b>And there is a patch.</b> The proof says that, for a given range, the average close is the middle of the bar. So if you must sell inside a bar, book the middle and not the stop. For a single bar that is exactly fair on average. In my bot, which remembers old highs, it removed {mid_cut * 100:.0f}% of the error at ordinary volatility and {(1 - WILD['engines']['middle']['bp_per_trade'] / WILD['engines']['gap']['bp_per_trade']) * 100:.0f}% in wild markets. A patch. Use finished bars or ticks.</p>

<h2>8. Other lies in the same code</h2>
<p>The null test finds errors in prices. It does not find everything. These came from reading my old code and running it, on invented prices again.</p>
<p class="cap"><b>Table 5.</b> What else was wrong. I reran each one for this paper.</p>
<table class="wide"><tbody>{table5}</tbody></table>
<p>None of these crashed. That is the point. A broken simulator does not stop. It gives you a number, and the number has two decimals.</p>

<h2>9. How to build one that does not lie</h2>
<ol>
<li><b>Run the null test on every change.</b> Fair prices, no fees, average zero. It takes a minute. If the average moves, the change does not go in.</li>
<li><b>Fill from ticks.</b> Bars are for drawing on the screen.</li>
<li><b>If all you have is bars, trail from finished ones.</b> Never let today's high move today's stop.</li>
<li><b>Keep the bar small next to the stop.</b> If the usual range is under half the stop width, every guess I tried landed within {small:.0f}% of a stop from the ticks.</li>
<li><b>Trade at the next price.</b> Never at the one that made you decide.</li>
<li><b>Look at stops before anything else.</b> Nothing gets to skip them.</li>
<li><b>One engine.</b> Backtest, replay and live run the same code. My old project had four, and they disagreed.</li>
<li><b>Same seed, same result.</b> So that somebody else can catch you.</li>
</ol>
<p>I am dropping the bot. ZeroBot will not trade real markets. The simulator is the part worth keeping, and I will build the next one from these rules, with an invented market where the truth is always known. None of that exists yet.</p>

<h2>10. What this does not show</h2>
<ul>
<li>The law is about one bar, small moves, and a market with no favourite direction. Real stocks tend to fall faster than they rise. There it is an estimate.</li>
<li>One strategy, one shape of stop, buying only. The numbers in Tables 1 to 3 belong to that strategy. The reason behind them does not.</li>
<li>Invented ticks are tidy. Real ones come in bursts, with gaps and spreads.</li>
<li>No fees and no slippage. That is on purpose, because the test needs a known answer.</li>
<li>Table 4 is one trade in one setup. It is not a review of those projects. freqtrade needs an exchange, so I gave it a fake one. I also rebuilt its rule by hand, and the two agree to within {max(abs(v['mean'] - lib('old-stop-first', k)['mean']) for k, v in LIB['freqtrade']['ratios'].items()) * 100:.0f}% of a stop at every ratio.</li>
<li>Passing the null test does not make a strategy good. It makes the report worth reading.</li>
<li>I have not seen the law written down anywhere. That does not mean nobody has. If you know where, tell me.</li>
<li>Table 5 comes from the old project, which is private. You can rerun everything else. For Table 5 you have to take my word.</li>
</ul>

{DEMO}

<h2>11. Run it yourself</h2>
<p>The code, the results and a live version of this paper are at <a href="https://github.com/MrEmoji27/market-where-nobody-wins">github.com/MrEmoji27/market-where-nobody-wins</a>. Python and numpy, no network. The first three take about a minute each on my machine. The last wants each library in its own environment. The seeds are fixed, so you get my numbers.</p>
<pre>python null_test.py     Tables 1 and 2, Figure 1    {total_markets:,} markets
python law.py           section 5, Figure 3
python exploit.py       Table 3, Figures 4 and 5
python libraries.py     Table 4, one library at a time</pre>
<p>To test your own simulator, take <code>market()</code> from the first file, turn the ticks into bars, feed them in with fees off, and look at the average. You already know what it should say.</p>

<h2>Notes and references</h2>
<p class="refs">This is about software. It is not advice about any investment. No real price or company was used. The code review, the experiments, the proof and the draft were done with an AI tool.</p>
<ol class="refs">
<li>E. J. Weyuker, \u201cOn Testing Non-Testable Programs\u201d, <i>The Computer Journal</i> 25(4), 1982, pp. 465\u2013470. <a href="https://doi.org/10.1093/comjnl/25.4.465">doi.org/10.1093/comjnl/25.4.465</a></li>
<li>D. Williams, <i>Probability with Martingales</i>, Cambridge University Press, 1991. See optional stopping.</li>
<li>H. White, \u201cA Reality Check for Data Snooping\u201d, <i>Econometrica</i> 68(5), 2000, pp. 1097\u20131126. <a href="https://doi.org/10.1111/1468-0262.00152">doi.org/10.1111/1468-0262.00152</a></li>
<li>D. H. Bailey, J. M. Borwein, M. L\u00f3pez de Prado and Q. J. Zhu, \u201cPseudo-Mathematics and Financial Charlatanism: The Effects of Backtest Overfitting on Out-of-Sample Performance\u201d, <i>Notices of the AMS</i> 61(5), 2014, pp. 458\u2013471.</li>
<li>For the same question on real gold prices, with a fixed stop and target, see R. Baraja, \u201cOne bar, two answers\u201d, 16 December 2026. <a href="https://www.mql5.com/en/blogs/post/785096">mql5.com/en/blogs/post/785096</a></li>
<li>W. Feller, \u201cThe Asymptotic Distribution of the Range of Sums of Independent Random Variables\u201d, <i>Annals of Mathematical Statistics</i> 22(3), 1951, pp. 427\u2013432. <a href="https://doi.org/10.1214/aoms/1177729589">doi.org/10.1214/aoms/1177729589</a></li>
<li>M. Broadie, P. Glasserman and S. Kou, \u201cA Continuity Correction for Discrete Barrier Options\u201d, <i>Mathematical Finance</i> 7(4), 1997, pp. 325\u2013349. <a href="https://doi.org/10.1111/1467-9965.00035">doi.org/10.1111/1467-9965.00035</a></li>
<li>B. Miles, \u201cBacktesting Traps\u201d, 12 April 2021. <a href="https://brookmiles.github.io/freqtrade-stuff/2021/04/12/backtesting-traps">brookmiles.github.io/freqtrade-stuff/2021/04/12/backtesting-traps</a></li>
<li>freqtrade documentation, \u201cBacktesting\u201d, section \u201cAssumptions made by backtesting\u201d, read 26 December 2026. <a href="https://www.freqtrade.io/en/stable/backtesting/">freqtrade.io/en/stable/backtesting</a></li>
<li>TradingView, Pine Script documentation, \u201cStrategies\u201d, section on the broker emulator, read 26 December 2026. <a href="https://www.tradingview.com/pine-script-docs/concepts/strategies/">tradingview.com/pine-script-docs/concepts/strategies</a></li>
<li>insyra, pull request 763, 6 December 2026. <a href="https://github.com/HazelnutParadise/insyra/pull/763">github.com/HazelnutParadise/insyra/pull/763</a></li>
</ol>
</body></html>
"""

with open(os.path.join(HERE, "index.html"), "w", encoding="utf-8", newline="\n") as f:
    f.write(HTML)
print("index.html written. Every claim checked.")
