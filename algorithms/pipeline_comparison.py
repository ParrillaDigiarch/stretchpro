#%%
import sys
from pathlib import Path

# Add the repository root to the path, so that the "algorithms" package can be imported
ROOT = Path(__file__).resolve().parents[1] if "__file__" in globals() else Path.cwd().parent
sys.path.insert(0, str(ROOT))

from algorithms.mca import mca
from algorithms.pipeline import run_pipeline

import glob
import os
import cv2
import pandas as pd
from scipy.stats import wilcoxon
import json
import platform
from datetime import datetime

"""
Applies the same StretchPro pipeline with three decorrelation algorithms
(PCA, I1I2I3 and MCA), changing only the decorrelation step.
"""

from __future__ import annotations
import numpy as np

from algorithms.mca import mca
from algorithms.pipeline import run_pipeline


# Ohta (1980) axes: I1 = (R+G+B)/3, I2 = (R-B)/2, I3 = (2G-R-B)/4,
I1 = np.array([1/3, 1/3, 1/3]) 
I2 = np.array([0.5, 0.0, -0.5])  
I3 = np.array([0.25, -0.5, 0.25]) 


def pca_rgb(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    Applies full PCA to an RGB image. Returns the transformed image and the 3x3 matrix M.
    Axes are ordered by descending variance (PC1, PC2, PC3).
    """
    img_float = img.astype(np.float32) / 255.0 if img.dtype == np.uint8 else img.astype(np.float32)
    pixels = img_float.reshape(-1, 3)

    # Covariance of the centred data; projection of the uncentred pixels
    centered = pixels - pixels.mean(axis=0)
    eigenvalues, eigenvectors = np.linalg.eigh(np.cov(centered.T))

    # eigh returns ascending order: reverse for descending variance
    M = eigenvectors[:, ::-1].T

    result = (M @ pixels.T).T.reshape(img_float.shape)
    return result, M


def ohta_rgb(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    Applies the fixed Ohta (I1, I2, I3) colour space. Returns the transformed image
    and the 3x3 orthonormal matrix M.
    """
    img_float = img.astype(np.float32) / 255.0 if img.dtype == np.uint8 else img.astype(np.float32)
    pixels = img_float.reshape(-1, 3)

    M = np.stack([
        I1 / np.linalg.norm(I1),
        I2 / np.linalg.norm(I2),
        I3 / np.linalg.norm(I3),
    ], axis=0)

    result = (M @ pixels.T).T.reshape(img_float.shape)
    return result, M

def mca_reversed(img: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    MCA with the polarity of u2 reversed (and therefore of u3, obtained by cross product).
    Used only to test that the sign of u2 does not affect the final output.
    """
    result, M = mca(img)
    M = M.copy()
    M[1:] *= -1
    result = result.copy()
    result[..., 1:] *= -1
    return result, M

ALGORITHMS = {"PCA": pca_rgb, "I1I2I3": ohta_rgb, "MCA": mca}


def compare_algorithms(img: np.ndarray) -> dict:
    """
    Runs the StretchPro pipeline on one image with each algorithm.

    Returns:
        dict {algorithm name: PipelineResult}.
    """
    return {name: run_pipeline(img, algorithm=func) for name, func in ALGORITHMS.items()}

def occupancy(img: np.ndarray) -> float:
    """Percentage of distinct RGB colours with respect to 256^3."""
    px = img.reshape(-1, img.shape[-1])[:, :3].astype(np.uint32)
    codes = (px[:, 0] << 16) | (px[:, 1] << 8) | px[:, 2]
    return len(np.unique(codes)) / 256**3 * 100


def stretching(img_mod: np.ndarray, img_orig: np.ndarray) -> dict:
    """Per-channel spread (std ratio) and detail (mean absolute neighbour difference ratio)."""
    a = img_orig.astype(np.float64)
    b = img_mod.astype(np.float64)
    eps = 1e-8

    def local_diff(x):
        return (np.abs(np.diff(x, axis=1)).mean() + np.abs(np.diff(x, axis=0)).mean()) / 2

    out = {"spread": [], "detail": []}
    for c in range(3):
        o, m = a[..., c], b[..., c]
        out["spread"].append(m.std() / (o.std() + eps))
        out["detail"].append(local_diff(m) / (local_diff(o) + eps))
    return out


def image_properties(filepath: str, img: np.ndarray) -> list:
    """Properties of the original image (Supplementary Table S1)."""
    rgb = img[..., :3]
    if rgb.dtype != np.uint8:
        rgb = np.clip(rgb, 0, 255).astype(np.uint8)
    gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)          # Rec. 601 luma
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)            # OpenCV scale: H 0-179, S 0-255
    flat = rgb.reshape(-1, 3).astype(np.float64)
    return [
        os.path.getsize(filepath) / 1024**2,              # Size (MB)
        rgb.shape[1],                                     # Width
        rgb.shape[0],                                     # Height
        os.path.splitext(filepath)[1].lstrip(".").upper(),  # Format
        *flat.mean(axis=0),                               # Mean R, G, B
        *flat.std(axis=0),                                # SD R, G, B
        float(gray.mean()),                               # Mean brightness
        float(gray.std()),                                # SD brightness
        float(cv2.Laplacian(gray, cv2.CV_64F).var()),     # Sharpness (variance of Laplacian)
        float(hsv[..., 1].mean()),                        # Mean saturation
        float(hsv[..., 0].mean()),                        # Mean hue
    ]

def statistical_comparison(metrics: pd.DataFrame) -> pd.DataFrame:
    """
    Paired comparison of MCA with PCA and I1I2I3 (Supplementary Table S3).
    For each space and metric: mean, SD, median and IQR of each method, number of images
    in which MCA is higher, and two-sided Wilcoxon signed-rank p-value, before and after
    Holm correction for all the tests performed.
    """
    columns = metrics.columns[3:]
    rows = []
    for space in metrics["Space"].unique():
        subset = metrics[metrics["Space"] == space]
        for metric in columns:
            values = subset.pivot(index="Image", columns="Algorithm", values=metric)
            for other in ["PCA", "I1I2I3"]:
                mca_values, other_values = values["MCA"], values[other]
                rows.append({
                    "Space": space, "Metric": metric, "Comparison": f"MCA vs. {other}",
                    "Mean MCA": mca_values.mean(), "SD MCA": mca_values.std(),
                    "Median MCA": mca_values.median(),
                    "IQR MCA": mca_values.quantile(0.75) - mca_values.quantile(0.25),
                    "Mean other": other_values.mean(), "SD other": other_values.std(),
                    "Median other": other_values.median(),
                    "IQR other": other_values.quantile(0.75) - other_values.quantile(0.25),
                    "MCA > other (n images)": f"{(mca_values > other_values).sum()}/{len(mca_values)}",
                    "p": wilcoxon(mca_values, other_values).pvalue,
                })
    stats = pd.DataFrame(rows)

    # Holm correction over all the tests (28 = 7 metrics x 2 spaces x 2 comparisons)
    order = stats["p"].sort_values().index
    n_tests = len(stats)
    adjusted, running = {}, 0.0
    for rank, idx in enumerate(order):
        running = max(running, min(1.0, (n_tests - rank) * stats.loc[idx, "p"]))
        adjusted[idx] = running
    stats["p (Holm)"] = pd.Series(adjusted)
    return stats

SPACES = {"Decorrelated": "decorrelated_uint8", "Inverse": "white_balanced"}


#%% Settings
FOLDER = r"C:\Users\mrrub\Desktop\codes\2026_stretchpro-dev\stretchpro-dev\images2"   # folder with the input images

#%% Evaluation: all tests, image by image
image_rows, metric_rows, polarity_rows, file_paths = [], [], [], []

for path in sorted(glob.glob(os.path.join(FOLDER, "*"))):

    name = os.path.basename(path)
    file_paths.append(os.path.abspath(path))
    img = cv2.cvtColor(cv2.imread(path), cv2.COLOR_BGR2RGB)

    # 1. Properties of the original image (Supplementary Table S1)
    image_rows.append([name, *image_properties(path, img)])

    # 2. Metrics of the three algorithms in both spaces (Supplementary Table S2)
    results = compare_algorithms(img)
    for space, attribute in SPACES.items():
        for algorithm, result in results.items():
            output = getattr(result, attribute)
            st = stretching(output, img)
            metric_rows.append([name, space, algorithm, *st["spread"], *st["detail"], occupancy(output)])

    # 3. Polarity test of u2 (response to Improvement-2)
    original = results["MCA"].white_balanced.astype(int)
    reversed_ = run_pipeline(img, algorithm=mca_reversed).white_balanced.astype(int)
    diff = np.abs(original - reversed_)
    polarity_rows.append([name, diff[..., 0].max(), diff[..., 1].max(), diff[..., 2].max(),
                          100 * np.mean(diff.max(axis=2) > 0)])

    print(name, "done")

images = pd.DataFrame(image_rows, columns=[
    "Image", "Size (MB)", "Width (px)", "Height (px)", "Format",
    "Mean R", "Mean G", "Mean B", "SD R", "SD G", "SD B",
    "Mean brightness", "SD brightness", "Sharpness", "Mean saturation", "Mean hue"])
print (images)

metrics = pd.DataFrame(metric_rows, columns=[
    "Image", "Space", "Algorithm",
    "Spread band 1", "Spread band 2", "Spread band 3",
    "Detail band 1", "Detail band 2", "Detail band 3", "Occupancy (%)"])
print (metrics)

polarity = pd.DataFrame(polarity_rows, columns=[
    "Image", "max|R diff|", "max|G diff|", "max|B diff|", "Pixels changed (%)"])
print (polarity)

# 4. Paired statistical comparison (Supplementary Table S3)
stats = statistical_comparison(metrics)
print (stats)

#%% Save all results to JSON
OUTPUT_JSON = os.path.join(Path(__file__).resolve().parent if "__file__" in globals() else Path.cwd(), "evaluation_results.json")

def to_records(df):
    """DataFrame to a list of dicts with full numeric precision."""
    return json.loads(df.to_json(orient="records", double_precision=15))

results_json = {
    "generated": datetime.now().isoformat(timespec="seconds"),
    "input_folder": os.path.abspath(FOLDER),
    "input_files": file_paths,
    "environment": {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "opencv": cv2.__version__,
        "pandas": pd.__version__,
        "platform": platform.platform(),
    },
    "images": to_records(images),
    "metrics": to_records(metrics),
    "statistics": to_records(stats),
    "polarity_test": to_records(polarity),
}

with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
    json.dump(results_json, f, indent=2, ensure_ascii=False)

print(f"Saved to {os.path.abspath(OUTPUT_JSON)}")
# %%
