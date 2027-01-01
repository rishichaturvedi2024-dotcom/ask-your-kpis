import { useEffect, useState } from "react";
import { sqlLines } from "../format";

interface Props {
  title: string;
  sql: string;
  note: string;
  open?: boolean;
}

export function SqlBlock({ title, sql, note, open = false }: Props) {
  const [copy, setCopy] = useState<"idle" | "done" | "blocked">("idle");

  useEffect(() => {
    if (copy !== "done") return;
    const timer = setTimeout(() => setCopy("idle"), 2000);
    return () => clearTimeout(timer);
  }, [copy]);

  async function copySql() {
    try {
      await navigator.clipboard.writeText(sql);
      setCopy("done");
    } catch {
      setCopy("blocked");
    }
  }

  return (
    <details className="disclosure" open={open}>
      <summary>{title}</summary>
      <div className="sql-head">
        <p className="small">{note}</p>
        <button type="button" className="button button-quiet" onClick={() => void copySql()}>
          {copy === "done" ? "Copied" : "Copy SQL"}
        </button>
      </div>
      <p role="status" className={copy === "blocked" ? "small" : "sr-only"}>
        {copy === "done" && "The SQL was copied."}
        {copy === "blocked" && "Copying was blocked. Select the text instead."}
      </p>
      <pre tabIndex={0} aria-label="SQL query">
        <code>
          {sqlLines(sql)
            .split(/('(?:[^']|'')*')/)
            .map((part, i) =>
              // Every second part is a quoted value, which must not break across lines.
              i % 2 ? (
                <span className="literal" key={i}>
                  {part}
                </span>
              ) : (
                part
              ),
            )}
        </code>
      </pre>
    </details>
  );
}
