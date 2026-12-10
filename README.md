# StretchPro

**StretchPro** is a tool for the automatic enhancement of rock art images.
It is based on **Mean Component Analysis (MCA)**, an adaptation of PCA and the
I1I2I3 colour space that uses the mean colour of each image as its first axis,
followed by decorrelation stretching. It produces a set of complementary images
that help visually distinguish faint or overlapping pigments that are hard to
differentiate in the original photograph. The whole workflow is parameter-free:
every step is derived from the statistics of the image itself.

StretchPro is distributed in two forms:

- a **Windows executable**, for use without programming knowledge;
- the complete **Python source code** of MCA, the StretchPro workflow and the
  evaluation carried out in the article.

## Download

⬇️ [**Download StretchPro.exe**](https://github.com/ParrillaDigiarch/stretchpro/releases/download/v0.1.0/StretchPro.exe)

## Support

If you find StretchPro useful, consider supporting its development:

☕ [ko-fi.com/rparrilla](https://ko-fi.com/rparrilla)

## Using the executable

1. **Select image**: choose the photo you want to process (any common image
   format: PNG, JPG, TIFF, BMP...).
2. **Select output path**: choose the folder where results will be saved.
3. **Select outputs to export**: tick which of the images below you want
   (all are ticked by default).
4. **Proceed**: StretchPro runs the full workflow and saves the selected files
   into your chosen folder, named `{original_name}_{output}.png`
   (e.g. `cabra_whitebalance.png`).

Processing runs in the background, so the window stays responsive; progress
and any errors are shown in the log panel at the bottom.

## Citation

If you use StretchPro in academic work, please cite the software:

> Parrilla, R. (2026). *StretchPro* [Software]. Zenodo.
> https://doi.org/10.5281/zenodo.24733532

and the article:

> Parrilla, R., Simón-Vallejo, M. D., Macías Tejada, S. & Cortés-Sánchez, M.
> StretchPro for Automatic Rock Art Enhancement using Mean Component Analysis
> at La Pileta Cave. *npj Heritage Science* (under review).

## License

StretchPro is released under the [MIT License](LICENSE). Please cite the
software and the article (see [Citation](#citation)) if it contributes to
published work.

## Outputs explained

| Output | What it shows |
|---|---|
| **Decorrelated MCA space** | The image projected onto its three MCA axes and stretched. This decorrelates the colour channels, separating the dominant colour of the image (usually the rock surface) from the chromatic deviations, where faint pigments are found. |
| **RGB inverse (white balanced)** | The final enhanced image: the stretched MCA space transformed back to RGB, with automatic white balance. This is usually the main result to look at. |
| **High saturation index** | A greyscale mask highlighting strongly saturated regions, typically intense reds. |
| **Low saturation index** | A greyscale mask highlighting less saturated tones, from dark reds to browns. |
| **Low luma index** | A greyscale mask highlighting regions that are dark in all channels, useful for black and grey pigments. |
| **Fusion image** | The final image blended with the High saturation index, giving an easy-to-read result in which the motifs stand out against an attenuated background. |
| **Transform matrix (`_matrix.txt`)** | The 3×3 MCA change-of-basis matrix used for that image, always exported regardless of your selection. It documents exactly how each result was produced. |

The masked images and other intermediate results described in the article can
be generated with the source code.

## Source code

The source code is in the `algorithms/` folder:

| File | Content |
|---|---|
| `mca.py` | Mean Component Analysis transform. |
| `pipeline.py` | Complete StretchPro workflow (`run_pipeline`). |
| `utils.py` | Stretching, inverse transform, white balance, masking and fusion. |
| `band_indices.py` | High sat, Low sat and Low luma indices. |
| `pipeline_comparison.py` | Evaluation code of the article: PCA, I1I2I3 and MCA within the same workflow, image metrics, paired statistical comparison and polarity test of the second MCA axis. |
| `evaluation_results.json` | Complete results of the evaluation on the 30 test images, at full numerical precision. |

### Requirements

Python 3.10 or later, with:

```
pip install numpy opencv-python pandas scipy
```

`pandas` and `scipy` are only needed for the evaluation code.

### Example

Run from the root of the repository:

```python
import cv2
from algorithms.pipeline import run_pipeline

img = cv2.cvtColor(cv2.imread("my_image.jpg"), cv2.COLOR_BGR2RGB)
result = run_pipeline(img)

cv2.imwrite("my_image_final.png", cv2.cvtColor(result.white_balanced, cv2.COLOR_RGB2BGR))
cv2.imwrite("my_image_high_sat.png", result.high_sat)
```

`result` contains every intermediate step of the workflow (decorrelated image,
transform matrix, reconstructed image, indices, masks and fusion).

### Reproducing the evaluation

`pipeline_comparison.py` applies PCA, I1I2I3 and MCA to every image in a folder,
changing only the decorrelation step, and computes the image properties, the
metrics (spread, detail and colour space occupancy), the paired statistical
comparison (Wilcoxon signed-rank test with Holm correction) and the polarity
test. Set `FOLDER` in the first cell and run the cells in order. The results
are saved to `evaluation_results.json`.

Most of the test images cannot be redistributed for copyright reasons. Images
obtained from websites are identified by their address, and published images by
their reference, in Supplementary Table S1 of the article. The complete results
obtained on the 30 images are provided in `evaluation_results.json`.