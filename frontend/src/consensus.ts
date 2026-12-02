import type { Breakdown } from './api'

/** Votes regroupés comme dans DESIGN.md : Buy = strong buy + buy, Sell = sell + strong sell. */
export function groupVotes(b: Breakdown) {
  return { buy: b.strongBuy + b.buy, hold: b.hold, sell: b.sell + b.strongSell }
}
