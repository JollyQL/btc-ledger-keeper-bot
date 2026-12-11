"""BTC Ledger bot: keep the BTC, take only confirmed momentum.

The score is final BTC times one minus the worst drawdown, every
trade pays 0.3%, and an entry with no filled trade takes no prize.
So this bot mostly holds BTC. It opens a single 30% position only
when an asset (quoted in BTC) has risen at least 1.2% over the last
8 candles (2 hours) with the last two candles both up, then rides
it with a trailing stop 0.9% below the best close since entry, a
+3% take-profit, and a hard exit after 40 candles. One position at
a time, and a cooldown after each exit, cap how much of the stack
is ever at risk and how often fees are paid.

Insurance for the one-trade bar: if nothing has traded by step 240
of the 288-step window, it buys 20% of ETH once and sells it on the
next ETH line, paying two small fees instead of forfeiting.

Protocol: one JSON candle per line in, one JSON decision per line
out, flushed at once. An order decided on a line fills at the next
step's open for that asset; a later next line means it was rejected.
"""

import json
import sys

STEP_MS = 15 * 60_000
HOLD = '{"action":"hold"}'
BUY = '{"action":"buy","pct":30}'
BUY_MIN = '{"action":"buy","pct":20}'
SELL = '{"action":"sell","pct":100}'

LOOKBACK = 8            # candles for the momentum return (2 hours)
ENTRY_RETURN = 0.012    # +1.2% over the lookback to enter
TRAIL = 0.009           # trailing stop 0.9% below the best close
TAKE_PROFIT = 0.03      # +3% from the entry close
MAX_HOLD = 40           # candles (10 hours) at most
COOLDOWN = 8            # candles between positions
FORCE_STEP = 240        # guarantee one filled trade by here


class Bot:
    def __init__(self):
        self.closes = {}        # asset -> recent closes (floats)
        self.steps = {}         # asset -> lines seen
        self.pending = {}       # asset -> (side, t) awaiting its fill
        self.position = None    # asset currently held, or None
        self.entry_close = 0.0
        self.best_close = 0.0
        self.held_for = 0
        self.cooldown_until = {}  # asset -> step when it may re-enter
        self.traded = False
        self.force_state = 0    # 0 idle, 1 buy sent, 2 sell sent

    def decide(self, line):
        try:
            c = json.loads(line)
            asset = c["asset"]
            t = c["t"]
            close = int(c["close"])
            int(c["open"])
        except (ValueError, KeyError, TypeError):
            return HOLD
        if not isinstance(asset, str) or type(t) is not int or close <= 0:
            return HOLD

        step = self.steps.get(asset, 0) + 1
        self.steps[asset] = step
        history = self.closes.setdefault(asset, [])
        history.append(float(close))
        if len(history) > LOOKBACK + 2:
            del history[0]

        # Settle the order decided on this asset's previous line: it
        # filled at this candle's open only if this is the next step.
        pending = self.pending.pop(asset, None)
        if pending is not None and t == pending[1] + STEP_MS:
            self.traded = True
            if pending[0] == "buy":
                self.position = asset
                self.entry_close = history[-2] if len(history) > 1 else history[-1]
                self.best_close = max(self.entry_close, history[-1])
                self.held_for = 0
            elif self.position == asset:
                self.position = None
                self.cooldown_until[asset] = step + COOLDOWN

        # Forced minimum trade near the end if nothing ever traded.
        if not self.traded and self.position is None and asset == "ETH":
            if self.force_state == 0 and step >= FORCE_STEP:
                self.force_state = 1
                self.pending[asset] = ("buy", t)
                return BUY_MIN
            if self.force_state == 1:
                self.force_state = 2
                self.pending[asset] = ("sell", t)
                return SELL

        # Manage the open position on its own asset's lines.
        if self.position == asset:
            self.held_for += 1
            if history[-1] > self.best_close:
                self.best_close = history[-1]
            gain = history[-1] / self.entry_close - 1.0
            pullback = history[-1] / self.best_close - 1.0
            if pullback <= -TRAIL or gain >= TAKE_PROFIT or self.held_for >= MAX_HOLD:
                self.pending[asset] = ("sell", t)
                return SELL
            return HOLD

        # Entries: flat, cooled down, confirmed momentum.
        if self.position is not None or pending is not None:
            return HOLD
        if step < self.cooldown_until.get(asset, 0):
            return HOLD
        if len(history) > LOOKBACK:
            momentum = history[-1] / history[-1 - LOOKBACK] - 1.0
            last_two_up = history[-1] > history[-2] > history[-3]
            # Skip a single-candle spike: the last candle alone must
            # not account for most of the move being chased.
            last_jump = history[-1] / history[-2] - 1.0
            if momentum >= ENTRY_RETURN and last_two_up and last_jump < momentum * 0.6:
                self.pending[asset] = ("buy", t)
                return BUY
        return HOLD


def main():
    bot = Bot()
    out = sys.stdout
    for raw in sys.stdin.buffer:
        line = raw.decode("utf-8", errors="replace").strip()
        out.write(bot.decide(line) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
