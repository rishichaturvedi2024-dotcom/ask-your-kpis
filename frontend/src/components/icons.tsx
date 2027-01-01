import type { Direction } from "../format";

/** The direction mark. Its shape shows the direction without colour; a word beside it is for screen readers at least. */
export function Triangle({ way }: { way: Direction }) {
  if (way === "flat") return null;
  return (
    <svg className={`tri tri-${way}`} viewBox="0 0 12 10" aria-hidden="true">
      <path d={way === "down" ? "M0 0h12L6 10z" : "M0 10h12L6 0z"} />
    </svg>
  );
}

export function Arrow() {
  return (
    <svg className="arrow" viewBox="0 0 24 24" aria-hidden="true">
      <path d="M4 12h15M13 5.5 19.5 12 13 18.5" />
    </svg>
  );
}
