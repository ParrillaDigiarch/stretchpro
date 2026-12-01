"""
Band-index masks derived from the corrected image.

These are soft, continuous indicators (not a hard pixel classification),
built from combinations of the channels of final image.
"""

from __future__ import annotations
import numpy as np


def compute_band_indices(corrected: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Computes three pigment-related band indices from a corrected RGB image.

    Args:
        corrected: corrected RGB image, shape (H, W, 3), uint8 or float.

    Returns:
        high_sat: index highlighting high-saturation regions, float [0, 1].
        low_sat: index highlighting low-saturation, mid-tone regions, float [0, 1].
        low_luma: index highlighting low-luminance (dark) regions, float [0, 1].
    """
    r = corrected[..., 0].astype(np.float32)
    g = corrected[..., 1].astype(np.float32)
    b = corrected[..., 2].astype(np.float32)

    # low_luma: high when R, G and B are all low (dark regions)
    low_luma = (255 - r) * (255 - g) * (255 - b)

    # high_sat: high when R is high and G is low
    high_sat = (255 - g) * r

    # low_sat: high when B is low, R is mid-high, and G is low
    low_sat = (255 - b) * r * (255 - g)

    def _normalize(x: np.ndarray) -> np.ndarray:
        """Rescales an array to [0, 1]."""
        x = x.astype(np.float32)
        return (x - x.min()) / (x.max() - x.min() + 1e-8)

    return _normalize(high_sat), _normalize(low_sat), _normalize(low_luma)