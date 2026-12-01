"""
Core algorithm of "Mean Components Analysis".
"""

from __future__ import annotations
import numpy as np


def mca(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    Applies MCA (Mean Component Analysis) to an image.

    Args:
        img: input image as np.ndarray, shape (H, W, 3).
             Accepts uint8 (0-255) or float (0-1).

    Returns:
        result: image projected onto the 3 MCA axes, same shape as "img".
        M: (3, 3) matrix whose rows are axis1, axis2, axis3.
    """
        # Normalize to float32 in [0, 1] if the input is uint8; leave as-is if already float
    img_float = img.astype(np.float32) / 255.0 if img.dtype == np.uint8 else img.astype(np.float32)
    pixels = img_float.reshape(-1, 3)

    # axis1: direction of the mean color of the image (normalized mean RGB vector)
    mean_rgb = pixels.mean(axis=0)
    norm1 = np.linalg.norm(mean_rgb)
    axis1 = mean_rgb / norm1 if norm1 > 1e-8 else np.array([1, 0, 0], dtype=np.float32)

    # Project each pixel onto axis1 and compute the residual (what's left outside axis1)
    proj_onto_axis1 = (pixels @ axis1)[:, np.newaxis] * axis1
    residuals = pixels - proj_onto_axis1

    # axis2: direction of maximum variance of the residuals, via PCA (eigenvector with largest eigenvalue)
    cov = residuals.T @ residuals
    eigvals, eigvecs = np.linalg.eigh(cov)
    axis2 = eigvecs[:, np.argmax(eigvals)].copy()

    # Re-orthogonalize axis2 against axis1 (Gram-Schmidt) in case it wasn't perfectly perpendicular
    axis2 -= np.dot(axis2, axis1) * axis1
    norm2 = np.linalg.norm(axis2)

    if norm2 < 1e-8:
        # No variance outside axis1: pick an arbitrary orthogonal vector. Useful for non-photographic images
        candidate = np.array([1, 0, 0], dtype=np.float32)
        axis2 = candidate - np.dot(candidate, axis1) * axis1
        if np.linalg.norm(axis2) < 1e-8:
            candidate = np.array([0, 1, 0], dtype=np.float32)
            axis2 = candidate - np.dot(candidate, axis1) * axis1
        axis2 /= np.linalg.norm(axis2)
    else:
        axis2 /= norm2

    # Deterministic sign convention: orient axis2 towards B - R (tie-break: positive G component)
    ref = np.dot(axis2, np.array([-1.0, 0.0, 1.0]))
    if ref < 0 or (abs(ref) < 1e-8 and axis2[1] < 0):
        axis2 = -axis2

    # axis3: completes the orthonormal basis as the cross product of axis1 and axis2
    axis3 = np.cross(axis1, axis2)
    axis3 /= np.linalg.norm(axis3)

    # M is the change-of-basis matrix (rows = axes); projecting all pixels is a single matrix multiplication
    M = np.stack([axis1, axis2, axis3], axis=0)
    result = (M @ pixels.T).T.reshape(img_float.shape)

    # print(f"  MCA  axis1: {M[0].round(3)}")
    # print(f"  MCA  axis2: {M[1].round(3)}")
    # print(f"  MCA  axis3: {M[2].round(3)}")

    return result, M