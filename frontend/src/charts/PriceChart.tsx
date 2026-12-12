import { useEffect, useRef, useState } from "react";
import {
  createChart,
  CandlestickSeries,
  AreaSeries,
  HistogramSeries,
  ColorType,
  type UTCTimestamp,
} from "lightweight-charts";
import type { Trade } from "../types/market";
export default function PriceChart({ trades }: { trades: Trade[] }) {
  const host = useRef<HTMLDivElement>(null);
  const [mode, setMode] = useState<"candles" | "line">("line");
  const [interval, setInterval] = useState(5);
  const chartRef = useRef<ReturnType<typeof createChart> | null>(null);
  const candle = useRef<ReturnType<typeof makeCandle> | null>(null),
    line = useRef<ReturnType<typeof makeLine> | null>(null),
    volume = useRef<ReturnType<typeof makeVolume> | null>(null);
  function makeCandle(c: ReturnType<typeof createChart>) {
    return c.addSeries(CandlestickSeries, {
      upColor: "#84c5ae",
      downColor: "#e291a7",
      borderVisible: false,
      wickUpColor: "#84c5ae",
      wickDownColor: "#e291a7",
    });
  }
  function makeLine(c: ReturnType<typeof createChart>) {
    return c.addSeries(AreaSeries, { lineColor: "#f3f2f5", topColor: "#bab6ca12", bottomColor: "#bab6ca00", lineWidth: 2, pointMarkersVisible: false });
  }
  function makeVolume(c: ReturnType<typeof createChart>) {
    return c.addSeries(HistogramSeries, {
      priceScaleId: "volume",
      priceFormat: { type: "volume" },
      lastValueVisible: false,
      priceLineVisible: false,
    });
  }
  useEffect(() => {
    if (!host.current) return;
    const c = createChart(host.current, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "#0c0b10" },
        textColor: "#aaa9b0",
        attributionLogo: true,
      },
      grid: {
        vertLines: { visible: false },
        horzLines: { color: "#252429" },
      },
      timeScale: {
        timeVisible: true,
        secondsVisible: true,
        barSpacing: 8,
        minBarSpacing: 3,
        rightOffset: 5,
        shiftVisibleRangeOnNewBar: true,
      },
      rightPriceScale: { scaleMargins: { top: 0.1, bottom: 0.25 } },
    });
    chartRef.current = c;
    candle.current = makeCandle(c);
    line.current = makeLine(c);
    volume.current = makeVolume(c);
    c.priceScale("volume").applyOptions({
      scaleMargins: { top: 0.8, bottom: 0 },
    });
    return () => {
      chartRef.current = null;
      c.remove();
    };
  }, []);
  const fitted = useRef(false);
  useEffect(() => {
    const buckets = new Map<
      number,
      {
        time: UTCTimestamp;
        open: number;
        high: number;
        low: number;
        close: number;
        value: number;
      }
    >();
    for (const t of [...trades].sort(
      (a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp),
    )) {
      const time =
          Math.floor(Date.parse(t.timestamp) / 1000 / interval) * interval,
        p = Number(t.price);
      if (!Number.isFinite(time) || !Number.isFinite(p)) continue;
      const b = buckets.get(time);
      if (b) {
        b.high = Math.max(b.high, p);
        b.low = Math.min(b.low, p);
        b.close = p;
        b.value += t.quantity;
      } else
        buckets.set(time, {
          time: time as UTCTimestamp,
          open: p,
          high: p,
          low: p,
          close: p,
          value: t.quantity,
        });
    }
    const data = [...buckets.values()];
    candle.current?.setData(data);
    line.current?.setData(data.map((b) => ({ time: b.time, value: b.close })));
    volume.current?.setData(
      data.map((b) => ({
        time: b.time,
        value: b.value,
        color: "#aa8cc777",
      })),
    );
    candle.current?.applyOptions({ visible: mode === "candles" });
    line.current?.applyOptions({ visible: mode === "line" });
    if (data.length && !fitted.current) {
      const timeScale = chartRef.current?.timeScale();

      timeScale?.setVisibleLogicalRange({
        from: Math.max(-1, data.length - 80),
        to: data.length + 5,
      });

      fitted.current = true;
    }
    if (!data.length) fitted.current = false;
  }, [trades, mode, interval]);
  return (
    <>
      <div className="toolbar">
        <div className="seg">
          {(["candles", "line"] as const).map((m) => (
            <button
              key={m}
              aria-pressed={mode === m}
              onClick={() => setMode(m)}
            >
              {m}
            </button>
          ))}
        </div>
        <div className="seg">
          {[5, 15, 60].map((n) => (
            <button
              key={n}
              aria-pressed={interval === n}
              onClick={() => {
                fitted.current = false;
                setInterval(n);
              }}
            >
              {n}s
            </button>
          ))}
        </div>
        <button
          onClick={() => chartRef.current?.timeScale().scrollToRealTime()}
        >
          Live
        </button>

        <button onClick={() => chartRef.current?.timeScale().fitContent()}>
          Fit
        </button>
      </div>
      <div className="plot"><div ref={host} className="chart-host" />
        {!trades.length && <p className="chart-empty">The chart begins with the first trade.</p>}
      </div>
      <div className="panel-foot">
        Price in rupees · Bars show the quantity traded
      </div>
    </>
  );
}
