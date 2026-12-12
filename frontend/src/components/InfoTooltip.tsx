import { useState } from "react";

export default function InfoTooltip({ text }: { text: string }) {
  const [open, setOpen] = useState(false);

  return (
    <span className="info-tooltip">
      <button
        type="button"
        className="info-icon"
        aria-label="More information"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        onKeyDown={(e) => {
          if (e.key === "Escape") setOpen(false);
        }}
      >
        i
      </button>

      {open && <span className="info-popup">{text}</span>}
    </span>
  );
}
