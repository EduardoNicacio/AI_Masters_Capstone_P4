# Project Notes — Capstone P4 (Deep Learning Systems)

Working notes for the EuroSAT RGB baseline-versus-BatchNorm comparison. Everything below was checked on the build machine while the project was produced.

## 1. Environment

| Item | Value |
| --- | --- |
| OS | Windows 10/11 x64 |
| GPU | NVIDIA RTX 500 Ada Laptop GPU, 4 GB, driver 595.95 (CUDA runtime 13.2) |
| Python | 3.13.12 (uv-managed CPython 3.13.12; the fully installed system interpreter was 3.14.11, and the project contains no C-extension code that needs a specific version) |
| Virtual environment | `.venv/` at the repo root (git-ignored), created with `python -m venv .venv` |
| PyTorch | `torch 2.8.0+cu129`, `torchvision 0.23.0+cu129`, installed from `https://download.pytorch.org/whl/cu129` (the selector on pytorch.org at build time offered the cu129 wheel for Python 3.13; driver 595.95 runs it) |
| CUDA visible to torch | `torch.cuda.is_available() == True`, device `NVIDIA RTX 500 Ada Laptop GPU` |
| Word | Microsoft Word 16 (`WINWORD.EXE`) used for the DOCX → PDF export |

Other packages (full pins in `requirements.txt`): pandas, matplotlib, seaborn, scikit-learn, jupyter, nbconvert, ipykernel, python-docx (only needed to build the report; not needed to run the notebook).

## 2. Dataset

- Source: Zenodo record <https://zenodo.org/records/7711810>, file `EuroSAT_RGB.zip` (DOI 10.5281/zenodo.7711810, MIT licence). The record's API was queried and reports size 94,658,721 bytes and `md5:f46e308c4d50d4bf32fedad2d3d62f3b`.
- `scripts/fetch_data.py` downloads the archive to `data/EuroSAT_RGB.zip`, computes the MD5, **stops without extracting on any mismatch**, then extracts to `data/EuroSAT_RGB/<class>/*.jpg` and checks 27,000 images in 10 classes.
- The URL needs `?download=1` plus a browser-like `User-Agent`; the bare record link answers 403 to `urllib`.
- Verified locally: 27,000 JPEG files, all 64×64 RGB, 0 unreadable files, **0 byte-identical duplicate groups** (so the duplicate policy removed 0 images), class counts: AnnualCrop 3000, Forest 3000, HerbaceousVegetation 3000, Highway 2500, Industrial 2500, Pasture 2000, PermanentCrop 2500, Residential 3000, River 2500, SeaLake 3000.
- `data/` is git-ignored; the dataset is never committed.

## 3. Source verification log (report citations)

Every report reference was opened on the build machine (publisher page, Crossref metadata, or official proceedings page) and kept only if authors, year, venue, volume/issue, pages and DOI/URL all matched. None of these is cited as my own work; my code and results are never cited.

| Reference key | Verified metadata | Support checked |
| --- | --- | --- |
| Al-Emadi, Yang, & Ofli (2025) | *Int. J. Comput. Vis.*, 133(11), 7672–7709, DOI 10.1007/s11263-025-02518-z (Springer page + Crossref) | Abstract: DL models degrade under distribution shift; data scarcity in underrepresented regions such as Africa and Oceania; DG methods weak on DSGR; spatial domain shift in land-use classification |
| Helber, Bischke, Dengel, & Borth (2019) | *IEEE JSTARS*, 12(7), 2217–2226, DOI 10.1109/JSTARS.2019.2918242 (Crossref + arXiv 1709.00029 abstract + Zenodo record) | 10 classes, 27,000 labelled geo-referenced Sentinel-2 images, 13 spectral bands; RGB variant is the R/G/B bands as JPEG on Zenodo |
| Huang, Bradbury, Collins, & Malof (2020) | IGARSS 2020, pp. 1476–1479, DOI 10.1109/IGARSS39084.2020.9323080 (Crossref + IGARSS abstract) | CNNs generalize poorly to overhead imagery from geographic locations not present in training (xGD benchmark) |
| Ioffe & Szegedy (2015) | *PMLR* 37, 448–456 (official PMLR page + BibTeX) | Batch normalization: normalizes layer inputs per mini-batch, higher learning rates, less initialization care |
| Kingma & Ba (2015) | ICLR 2015 (arXiv 1412.6980, DOI 10.48550/arXiv.1412.6980, arXiv page) | Adam optimizer: first-order adaptive-moment method, efficient, little memory, little tuning |
| LeCun, Bottou, Bengio, & Haffner (1998) | *Proceedings of the IEEE*, 86(11), 2278–2324, DOI 10.1109/5.726791 (Crossref) | Gradient-based learning with convolutional weight-sharing networks for image/grid data |
| Paszke et al. (2019) | *Advances in Neural Information Processing Systems*, 32 (NeurIPS proceedings page + BibTeX; official pages field empty, so no page range is given) | PyTorch: imperative deep-learning library used for both models |
| Pedregosa et al. (2011) | *JMLR*, 12(85), 2825–2830 (official JMLR page) | scikit-learn: stratified splitting and classification metrics |
| Roberts et al. (2017) | *Ecography*, 40(8), 913–929, DOI 10.1111/ecog.02881 (Crossref + full text of abstract) | Random cross-validation on spatially autocorrelated data underestimates predictive error; block cross-validation recommended |
| Santurkar, Tsipras, Ilyas, & Madry (2018) | *Advances in Neural Information Processing Systems*, 31 (NeurIPS proceedings page + BibTeX; pages empty) | BatchNorm's benefit is a smoother optimization landscape, not reduced internal covariate shift |
| Srivastava, Hinton, Krizhevsky, Sutskever, & Salakhutdinov (2014) | *JMLR*, 15(56), 1929–1958 (official JMLR page) | Dropout randomly drops units during training to reduce overfitting |
| Zhu et al. (2017) | *IEEE Geoscience and Remote Sensing Magazine*, 5(4), 8–36, DOI 10.1109/MGRS.2017.2762307 (Crossref) | Review of deep learning in remote sensing |

## 4. Key design decisions

- **One change between models:** `BatchNorm2d` between Conv and ReLU in all four blocks. Conv bias kept `bias=True` in both models (approved); redundant with BatchNorm but kept so normalization is the only difference.
- **Controlled comparison:** both model classes are built under the same seed before training; the notebook asserts that every Conv and Linear weight and bias is identical across the two architectures, and that each epoch's batch order comes from a dedicated `torch.Generator` re-drawn identically for both models. Both assertions run before any training.
- **Split:** stratified 70/15/15 with `random_state=42`, built once from the (deduplicated) index and reused by all seeds and both models. Normalization mean/std are computed from the training split only.
- **Selection:** checkpoint with the lowest validation loss per run; the test split is evaluated once per seed and model and never used for choices.
- **Seeds:** 42, 43, 44; mean and sample standard deviation across seeds; seed 42 draws the figures.
- **Duplicates:** byte-identical images checked before splitting; identical copies collapsed to one; conflicting-label groups removed entirely. Result: 0 duplicates, 0 removed.
- **Notebook figures:** each saved twice at 300 dpi — `figures/figure_N.png` (with title, for the notebook) and `figures/figure_Na.png` (title hidden, for the report). The report uses `figure_2a` (class counts per split) and three report-only figures redrawn for legibility at the 6.5-inch text width, all from saved outputs with no retraining: `figures/figure_6b.png` (stacked seed-42 test confusion matrices from the saved checkpoints, via `report/build_figure_6b.py`; verified accuracy 0.9425/0.9514 and macro F1 0.9415/0.9500), and `figures/figure_5b.png` / `figures/figure_8b.png` (both models' seed-42 curves as two stacked panels with one legend per panel, parsed from the executed notebook's epoch logs; and the 12 most confident baseline errors as a 3-column × 4-row grid with print-size labels, re-derived from the saved baseline checkpoint), both from `report/build_report_figures.py`, which asserts the parsed curves and the 12 error rows against the values printed by the executed notebook (the 12 indices, classes and confidences match exactly; six of the twelve panels involve River: test indices 3464, 3400, 1523, 3226, 1067 and 3287). The per-class F1 chart (`figure_7a`) stays notebook-only, as agreed.
- **Report build:** `report/build_report.py` opens the untouched template (SHA-256 checked before building), fills the title page and body, keeps the template's page break before References, and guards placeholders, heading order, 2 tables / 4 figures, and citations in both directions (every reference cited; no unlisted `et al.`, ampersand or year token in body text). `report/italicize_symbols.py` italicizes *M*, *SD* and *n* = in body and table cells only (references untouched). Table 1 column widths were adjusted twice after page inspection so that no data cell or model name wraps; Figure 3 was replaced by the stacked `figure_6b.png` for the same reason.
- **Notebook builder bug fixed during development:** the first generated notebook used raw-string cells containing escaped docstring quotes (`\"\"\"`), which produced a `SyntaxError` in cell 2; the builder was changed to single-quoted docstrings, the notebook re-validated (all code cells compile) and re-executed.

## 5. Reproducibility

- `requirements.txt` is produced with `cmd /c ".venv\Scripts\python -m pip freeze > requirements.txt"`, then two documented edits are applied: a first-line `--extra-index-url https://download.pytorch.org/whl/cu129` so the `+cu129` torch wheels resolve, and `; sys_platform == "win32"` markers on the Windows-only packages (`colorama`, `pywinpty`, `pywin32`-style packages) so the file installs on other platforms where possible. Both edits are explained in `README.md` and here.
- Fresh-venv test results (2026-12-29): a fresh venv at `%TEMP%\opencode\p4_venv_test` (Python 3.13.12) installed from the edited `requirements.txt` (122 pins, including `torch 2.8.0+cu129` / `torchvision 0.23.0+cu129` via the extra index); `pip check` reported no broken requirements; `torch.cuda.is_available()` is True in that venv. The notebook was then executed **in that venv** (`python -m nbconvert --to notebook --execute --inplace`, run in a scratch copy at `%TEMP%\opencode\p4_fresh_run` with the dataset junctioned in, so the committed artifacts stayed untouched): 28/28 code cells executed, 0 errors, 0 byte-identical duplicate groups, and **every reported metric identical to the committed notebook** (per-seed test accuracy 0.9425/0.9449/0.9462 baseline and 0.9514/0.9553/0.9474 BatchNorm; macro F1 0.9415/0.9431/0.9446 and 0.9500/0.9544/0.9464; parameters 390,986 / 391,946; lowest val losses 0.1477 / 0.1766). It regenerated 16 figures and 6 checkpoints in the scratch directory. Only wall-clock epoch times differed (fresh-venv mean 26.45 s vs 25.77 s across the 150 epochs), as expected for GPU timing. This confirms the committed notebook reproduces from `requirements.txt` alone.

## 6. Build log

- Step 1 scaffold: `.gitignore`, `.gitattributes`, `.venv` with Python 3.13.12, torch 2.8.0+cu129, CUDA verified.
- Step 2 data: `scripts/fetch_data.py`; MD5 matched; 27,000 images extracted.
- Step 3 notebook: generated, executed via `nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=-1`; final execution: 28/28 code cells, 0 errors, figures 1–8 (+`*a` copies) and the six lowest-val-loss checkpoints written.
- Step 4 report: template SHA-256 verified before building; `module_summary.docx` built with 2 tables, 4 figures and 12 references; `italicize_symbols.py` applied; PDF exported with Word. Text-level checks: 21 pages, no near-empty pages, no placeholder tokens, References starts on page 19, captions Figure 1–4 and Table 1–2 present.
- Step 5 reproducibility: `requirements.txt` from `pip freeze` with the two documented edits; fresh venv at `%TEMP%\opencode\p4_venv_test` (Python 3.13, torch 2.8.0+cu129, CUDA available); `pip check` clean; notebook executed in the fresh venv — see Section 5.
- Step 6 audit: rubric table below; one defect found and fixed — the report's epoch-time column carried 25.20/25.50 s from an earlier notebook execution, which no longer exists in any artifact; replaced with the committed notebook's values (three-seed means 25.98 s baseline / 25.56 s BatchNorm), the table note and the Results prose updated accordingly (BatchNorm now correctly described as no meaningful time difference, within wall-clock variation), DOCX rebuilt, italics re-applied, PDF re-exported and re-checked; README corrected (21 pages, ~70-minute runtime, same timing numbers).
- Step 6 fixes (second pass, after re-checking claims against the outputs): (1) all remaining "0.3 extra seconds" phrasing replaced with "no meaningful difference in epoch time" in the report's plain-language paragraph and the notebook summary; (2) the Figure 4 discussion corrected from five to six River-involving panels of the twelve (test indices 3464, 3400, 1523, 3226, 1067, 3287 — confirmed by re-deriving the 12 most confident errors from the saved checkpoint); (3) the notebook summary's largest-F1-gain classes corrected to SeaLake (+0.021) and Industrial (+0.019); (4) "validation performance stopped improving after roughly the middle of training" replaced with wording matching the selected epochs (19 to 25 of the 25-epoch budget; epochs 20 and 22 in seed 42), and a Limitations sentence added noting that baseline seed 43 reached its lowest validation loss only at the final, 25th epoch, so 25 epochs may not have been enough for that run; (5) two new report-only figures built from saved outputs by `report/build_report_figures.py` — `figure_5b.png` (curves stacked, one legend per panel) and `figure_8b.png` (12 error panels as 3 columns × 4 rows, print-size labels) — replacing `figure_5a.png` / `figure_8a.png` in the report only; (6) Table 1's block re-verified on one page with its complete note (page 8 of the rebuilt PDF; keep-with-next plus note keep-together guard this). DOCX rebuilt, italics re-applied, PDF re-exported (24 pages); README page count and figure-script documentation updated. The notebook's only change is the summary cell's Markdown (5 sentences, still within the 4–6 requirement); nothing was re-executed or retrained.

## 7. Rubric audit

Audited 2026-12-29 against `docs/4. Rubric.md`. Every verdict was re-verified programmatically on the final artifacts (executed notebook, built DOCX, exported PDF, git index).

| # | Criterion | Verdict | Evidence |
| --- | --- | --- | --- |
| 1 | Notebook execution | PASS | `deep_learning.ipynb`: 28/28 code cells executed, 0 error outputs; training logs, metrics and figures present |
| 2 | Problem definition & dataset selection | PASS | Notebook §1 states "Task type: image classification with a CNN"; EuroSAT RGB: 27,000 real Sentinel-2 images (≥1,000), public Zenodo DOI, access via `scripts/fetch_data.py`; not used in prior projects (README reuse disclosure) |
| 3 | Dataset handling | PASS | Notebook §2: per-class sample grid (Figure 1), image shapes/dtypes/label counts in outputs, corrupt-file check (0 unreadable) and duplicate check (0 byte-identical groups) |
| 4 | Baseline model implementation | PASS | Notebook §4: full `nn.Module`, printed 390,986 trainable parameters, Markdown on layers/activations/outputs |
| 5 | Model training | PASS | CrossEntropyLoss on raw logits, Adam lr 1e-3; per-epoch loss/accuracy logs and curves (Figures 4–5) |
| 6 | Experimental comparison implementation | PASS | Notebook §6: `BatchNorm2d` between every Conv and ReLU; changed-vs-held-constant table printed; identical starting weights (10 tensors, 0 mismatched) and identical batch order (per-seed digests) asserted before training, conv `bias=True` in both models |
| 7 | Model evaluation & comparison | PASS | Notebook §7: both models evaluated once per seed on the test split; accuracy/macro-F1 per seed, confusion matrices (Figures 6a/6b), per-class metrics (Figure 7), direct comparison in text |
| 8 | Notebook summary | PASS | Notebook §9: 5 sentences (4–6 required) covering task, dataset, both models, key differences, challenges |
| 9 | Report overview | PASS | Report §Report Overview: 4 sentences (2–4 required) stating problem, dataset and model type |
| 10 | Dataset & task description (report) | PASS | Report §Dataset and Task Description: content, 27,000 images, 10 classes, Sentinel-2, suitability for the task |
| 11 | Model architecture & design decisions (report) | PASS | Report §Model Architecture and Design Decisions: layer types/depth/activations/output, justified with LeCun et al. (1998), Srivastava et al. (2014) and own results |
| 12 | Experimental comparison (report) | PASS | Report §Experimental Comparison: the single change, why it is a meaningful controlled comparison |
| 13 | Results & interpretation (report) | PASS | Report §Results and Interpretation: trade-offs (mean gain vs seed variance, seed-44 margin 0.0012 < SD), specific behaviors: val-loss spikes (0.8781 at epoch 2, 0.4235/0.4291 later), overfitting, the confidence-1.0000 River→Highway error |
| 14 | Limitations & risks (report) | PASS | Report §Limitations and Risks: random splits of neighbouring tiles (Roberts et al., 2017), Europe-only coverage, RGB vs 13 bands, one dataset, three seeds, 64×64 resolution, each tied to evidence |
| 15 | Ethical & responsible use (report) | PASS | Report §Ethical and Responsible Use: geographic bias outside Europe, surveillance/land-enforcement/insurance misuse, human-review recommendation |
| 16 | Future improvements (report) | PASS | Report §Future Improvements: block/geographic cross-validation, more seeds, multispectral input, augmentation, longer budgets |
| 17 | Academic citations | PASS | 12 references, all scholarly, all verified on the build machine (Section 3); alphabetical APA 7 with DOIs/URLs; every reference cited in body and every citation resolves (checked programmatically); own code/results never cited |
| 18 | requirements.txt | PASS | `pip freeze` with documented `--extra-index-url` first line and `sys_platform == "win32"` markers; fresh-venv install + `pip check` clean + notebook executed there (Section 5) |

**Audit fixes applied:** criterion 13's prose and Table 1 carried stale epoch-time values from a superseded execution; corrected and rebuilt (see Section 6, Step 6). A second review pass corrected the River-panel count (six, not five), the notebook summary's largest-F1-gain classes (SeaLake and Industrial), the overfitting wording (selected epochs 19–25), added a Limitations note on baseline seed 43's final-epoch selection, and replaced two report figures with report-only redraws (`figure_5b.png`, `figure_8b.png`). No other FAILs.

**Tracked-file check:** only 7 files tracked (4× `docs/`, `.gitignore`, `.gitattributes`, `scripts/fetch_data.py`); `data/`, `*.pt`, `.venv`, `opencode.json` are git-ignored (verified with `git check-ignore`); no secrets found in repository text files.
