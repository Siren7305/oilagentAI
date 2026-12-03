/**
 * Paint a block of the live page onto a canvas and hand it back as a PNG.
 *
 * The report tables end up in a thesis, where a screen capture is clipped by
 * the scroll box and comes out too soft to read. Painting from the layout the
 * browser already computed keeps every column, the row highlighting and the
 * exact numbers on screen, at whatever pixel ratio the caller asks for.
 *
 * The picture is built in four passes, each in its own module: boxes, text,
 * form controls, then icons.
 */

import { hasOwnFrame, paintBoxes } from "./boxes";
import { paintControls } from "./controls";
import { collectIcons, paintIcons } from "./icons";
import { slug } from "./slug";
import { paintText } from "./text";

export { applyTextTransform } from "./text";
export { isTransparent } from "./boxes";
export { slug } from "./slug";

export interface NodeImageOptions {
  /** Caption drawn above the picture, also the exported file name. */
  label: string;
  /** Device pixels per CSS pixel; 3 keeps the type sharp inside a document. */
  scale?: number;
}

const PADDING = 20;
const TITLE_SIZE = 15;
const TITLE_GAP = 14;
const FONT_STACK = '"Segoe UI", "Noto Sans", Arial, sans-serif';
const INK = "#102044";
const FRAME = "#dbe2ec";
const PAPER = "#ffffff";
const FALLBACK_FILE_NAME = "bang-so-lieu";

/**
 * Draw `node` exactly as it is laid out, on white paper with its caption.
 * Returns `null` when there is nothing on screen to copy — a collapsed
 * section, or an environment without a 2D context.
 *
 * Every measurement of the page happens before the first `await`, so a caller
 * may put a scrolled box back where it was as soon as the call returns.
 */
export async function paintNode(node: HTMLElement, { label, scale = 3 }: NodeImageOptions) {
  const rect = node.getBoundingClientRect();
  if (rect.width === 0 || rect.height === 0) return null;
  const scratch = document.createElement("canvas").getContext("2d");
  if (!scratch) return null;

  scratch.font = `700 ${TITLE_SIZE}px ${FONT_STACK}`;
  const titleBlock = label === "" ? 0 : TITLE_SIZE + TITLE_GAP;
  const width = Math.ceil(Math.max(rect.width, scratch.measureText(label).width) + PADDING * 2);
  const height = Math.ceil(rect.height + titleBlock + PADDING * 2);

  const canvas = document.createElement("canvas");
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const ctx = canvas.getContext("2d");
  if (!ctx) return null;
  ctx.scale(scale, scale);
  ctx.fillStyle = PAPER;
  ctx.fillRect(0, 0, width, height);
  if (label !== "") {
    ctx.font = `700 ${TITLE_SIZE}px ${FONT_STACK}`;
    ctx.fillStyle = INK;
    ctx.textAlign = "left";
    ctx.textBaseline = "alphabetic";
    ctx.fillText(label, PADDING, PADDING + TITLE_SIZE);
  }

  const offsetX = PADDING - rect.left;
  const offsetY = PADDING + titleBlock - rect.top;
  const alphas = paintBoxes(ctx, node, offsetX, offsetY);
  paintText(ctx, node, offsetX, offsetY, alphas);
  paintControls(ctx, node, offsetX, offsetY, alphas);
  const icons = collectIcons(node, alphas);

  // The scroll box that frames a table on screen is not part of the picture, so
  // its hairline is redrawn here to give the export an edge on white paper —
  // unless the block already carries a border of its own.
  if (!hasOwnFrame(getComputedStyle(node))) {
    ctx.strokeStyle = FRAME;
    ctx.lineWidth = 1;
    ctx.setLineDash([]);
    ctx.strokeRect(PADDING + 0.5, PADDING + titleBlock + 0.5, rect.width - 1, rect.height - 1);
  }
  await paintIcons(ctx, icons, offsetX, offsetY);
  return canvas;
}

/** Paint `node` and push the PNG into the browser download flow. */
export async function downloadNodeImage(node: HTMLElement | null, options: NodeImageOptions) {
  if (!node) return false;
  const canvas = await paintNode(node, options);
  if (!canvas || typeof canvas.toDataURL !== "function") return false;
  const url = canvas.toDataURL("image/png");
  if (!url.startsWith("data:image/png")) return false;
  const link = document.createElement("a");
  link.href = url;
  link.download = `${slug(options.label) || FALLBACK_FILE_NAME}.png`;
  link.click();
  return true;
}
