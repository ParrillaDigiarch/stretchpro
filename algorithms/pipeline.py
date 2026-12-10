"""
Full StretchPro processing pipeline.
"""

from __future__ import annotations
from dataclasses import dataclass
import numpy as np

from .mca import mca
from . import utils
from .band_indices import compute_band_indices


@dataclass
class PipelineResult:
    decorrelated_float: np.ndarray     # MCA-decorrelated image, float
    transform_matrix: np.ndarray       #(3, 3) MCA change-of-basis matrix

    decorrelated_uint8: np.ndarray     # decorrelated image, quantized to uint8 - OUTPUT
    reconstructed_rgb: np.ndarray      # decorrelated_uint8 mapped back to RGB space via M^-1, float
    stretched_uint8: np.ndarray        # reconstructed_rgb re-quantized with chroma stretch, uint8
    white_balanced: np.ndarray         # final image after automatic white balance - OUTPUT

    high_sat: np.ndarray                # band-index mask, uint8 grayscale, from white_balanced - OUTPUT
    low_sat: np.ndarray                 # band-index mask, uint8 grayscale, from white_balanced - OUTPUT
    low_luma: np.ndarray                # band-index mask, uint8 grayscale, from white_balanced - OUTPUT
   
    high_sat_mask: np.ndarray           # mask image, uint8, from white_balanced
    fusion_image: np.ndarray            # optional fusion image, uint8, high_sat | white_balanced - OUTPUT

def run_pipeline(img: np.ndarray, percentile: float = 2.0, algorithm=mca) -> PipelineResult:
    """
    Runs the full StretchPro pipeline on a single image.

    Args:
        img: input image as np.ndarray (H, W, 3), uint8 or float.
        percentile: percentile used for robust clipping in both quantization steps.

    Returns:
        PipelineResult with every intermediate step.
    """
    decorrelated_float, transform_matrix = algorithm(img)

    decorrelated_uint8 = utils.to_uint8(
        decorrelated_float, method="robust", percentile=percentile
    )

    reconstructed_rgb = utils.apply_inverse_transform(decorrelated_uint8, transform_matrix)

    stretched_uint8 = utils.to_uint8(
        reconstructed_rgb, method="robust_chroma", percentile=percentile
    )

    white_balanced = utils.auto_white_balance(stretched_uint8)

    high_sat, low_sat, low_luma = compute_band_indices(white_balanced)

    high_sat_mask = utils.apply_mask(white_balanced, high_sat)
    fusion_image = utils.color_fusion(white_balanced,high_sat_mask)

    # Band-index masks, computed on the final white-balanced image.
    high_sat = (high_sat * 255).astype(np.uint8)
    low_sat = (low_sat * 255).astype(np.uint8)
    low_luma = (low_luma * 255).astype(np.uint8)

    return PipelineResult(
        decorrelated_float=decorrelated_float,
        transform_matrix=transform_matrix,
        decorrelated_uint8=decorrelated_uint8,
        reconstructed_rgb=reconstructed_rgb,
        stretched_uint8=stretched_uint8,
        white_balanced=white_balanced,
        high_sat=high_sat,
        low_sat=low_sat,
        low_luma=low_luma,
        high_sat_mask=high_sat_mask,
        fusion_image=fusion_image
    )