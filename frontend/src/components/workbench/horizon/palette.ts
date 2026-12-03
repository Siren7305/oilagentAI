/**
 * Colours of the diagnostic charts.
 *
 * Deliberately the same three the printed report uses, so a figure on screen
 * and the same figure in the PDF read as one picture. The forecast chart has
 * its own palette and does not share this one.
 */

export const DIAGNOSTIC_MODEL_COLORS: Record<string, string> = {
  logistic_regression: "#3b6fd4",
  xgboost: "#e5843a",
  lightgbm: "#2aa876",
};

/**
 * The max_depth lines of the tuning chart.
 *
 * These are three separate hues, not three steps of one hue. The previous ramp
 * ("#7fb2ff", "#5b8ff9", "#2f5fbf") was a sequential blue used for what is a
 * categorical job: telling three crossing lines apart. Its first two steps sat
 * at ΔE 10.4 in normal vision — below the 15 floor, i.e. hard to separate even
 * with full colour vision, which is exactly how it read on screen.
 *
 * Validated all-pairs on the light surface: worst CVD ΔE 17.6 (protan),
 * worst normal-vision ΔE 33.9. Magenta sits at 2.62:1 against the surface, so
 * the chart carries visible value labels as the required relief.
 *
 * They deliberately avoid the three model hues above: the tuning chart is read
 * on the same page as the ROC comparison, where blue/orange/aqua mean
 * "which model", and reusing them here would make one colour mean two things.
 */
export const DEPTH_COLORS = ["#4a3aa7", "#e87ba4", "#008300"];

export const FALLBACK_BAR_COLOR = "#8b5cf6";
