import { Download } from "lucide-react";
import { useRef, useState } from "react";
import type { ReactNode } from "react";
import { downloadNodeImage } from "../lib/nodeImage";

interface FrameProps {
  /** Caption drawn on the picture and stem of the downloaded file name. */
  label: string;
  /** Class of the box around the content; each caller keeps the one its own
   *  layout already uses. */
  className?: string;
  children: ReactNode;
}

const FAILED = "Trình duyệt không tạo được ảnh cho bảng này.";

/** Toolbar button plus the error line, shared by both frames below. */
function useImageDownload(label: string) {
  const ref = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);
  const download = (pick: (host: HTMLDivElement) => HTMLElement | null) => {
    const host = ref.current;
    if (!host) return;
    // A sticky header follows the scroll position and a wide table is clipped,
    // so the box is rewound before measuring and put back straight after. The
    // browser never paints in between: both happen inside the same task.
    const { scrollLeft, scrollTop } = host;
    host.scrollLeft = 0;
    host.scrollTop = 0;
    // The painter reads the whole layout before it waits on anything, so the
    // box goes back to where the reader left it as soon as the call returns;
    // only the icons of the picture are still loading at that point.
    const pending = downloadNodeImage(pick(host), { label });
    host.scrollLeft = scrollLeft;
    host.scrollTop = scrollTop;
    void pending.then((done) => setFailed(!done));
  };
  return { ref, failed, download };
}

function Toolbar({ label, onDownload }: { label: string; onDownload: () => void }) {
  return (
    <div className="table-frame-tools">
      <button type="button" onClick={onDownload} aria-label={`Tải ảnh PNG: ${label}`} title={`Tải ảnh PNG nét cao: ${label}`}>
        <Download size={13} aria-hidden="true" />
        Tải ảnh PNG
      </button>
    </div>
  );
}

/**
 * Standard scroll box for a data table, with a high-resolution PNG export.
 *
 * The picture is painted from the table element itself rather than from the
 * box around it, so it carries every column and every row of the page on
 * screen even when the box clips them.
 */
export function TableFrame({ label, className = "table-scroll", children }: FrameProps) {
  const { ref, failed, download } = useImageDownload(label);
  return (
    <div className="table-frame">
      <Toolbar label={label} onDownload={() => download((host) => host.querySelector("table") ?? host)} />
      <div className={className} ref={ref}>{children}</div>
      {failed && <p className="table-frame-error" role="alert">{FAILED}</p>}
    </div>
  );
}

/**
 * Same export button for a block that is not a single table — the confusion
 * matrix, classification report and scores of one model belong on one picture.
 */
export function BlockFrame({ label, className, children }: FrameProps) {
  const { ref, failed, download } = useImageDownload(label);
  return (
    <div className="table-frame">
      <Toolbar label={label} onDownload={() => download((host) => host)} />
      <div className={className} ref={ref}>{children}</div>
      {failed && <p className="table-frame-error" role="alert">{FAILED}</p>}
    </div>
  );
}
