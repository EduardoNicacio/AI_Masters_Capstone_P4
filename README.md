# Land Use and Land Cover Classification with a Baseline CNN and Batch Normalization on EuroSAT RGB — Udacity AI Masters Capstone, Project 4

## Project Description

This project trains a small convolutional neural network (CNN) from scratch on EuroSAT RGB satellite image patches and tests one controlled change: inserting a `BatchNorm2d` layer between every convolution and ReLU of the baseline network. Everything else is held constant (data split, initialization, batch order, optimizer, learning rate, batch size, epochs, dropout, and the rule that selects the checkpoint with the lowest validation loss) and verified before training. Both models are trained with seeds 42, 43 and 44 on one fixed stratified 70/15/15 split, evaluated once per selected checkpoint on the held-out test split, and compared through accuracy, macro F1, per-class metrics, training curves, confusion matrices and concrete misclassified examples.

The repository contains the executed notebook `deep_learning.ipynb`, the written report exported as `module_summary.pdf`, `requirements.txt`, the data fetch script, figures, and the report build scripts.

**Reuse disclosure.** The notebook and report were written from scratch for this project. The notebook adapts only general patterns from my earlier Udacity Landmark Classification (CNN) project — a training/validation loop, per-channel mean/std computation and plotting helpers — without copying its code or data. EuroSAT RGB was not used in any previous capstone project.

## Dataset

- **Name:** EuroSAT RGB (land use / land cover classification)
- **Source:** Zenodo record <https://zenodo.org/records/7711810>, file `EuroSAT_RGB.zip`
- **DOI:** <https://doi.org/10.5281/zenodo.7711810>
- **Licence:** MIT
- **Reference:** Helber, Bischke, Dengel, and Borth (2019), *IEEE JSTARS*, 12(7), 2217–2226
- **Contents:** 27,000 real Sentinel-2 image patches, 64 × 64 pixels, RGB JPEG, in 10 classes (AnnualCrop 3,000; Forest 3,000; HerbaceousVegetation 3,000; Highway 2,500; Industrial 2,500; Pasture 2,000; PermanentCrop 2,500; Residential 3,000; River 2,500; SeaLake 3,000), collected over 34 European countries
- **Integrity:** the archive's MD5 is `f46e308c4d50d4bf32fedad2d3d62f3b`; `scripts/fetch_data.py` stops without extracting on any mismatch. Local checks found 0 unreadable files and 0 byte-identical duplicate groups.
- `data/` is git-ignored; the dataset is never committed. Fetch it with `python scripts/fetch_data.py`.

## Repository Contents

- `deep_learning.ipynb` — executed notebook, sections 1–9 from problem statement to notebook summary, including training logs and all eight figures.
- `module_summary.pdf` — written report exported from Microsoft Word (APA 7 format, 24 pages).
- `report/module_summary.docx` — report source produced by `report/build_report.py` and `report/italicize_symbols.py`.
- `report/build_report.py` — builds the DOCX from the untouched APA 7 template without hand-setting fonts, sizes, margins or spacing.
- `report/italicize_symbols.py` — italicizes statistical symbols (*M*, *SD*, *n*) in the built DOCX (APA 7).
- `report/build_figure_6b.py` — regenerates `figures/figure_6b.png`, a vertically stacked version of the seed-42 test confusion matrices drawn from the saved checkpoints so the cells and labels stay legible at report width.
- `report/build_report_figures.py` — regenerates `figures/figure_5b.png` (both models' seed-42 curves as two stacked panels with one legend per panel, from the executed notebook's epoch logs) and `figures/figure_8b.png` (the baseline's 12 most confident errors as a 3-column × 4-row grid with print-size labels, from the saved checkpoint); no training is repeated.
- `report/template/apa-7-template-word-doc.docx` — untouched APA 7 template.
- `figures/` — eight notebook figures (`figure_1.png` to `figure_8.png`, with in-image titles), eight title-free copies (`figure_1a.png` to `figure_8a.png`), and three report-only versions redrawn for legibility at report width (`figure_5b.png`, `figure_6b.png`, `figure_8b.png`), all at 300 dpi.
- `scripts/fetch_data.py` — downloads EuroSAT RGB from Zenodo, verifies the MD5, extracts it and validates the class counts.
- `requirements.txt` — pinned Python dependencies (`pip freeze`).
- `notes.md` — environment, dataset integrity, source verification, design decisions, reproducibility test, build log and rubric audit.
- `docs/` — project overview, environment setup, instructions and rubric.

## Setup

Requires Python 3.13 (tested on 3.13.12) and, for the timings reported here, an NVIDIA GPU with CUDA 12.9-capable drivers (tested on an RTX 500 Ada Laptop GPU, 4 GB). The notebook falls back to CPU if CUDA is unavailable, which works but is much slower.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## How to Run

**(a) Fetch the dataset** (needs internet access):

```powershell
python scripts/fetch_data.py
```

**(b) Run the notebook** (about 70 minutes on the reference laptop GPU; 6 training runs of 25 epochs each):

```powershell
python -m nbconvert --to notebook --execute --inplace deep_learning.ipynb --ExecutePreprocessor.timeout=-1
```

Or open it interactively with `jupyter notebook deep_learning.ipynb`. The run writes `figures/figure_1.png`–`figure_8.png` (plus the title-free `*a.png` copies) and the six lowest-validation-loss checkpoints to `checkpoints/` (git-ignored).

**(c) Regenerate the report** (needs Microsoft Word for the PDF export):

```powershell
python report/build_figure_6b.py
python report/build_report_figures.py
python report/build_report.py
python report/italicize_symbols.py
```

Then open `report/module_summary.docx` in Microsoft Word and export it to PDF as `module_summary.pdf` (the committed PDF was produced that way). The model seed for all figures is 42; an earlier full execution of the notebook produced metrics identical to the committed one, consistent with deterministic seeding.

**Notes on `requirements.txt`.** The file was generated with `pip freeze` run through `cmd /c` (for example, `cmd /c ".venv\Scripts\python -m pip freeze > requirements.txt"`), because plain `>` redirection in PowerShell writes UTF-16 text. Two documented edits were then applied: a first line `--extra-index-url https://download.pytorch.org/whl/cu129` so the `+cu129` PyTorch wheels resolve, and `; sys_platform == "win32"` markers on the Windows-only packages (`colorama`, `pywinpty`) so the rest of the file installs on other platforms. A fresh virtual environment installed from the edited file and executed the notebook successfully (see `notes.md`, Section 5).

## Results in Brief

- **Split:** one stratified 70/15/15 split (random seed 42): 18,900 train, 4,050 validation, 4,050 test images; normalization statistics computed on the training split only; 0 duplicates removed.
- **Models:** baseline CNN with 390,986 trainable parameters; BatchNorm CNN with 391,946 (+960 parameters, +0.25%). Pre-training checks confirmed identical shared weights and identical batch order for both models in all three seeds.
- **Three-seed test performance (mean ± sample SD, seeds 42/43/44):** baseline accuracy **0.9445 ± 0.0019**, macro F1 **0.9431 ± 0.0016**; BatchNorm accuracy **0.9514 ± 0.0040**, macro F1 **0.9503 ± 0.0040**. BatchNorm was higher in every seed, but with larger seed-to-seed variance and a margin of only 0.0012 in seed 44.
- **Cost:** mean epoch time 25.98 s (baseline) vs. 25.56 s (BatchNorm) across the three seeds on the reference laptop GPU — no meaningful difference; wall-clock times vary between repeated runs.
- **Seed-42 test results:** baseline accuracy 0.9425 / macro F1 0.9415 with 233 errors; BatchNorm accuracy 0.9514 / macro F1 0.9500 with 197 errors. Mean confidence on errors was 0.7381 (baseline) and 0.7250 (BatchNorm); 53 and 50 errors respectively were made with confidence ≥ 0.90.
- **Training behavior (seed 42):** the BatchNorm model learned faster at the start (epoch-1 validation accuracy 0.7914 vs. 0.7168) and reached a lower minimum validation loss (0.1477 at epoch 22 vs. 0.1766 at epoch 20), but its validation loss spiked repeatedly and ended at 0.2596 against 0.1873 for the baseline; both models overfit.
- **Errors:** PermanentCrop was the weakest class for both models (F1 0.9056 baseline, 0.9196 BatchNorm); SeaLake (+0.021), Industrial (+0.019) and Forest (+0.017) improved most, and Pasture was the only class that dropped. The most confident baseline error was a River patch labelled Highway with confidence 1.0000.
- **Conclusion:** batch normalization gave a small, direction-consistent improvement at this fixed operating point, with a slight accuracy-variance and validation-stability cost; it is not evidence that batch normalization helps CNNs in general.

## Data Licence and Citation

The EuroSAT RGB dataset is distributed under the MIT licence via Zenodo (<https://doi.org/10.5281/zenodo.7711810>). Cite the dataset as:

Helber, P., Bischke, B., Dengel, A., & Borth, D. (2019). EuroSAT: A novel dataset and deep learning benchmark for land use and land cover classification. *IEEE Journal of Selected Topics in Applied Earth Observations and Remote Sensing, 12*(7), 2217–2226. <https://doi.org/10.1109/JSTARS.2019.2918242>
