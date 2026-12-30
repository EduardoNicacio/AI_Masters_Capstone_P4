"""Build report-only versions of the seed-42 training curves and the most
confident baseline errors (figures/figure_5b.png and figures/figure_8b.png)
from saved outputs only: the executed notebook's printed epoch logs and the
saved seed-42 checkpoints. No training is repeated.

The notebook's own versions are laid out for the notebook page (two panels
side by side; a 3-row x 4-column error grid with small labels), which is too
wide and too small-labelled at the 6.5-inch text width of the report. This
script redraws the identical data stacked vertically (one legend per panel)
and as a 3-column x 4-row grid with labels sized for print. Run from the
repository root after the notebook:
    .venv\\Scripts\\python.exe report\\build_report_figures.py
"""

import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from PIL import Image
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, Dataset

from build_figure_6b import (
    BaselineCNN,
    CKPT_DIR,
    DATA_DIR,
    EuroSATDataset,
    compute_mean_std,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
NB_PATH = REPO_ROOT / "deep_learning.ipynb"
OUT_5B = REPO_ROOT / "figures" / "figure_5b.png"
OUT_8B = REPO_ROOT / "figures" / "figure_8b.png"

SPLIT_SEED = 42
EPOCHS = 25
BASELINE_COLOR = "#2b6cb0"
BATCHNORM_COLOR = "#c53030"

# Anchors printed by the executed notebook (seed 42), used to prove the
# parsed curves are the notebook's own numbers.
CURVE_ANCHORS = {
    ("baseline", 1): {"train_loss": 1.0840, "train_acc": 0.6006,
                      "val_loss": 0.8063, "val_acc": 0.7168},
    ("baseline", 20): {"val_loss": 0.1766},
    ("baseline", 25): {"train_loss": 0.0789, "val_loss": 0.1873,
                       "train_acc": 0.9719, "val_acc": 0.9437},
    ("batchnorm", 1): {"val_acc": 0.7914},
    ("batchnorm", 22): {"val_loss": 0.1477},
    ("batchnorm", 25): {"train_loss": 0.0841, "val_loss": 0.2596,
                        "train_acc": 0.9702, "val_acc": 0.9148},
}

# The 12 most confident baseline errors printed by the executed notebook,
# (test index, true class, predicted class, confidence). The rebuilt grid
# must reproduce exactly this list.
EXPECTED_ERRORS = [
    (3464, "River", "Highway", 1.0000),
    (3400, "River", "AnnualCrop", 0.9987),
    (1523, "Highway", "River", 0.9951),
    (2723, "PermanentCrop", "AnnualCrop", 0.9942),
    (1295, "HerbaceousVegetation", "Highway", 0.9931),
    (1827, "Industrial", "Residential", 0.9922),
    (3226, "River", "Forest", 0.9904),
    (2182, "Pasture", "AnnualCrop", 0.9891),
    (1067, "HerbaceousVegetation", "River", 0.9887),
    (3287, "River", "Highway", 0.9861),
    (1943, "Industrial", "Highway", 0.9850),
    (463, "Forest", "SeaLake", 0.9844),
]


def parse_seed42_curves():
    """Parse the per-epoch logs of the executed notebook for seed 42."""
    nb = json.loads(NB_PATH.read_text(encoding="utf-8"))
    lines = []
    for cell in nb["cells"]:
        if cell["cell_type"] != "code":
            continue
        for output in cell.get("outputs", []):
            text = output.get("text")
            if text is None and isinstance(output.get("data"), dict):
                text = output["data"].get("text/plain")
            if text:
                lines.append("".join(text))
    pattern = re.compile(
        r"^(baseline|batchnorm)\s+seed\s+42\s+\|\s+epoch\s+(\d+)\s+\|"
        r"\s+train loss ([\d.]+) acc ([\d.]+) \|"
        r"\s+val loss ([\d.]+) acc ([\d.]+) \|",
    )
    histories = {
        "baseline": {key: [] for key in
                     ("train_loss", "train_acc", "val_loss", "val_acc")},
        "batchnorm": {key: [] for key in
                      ("train_loss", "train_acc", "val_loss", "val_acc")},
    }
    for line in "\n".join(lines).splitlines():
        match = pattern.match(line.strip())
        if not match:
            continue
        name, epoch = match.group(1), int(match.group(2))
        if epoch != len(histories[name]["train_loss"]) + 1:
            raise ValueError(f"unexpected epoch order for {name}: {line}")
        histories[name]["train_loss"].append(float(match.group(3)))
        histories[name]["train_acc"].append(float(match.group(4)))
        histories[name]["val_loss"].append(float(match.group(5)))
        histories[name]["val_acc"].append(float(match.group(6)))
    for name in ("baseline", "batchnorm"):
        if len(histories[name]["train_loss"]) != EPOCHS:
            raise ValueError(f"{name}: expected {EPOCHS} epochs, "
                             f"parsed {len(histories[name]['train_loss'])}")
    for (name, epoch), expected in CURVE_ANCHORS.items():
        for key, value in expected.items():
            parsed = histories[name][key][epoch - 1]
            if abs(parsed - value) > 5e-5:
                raise ValueError(
                    f"{name} epoch {epoch} {key}: parsed {parsed}, "
                    f"notebook printed {value}")
    return histories


def build_figure_5b(histories):
    """Seed-42 curves as two stacked panels with one legend each."""
    labels = {"baseline": "Baseline CNN", "batchnorm": "BatchNorm CNN"}
    colors = {"baseline": BASELINE_COLOR, "batchnorm": BATCHNORM_COLOR}
    epochs = np.arange(1, EPOCHS + 1)
    fig, axes = plt.subplots(2, 1, figsize=(6.5, 7.6))
    panels = [
        ("Loss", "Cross-entropy loss", "loss"),
        ("Accuracy", "Accuracy", "acc"),
    ]
    for ax, (title, ylabel, kind) in zip(axes, panels):
        for name in ("baseline", "batchnorm"):
            history = histories[name]
            ax.plot(epochs, history[f"train_{kind}"], linestyle="--",
                    color=colors[name], label=f"{labels[name]} train")
            ax.plot(epochs, history[f"val_{kind}"], color=colors[name],
                    label=f"{labels[name]} validation")
        ax.set_xlabel("Epoch")
        ax.set_ylabel(ylabel)
        ax.set_title(title)
        ax.legend(fontsize=9, framealpha=0.9)
        ax.grid(alpha=0.3)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_xticks([1, 5, 10, 15, 20, 25])
    fig.tight_layout()
    fig.savefig(OUT_5B, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {OUT_5B}")


def rebuild_test_predictions():
    """Reconstruct the test split and rerun inference on the baseline
    checkpoint (evaluation only, no training)."""
    class_names = sorted(p.name for p in DATA_DIR.iterdir() if p.is_dir())
    class_to_idx = {name: i for i, name in enumerate(class_names)}
    rows = []
    for name in class_names:
        for path in sorted((DATA_DIR / name).glob("*.jpg")):
            rows.append({"path": path, "label": name,
                         "label_idx": class_to_idx[name]})
    images_df = pd.DataFrame(rows)

    indices = np.arange(len(images_df))
    labels = images_df["label_idx"].to_numpy()
    train_idx, temp_idx = train_test_split(
        indices, test_size=0.30, stratify=labels, random_state=SPLIT_SEED
    )
    _, test_idx = train_test_split(
        temp_idx, test_size=0.5, stratify=labels[temp_idx],
        random_state=SPLIT_SEED,
    )
    # The notebook computes normalization statistics on the training split
    # only; the same statistics are needed here to reproduce its predictions.
    # Its test frame is the boolean-mask selection of the split column, which
    # preserves the original ascending row order -- NOT the shuffled order of
    # ``test_idx``. The sorted index reproduces that row order exactly.
    train_df = images_df.loc[np.sort(train_idx)].reset_index(drop=True)
    test_df = images_df.loc[np.sort(test_idx)].reset_index(drop=True)
    mean, std = compute_mean_std(train_df["path"].tolist())
    dataset = EuroSATDataset(test_df, mean, std)
    loader = DataLoader(dataset, batch_size=256, shuffle=False,
                        num_workers=0)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = BaselineCNN()
    state = torch.load(CKPT_DIR / "baseline_seed42.pt",
                       map_location="cpu", weights_only=True)
    model.load_state_dict(state)
    model.to(device)
    model.eval()
    probabilities = []
    with torch.no_grad():
        for images, _ in loader:
            logits = model(images.to(device))
            probabilities.append(torch.softmax(logits, dim=1).cpu())
    probabilities = torch.cat(probabilities).numpy()
    predictions = probabilities.argmax(axis=1)
    confidence = probabilities.max(axis=1)
    true = test_df["label_idx"].to_numpy()
    return class_names, test_df, true, predictions, confidence


def build_figure_8b(class_names, test_df, true, predictions, confidence):
    """The baseline's 12 most confident errors as 3 columns x 4 rows."""
    wrong = np.flatnonzero(true != predictions)
    # Same selection rule as the notebook: highest confidence first, ties
    # broken by the lower test index.
    order = wrong[np.lexsort((wrong, -confidence[wrong]))][:12]
    expected = [row[0] for row in EXPECTED_ERRORS]
    if order.tolist() != expected:
        raise ValueError(f"selection mismatch: got {order.tolist()}, "
                         f"expected {expected}")
    for position, (idx, true_name, pred_name, conf) in enumerate(EXPECTED_ERRORS):
        got = (class_names[true[idx]], class_names[predictions[idx]],
               confidence[idx])
        if (got[0], got[1]) != (true_name, pred_name) or abs(got[2] - conf) > 5e-5:
            raise ValueError(f"row {position + 1} mismatch: got {got}, "
                             f"expected {(true_name, pred_name, conf)}")
    river_panels = [row for row in EXPECTED_ERRORS
                    if "River" in (row[1], row[2])]
    print(f"error panels that involve River: {len(river_panels)} "
          f"(indices {[row[0] for row in river_panels]})")

    fig, axes = plt.subplots(4, 3, figsize=(6.4, 9.2))
    for ax, (idx, true_name, pred_name, conf) in zip(axes.flat, EXPECTED_ERRORS):
        ax.imshow(Image.open(test_df.loc[idx, "path"]))
        ax.set_title(
            f"True: {true_name}\nPredicted: {pred_name} ({conf:.2f})",
            fontsize=10.5,
        )
        ax.set_xticks([])
        ax.set_yticks([])
    fig.tight_layout()
    fig.savefig(OUT_8B, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {OUT_8B}")


def main():
    histories = parse_seed42_curves()
    build_figure_5b(histories)
    class_names, test_df, true, predictions, confidence = (
        rebuild_test_predictions())
    build_figure_8b(class_names, test_df, true, predictions, confidence)


if __name__ == "__main__":
    main()
