import type { Writer } from "../types";

/** Teaches the one visual rule of the app before anyone has to rely on it. */
export function Key({ writer }: { writer: Writer | undefined }) {
  return (
    <section>
      <h2>How to read an answer</h2>
      <dl className="key">
        <div>
          <dt>
            <span className="key-solid" aria-hidden="true" />
            Solid is measured
          </dt>
          <dd>Calculated by code from the table. Check the measure, months and region before you repeat it.</dd>
        </div>
        <div>
          <dt>
            <span className="key-striped" aria-hidden="true" />
            Striped is a hypothesis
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
