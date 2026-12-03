/**
 * The chronological train / validation / test shares.
 *
 * Only train and validation are editable; the test partition is whatever is
 * left, so the three shares can never drift out of 100%.
 */

export const TRAIN_MIN = 40;
export const TRAIN_MAX = 90;
export const VALIDATION_MIN = 5;
export const VALIDATION_MAX = 40;
export const TEST_MIN = 5;

export interface SplitPercents {
  train: number;
  validation: number;
  test: number;
}

/** A typed percentage, accepting the Vietnamese decimal comma. */
export function readPercent(value: string): number | null {
  const raw = value.trim().replace(",", ".");
  const parsed = raw === "" ? Number.NaN : Number(raw);
  return Number.isFinite(parsed) ? Math.round(parsed) : null;
}

export function isWithinLimits(train: number | null, validation: number | null): boolean {
  return train != null
    && validation != null
    && train >= TRAIN_MIN
    && train <= TRAIN_MAX
    && validation >= VALIDATION_MIN
    && validation <= VALIDATION_MAX
    && 100 - train - validation >= TEST_MIN;
}

/**
 * Pull a pair of percentages back inside the limits.
 *
 * Validation is trimmed first and train only if that is not enough, because
 * the train figure is the more deliberate of the two.
 */
export function clampSplit(train: number, validation: number): SplitPercents {
  let nextTrain = Math.min(TRAIN_MAX, Math.max(TRAIN_MIN, train));
  let nextValidation = Math.min(VALIDATION_MAX, Math.max(VALIDATION_MIN, validation));
  if (100 - nextTrain - nextValidation < TEST_MIN) {
    nextValidation = Math.max(VALIDATION_MIN, 100 - TEST_MIN - nextTrain);
  }
  if (100 - nextTrain - nextValidation < TEST_MIN) {
    nextTrain = Math.max(TRAIN_MIN, 100 - TEST_MIN - nextValidation);
  }
  return { train: nextTrain, validation: nextValidation, test: 100 - nextTrain - nextValidation };
}
