export interface Scale {
  low: number;
  high: number;
  ticks: number[];
}

const NICE = [1, 2, 2.5, 5, 10];

/** A y scale on round numbers. It starts at zero when the data comes close enough to zero. */
export function niceScale(values: number[]): Scale {
  const min = Math.min(...values);
  const max = Math.max(...values);
  const pad = min === max ? Math.abs(max) * 0.1 || 1 : 0;
  let from = min - pad;
  const to = max + pad;
  if (min === 0 || (min > 0 && min < max * 0.3)) from = 0;
  const raw = (to - from) / 3;
  const power = 10 ** Math.floor(Math.log10(raw));
  const step = (NICE.find((n) => n * power >= raw * 0.999) ?? 10) * power;
  const first = Math.floor(from / step + 1e-9);
  const last = Math.ceil(to / step - 1e-9);
  const ticks = Array.from({ length: last - first + 1 }, (_, i) => (first + i) * step);
  return { low: first * step, high: last * step, ticks };
}
