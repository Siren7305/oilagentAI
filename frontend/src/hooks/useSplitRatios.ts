/**
 * The two editable split percentages while the user is typing them.
 *
 * The fields hold raw text so a half-typed number is not rewritten under the
 * cursor; the configuration is only updated on blur or Enter, where the values
 * are clamped back inside their limits.
 */

import { useEffect, useRef, useState } from "react";
import {
  TRAIN_MAX,
  TRAIN_MIN,
  VALIDATION_MAX,
  VALIDATION_MIN,
  clampSplit,
  isWithinLimits,
  readPercent,
} from "../lib/splitRatios";
import type { WorkbenchConfig } from "../types/api";

export function useSplitRatios(config: WorkbenchConfig, onChange: (config: WorkbenchConfig) => void) {
  const configuredTrain = Math.round((config.trainRatio ?? 0.7) * 100);
  const configuredValidation = Math.round((config.validationRatio ?? 0.15) * 100);
  const [trainInput, setTrainInput] = useState(String(configuredTrain));
  const [validationInput, setValidationInput] = useState(String(configuredValidation));
  const [error, setError] = useState<string | null>(null);
  const focused = useRef(false);

  useEffect(() => {
    if (focused.current) return;
    setTrainInput(String(configuredTrain));
    setValidationInput(String(configuredValidation));
  }, [configuredTrain, configuredValidation]);

  const draftTrain = readPercent(trainInput);
  const draftValidation = readPercent(validationInput);
  const draftIsValid = isWithinLimits(draftTrain, draftValidation);
  const preview = draftIsValid
    ? { train: draftTrain as number, validation: draftValidation as number, test: 100 - (draftTrain as number) - (draftValidation as number) }
    : null;

  /** Writes the clamped split into the config and returns the config used. */
  const commit = (): WorkbenchConfig => {
    focused.current = false;
    const rawTrain = readPercent(trainInput);
    const rawValidation = readPercent(validationInput);
    if (rawTrain == null || rawValidation == null) {
      setTrainInput(String(configuredTrain));
      setValidationInput(String(configuredValidation));
      setError(`Hãy nhập số phần trăm hợp lệ. Đã giữ ${configuredTrain}% / ${configuredValidation}%.`);
      return config;
    }
    const next = clampSplit(rawTrain, rawValidation);
    setTrainInput(String(next.train));
    setValidationInput(String(next.validation));
    setError(
      next.train === rawTrain && next.validation === rawValidation
        ? null
        : `Đã điều chỉnh thành ${next.train}% / ${next.validation}% / ${next.test}% để train ${TRAIN_MIN}–${TRAIN_MAX}, xác thực ${VALIDATION_MIN}–${VALIDATION_MAX} và kiểm tra luôn còn phần dữ liệu riêng.`,
    );
    const nextConfig = {
      ...config,
      trainRatio: next.train / 100,
      validationRatio: next.validation / 100,
      testRatio: next.test / 100,
    };
    onChange(nextConfig);
    return nextConfig;
  };

  const fieldProps = (value: string, setValue: (next: string) => void) => ({
    value,
    "aria-invalid": Boolean(error),
    "aria-describedby": "split-help",
    onFocus: () => {
      focused.current = true;
    },
    onChange: (event: React.ChangeEvent<HTMLInputElement>) => {
      setValue(event.target.value);
      setError(null);
    },
    onBlur: commit,
    onKeyDown: (event: React.KeyboardEvent<HTMLInputElement>) => {
      if (event.key !== "Enter") return;
      event.preventDefault();
      commit();
      event.currentTarget.blur();
    },
  });

  return {
    error,
    preview,
    commit,
    trainField: fieldProps(trainInput, setTrainInput),
    validationField: fieldProps(validationInput, setValidationInput),
  };
}
