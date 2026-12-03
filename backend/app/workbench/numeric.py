"""Float coercion shared by every payload builder."""

from __future__ import annotations

import numpy as np

def finite_or_none(value: float) -> float | None:
    """JSON cannot carry NaN or infinity, so unusable statistics become null."""

    number = float(value)
    return number if np.isfinite(number) else None
