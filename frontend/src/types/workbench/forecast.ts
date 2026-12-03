// The published forecast: one row per horizon, per model prices, price history.

export interface WorkbenchForecast {
  horizon: number;
  forecastDate: string;
  modelName: string;
  predictedDirection: "up" | "down";
  probabilityUp: number;
  confidence: number;
  modelProbabilities: Record<string, number>;
  originPrice: number | null;
  predictedPrice: number | null;
  lower80: number | null;
  upper80: number | null;
  modelPrices: Record<string, WorkbenchModelPrice>;
}

export interface WorkbenchModelPrice {
  probabilityUp: number | null;
  predictedPrice: number | null;
  expectedReturnPct: number | null;
  lower80: number | null;
  upper80: number | null;
  method: string;
}

export interface WorkbenchPriceHistoryPoint {
  date: string;
  price: number;
}
