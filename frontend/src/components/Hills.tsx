/** Scenery for the pages without a graph. It has no axis and no months, so nobody reads it as a chart. */
export function Hills() {
  return (
    <svg className="hills" viewBox="0 0 1200 300" preserveAspectRatio="none" aria-hidden="true">
      <path
        className="hill-far"
        d="M0 190 150 130 260 165 430 60 560 130 700 95 860 20 980 110 1090 70 1200 140V300H0Z"
      />
      <path
        className="hill-near"
        d="M0 250 180 215 330 240 520 150 640 205 790 170 930 120 1060 200 1200 175V300H0Z"
      />
    </svg>
  );
}
