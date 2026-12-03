import { ChevronDown } from "lucide-react";
import { useId, useState, type ReactNode } from "react";

interface CollapsibleSectionProps {
  title: string;
  detail?: string;
  badge?: string;
  defaultOpen?: boolean;
  children: ReactNode;
}

/** Panel with a disclosure arrow, used by the analysis report sections. */
export function CollapsibleSection({ title, detail, badge, defaultOpen = false, children }: CollapsibleSectionProps) {
  const [open, setOpen] = useState(defaultOpen);
  const contentId = useId();
  return (
    <section className={`workbench-panel collapsible-section${open ? " open" : ""}`}>
      <button
        type="button"
        className="collapsible-header"
        aria-expanded={open}
        aria-controls={contentId}
        onClick={() => setOpen((current) => !current)}
      >
        <ChevronDown className="collapsible-arrow" size={20} aria-hidden="true" />
        <span className="collapsible-title">
          <strong>{title}</strong>
          {detail && <small>{detail}</small>}
        </span>
        {badge && <em className="collapsible-badge">{badge}</em>}
      </button>
      {open && <div className="collapsible-body" id={contentId}>{children}</div>}
    </section>
  );
}

interface CollapsibleSubsectionProps {
  title: string;
  note?: string;
  defaultOpen?: boolean;
  children: ReactNode;
}

/** Nested disclosure used for the numbered sub-sections (a.1, b.1, c.1...). */
export function CollapsibleSubsection({ title, note, defaultOpen = true, children }: CollapsibleSubsectionProps) {
  const [open, setOpen] = useState(defaultOpen);
  const contentId = useId();
  return (
    <div className={`collapsible-subsection${open ? " open" : ""}`}>
      <button
        type="button"
        className="collapsible-subheader"
        aria-expanded={open}
        aria-controls={contentId}
        onClick={() => setOpen((current) => !current)}
      >
        <ChevronDown className="collapsible-arrow" size={16} aria-hidden="true" />
        <span>{title}</span>
        {note && <em>{note}</em>}
      </button>
      {open && <div className="collapsible-subbody" id={contentId}>{children}</div>}
    </div>
  );
}
