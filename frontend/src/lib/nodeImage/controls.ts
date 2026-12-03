/**
 * The third pass: form controls.
 *
 * A select or an input holds its value on the element rather than in the text
 * tree, and a checkbox is drawn by the platform, so both are redrawn here.
 */

import { fillBox } from "./boxes";

const TICK = "#075bd8";
const TICK_BORDER = "#8a93a6";

/** The value of a form control lives on the element, not in the text tree, so
 *  a mapped column would otherwise export as an empty box. */
function controlText(control: HTMLElement) {
  if (control instanceof HTMLSelectElement) return control.selectedOptions[0]?.textContent?.trim() ?? "";
  if (control instanceof HTMLTextAreaElement) return control.value;
  if (control instanceof HTMLInputElement) return control.type === "checkbox" || control.type === "radio" ? "" : control.value;
  return "";
}

/** Ticked box for a checkbox or radio: the native widget paints nothing that
 *  computed styles expose, so it is redrawn here. */
function paintTickBox(ctx: CanvasRenderingContext2D, control: HTMLInputElement, x: number, y: number, width: number, height: number) {
  const round = control.type === "radio" ? Math.min(width, height) / 2 : 3;
  ctx.lineWidth = 1;
  ctx.strokeStyle = TICK_BORDER;
  ctx.fillStyle = control.checked ? TICK : "#ffffff";
  fillBox(ctx, x, y, width, height, [round, round, round, round]);
  ctx.beginPath();
  if (round > 3) ctx.arc(x + width / 2, y + height / 2, Math.min(width, height) / 2, 0, Math.PI * 2);
  else ctx.rect(x + 0.5, y + 0.5, width - 1, height - 1);
  ctx.stroke();
  if (!control.checked) return;
  ctx.strokeStyle = "#ffffff";
  ctx.lineWidth = Math.max(1.4, width * 0.14);
  ctx.beginPath();
  ctx.moveTo(x + width * 0.24, y + height * 0.52);
  ctx.lineTo(x + width * 0.43, y + height * 0.72);
  ctx.lineTo(x + width * 0.77, y + height * 0.29);
  ctx.stroke();
}

export function paintControls(ctx: CanvasRenderingContext2D, root: HTMLElement, offsetX: number, offsetY: number, alphas: Map<Element, number>) {
  const controls = Array.from(root.querySelectorAll<HTMLElement>("select, input, textarea"));
  if (root.matches("select, input, textarea")) controls.unshift(root);
  ctx.textBaseline = "middle";
  ctx.textAlign = "left";
  for (const control of controls) {
    const alpha = alphas.get(control);
    if (alpha == null || alpha === 0) continue;
    const box = control.getBoundingClientRect();
    if (box.width === 0 || box.height === 0) continue;
    const x = box.left + offsetX;
    const y = box.top + offsetY;
    ctx.globalAlpha = alpha;
    if (control instanceof HTMLInputElement && (control.type === "checkbox" || control.type === "radio")) {
      paintTickBox(ctx, control, x, y, box.width, box.height);
      continue;
    }
    const value = controlText(control);
    if (value.trim() === "") continue;
    const style = getComputedStyle(control);
    ctx.font = `${style.fontStyle} ${style.fontWeight} ${style.fontSize} ${style.fontFamily}`;
    ctx.fillStyle = style.color;
    const left = parseFloat(style.paddingLeft) + parseFloat(style.borderLeftWidth);
    const right = parseFloat(style.paddingRight) + parseFloat(style.borderRightWidth);
    const inner = box.width - left - right;
    const spare = Math.max(0, inner - ctx.measureText(value).width);
    const shift = style.textAlign === "right" || style.textAlign === "end" ? spare : style.textAlign === "center" ? spare / 2 : 0;
    ctx.fillText(value, x + left + shift, y + box.height / 2, Math.max(inner, 1));
  }
  ctx.globalAlpha = 1;
  ctx.textBaseline = "alphabetic";
}
