"""The null test on public backtesting libraries, and on the common ways to read a bar.

One trade, the same everywhere: always in, one trailing stop, no fees, fair prices.
The right answer is zero for all of them.

    python libraries.py ENGINE RATIO [RATIO ...]     prints one line per ratio
    python libraries.py collect FILE [FILE ...]      gathers those lines into libraries.json

ENGINE is a library: vectorbt, vectorbt-fine (16 times the ticks), backtrader, backtesting, freqtrade, freqtrade-docs,
freqtrade-fine, freqtrade-miles, freqtrade-plain. Or a way to read a bar, which needs only numpy:
ticks, high-first, low-first, nearest-first, finished-bars, middle, old-stop-first.

RATIO is how much a bar moves, measured in stop widths. A bar that moves 3% with a
2% stop is 1.5. Install each library in its own environment. No network is used.
freqtrade wants an exchange, so it gets a fake one.
"""

import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TICKS = 100


def bars(ratio, width, symbols, n, ticks=TICKS):
    """Fair prices. Each bar opens where the last one closed. Rounded, because real prices sit on a grid."""
    s = ratio * width / np.sqrt(ticks)
    z = np.random.default_rng(int(round(ratio * 1000))).normal(-s * s / 2, s, (symbols, n * ticks))
    p = np.round(100 * np.exp(np.cumsum(z, axis=1)), 6)
    p = np.hstack([np.full((symbols, 1), 100.0), p])
    path = p[:, 1:].reshape(symbols, n, ticks)
    o = p[:, :-1:ticks]
    return o, np.maximum(path.max(2), o), np.minimum(path.min(2), o), path[:, :, -1], path


def report(name, version, ratio, width, gains, symbol):
    """Average per trade in stop widths. The error is over symbols, whose prices are independent."""
    g, s = np.asarray(gains, float) / width, np.asarray(symbol)
    mean = g.mean()
    err = np.sqrt(sum((g[s == k].sum() - mean * (s == k).sum()) ** 2 for k in np.unique(s))) / len(g)
    print(f"{name},{version},{ratio},{mean:.5f},{err:.5f},{len(g)}", flush=True)


# --- ways to read a bar -------------------------------------------------------------------------

def read_bar(rule, o, h, l, c, path, peak, q, entry, fresh):
    """(price sold at or None, new peak) for one bar. q is 1 minus the stop width."""
    if rule == "ticks":
        peaks = np.maximum(np.maximum.accumulate(path), peak)
        hit = path <= peaks * q
        k = int(hit.argmax())
        return (path[k] if hit[k] else None), peaks[-1]
    if rule == "finished-bars":  # today's high counts from tomorrow
        return (min(o, peak * q) if l <= peak * q else None), max(peak, h)
    if rule == "old-stop-first":  # freqtrade: low against the old stop, then the high, then the low again
        if l <= peak * q:
            return (o if peak * q > h else peak * q), peak
        peak = max(peak, h)
        return ((max(l, entry * q) if fresh else peak * q) if l <= peak * q else None), peak
    if rule in ("high-first", "middle") or (rule == "nearest-first" and h - o <= o - l):
        new, peak = h > peak, max(peak, h)
        if l > peak * q:
            return None, peak
        return ((h + l) / 2 if new and rule == "middle" else peak * q), peak
    if l <= peak * q:  # low first
        return peak * q, peak
    peak = max(peak, h)
    return (peak * q if c <= peak * q else None), peak


def by_rule(rule, ratio, width=0.01, symbols=60, n=1000):
    o, h, l, c, path = bars(ratio, width, symbols, n)
    gains, symbol, q = [], [], 1 - width
    at_open = rule == "old-stop-first"  # freqtrade buys at the open, so that bar is traded too
    for s in range(symbols):
        entry = None if at_open else c[s, 0]
        peak = entry
        for t in range(0 if at_open else 1, n):
            fresh = entry is None
            if fresh:
                entry = peak = o[s, t]
            price, peak = read_bar(rule, o[s, t], h[s, t], l[s, t], c[s, t], path[s, t], peak, q, entry, fresh)
            if price is not None:
                gains.append(price / entry - 1)
                symbol.append(s)
                entry = None if at_open else c[s, t]
                peak = entry
        if entry:
            gains.append(c[s, -1] / entry - 1)
            symbol.append(s)
    report(rule, "-", ratio, width, gains, symbol)


# --- libraries ----------------------------------------------------------------------------------

def frame(i, *cols, names=("open", "high", "low", "close"), volume="volume"):
    import pandas as pd
    df = pd.DataFrame({k: v[i] for k, v in zip(names, cols)}, index=pd.date_range("2000-01-01", periods=len(cols[0][i])))
    df[volume] = 1e6
    return df


def with_vectorbt(ratio, width=0.01, name="vectorbt", symbols=60, n=1000, ticks=TICKS):
    import pandas as pd
    import vectorbt as vbt
    o, h, l, c = (pd.DataFrame(x.T) for x in bars(ratio, width, symbols, n, ticks)[:4])
    pf = vbt.Portfolio.from_signals(c, entries=pd.DataFrame(True, index=c.index, columns=c.columns), exits=False,
                                    open=o, high=h, low=l, sl_stop=width, sl_trail=True, size=1.0, init_cash=1e9, fees=0.0)
    t = pf.trades.records
    report(name, vbt.__version__, ratio, width, t["return"], t["col"])


def with_backtrader(ratio, width=0.01):
    import backtrader as bt

    class Always(bt.Strategy):
        def __init__(self):
            self.gains, self.waiting = [], False

        def next(self):
            if not self.position and not self.waiting:
                self.waiting = True
                self.buy(size=1)

        def notify_order(self, order):
            if order.status != order.Completed:
                return
            if order.isbuy():
                self.entry = order.executed.price
                self.sell(size=1, exectype=bt.Order.StopTrail, trailpercent=width)
            else:
                self.gains.append(order.executed.price / self.entry - 1)
                self.waiting = False

    o, h, l, c, _ = bars(ratio, width, 50, 1000)
    gains, symbol = [], []
    for i in range(50):
        engine = bt.Cerebro(stdstats=False)
        engine.adddata(bt.feeds.PandasData(dataname=frame(i, o, h, l, c)))
        engine.addstrategy(Always)
        engine.broker.setcash(1e9)
        s = engine.run()[0]
        got = s.gains + ([c[i, -1] / s.entry - 1] if s.position else [])
        gains += got
        symbol += [i] * len(got)
    report("backtrader", bt.__version__, ratio, width, gains, symbol)


def with_backtesting(ratio, width=0.01):
    import warnings
    warnings.filterwarnings("ignore")
    import backtesting
    from backtesting.lib import TrailingStrategy

    class Always(TrailingStrategy):
        def init(self):
            super().init()
            self.set_trailing_pct(width)

        def next(self):
            super().next()
            if not self.position:
                self.buy(size=1)

    o, h, l, c, _ = bars(ratio, width, 50, 1000)
    gains, symbol = [], []
    for i in range(50):
        df = frame(i, o, h, l, c, names=("Open", "High", "Low", "Close"), volume="Volume")
        t = backtesting.Backtest(df, Always, cash=1e7, finalize_trades=True).run()._trades
        gains += list(t.ReturnPct)
        symbol += [i] * len(t)
    report("backtesting", backtesting.__version__, ratio, width, gains, symbol)


def with_freqtrade(ratio, mode):
    """freqtrade's own Backtesting class.

    ""      a stop that trails from the start
    docs    the trailing example in its documentation: stop 10%, trail 2% once 3% up
    fine    docs, with --timeframe-detail set to 1h candles
    miles   the strategy from Brook Miles's 2021 post: stop 1%, take profit 1%, trail 0.1%
    plain   a control. A fixed 2% stop and an exit every fifth day, nothing trailing
    """
    import logging
    import tempfile
    from pathlib import Path
    from unittest.mock import MagicMock, PropertyMock, patch

    import pandas as pd
    logging.disable(logging.CRITICAL)
    import freqtrade
    from freqtrade.enums import CandleType, RunMode
    from freqtrade.exchange.exchange import Exchange
    from freqtrade.optimize.backtesting import Backtesting
    from freqtrade.resolvers.strategy_resolver import StrategyResolver
    from freqtrade.strategy import IStrategy

    width, symbols, n = {"": 0.01, "miles": 0.001}.get(mode, 0.02), (80 if mode in ("docs", "fine") else 20), (600 if mode == "fine" else 1000)

    class Always(IStrategy):
        INTERFACE_VERSION = 3
        timeframe, minimal_roi, startup_candle_count = "1d", ({"0": 0.01} if mode == "miles" else {}), 0
        use_exit_signal = mode == "plain"
        trailing_stop = mode != "plain"
        stoploss = {"": -width, "plain": -0.02, "miles": -0.01}.get(mode, -0.10)
        if mode in ("docs", "fine"):
            trailing_stop_positive, trailing_stop_positive_offset = 0.02, 0.03
            trailing_only_offset_is_reached = True
        if mode == "miles":
            trailing_stop_positive = 0.001

        def populate_indicators(self, df, meta):
            return df

        def populate_entry_trend(self, df, meta):
            df["enter_long"] = ((np.arange(len(df)) % 5 != 4) | (mode != "plain")).astype(int)
            return df

        def populate_exit_trend(self, df, meta):
            df["exit_long"] = ((np.arange(len(df)) % 5 == 4) & (mode == "plain")).astype(int)
            return df

    pairs = [f"C{i}/USDT" for i in range(symbols)]
    none = {"min": None, "max": None}
    markets = {p: dict(id=p.replace("/", ""), symbol=p, base=p[:-5], quote="USDT", active=True, spot=True, swap=False, future=False,
                       margin=False, linear=None, type="spot", contractSize=None, precision=dict(price=1e-6, amount=1e-9),
                       limits=dict(amount=none, price=none, cost=none, leverage=none), taker=0.0, maker=0.0, info={}) for p in pairs}
    folder = Path(tempfile.mkdtemp())
    price = dict(price_side="same", use_order_book=False)
    config = dict(runmode=RunMode.BACKTEST, strategy="Always", timeframe="1d", stake_currency="USDT", stake_amount=100, dry_run=True,
                  dry_run_wallet=1e7, max_open_trades=symbols, fee=0.0, tradable_balance_ratio=0.99, trading_mode="spot", margin_mode="",
                  candle_type_def=CandleType.SPOT, pairlists=[dict(method="StaticPairList", allow_inactive=True)],
                  exchange=dict(name="binance", key="", secret="", pair_whitelist=pairs, pair_blacklist=[]),
                  user_data_dir=folder, datadir=folder, entry_pricing=price, exit_pricing=price, export="none",
                  dataformat_ohlcv="feather", dataformat_trades="feather", backtest_cache="none", original_config={}, internals={})
    if mode == "fine":
        config["timeframe_detail"] = "1h"
    fakes = [patch.object(Exchange, "validate_config", MagicMock()), patch.object(Exchange, "reload_markets", MagicMock()),
             patch.object(Exchange, "markets", PropertyMock(return_value=markets)),
             patch.object(Exchange, "precisionMode", PropertyMock(return_value=4)),
             patch.object(Exchange, "get_fee", MagicMock(return_value=0.0)),
             patch.object(Exchange, "get_max_pair_stake_amount", MagicMock(return_value=float("inf"))),
             patch.object(Exchange, "get_min_pair_stake_amount", MagicMock(return_value=1e-4)),
             patch("freqtrade.exchange.binance.Binance.additional_exchange_init", MagicMock()),
             patch.object(StrategyResolver, "_load_strategy", staticmethod(lambda name, config=None, extra_dir=None: Always(config)))]
    for f in fakes:
        f.start()

    def table(i, start, freq, *cols):
        d = dict(date=pd.date_range(start, periods=len(cols[0][i]), freq=freq, tz="UTC"))
        return pd.DataFrame(d | {k: v[i] for k, v in zip(("open", "high", "low", "close"), cols)} | {"volume": 1e6})

    engine = Backtesting(config)
    engine._set_strategy(engine.strategylist[0])
    if mode == "fine":
        o, h, l, c, _ = bars(ratio / 24**0.5, width, symbols, n * 24, ticks=20)
        engine.detail_data = {p: table(i, "2000-01-01", "1h", o, h, l, c) for i, p in enumerate(pairs)}
        day = lambda x: x.reshape(symbols, n, 24)
        o, h, l, c = day(o)[:, :, 0], day(h).max(2), day(l).min(2), day(c)[:, :, -1]
    else:
        o, h, l, c, _ = bars(ratio, width, symbols, n)
    data = {p: table(i, "2000-01-01", "D", o, h, l, c) for i, p in enumerate(pairs)}
    dates = data[pairs[0]].date
    res = engine.backtest(processed=engine.strategy.advise_all_indicators(data), start_date=dates.iloc[0].to_pydatetime(),
                          end_date=dates.iloc[-1].to_pydatetime())["results"]
    report("freqtrade" + (mode and "-" + mode), freqtrade.__version__, ratio, width, res.profit_ratio, res.pair)


def collect(files):
    out = {}
    for name in files:
        for line in open(name):
            engine, version, ratio, mean, err, n = line.strip().split(",")
            e = out.setdefault(engine, {"version": version, "ratios": {}})
            e["ratios"][ratio] = {"mean": float(mean), "error": float(err), "trades": int(n)}
    for e in out.values():
        e["ratios"] = dict(sorted(e["ratios"].items(), key=lambda kv: float(kv[0])))
    with open(os.path.join(HERE, "libraries.json"), "w") as f:
        json.dump(out, f, indent=1)
    for engine, e in sorted(out.items()):
        print(f"{engine:16}", " ".join(f"{r}:{v['mean']:+.3f}({v['error']:.3f})" for r, v in e["ratios"].items()))


if __name__ == "__main__":
    what, rest = sys.argv[1], sys.argv[2:]
    if what == "collect":
        collect(rest)
    for r in [] if what == "collect" else map(float, rest):
        if what.startswith("freqtrade"):
            with_freqtrade(r, what[10:])
        elif what == "vectorbt-fine":
            with_vectorbt(r, name=what, symbols=40, n=1000, ticks=1600)
        elif "with_" + what in globals():
            globals()["with_" + what](r)
        else:
            by_rule(what, r)
