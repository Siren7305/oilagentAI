// What the user asks the workbench to run.

export interface WorkbenchConfig {
  target: "brent" | "wti";
  horizon: 1 | 3 | 5;
  evaluationWindow: 20 | 40 | 60;
  /** Fraction of chronological observations used to fit the models. */
  trainRatio: number;
  /** Fraction used to tune hyper-parameters and the operating point. */
  validationRatio: number;
  /** Remainder held out after train + validation; never fit, never tuned on. */
  testRatio: number;
  signalThreshold: number;
  /** "auto" keeps the default display model; "manual" pins the one below. */
  selectionMode: "auto" | "manual";
  /** Which model to display. Not a ranking - the three are never scored against each other. */
  selectedModel?: string;
  /** Canonical input variables explicitly selected by the user. */
  selectedVariables?: string[];
  featureGroups: {
    price: boolean;
    technical: boolean;
    spread: boolean;
    market: boolean;
  };
}
