import type { Writer } from "../types";

/** Teaches the one visual rule of the app before anyone has to rely on it. */
export function Key({ writer }: { writer: Writer | undefined }) {
  return (
    <section className="panel">
      <h2>How to read an answer</h2>
      <dl className="key">
        <div>
          <dt>
            <svg className="key-solid" viewBox="0 0 240 48" preserveAspectRatio="none" aria-hidden="true">
              <path className="area" d="M0 48V34L60 28 120 18 170 6 205 22 240 40V48Z" />
              <path className="trend" d="M0 34 60 28 120 18 170 6 205 22 240 40" />
            </svg>
            Solid is measured
          </dt>
          <dd>Calculated by code from the table. Check the measure, months and region before you repeat it.</dd>
        </div>
        <div>
          <dt>
            <span className="key-dashed" aria-hidden="true" />
            Dashed is a hypothesis
          </dt>
          <dd>
            {writer === "model"
              ? "A model’s guess at the reason."
              : writer === "rules"
                ? "A guess at the reason, written by fixed rules."
                : "A guess at the reason."}{" "}
            Check it before you repeat it.
          </dd>
        </div>
      </dl>
    </section>
  );
}
