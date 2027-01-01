import { useState } from "react";

interface Props {
  title: string;
  sql: string;
  note: string;
  open?: boolean;
}

export function SqlBlock({ title, sql, note, open = false }: Props) {
  const [status, setStatus] = useState("");

  async function copy() {
    try {
      await navigator.clipboard.writeText(sql);
      setStatus("Copied");
    } catch {
      setStatus("Copying was blocked. Select the text instead.");
    }
  }

  return (
    <details className="disclosure" open={open}>
      <summary>{title}</summary>
      <div className="sql-head">
        <p className="small">{note}</p>
        <button type="button" className="button button-quiet" onClick={() => void copy()}>
          Copy SQL
        </button>
      </div>
      <pre tabIndex={0} aria-label="SQL query">
        <code>{sql}</code>
      </pre>
      <p role="status" className="small">
        {status}
      </p>
    </details>
  );
}
