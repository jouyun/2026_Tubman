# Image analysis for Tubman et al. (2026)

Code for two image-analysis experiments from the paper:

| Folder | Experiment |
| --- | --- |
| [`HCRQuantification/`](HCRQuantification) | Fraction of cardiomyocytes that are also positive for an HCR probe (wt1b), from 3D confocal stacks |
| [`WoundResponse/`](WoundResponse) | Reporter fluorescence as a function of distance from the wound, over a 3–10 dpi time course |

> **Citation:** _TODO: add the paper title, authors, journal and DOI._

Both analyses are semi-manual: a napari viewer is used for annotation or threshold picking, and Jupyter notebooks do the measurement and plotting. The files in each folder are lettered in the order they are run.

## Installation

Python 3.11 is required. The simplest route is the conda environment, which pins the versions the analyses were run with:

```bash
conda env create -f environment.yml
conda activate tubman2026
```

Or, with pip in an existing Python 3.11 environment (minimum versions from `pyproject.toml`):

```bash
pip install .
```

Notes:

- `environment.yml` installs a CUDA 12.8 build of PyTorch for cellpose. On a CPU-only machine or macOS, delete the `--extra-index-url` line and set `gpu=False` in `HCRQuantification/B-QuantifyAndMask.ipynb`. Segmentation will be much slower.
- `pip install .` takes whichever torch build PyPI serves for your platform. For GPU inference, install torch from the [PyTorch index](https://pytorch.org/get-started/locally/) first.
- Only `HCRQuantification` needs cellpose and torch. `WoundResponse` runs without a GPU.
- The cellpose model weights (`cpdino`) are downloaded on first use.

Tested on Windows 10 with Python 3.11.15 and an NVIDIA GPU.

## Data layout

Each analysis reads from a `Data/` folder beside its notebooks and must be run with that analysis folder as the working directory. Raw images are Zeiss `.czi` files and are not included in this repository.

```
HCRQuantification/
    Data/*.czi
WoundResponse/
    Data/*.czi
    output/          # create this before running notebook E
```

Intermediate files (masks, labels, projections) are written next to the raw images in `Data/`, and the notebooks reuse them if they already exist.

## HCRQuantification

Input: 3D multi-channel `.czi` stacks with the HCR probe in channel 0, the cardiomyocyte marker in channel 2 and DAPI in the last channel.

1. **`A-SetThreshold.py`** steps through each file in napari with candidate HCR spots overlaid and coloured by Laplacian-of-Gaussian (LoG) amplitude. A slider sets the per-file LoG threshold, which is saved to `peak_thresholds.csv`. Progress is saved, so the session can be stopped and resumed.

   ```bash
   python A-SetThreshold.py [substring of a file name to start at]
   ```

2. **`B-QuantifyAndMask.ipynb`** processes each file:
   - Nuclei are segmented in 3D from the DAPI channel with cellpose (`cpdino` model, resampled to 0.25 µm isotropic). Labels are cached as `Data/<name>.tiff`.
   - Channel 2 is segmented the same way (cached as `Data/<name>_blood.tiff`). Nuclei that overlap those objects by 5% or more, or that are 350 voxels or smaller, are discarded.
   - Channel 2 is background-subtracted plane by plane (top-hat, 60 px kernel). Each nucleus is expanded by 0.5 µm, and it is called a cardiomyocyte if its log mean intensity is more than 1.8 above the per-image median.
   - HCR spots are local maxima of the LoG-filtered channel 0 (σ = 0.5, 1, 1 px) above the per-file threshold from step A. A nucleus is probe-positive if it contains two or more spots.
   - Per-nucleus results are written to `Results.csv`. The reported measure is the fraction of cardiomyocytes that are also probe-positive, per image (`double_pos_ratio_box.html`).

   Clicking a point in the box plots reloads that image and its segmentation in napari for inspection.

## WoundResponse

Input: 3D multi-channel `.czi` stacks of cleared hearts at 3, 5, 7 and 10 dpi (plus sham). The time point is read from the file name, so file names must contain `3dpi`, `5dpi`, `7dpi` or `10dpi`. The reporter quantified is channel 1.

1. **`B-DrawWound.ipynb`** opens each stack in napari. Paint the wound on a single z-slice and press _Save & next_. Saves `Data/<name>_wound.tiff`.
2. **`C-ExportProjections.ipynb`** finds the annotated slice, background-subtracts it and the two slices either side of it (top-hat, 120 px kernel), and sums the five. Saves `Data/<name>_projection.tiff` and `Data/<name>_wound_proj.tiff`.
3. **`D-MaskVentricleManual.ipynb`** opens each projection in napari. Paint the ventricle, leaving out the tissue edge, which is very bright, and any large empty valve areas. Saves `Data/<name>_ventricle.tiff`.
4. **`E-QuantifyWoundMasked.ipynb`** computes the distance of every ventricle pixel from the wound, bins it into 100 µm bands and measures mean intensity per band. Each band is also normalised to the sum of the band means for that image. Outputs:
   - `Results.csv`: per-image, per-band measurements
   - `output/processed_data.csv`: the same with time point and normalised intensity
   - `output/aggregated_mean_sem.csv`: mean and SEM per time point and distance
   - `output/average_fluorescence_intensity_vs_distance.html`: the summary plot

   The pixel size is set in the notebook (`scale = [0.83, 0.83]` µm). Change it if your images differ.

The ventricle is masked by hand because automatic intensity-based masking of the tissue was unreliable on these images.

## Running the notebooks

```bash
cd WoundResponse        # or HCRQuantification
jupyter lab
```

The notebooks open a napari window from the kernel, so they need a local desktop session rather than a headless server.
