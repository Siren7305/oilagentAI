/**
 * Backgrounds, rounded corners and borders — the first pass of the export.
 *
 * The pass also returns the effective opacity of every element, which the text
 * and control passes need and cannot recompute on their own.
 */

/** A colour that paints nothing: the keyword, or any notation with alpha 0. */
export function isTransparent(color: string) {
  const value = color == null ? "" : color.trim().toLowerCase();
  if (value === "" || value === "transparent" || value === "none") return true;
  const parts = /^rgba?\(([^)]+)\)$/.exec(value)?.[1].split(/[\s,/]+/).filter(Boolean);
  return parts != null && parts.length > 3 && Number(parts[3]) === 0;
}

function radiusOf(style: CSSStyleDeclaration, box: DOMRect) {
  const parse = (value: string) => {
    const size = parseFloat(value);
    if (!Number.isFinite(size)) return 0;
    return value.endsWith("%") ? (size / 100) * Math.min(box.width, box.height) : size;
  };
  return [
    parse(style.borderTopLeftRadius),
    parse(style.borderTopRightRadius),
    parse(style.borderBottomRightRadius),
    parse(style.borderBottomLeftRadius),
  ];
}

export function fillBox(ctx: CanvasRenderingContext2D, x: number, y: number, width: number, height: number, radii: number[]) {
  ctx.beginPath();
  if (radii.some((radius) => radius > 0) && typeof ctx.roundRect === "function") ctx.roundRect(x, y, width, height, radii);
  else ctx.rect(x, y, width, height);
  ctx.fill();
}

const SIDES = ["top", "right", "bottom", "left"] as const;

function paintBorders(ctx: CanvasRenderingContext2D, style: CSSStyleDeclaration, x: number, y: number, width: number, height: number) {
  for (const side of SIDES) {
    const thickness = parseFloat(style.getPropertyValue(`border-${side}-width`));
    const kind = style.getPropertyValue(`border-${side}-style`);
    const color = style.getPropertyValue(`border-${side}-color`);
    if (!(thickness > 0) || kind === "none" || kind === "hidden" || isTransparent(color)) continue;
    const inset = thickness / 2;
    // Borders sit inside the box, so each line runs along the middle of its own
    // edge band instead of on the box outline.
    const edge = {
      top: [x, y + inset, x + width, y + inset],
      right: [x + width - inset, y, x + width - inset, y + height],
      bottom: [x, y + height - inset, x + width, y + height - inset],
      left: [x + inset, y, x + inset, y + height],
    }[side];
    ctx.strokeStyle = color;
    ctx.lineWidth = thickness;
    ctx.setLineDash(kind === "dashed" ? [thickness * 2.5, thickness * 2] : kind === "dotted" ? [thickness, thickness * 1.8] : []);
    ctx.beginPath();
    ctx.moveTo(edge[0], edge[1]);
    ctx.lineTo(edge[2], edge[3]);
    ctx.stroke();
  }
  ctx.setLineDash([]);
}

/** True when the node draws its own outline, so the export needs no extra one. */
export function hasOwnFrame(style: CSSStyleDeclaration) {
  return SIDES.every((side) => parseFloat(style.getPropertyValue(`border-${side}-width`)) > 0
    && style.getPropertyValue(`border-${side}-style`) !== "none"
    && !isTransparent(style.getPropertyValue(`border-${side}-color`)));
}

/**
 * Backgrounds and borders of every element, in tree order, so a row highlight
 * lands under its own cells. Returns the effective opacity of each element,
 * which the text pass needs as well.
 */
export function paintBoxes(ctx: CanvasRenderingContext2D, root: HTMLElement, offsetX: number, offsetY: number) {
  const alphas = new Map<Element, number>();
  for (const element of [root, ...Array.from(root.querySelectorAll<HTMLElement>("*"))]) {
    const style = getComputedStyle(element);
    if (style.display === "none" || style.visibility === "hidden") continue;
    const own = Number(style.opacity);
    const inherited = element === root ? 1 : alphas.get(element.parentElement as Element) ?? 1;
    const alpha = (Number.isFinite(own) ? own : 1) * inherited;
    alphas.set(element, alpha);
    if (alpha === 0) continue;
    const box = element.getBoundingClientRect();
    if (box.width === 0 || box.height === 0) continue;
    const x = box.left + offsetX;
    const y = box.top + offsetY;
    ctx.globalAlpha = alpha;
    if (!isTransparent(style.backgroundColor)) {
      ctx.fillStyle = style.backgroundColor;
      fillBox(ctx, x, y, box.width, box.height, radiusOf(style, box));
    }
    paintBorders(ctx, style, x, y, box.width, box.height);
  }
  ctx.globalAlpha = 1;
  return alphas;
}
