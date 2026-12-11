# Strategy

The score is final BTC times one minus the worst drawdown, every
trade pays 0.3%, and an entry with no filled trade takes no prize.
So the default position is BTC itself, and risk is taken only when
the market pays for it.

## Entry

- One position at a time, 30% of total holdings, in ETH, SOL or RAY
  quoted in BTC.
- Enter only on confirmed momentum: the asset is up at least 1.2%
  over the last 8 candles (2 hours), the last two candles both
  closed up, and the final candle alone does not account for most
  of the move (no chasing a single-candle spike).

## Exit

- Trailing stop 0.9% below the best close since entry, so a winner
  that rolls over is banked before it becomes a drawdown.
- Take-profit at +3% from the entry close.
- Hard exit after 40 candles (10 hours) whatever happens.
- An 8-candle cooldown on that asset after every exit, so chop
  cannot bleed fees trade after trade.

## The one-trade bar

If nothing has traded by step 240 of the 288-step window, the bot
buys 20% of ETH once and sells it on the next ETH line. Two small
fees on a fifth of the stack are cheaper than forfeiting the prize
places for never trading.
