# AGENTS.md

A paper and the scripts that produce it. Read this first.

## Rules

- Every price is invented. Never add real prices, tickers or company names. No network calls.
- Every measured number in the paper comes from a json file made by a script here. Do not type one in.
- `build_paper.py` asserts the claims before it writes. If an assert fails, the claim is wrong. Fix the claim, not the assert.
- Seeds are fixed. A change to `null_test.py` must leave `results.json` alone, or say why it moved.
- Plain words, short sentences.

## Commands

| Job | Command |
|---|---|
| Main test, writes `results.json` | `python null_test.py` |
| The law, writes `law.json` | `python law.py` |
| Optimizer, writes `exploit.json` | `python exploit.py` |
| One library or bar rule | `python libraries.py ENGINE RATIO...` |
| Gather those into `libraries.json` | `python libraries.py collect FILE...` |
| Build the page | `python build_paper.py` |
| `paper.pdf` | print `index.html` from Chromium, A4, CSS page size |

## Map

- `null_test.py`: `market` makes fair prices. `leave` is where the five engines differ. `run` is one account. `summary` does the averages.
- `law.py`: `one_bar` measures the lie, `brownian_law` is the closed form, `past_the_line` is the overshoot, `careful_bot` checks it on whole markets.
- `exploit.py`: `map_row` is Figure 5, `search` is the optimizer.
- `libraries.py`: `read_bar` holds every way to read a bar. `with_*` run the real libraries.
- `build_paper.py`: claims, figures (`fig_*`), tables, text. `demo.js` is the live part of the page.
- `checks.json`: numbers from the old private bot (Table 5 and the match in section 2). Nothing here can remake them.
- `days.json`: the two example days in Figure 2.

## Traps

- freqtrade: prices must sit on the exchange's price grid. If not, half its same-day sales never fill and the result is wrong.
- `middle` is exact for one bar only. In the bot it is a patch.
- The error is over markets or symbols, never over trades. Trades in one market are not independent.
