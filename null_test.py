"""The null test: run a backtester on a market where nobody can win.

    python null_test.py            about a minute, writes results.json

Every price here is invented, and fair: the average of where it could go next is
where it is now. That gives no strategy an edge, so an honest simulator must report
an average profit of zero. Whatever it reports instead is the simulator's own.

Needs Python 3.10+ and numpy. Nothing else, and no network.

Five engines trade the same prices by the same rules. They differ only in what
they believe about a daily bar (open, high, low, close):

  old      what the ZeroBot backtester did
  gap      old, but a stop that is jumped over fills at the open, not at the stop
  middle   gap, but a stop set by today's own high sells at the middle of the bar
  careful  gap, and a trailing stop only knows about highs from earlier days
  truth    no bars. It walks the ticks the bars were made from.
"""

import json
import math
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

SYMBOLS, BARS, WARMUP, TICKS = 10, 300, 50, 100
CAPITAL, POSITION, MAX_OPEN = 100_000.0, 0.05, 3
RULES = (0.02, 0.015, 0.01)  # stop 2%, trail 1.5%, trail arms at +1%
RSI_N, BUY_BELOW, SELL_ABOVE = 14, 45, 60
ENGINES = ("old", "gap", "middle", "careful", "truth")


def market(seed, sigma=0.015, overnight=0.25, symbols=SYMBOLS, bars=BARS, ticks=TICKS):
    """Fair prices. `sigma` is a day's volatility, `overnight` the share of its variance that is a gap."""
    rng = np.random.default_rng(seed)
    step = np.empty((symbols, bars, ticks + 1))
    s_gap, s_tick = sigma * math.sqrt(overnight), sigma * math.sqrt((1 - overnight) / ticks)
    # The minus half variance is what makes the price itself fair, not its logarithm.
    step[:, :, 0] = rng.normal(-s_gap**2 / 2, s_gap, (symbols, bars)) if overnight else 0.0
    step[:, :, 1:] = rng.normal(-s_tick**2 / 2, s_tick, (symbols, bars, ticks))
    return 100.0 * np.exp(np.cumsum(step.reshape(symbols, -1), axis=1)).reshape(symbols, bars, ticks + 1)


def rsi(close, window):
    """Wilder's RSI at every bar, seeing only the last `window` closes, as the bot did."""
    n_sym, n = close.shape
    out = np.full((n_sym, n), np.nan)
    for size in range(RSI_N + 1, window + 1):  # short windows near the start
        ends = np.arange(window - 1, n) if size == window else np.array([size - 1])
        ends = ends[ends < n]
        up = np.zeros((n_sym, len(ends)))
        down = np.zeros((n_sym, len(ends)))
        for k in range(1, size):
            d = close[:, ends - size + 1 + k] - close[:, ends - size + k]
            up += (np.maximum(d, 0) - up) / RSI_N
            down += (np.maximum(-d, 0) - down) / RSI_N
        with np.errstate(divide="ignore", invalid="ignore"):
            out[:, ends] = np.where(down == 0, 100.0, 100 - 100 / (1 + up / down))
    return out


def leave(engine, day, entry, high, rules=RULES):
    """Does a position leave today, and at what price? Returns (price or None, new high)."""
    STOP, TRAIL, ARM = rules
    o, h, l = day[0], day.max(), day.min()
    arm, stop = entry * (1 + ARM), entry * (1 - STOP)

    if engine == "truth":
        peaks = np.maximum(np.maximum.accumulate(day), high)
        hit = (day <= stop) | ((peaks >= arm) & (day <= peaks * (1 - TRAIL)))
        k = int(hit.argmax())
        return (day[k] if hit[k] else None), peaks[-1]

    if engine == "careful":  # yesterday's high decides today's stop
        level = max(stop, high * (1 - TRAIL)) if high >= arm else stop
        return (min(o, level) if l <= level else None), max(high, h)

    if engine in ("gap", "middle"):  # did it open below a stop that already existed?
        level = max(stop, high * (1 - TRAIL)) if high >= arm else stop
        if o <= level:
            return o, max(high, h)

    new, high = h > high, max(high, h)  # assumes the high came before the low
    if high >= arm and l <= high * (1 - TRAIL):
        return ((h + l) / 2 if engine == "middle" and new else high * (1 - TRAIL)), high
    return (stop if l <= stop else None), high


def run(engine, ticks, entry_rsi, exit_rsi, stops=None, rules=RULES, buy_below=BUY_BELOW, start=WARMUP):
    """One account, one engine. Returns the trades as (symbol, day in, day out, price in, price out, shares).

    Pass a list as `stops` to collect, for every stop this engine books, what the ticks did that day:
    (booked price, tick price or None if no stop was hit, closing price, price in).
    """
    close = ticks[:, :, -1]
    cash, held, trades = CAPITAL, {}, []
    for t in range(start, close.shape[1]):
        for s in list(held):
            day_in, price_in, shares, high = held[s]
            before = high
            price, high = leave(engine, ticks[s, t], price_in, high, rules)
            if stops is not None and price is not None:
                stops.append((price, leave("truth", ticks[s, t], price_in, before, rules)[0], close[s, t], price_in))
            if price is None and exit_rsi[s, t] > SELL_ABOVE:
                price = close[s, t]
            if price is None:
                held[s] = (day_in, price_in, shares, high)
                continue
            trades.append((s, day_in, t, price_in, price, shares))
            cash += (price - price_in) * shares
            del held[s]
        for s in range(close.shape[0]):
            if len(held) >= MAX_OPEN:
                break
            if s not in held and entry_rsi[s, t] < buy_below and close[s, t] > close[s, t - 1]:
                shares = int(cash * POSITION / close[s, t])
                if shares > 0:
                    held[s] = (t, close[s, t], shares, close[s, t])
    for s, (day_in, price_in, shares, _) in held.items():
        trades.append((s, day_in, close.shape[1] - 1, price_in, close[s, -1], shares))
    return trades


def one_market(job):
    seed, sigma, overnight, per_day = job
    ticks = market(seed, sigma, overnight, ticks=per_day)
    close = ticks[:, :, -1]
    entry_rsi, exit_rsi = rsi(close, 60), rsi(close, 30)
    out, stops = {}, []
    for engine in ENGINES:
        tr = run(engine, ticks, entry_rsi, exit_rsi, stops if engine == "old" else None)
        gains = np.array([(b - a) / a for _, _, _, a, b, _ in tr])
        out[engine] = (len(tr), gains.sum(), int((gains > 0).sum()), sum((b - a) * n for *_, a, b, n in tr))
    # A ghost is a stop no tick hit. The fair price for it is the close, and for the others the tick that hit.
    ghosts = [(p - c) / a for p, tick, c, a in stops if tick is None]
    real = [(p - tick) / a for p, tick, c, a in stops if tick is not None]
    out["stops"] = (len(ghosts), sum(ghosts), len(real), sum(real))
    return out


def summary(rows):
    """Averages over markets. The error is over markets, because trades in one market are not independent."""
    out = {}
    for engine in ENGINES:
        n, g, w, p = (np.array([r[engine][i] for r in rows], float) for i in range(4))
        ratio = g.sum() / n.sum()
        err = math.sqrt(((g - ratio * n) ** 2).sum()) / n.sum()
        out[engine] = {
            "trades": int(n.sum()),
            "bp_per_trade": round(ratio * 1e4, 2), "bp_error": round(err * 1e4, 2),
            "win_rate_pct": round(100 * w.sum() / n.sum(), 1),
            "return_pct": round(p.mean() / CAPITAL * 100, 3),
            "return_error": round(p.std(ddof=1) / math.sqrt(len(p)) / CAPITAL * 100, 3),
            "markets_in_profit_pct": round(100 * (p > 0).mean(), 1),
            "best_return_pct": round(p.max() / CAPITAL * 100, 2),
        }
    return out


def main():
    main_n, side_n = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) > 2 else (1000, 400)
    cases = [("main", 0.015, 0.25, TICKS, main_n)]
    cases += [(f"volatility {v:.1%}", v, 0.25, TICKS, side_n) for v in (0.005, 0.01, 0.02, 0.025, 0.03, 0.04)]
    cases += [(f"gap share {g:.0%}", 0.015, g, TICKS, side_n) for g in (0.0, 0.5)]
    cases += [("400 ticks a day", 0.015, 0.25, 400, side_n)]
    results = {}
    with ProcessPoolExecutor(max(1, min(8, (os.cpu_count() or 2) // 2))) as pool:
        for i, (name, sigma, overnight, per_day, n) in enumerate(cases):
            jobs = [(i * 1_000_000 + k, sigma, overnight, per_day) for k in range(n)]
            rows = list(pool.map(one_market, jobs, chunksize=10))
            results[name] = {"sigma": sigma, "overnight": overnight, "ticks": per_day, "markets": n, "engines": summary(rows)}
            ghosts, g_sum, real, r_sum = (float(sum(r["stops"][k] for r in rows)) for k in range(4))
            trades = results[name]["engines"]["old"]["trades"]
            results[name]["old_stops"] = {
                "ghost_pct": round(100 * ghosts / (ghosts + real), 1),
                "ghost_bp_each": round(1e4 * g_sum / ghosts, 1), "real_bp_each": round(1e4 * r_sum / real, 1),
                "ghost_bp_per_trade": round(1e4 * g_sum / trades, 2), "real_bp_per_trade": round(1e4 * r_sum / trades, 2)}
            print(f"\n{name}  ({n} markets)")
            for engine, r in results[name]["engines"].items():
                print(f"  {engine:8} {r['bp_per_trade']:+7.2f} bp a trade (error {r['bp_error']:.2f})  "
                      f"wins {r['win_rate_pct']}%  year {r['return_pct']:+.3f}% (error {r['return_error']:.3f})  "
                      f"in profit {r['markets_in_profit_pct']}%  best {r['best_return_pct']:+.2f}%  n={r['trades']}", flush=True)
            print("  stops the old engine booked:", results[name]["old_stops"], flush=True)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "results.json"), "w") as f:
        json.dump(results, f, indent=1)


if __name__ == "__main__":
    main()
