import InfoTooltip from "./InfoTooltip";

const definitions = {
  "Best bid": "The highest price a buyer currently offers for one unit.",
  "Best ask": "The lowest price a seller currently accepts for one unit.",
  "Spread": "The gap between the best ask and the best bid. A bid of ₹99.50 and an ask of ₹100.00 give a ₹0.50 spread.",
  "Last trade": "The price at which a buyer and seller most recently traded.",
  "VWAP": "Volume-weighted average price. A trade of 50 units counts five times as much as a trade of 10 units in this average.",
  "Mid-price": "The price halfway between the best bid and the best ask.",
  "Spread (bps)": "The spread as a percentage of the mid-price, expressed in basis points. One basis point is 0.01%.",
  "Bid depth": "The number of units buyers are offering to buy across the five highest bid prices.",
  "Ask depth": "The number of units sellers are offering across the five lowest ask prices.",
  "Imbalance": "The difference between bid and ask depth divided by their sum. A positive value means more units are waiting to buy across the top five levels.",
  "Volume": "The total number of units traded during the last 50 simulation steps.",
  "Size": "The number of units available at this one price.",
  "Total": "The number of units available from the best price through this row on the same side of the book.",
  "Market order": "An order that immediately takes available quotes, starting at the best price. A large order can fill at several prices.",
  "Limit order": "An order with a maximum buy price or a minimum sell price. Any quantity still waiting can trade later at that price or better.",
  "Average fill price": "The average price per unit this order received. Each execution price is weighted by how many units traded there.",
  "Reference": "The mid-price when the order arrived. If there was no mid-price, the simulator uses the last trade price when available.",
  "Slippage": "How much more per unit a buy paid, or how much less a sell received, compared with the reference price.",
  "Spread cost": "The part of slippage from trading at the best opposing quote instead of the mid-price. It equals half the spread at arrival.",
  "Depth cost": "The extra cost per unit when the best quote has too few units and the order fills at worse prices.",
  "Five-tick impact": "The change from the arrival reference to the mid-price five simulation steps later. A rise counts as positive for a buy and a fall counts as positive for a sell.",
} as const;

export type Term = keyof typeof definitions;

export default function MarketTerm({ term, label = term }: { term: Term; label?: string }) {
  return <InfoTooltip label={label} text={definitions[term]} />;
}
