"""The law: what "the high came first" is worth, worked out and then measured.

    python law.py            under a minute, writes law.json

The claim. Take one bar. The path inside it starts at the open and is as likely
upside down as it is the right way up. H, L, C are its high, low and close, and
R = H - L. A trailing stop of width d follows the price. An engine that assumes
the high came first sells at H - d whenever R >= d. On average that sale beats
or misses the fair price by exactly

    R/2 - d

The proof. Flip the path. H becomes -L, L becomes -H, C becomes -C, R stays.
So the average of H - C and the average of C - L are equal for any given R. They
add up to R. Each is R/2. The fair price of a position you did not have to sell
is C, so selling at H - d gains H - d - C, which averages R/2 - d. Done.

Needs Python 3.10+ and numpy, and null_test.py beside it. No network.
"""

import json
import math
import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import null_test as nt

RATIOS = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.25, 1.4, 1.6, 1.8, 2.0, 2.4, 2.8)
STEPS, PATHS, CHUNK = 2500, 64_000, 2_000
OVERSHOOT = 0.5826  # -zeta(1/2)/sqrt(2 pi): how far a random walk steps past a line, in steps


def brownian_law(u):
    """The average lie per bar, in trail widths, for endless tiny ticks. u = bar volatility / trail width."""
    phi = lambda x: math.exp(-x * x / 2) / math.sqrt(2 * math.pi)
    tail = lambda x: math.erfc(x / math.sqrt(2)) / 2
    ks = range(1, 400)
    return (4 * u * sum((-1) ** (k - 1) * phi(k / u) for k in ks)
            - 8 * sum((-1) ** (k - 1) * k * tail(k / u) for k in ks))


def noise(kind, rng, n):
    if kind == "normal":
        return rng.standard_normal((n, STEPS))
    if kind == "fat tails":  # Student t with 3 degrees of freedom: rare violent ticks
        return rng.standard_t(3, (n, STEPS)) / math.sqrt(3)
    if kind == "calm and wild days":  # each bar draws its own volatility, up to several times the usual
        return rng.standard_normal((n, STEPS)) * np.exp(rng.normal(-0.25, math.sqrt(0.5), (n, 1)))
    if kind == "lopsided":  # small rises, sudden falls. Fair, but not the same upside down
        z = rng.standard_normal((n, STEPS))
        crash = rng.random((n, STEPS)) < 1 / STEPS
        z = z * 0.5 + 0.0
        return z + (1 / STEPS - crash) * math.sqrt(0.75 * STEPS)
    raise ValueError(kind)


def one_bar(job):
    """For every ratio: the measured lie, what range/2 - d says, the midpoint sale, and their squares."""
    kind, seed = job
    x = np.cumsum(noise(kind, np.random.default_rng(seed), CHUNK), axis=1) / math.sqrt(STEPS)
    h, l, c = np.maximum(x.max(1), 0), np.minimum(x.min(1), 0), x[:, -1]
    r = h - l
    rows = []
    for u in RATIOS:
        d = 1 / u
        hit = r >= d
        lie = np.where(hit, h - d - c, 0) / d
        law = np.where(hit, r / 2 - d, 0) / d
        middle = np.where(hit, (h + l) / 2 - c, 0) / d
        rows.append([f(v) for v in (lie, law, lie - law, middle) for f in (np.sum, lambda a: (a * a).sum())])
    return kind, np.array(rows)


def past_the_line(job):
    """How far past a stop the first tick lands, in units of the bar's volatility."""
    ticks, seed = job
    x = np.cumsum(np.random.default_rng(seed).standard_normal((20_000, ticks)), axis=1) / math.sqrt(ticks)
    hit = x <= -1.0
    rows = hit.any(1)
    over = -1.0 - x[rows, hit[rows].argmax(1)]
    return ticks, over.sum(), len(over)


def careful_bot(job):
    """The careful engine on whole markets: its average, and how many trades it closed exactly at a stop."""
    ticks, seed = job
    t = nt.market(seed, ticks=ticks)
    c = t[:, :, -1]
    trades = nt.run("careful", t, nt.rsi(c, 60), nt.rsi(c, 30))
    at_stop = sum(1 for s, _, out, _, price, _ in trades if price != t[s, out, 0] and price != c[s, out])
    return ticks, sum((b - a) / a for _, _, _, a, b, _ in trades), len(trades), at_stop


def main():
    out = {"ratios": RATIOS, "steps": STEPS, "bars": PATHS, "markets": {}}
    kinds = ("normal", "fat tails", "calm and wild days", "lopsided")
    with ProcessPoolExecutor(max(1, min(8, (os.cpu_count() or 2) // 2))) as pool:
        total = {k: 0 for k in kinds}
        for kind, rows in pool.map(one_bar, [(k, 7000 + i) for k in kinds for i in range(PATHS // CHUNK)]):
            total[kind] = total[kind] + rows
        for kind, t in total.items():
            mean = t[:, ::2] / PATHS
            err = np.sqrt((t[:, 1::2] / PATHS - mean**2) / PATHS)
            out["markets"][kind] = {name: {"mean": mean[:, i].round(5).tolist(), "error": err[:, i].round(5).tolist()}
                                    for i, name in enumerate(("measured", "law", "difference", "middle"))}
        shoot = {}
        for ticks, s, n in pool.map(past_the_line, [(t, 100 * t + i) for t in (25, 100, 400, 1600) for i in range(4)]):
            a, b = shoot.get(ticks, (0, 0))
            shoot[ticks] = (a + s, b + n)
        out["overshoot"] = {t: {"measured": round(s / n, 4), "predicted": round(OVERSHOOT / math.sqrt(t), 4)}
                            for t, (s, n) in shoot.items()}
        rows = list(pool.map(careful_bot, [(t, 50_000_000 + 1000 * t + i) for t in (25, 50, 100, 200, 400) for i in range(300)], chunksize=5))
    out["careful"] = {}
    for ticks in (25, 50, 100, 200, 400):
        g, n, k = (np.array([r[i] for r in rows if r[0] == ticks], float) for i in (1, 2, 3))
        mean = g.sum() / n.sum()
        err = math.sqrt(((g - mean * n) ** 2).sum()) / n.sum()
        tick = 0.015 * math.sqrt(0.75 / ticks)
        out["careful"][ticks] = {"bp": round(mean * 1e4, 2), "error": round(err * 1e4, 2),
                                 "predicted": round(OVERSHOOT * tick * k.sum() / n.sum() * 1e4, 2)}

    lo, hi = 1.0, 2.0
    while hi - lo > 1e-12:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if brownian_law(mid) < 0 else (lo, mid)
    grid = np.linspace(0.3, 1.3, 1001)
    worst = min(grid, key=brownian_law)
    out["flip"] = {"ratio": round(lo, 4), "mean_range_in_trails": round(lo * math.sqrt(8 / math.pi), 4)}
    out["worst"] = {"ratio": round(float(worst), 3), "lie": round(brownian_law(worst), 4)}
    out["curve"] = [[round(float(u), 3), round(brownian_law(u), 5)] for u in np.linspace(0.25, 2.85, 105)]

    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "law.json"), "w") as f:
        json.dump(out, f, indent=1)

    print("sign flips at volatility/trail =", out["flip"], " worst =", out["worst"])
    for kind, m in out["markets"].items():
        z = [d / e if e else 0 for d, e in zip(m["difference"]["mean"], m["difference"]["error"])]
        zm = [d / e if e else 0 for d, e in zip(m["middle"]["mean"], m["middle"]["error"])]
        print(f"{kind:20} measured {[round(v, 3) for v in m['measured']['mean'][1::3]]}  law {[round(v, 3) for v in m['law']['mean'][1::3]]}"
              f"  worst miss {max(z, key=abs):+.1f} errors, midpoint {max(zm, key=abs):+.1f} errors")
    print("past the line", out["overshoot"])
    print("careful bot", out["careful"])


if __name__ == "__main__":
    main()
