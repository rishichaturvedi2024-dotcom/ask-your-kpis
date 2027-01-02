import type { CSSProperties } from "react";
import {
  changeParts,
  direction,
  factDigits,
  formatChange,
  formatPct,
  formatValue,
  monthName,
  rateDigits,
  scopeTitle,
  spoken,
  WORD,
} from "../format";
import type { Driver, Facts, Followup, Hypothesis, Movement, Unit, Writer } from "../types";
import type { Shown } from "../useAsk";
import { Triangle } from "./icons";
import { PROBLEM_TITLE } from "./ProblemView";
import { SqlBlock } from "./SqlBlock";
import { TrendChart } from "./TrendChart";

interface Props {
  shown: Extract<Shown, { kind: "answer" }>;
  facts: Facts;
  writer: Writer | undefined;
  modelName: string | undefined;
  /** What the question box holds now. */
  draft: string;
  onRunFollowup: (followup: Followup) => void;
}

/** Nothing is claimed about the writer until the server has said who it is. */
const WRITTEN: Record<Writer, string> = {
  model: "Written by a model, checked by code",
  rules: "Written by fixed rules, checked by code",
};

export function AnswerView({ shown, facts, writer, modelName, draft, onRunFollowup }: Props) {
  const { answer } = shown;
  const written = writer ? WRITTEN[writer] : "Checked by code";
  return (
    <div className="answer">
      <section className="lead-col">
        {(shown.nameQuestion || draft.trim() !== answer.question) && <p className="asked">Answer to: {answer.question}</p>}
        <Headline facts={facts} />
        <TrendChart facts={facts} />
      </section>
      <Regions facts={facts} />
      <Guess hypothesis={answer.hypothesis} writer={writer} modelName={modelName} />
      <div className="next">
        {answer.followup && (
          <FollowupOffer
            shown={shown}
            followup={answer.followup}
            written={written}
            onRun={onRunFollowup}
          />
        )}
        {answer.sql && (
          <div className="panel sql-panel">
            <SqlBlock
              title="Show the SQL behind this answer"
              sql={answer.sql}
              note={`${written}, and run with read-only access.`}
            />
          </div>
        )}
      </div>
      {facts.drivers.length > 0 && <Drivers facts={facts} />}
    </div>
  );
}

function Headline({ facts }: { facts: Facts }) {
  const digits = factDigits(facts);
  const way = direction(facts.delta, facts.unit, digits);
  const value = formatValue(facts.focus.value, facts.unit, digits);
  const { change, against } = changeParts(facts);
  return (
    <div className="headline">
      <h2 className="lead" tabIndex={-1} data-focus="">
        {scopeTitle(facts)}
      </h2>
      <p className="number" style={{ "--chars": value.length } as CSSProperties}>
        <span>{value}</span>
      </p>
      <p className={`change change-${way}`}>
        <b>
          <Triangle way={way} />
          {change}
        </b>{" "}
        <span>{against}</span>
      </p>
      {facts.delta_pct === null && facts.unit !== "percent" && way !== "flat" && (
        <p className="small">There is no percentage, because the earlier figure is zero.</p>
      )}
    </div>
  );
}

function Regions({ facts }: { facts: Facts }) {
  const moves = facts.by_segment;
  const most = Math.max(...moves.map((move) => Math.abs(move.delta)), 0);
  return (
    <section className="panel where">
      <h2>Where it moved</h2>
      {moves.length > 1 ? (
        <>
          <p className="small">
            Each region against its own {monthName(facts.baseline.period)} figure.
          </p>
          <ul className="regions">
            {moves.map((move) => (
              <Region key={move.segment} move={move} unit={facts.unit} most={most} />
            ))}
          </ul>
        </>
      ) : (
        <p>{noSplit(facts)}</p>
      )}
    </section>
  );
}

function noSplit(facts: Facts): string {
  if (facts.region) return `This answer covers ${spoken(facts.region)} only, so there is no split.`;
  if (facts.kind === "ratio") {
    return "There is no split by region. This figure is an average or a rate, and those cannot be added up across regions.";
  }
  return "The query did not return a split by region.";
}

function Region({ move, unit, most }: { move: Movement; unit: Unit; most: number }) {
  const way = direction(move.delta, unit);
  const pct = formatPct(move.delta_pct, unit);
  return (
    <li>
      <span>{move.segment}</span>
      <span className="bar" aria-hidden="true">
        {way !== "flat" && (
          <span
            className={`bar-${way}`}
            style={{ width: `${(Math.abs(move.delta) / most) * 100}%` }}
          />
        )}
      </span>
      <b className={way === "flat" ? "region-flat" : undefined}>
        <Triangle way={way} />
        {way === "flat" ? (
          move.delta === 0 ? "No change" : "Almost no change"
        ) : (
          <>
            <span className="sr-only">{WORD[way]} </span>
            {formatChange(move.delta, unit)}
          </>
        )}
      </b>
      {way !== "flat" && <span className="region-pct">{pct}</span>}
    </li>
  );
}

const CONFIDENCE: Record<Hypothesis["confidence"], string> = {
  low: "Low confidence: a lead to check, no more.",
  medium: "Medium confidence: it fits the figures, but nothing here proves it.",
};

function Guess({
  hypothesis,
  writer,
  modelName,
}: {
  hypothesis: Hypothesis | null;
  writer: Writer | undefined;
  modelName: string | undefined;
}) {
  if (!hypothesis) {
    return (
      <section className="panel">
        <h2>No hypothesis this time</h2>
        <p>
          No explanation passed the checks, so none is shown. The figures are not affected.
        </p>
      </section>
    );
  }
  return (
    <section className="guess">
        <h2>Hypothesis, not a measurement</h2>
        <p>{hypothesis.text}</p>
        <p className="confidence">{CONFIDENCE[hypothesis.confidence]}</p>
        {writer === "rules" && (
          <p className="small">Written by fixed rules from the figures, not by a model.</p>
        )}
        {writer === "model" && (
          <p className="small">Written by a model{modelName ? `, ${modelName}` : ""}.</p>
        )}
    </section>
  );
}

function Drivers({ facts }: { facts: Facts }) {
  const segments = [...new Set(facts.drivers.map((driver) => driver.segment))];
  const metrics = [...new Set(facts.drivers.map((driver) => driver.metric))];
  const name = (segment: string) =>
    segment === "All" ? (facts.region ?? "All regions") : segment;
  return (
    <section className="panel drivers">
      <h2 id="drivers">What else moved</h2>
      <p className="small">
        Measured, {monthName(facts.focus.period)} against {monthName(facts.baseline.period)}. Moving
        together does not prove a cause.
      </p>
      <table aria-labelledby="drivers">
        <thead>
          <tr>
            <th scope="col">Measure</th>
            {segments.map((segment) => (
              <th scope="col" key={segment}>
                {name(segment)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {metrics.map((metric) => (
            <tr key={metric}>
              <th scope="row">{metric}</th>
              {segments.map((segment) => (
                <td key={segment}>
                  <DriverCell
                    driver={facts.drivers.find(
                      (each) => each.metric === metric && each.segment === segment,
                    )}
                  />
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

function DriverCell({ driver }: { driver: Driver | undefined }) {
  if (!driver) return <>Not available</>;
  const { delta, unit, focus, baseline } = driver;
  const digits = rateDigits(driver);
  const way = direction(delta, unit, digits);
  if (way === "flat") {
    return (
      <>
        {delta === 0 ? "No change" : "Almost no change"}, {formatValue(focus, unit, digits)}
      </>
    );
  }
  return (
    <>
      <b>
        <Triangle way={way} />
        <span className="sr-only">{WORD[way]} </span>
        {formatPct(driver.delta_pct, unit) ?? formatChange(delta, unit, digits)}
      </b>{" "}
      <span className="from-to">
        {formatValue(baseline, unit, digits)} to {formatValue(focus, unit, digits)}
      </span>
    </>
  );
}

function FollowupOffer({
  shown,
  followup,
  written,
  onRun,
}: {
  shown: Props["shown"];
  followup: Followup;
  written: string;
  onRun: (followup: Followup) => void;
}) {
  const problem = shown.followupProblem;
  return (
    <section className="panel followup">
      <h2>Suggested follow-up</h2>
      <p className="followup-question">{followup.question}</p>
      {problem && (
        <div className="notice">
          <h3 tabIndex={-1} data-focus="first">
            {PROBLEM_TITLE[problem.code]}
          </h3>
          <p>{problem.message}</p>
        </div>
      )}
      {shown.followupState === "ready" && (
        <>
          <button type="button" className="button" onClick={() => onRun(followup)}>
            Run follow-up
          </button>
          <p className="small">It runs only when you press the button.</p>
        </>
      )}
      {shown.followupState !== "ready" && (
        <p className="small">
          {shown.followupState === "sent" && "You stopped this after it was sent. "}
          It cannot be run again.
          {problem?.code !== "session_limit" &&
            " To get its answer, type it in the question box."}
        </p>
      )}
      <SqlBlock
        title="SQL for this follow-up"
        sql={followup.sql}
        note={
          shown.followupState === "ready"
            ? `${written}. ${problem ? "It gave no answer yet." : "Not run yet."}`
            : `${written}.`
        }
        open
      />
    </section>
  );
}
