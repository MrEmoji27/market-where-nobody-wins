# The Market Where Nobody Wins

A trading simulator should report zero on a market where nobody can win. Mine did not.

**[Read it, with a live simulator](https://mremoji27.github.io/market-where-nobody-wins/)** or get the [PDF](paper.pdf).

## What it says

- Make up a fair market. No strategy can win or lose on it, on average. Run your simulator there. Any profit it shows is the simulator talking.
- My old backtester assumed each day's high came before its low. On average, every sale it made that way was wrong by **half the day's range, minus the width of the stop**. There is a short proof.
- So it showed losses in ordinary markets and profits in wild ones.
- I let an optimizer tune a strategy on it. It made 13% on days it had never seen, in 40 markets out of 40. The true figure was zero. Testing on unseen data cannot catch a bug that is there on the unseen days too.

## Run it

Python 3.10 or newer, and numpy. No network. Every price is made up.

```
pip install -r requirements.txt
python null_test.py     the test itself, about a minute
python law.py           the proof, measured
python exploit.py       the optimizer, about a minute
python build_paper.py   checks every claim, then builds index.html
```

`libraries.py` runs the same test on vectorbt, backtrader, backtesting.py and freqtrade. Install each one in its own environment. The top of the file says how.

The seeds are fixed. You should get my numbers. If you do not, open an issue.

## Test your own simulator

Take `market()` from `null_test.py`. Turn the ticks into bars. Feed them in with fees off. Look at the average per trade. It should be zero, give or take the error.

## What this is not

It is about software. It is not advice about any investment. There are no real prices or companies in it.

The code review, the experiments, the proof and the draft were done with an AI tool.
