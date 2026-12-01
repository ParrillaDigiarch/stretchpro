"""
Image-processing utilities used by the StretchPro pipeline.

Only numpy and cv2 dependencies
"""
import numpy as np
import cv2


def normalize_to_range(image: np.ndarray, vmin: float = 0, vmax: float = 1) -> np.ndarray:
    """
    Linearly rescales an array to [vmin, vmax].

    Args:
        image: input array of any shape.
        vmin: lower bound of the output range.
        vmax: upper bound of the output range.

    Returns:
        Rescaled array as float64.
    """
    img_min, img_max = image.min(), image.max()
    return ((image - img_min) / np.maximum(img_max - img_min, 1e-6)) * (vmax - vmin) + vmin


def to_uint8(image: np.ndarray, method: str = "robust", **kwargs) -> np.ndarray:
    """
    Converts a float image to uint8, normalizing each channel independently
 
    Args:
        image: input image, float or already uint8.
        method: "minmax" (full-range stretch per channel) "robust"
                (percentile clipping per channel), or "robust_chroma"
                (channel 0 gets a plain minmax stretch)
        percentile (kwarg, for "robust"/"robust_chroma"): total percentile
            mass to clip from both tails combined (default 2).
 
    Returns:
        uint8 image, same shape as input. If already uint8, returns a copy unchanged.
    """
    if image.dtype == np.uint8:
        return image.copy()
 
    flat = image.reshape(-1, image.shape[2])
 
    if method == "minmax":
        img_min = flat.min(axis=0)
        img_max = flat.max(axis=0)
        return ((image - img_min) / np.maximum(img_max - img_min, 1e-6) * 255).round().astype(np.uint8)
 
    elif method == "robust":
        percentile = kwargs.get("percentile", 2)
        p_low = np.percentile(flat, percentile / 2, axis=0)
        p_high = np.percentile(flat, 100 - percentile / 2, axis=0)
        clipped = np.clip(image, p_low, p_high)
        return ((clipped - p_low) / np.maximum(p_high - p_low, 1e-6) * 255).round().astype(np.uint8)
     
    elif method == "robust_chroma":
        percentile = kwargs.get("percentile", 2)
        result = np.zeros_like(image)
 
        # Channel 0 (luma): plain minmax stretch
        ch = image[:, :, 0]
        ch_min, ch_max = flat[:, 0].min(), flat[:, 0].max()
        result[:, :, 0] = (ch - ch_min) / np.maximum(ch_max - ch_min, 1e-6) * 255
 
        # Channels 1 and 2 (chroma): percentile-based robust stretch
        for i in [1, 2]:
            p_low = np.percentile(flat[:, i], percentile / 2)
            p_high = np.percentile(flat[:, i], 100 - percentile / 2)
            clipped = np.clip(image[:, :, i], p_low, p_high)
            result[:, :, i] = (clipped - p_low) / np.maximum(p_high - p_low, 1e-6) * 255

        return result.round().astype(np.uint8)


def apply_inverse_transform(img_mca: np.ndarray, M: np.ndarray) -> np.ndarray:
    """
    Maps an image back from MCA-axis space to RGB space using Mᵀ
    (valid because M is orthonormal, so its inverse equals its transpose).

    Args:
        img_mca: image in MCA-axis space, uint8 or float.
        M: (3, 3) change-of-basis matrix returned by `mca()`.

    Returns:
        RGB image as float, same shape as input, values in [0, 1].
    """
    if img_mca.dtype == np.uint8 or img_mca.max() > 1.0:
        img_mca = img_mca.astype(np.float32) / 255.0
    pixels = img_mca.reshape(-1, 3)
    rgb = (M.T @ pixels.T).T
    return rgb.reshape(img_mca.shape)


def auto_white_balance(img: np.ndarray) -> np.ndarray:
    """
    Automatic white balance using the White Patch method: scales each
    channel so its brightest point (99th percentile) becomes white.

    Args:
        img: input image, uint8 or float.

    Returns:
        uint8 image, same shape as input.
    """
    img_float = img.astype(np.float32)
    p_high = np.percentile(img_float, 99, axis=(0, 1))
    corrected = img_float * (255.0 / (p_high + 1e-8))
    return np.clip(corrected, 0, 255).astype(np.uint8)


def color_fusion(img1: np.ndarray, img2: np.ndarray) -> np.ndarray:
    """
    Fuses two images by combining their colors while preserving luminosity.

    Args:
        img1, img2: uint8 images of the same shape.

    Returns:
        uint8 image.
    """
    base  = img1.astype(np.float32) / 255
    blend = img2.astype(np.float32) / 255
    w = np.array([0.30, 0.59, 0.11], dtype=np.float32)  # RGB luminance weights
    # SetLum: img2 color with the luminosity of img1
    l = (base @ w)[..., None]
    c = blend + l - (blend @ w)[..., None]

    # ClipColor: return to the range [0,1] preserving the luminosity
    n = c.min(axis=-1, keepdims=True)
    x = c.max(axis=-1, keepdims=True)
    c = np.where(n < 0, l + (c - l) * l / np.maximum(l - n, 1e-8), c)
    c = np.where(x > 1, l + (c - l) * (1 - l) / np.maximum(x - l, 1e-8), c)

    resultado = base + (np.clip(c, 0, 1) - base) * 1.0  # blend factor = 1.0
    return np.round(resultado * 255).astype(np.uint8)

def apply_mask(img, mask):
    return np.clip(img.astype(np.float32) * mask[..., np.newaxis], 0, 255).astype(np.uint8)

def read_image(filepath: str) -> np.ndarray:
    """
    Loads an image from disk.

    Args:
        filepath: path to the image file.

    Returns:
        RGB image as uint8.

    Raises:
        FileNotFoundError: if the file doesn't exist or isn't a readable image.
    """
    img_bgr = cv2.imread(filepath)
    if img_bgr is None:
        raise FileNotFoundError(f"Could not read image: {filepath}")
    return cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)


def save_image(filepath: str, image: np.ndarray) -> None:
    """
    Saves an RGB image to disk.

    Args:
        filepath: destination path.
        image: RGB image, uint8 or float (will be clipped and cast to uint8).
    """
    if image.dtype != np.uint8:
        image = np.clip(image, 0, 255).astype(np.uint8)
    img_bgr = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
    cv2.imwrite(filepath, img_bgr)