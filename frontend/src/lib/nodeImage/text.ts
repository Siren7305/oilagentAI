/**
 * The second pass: the characters the browser actually drew.
 *
 * Canvas has no notion of CSS text layout, so each text node is measured range
 * by range and painted where the browser put it.
 */

/** Canvas draws the string it is given, so the CSS transform is applied here. */
export function applyTextTransform(text: string, transform: string) {
  if (transform.startsWith("uppercase")) return text.toUpperCase();
  if (transform.startsWith("lowercase")) return text.toLowerCase();
  if (transform.startsWith("capitalize")) {
    return text.replace(/(^|\s)(\p{L})/gu, (_match, lead: string, letter: string) => lead + letter.toUpperCase());
  }
  return text;
}

interface TextRun {
  text: string;
  rect: DOMRect;
}

/**
 * The characters the browser actually drew, grouped per line box.
 *
 * A text node can wrap over several lines and can start with whitespace that
 * collapses away, so a run has to begin at a real glyph — otherwise the string
 * is painted a space too far to the right.
 */
function textRuns(node: Text): TextRun[] {
  const range = document.createRange();
  range.selectNodeContents(node);
  const rects = Array.from(range.getClientRects()).filter((rect) => rect.width > 0 && rect.height > 0);
  if (rects.length === 0) return [];
  const data = node.data;
  if (rects.length === 1 && data.trim() === data) return [{ text: data, rect: rects[0] }];
  const runs: TextRun[] = [];
  let current: TextRun | null = null;
  for (let index = 0; index < data.length; index += 1) {
    range.setStart(node, index);
    range.setEnd(node, index + 1);
    const rect = range.getBoundingClientRect();
    if (rect.width === 0) {
      // Collapsed whitespace draws nothing; a combining mark draws inside the
      // glyph before it and has to stay attached to that run.
      if (current && !/\s/.test(data[index])) current.text += data[index];
      continue;
    }
    if (current && Math.abs(rect.top - current.rect.top) < 0.5) current.text += data[index];
    else {
      current = { text: data[index], rect };
      runs.push(current);
    }
  }
  return runs;
}

/** Baseline that centres the font box inside the fragment the browser drew. */
function baselineOf(ctx: CanvasRenderingContext2D, rect: DOMRect, offsetY: number) {
  const metrics = ctx.measureText("Hg");
  const ascent = metrics.fontBoundingBoxAscent ?? metrics.actualBoundingBoxAscent;
  const descent = metrics.fontBoundingBoxDescent ?? metrics.actualBoundingBoxDescent;
  if (!(ascent > 0)) return rect.top + offsetY + rect.height * 0.78;
  return rect.top + offsetY + (rect.height - (ascent + (descent > 0 ? descent : 0))) / 2 + ascent;
}

export function paintText(ctx: CanvasRenderingContext2D, root: HTMLElement, offsetX: number, offsetY: number, alphas: Map<Element, number>) {
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  const spaced = ctx as CanvasRenderingContext2D & { letterSpacing?: string };
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
  for (let node = walker.nextNode(); node != null; node = walker.nextNode()) {
    const text = node as Text;
    const parent = text.parentElement;
    if (!parent || text.data.trim() === "") continue;
    const alpha = alphas.get(parent);
    if (alpha == null || alpha === 0) continue;
    const style = getComputedStyle(parent);
    ctx.globalAlpha = alpha;
    ctx.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    ctx.fillStyle = style.color;
    if (spaced.letterSpacing != null) spaced.letterSpacing = style.letterSpacing === "normal" ? "0px" : style.letterSpacing;
    for (const run of textRuns(text)) {
      ctx.fillText(applyTextTransform(run.text, style.textTransform), run.rect.left + offsetX, baselineOf(ctx, run.rect, offsetY));
    }
  }
  ctx.globalAlpha = 1;
  if (spaced.letterSpacing != null) spaced.letterSpacing = "0px";
}
