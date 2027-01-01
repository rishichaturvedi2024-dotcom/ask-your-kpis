import type { Problem, ProblemCode } from "../types";

export const PROBLEM_TITLE: Record<ProblemCode, string> = {
  invalid_question: "That question could not be sent",
  unsafe_sql: "The query was blocked",
  bad_model_output: "No usable answer came back",
  model_down: "The model is down",
  not_configured: "No model is set up",
  rate_limited: "The model needs a pause",
  session_limit: "This session is out of questions",
  db_down: "The database is down",
  followup_gone: "That follow-up is no longer available",
  unreachable: "The app is not responding",
  unknown: "Something went wrong",
};

/** Asking the same thing again cannot help with these. */
const EDIT: ProblemCode[] = ["invalid_question", "unsafe_sql"];
const NO_ACTION: ProblemCode[] = ["session_limit"];

interface Props {
  problem: Problem;
  onRetry: () => void;
  onEdit: () => void;
}

export function ProblemView({ problem, onRetry, onEdit }: Props) {
  return (
    <section className="problem">
      <h2 className="lead" tabIndex={-1} data-focus="">
        {PROBLEM_TITLE[problem.code]}
      </h2>
      <p className="prose big">{problem.message}</p>
      <p className="prose">Your question is still in the box. No number is shown, because none was calculated.</p>
      {EDIT.includes(problem.code) ? (
        <button type="button" className="button" onClick={onEdit}>
          Edit the question
        </button>
      ) : (
        !NO_ACTION.includes(problem.code) && (
          <button type="button" className="button" onClick={onRetry}>
            Ask again
          </button>
        )
      )}
    </section>
  );
}
