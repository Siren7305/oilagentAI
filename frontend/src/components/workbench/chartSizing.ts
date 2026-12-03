/** How far a chart box may be zoomed and stretched, and in what steps. */

export const ZOOM_MIN = 0.8;
export const ZOOM_MAX = 2.6;
export const ZOOM_STEP = 0.15;
export const WIDTH_STEP = 120;
export const HEIGHT_STEP = 80;
export const WIDTH_RANGE = [320, 4800] as const;
export const HEIGHT_RANGE = [200, 2400] as const;

export function clampSize(value: number, [low, high]: readonly [number, number]) {
  return Math.min(high, Math.max(low, Math.round(value)));
}
