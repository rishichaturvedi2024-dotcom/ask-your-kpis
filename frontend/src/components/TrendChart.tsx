import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent, type RefObject } from "react";
import {
  direction,
  factDigits,
  formatChange,
  formatPct,
  formatTick,
  formatValue,
  monthIndex,
  monthName,
  monthShort,
  tickDigits,
  WORD,
  type Direction,
} from "../format";
import { niceScale, type Scale } from "../scale";
import type { Facts, PeriodValue } from "../types";

/** Room for the labels at the usual text size. It grows with the reader's own text size. */
const room = (size: number) => ({
  gutter: 58 * size,
  right: 18 * size,
  axis: 46 * size,
  gap: 36 * size,
  line: 17 * size,
});
/** Below this distance the front, the ring and the dot would touch, so all three shrink. */
const TIGHT = 44;

interface Point extends PeriodValue {
  x: number;
  y: number;
}

export function TrendChart({ facts }: { facts: Facts }) {
  const { trend, unit, metric } = facts;
  const first = trend[0];
  if (!first || trend.length < 2) {
    return (
      <p className="chart-none">
        {first
          ? `The query returned only ${monthName(first.period)}, so there is no trend to draw.`
          : "The query returned no months, so there is no trend to draw."}
      </p>
    );
  }
  const scale = niceScale(trend.map((point) => point.value));
  const digits = tickDigits(scale.ticks, unit);
  return (
    <figure className="chart">
      <figcaption>
        <h3>{metric} by month</h3>
        <span className="small">
          {scale.low === 0
            ? "Scale starts at zero"
            : `Scale starts at ${formatTick(scale.low, unit, digits)}, not zero`}
        </span>
      </figcaption>
      <Plot facts={facts} scale={scale} digits={digits} />
      <details className="disclosure">
        <summary>Show the monthly figures</summary>
        <table className="months">
          <thead>
            <tr>
              <th scope="col">Month</th>
              <th scope="col">{metric}</th>
            </tr>
          </thead>
          <tbody>
            {trend.map((point) => (
              <tr key={point.period}>
                <th scope="row">{monthName(point.period)}</th>
                <td>{formatValue(point.value, unit, factDigits(facts))}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}

function Plot({ facts, scale, digits }: { facts: Facts; scale: Scale; digits: number }) {
  const { trend, unit } = facts;
  const frame = useRef<HTMLDivElement>(null);
  const width = useWidth(frame);
  const [active, setActive] = useState<number | null>(null);

  const precision = factDigits(facts);
  const way = direction(facts.delta, unit, precision);
  const apart = Math.abs(monthIndex(facts.focus.period) - monthIndex(facts.baseline.period)) > 1;
  const spans = apart && way !== "flat";

  const size = textSize();
  const { gutter, right, axis, gap, line } = room(size);
  const left = gutter + 14;
  const height = (width < 480 ? 250 : 300) * Math.min(size, 1.5);
  const top = spans ? 62 * size : 14;
  const bottom = height - axis;
  const start = monthIndex(trend[0]!.period);
  const months = monthIndex(trend.at(-1)!.period) - start || 1;
  const yOf = (value: number) =>
    bottom - ((value - scale.low) / (scale.high - scale.low)) * (bottom - top);
  const points: Point[] = trend.map((point) => ({
    ...point,
    x: left + ((monthIndex(point.period) - start) / months) * (width - left - right),
    y: yOf(point.value),
  }));
  const last = points.length - 1;
  const focus = points.find((point) => point.period === facts.focus.period);
  const baseline = points.find((point) => point.period === facts.baseline.period);
  const tight = !!focus && !!baseline && Math.abs(focus.x - baseline.x) < TIGHT;
  const focusIndex = focus ? points.indexOf(focus) : last;
  const shown = active === null ? undefined : points[active];
  const read = points[active ?? focusIndex]!;

  function onPointer(event: PointerEvent<HTMLDivElement>) {
    const x = event.clientX - event.currentTarget.getBoundingClientRect().left;
    let best = 0;
    points.forEach((point, i) => {
      if (Math.abs(point.x - x) < Math.abs(points[best]!.x - x)) best = i;
    });
    setActive(best);
  }

  function onKeyDown(event: KeyboardEvent) {
    if (event.key === "Escape") return setActive(null);
    const from = active ?? focusIndex;
    const to = {
      ArrowLeft: from - 1,
      ArrowDown: from - 1,
      ArrowRight: from + 1,
      ArrowUp: from + 1,
      Home: 0,
      End: last,
    }[event.key];
    if (to === undefined) return;
    event.preventDefault();
    setActive(Math.min(last, Math.max(0, to)));
  }

  return (
    <div className="plot" ref={frame} style={{ height }}>
      <svg width={width} height={height} aria-hidden="true">
        {scale.ticks.map((tick) => (
          <g key={tick}>
            <path
              className={tick === scale.low ? "axis" : "gridline"}
              d={`M${gutter} ${yOf(tick)}H${width}`}
            />
            <text x={gutter - 10} y={yOf(tick) + 5 * size} textAnchor="end">
              {formatTick(tick, unit, digits)}
            </text>
          </g>
        ))}
        <MonthLabels points={points} focus={focus} baseline={baseline} y={bottom} gap={gap} line={line} />
        <path
          className="trend"
          pathLength={1}
          d={`M${points.map((point) => `${point.x} ${point.y}`).join("L")}`}
        />
        {focus && baseline && way !== "flat" && (
          <Front
            way={way}
            focus={focus}
            baseline={baseline}
            points={points}
            spans={spans}
            top={top}
            bottom={bottom}
            gutter={gutter}
            edge={width}
            size={size}
            label={`${WORD[way]} ${formatPct(facts.delta_pct, unit) ?? formatChange(facts.delta, unit, precision)}`}
          />
        )}
        {shown && <path className="cursor" d={`M${shown.x} ${top}V${bottom}`} />}
        {baseline && <circle className="dot-baseline" cx={baseline.x} cy={baseline.y} r={tight ? 4 : 6} />}
        {focus && <circle className={`dot-${way}`} cx={focus.x} cy={focus.y} r={tight ? 5.5 : 8} />}
        {shown && <circle className="dot-active" cx={shown.x} cy={shown.y} r={6} />}
      </svg>
      <div
        className="plot-hit"
        role="slider"
        tabIndex={0}
        aria-label={`${facts.metric} by month. Use the arrow keys to read each month.`}
        aria-orientation="horizontal"
        aria-valuemin={1}
        aria-valuemax={points.length}
        aria-valuenow={points.indexOf(read) + 1}
        aria-valuetext={`${monthName(read.period)}: ${formatValue(read.value, unit, precision)}`}
        onFocus={() => setActive((now) => now ?? focusIndex)}
        onBlur={() => setActive(null)}
        onKeyDown={onKeyDown}
        onPointerMove={onPointer}
        onPointerDown={onPointer}
        onPointerLeave={(event) => {
          // A tap leaves at once, so its value stays up until focus moves on.
          if (event.pointerType === "mouse") setActive(null);
        }}
      />
      {shown && (
        <p
          className="tip"
          aria-hidden="true"
          style={{
            left: Math.min(Math.max(shown.x, 80), width - 80),
            top: shown.y < 70 ? shown.y + 16 : shown.y - 64,
          }}
        >
          {monthName(shown.period)}
          <b>{formatValue(shown.value, unit, precision)}</b>
        </p>
      )}
    </div>
  );
}

/** 1 at the browser's usual text size, 2 when the reader has doubled it. */
const textSize = (): number =>
  Math.max(1, parseFloat(getComputedStyle(document.documentElement).fontSize) / 16 || 1);

function useWidth(ref: RefObject<HTMLDivElement | null>): number {
  const [width, setWidth] = useState(760);
  useEffect(() => {
    const element = ref.current;
    if (!element || typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(([entry]) => {
      if (entry) setWidth(Math.max(240, Math.floor(entry.contentRect.width)));
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [ref]);
  return width;
}

interface MonthLabelsProps {
  points: Point[];
  focus: Point | undefined;
  baseline: Point | undefined;
  y: number;
  /** The least distance between two labels, and between a month and its year. */
  gap: number;
  line: number;
}

/** Labels the compared months first, then the ends, then whatever else fits. */
function MonthLabels({ points, focus, baseline, y, gap, line }: MonthLabelsProps) {
  const placed: Point[] = [];
  for (const point of [focus, baseline, points[0], points.at(-1), ...points]) {
    if (!point || placed.includes(point)) continue;
    const fits = placed.every((other) => Math.abs(other.x - point.x) >= gap);
    if (fits || point === baseline) placed.push(point);
  }
  placed.sort((a, b) => a.x - b.x);
  const touching = focus && baseline && Math.abs(focus.x - baseline.x) < gap;
  return placed.map((point, i) => {
    const year = point.period.slice(0, 4);
    const marked = point === focus || point === baseline;
    // On a narrow screen two neighbouring months would touch, so they lean apart.
    const other = point === focus ? baseline : focus;
    const apart = other ? point.x - other.x : 0;
    const lean = touching && marked ? Math.sign(apart) * Math.max(0, (gap - Math.abs(apart)) / 2) : 0;
    return (
      <text
        key={point.period}
        className={marked ? "month-marked" : undefined}
        x={point.x + lean}
        y={y + line + 3}
        textAnchor="middle"
      >
        {monthShort(point.period)}
        {year !== placed[i - 1]?.period.slice(0, 4) && (
          <tspan x={point.x + lean} dy={line}>
            {year}
          </tspan>
        )}
      </text>
    );
  });
}

interface FrontProps {
  way: Exclude<Direction, "flat">;
  focus: Point;
  baseline: Point;
  points: Point[];
  spans: boolean;
  top: number;
  bottom: number;
  gutter: number;
  /** The right edge of the chart. */
  edge: number;
  size: number;
  label: string;
}

/** The front line. Triangles point down for a fall and up for a rise. */
function Front({ way, focus, baseline, points, spans, top, bottom, gutter, edge, size, label }: FrontProps) {
  const [left, right] = focus.x < baseline.x ? [focus, baseline] : [baseline, focus];
  const middle = (left.x + right.x) / 2;
  const labelWidth = label.length * 8.5 * size;
  const fits = labelWidth < edge - gutter;
  const tight = right.x - left.x < TIGHT;
  const half = tight ? 5.5 : 8;
  const rise = half * 0.8 * (way === "down" ? 1 : -1);
  const mark = (x: number, y: number) =>
    `M${x - half} ${y - rise}h${half * 2}l${-half} ${rise * 2}z`;

  if (spans) {
    // The months are apart, so the front covers the whole stretch and claims no breaking point.
    const y = 14;
    const count = Math.max(1, Math.floor((right.x - left.x) / 70));
    const marks = Array.from({ length: count }, (_, i) =>
      mark(left.x + ((i + 0.5) * (right.x - left.x)) / count, y),
    );
    return (
      <g className={`front-${way}`} data-testid="front" data-spans="true">
        <path className="front-line" d={`M${left.x} ${left.y}V${y}H${right.x}V${right.y}`} />
        <path className="front-marks" d={marks.join("")} />
        {fits && (
          <text
            className="front-label"
            x={Math.min(Math.max(middle, gutter + labelWidth / 2), edge - labelWidth / 2)}
            y={y + 14 + 16 * size}
            textAnchor="middle"
          >
            {label}
          </text>
        )}
      </g>
    );
  }

  const crossing = (focus.y + baseline.y) / 2;
  const marks: string[] = [];
  for (let y = top + 14; y < bottom - 8; y += 40) {
    const near = tight ? [crossing, left.y, right.y] : [crossing];
    if (near.every((other) => Math.abs(y - other) > 18)) marks.push(mark(middle, y));
  }
  // The headline says the same, so a label with no room on either side is left out.
  // The label sits on the earlier side, at the end of the front with the most room.
  const onLeft = middle - labelWidth - 16 > gutter;
  const from = onLeft ? middle - labelWidth - 16 : middle + 16;
  const nearby = [0, 0.25, 0.5, 0.75, 1].map((share) => heightAt(points, from + share * labelWidth));
  const clearance = (y: number) => Math.min(...nearby.map((other) => Math.abs(other - y)));
  const atTop = top + 12;
  const atBottom = bottom - 14;
  return (
    <g className={`front-${way}`} data-testid="front">
      <path className="front-line" d={`M${middle} ${top - 6}V${bottom}`} />
      <path className="front-marks" d={marks.join("")} />
      {(onLeft || middle + 16 + labelWidth <= edge) && (
      <text
        className="front-label"
        x={onLeft ? middle - 16 : middle + 16}
        y={(clearance(atTop) > clearance(atBottom) ? atTop : atBottom) + 5}
        textAnchor={onLeft ? "end" : "start"}
      >
        {label}
      </text>
      )}
    </g>
  );
}

/** The height of the trend line at any x. */
function heightAt(points: Point[], x: number): number {
  const next = points.findIndex((point) => point.x >= x);
  const b = points[next === -1 ? points.length - 1 : next]!;
  const a = points[Math.max(0, next - 1)]!;
  return a.x === b.x ? b.y : a.y + ((b.y - a.y) * (x - a.x)) / (b.x - a.x);
}
