"""Build a report-specific, vertically stacked version of the seed-42 test
confusion matrices (figures/figure_6b.png) from the saved checkpoints.

The notebook's own side-by-side version (figures/figure_6a.png) is too wide to
be legible at the 6.5-inch text width of the report, so the same data are drawn
as two stacked panels. Run from the repository root after the notebook:
    .venv\\Scripts\\python.exe report\\build_figure_6b.py
"""

import hashlib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
import torch
import torch.nn as nn
from PIL import Image
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import train_test_split
from torch.utils.data import DataLoader, Dataset

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data" / "EuroSAT_RGB"
CKPT_DIR = REPO_ROOT / "checkpoints"
OUT_PATH = REPO_ROOT / "figures" / "figure_6b.png"

SPLIT_SEED = 42
DROPOUT = 0.2
NUM_WORKERS = 0


class EuroSATDataset(Dataset):
    def __init__(self, frame, mean, std):
        self.paths = frame["path"].tolist()
        self.labels = frame["label_idx"].tolist()
        self.mean = torch.tensor(mean, dtype=torch.float32).view(3, 1, 1)
        self.std = torch.tensor(std, dtype=torch.float32).view(3, 1, 1)

    def __len__(self):
        return len(self.paths)

    def __getitem__(self, index):
        image = np.array(Image.open(self.paths[index]).convert("RGB"))
        tensor = torch.from_numpy(image).permute(2, 0, 1).float() / 255.0
        return (tensor - self.mean) / self.std, self.labels[index]


class BaselineCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.conv1 = nn.Conv2d(3, 32, kernel_size=3, padding=1)
        self.conv2 = nn.Conv2d(32, 64, kernel_size=3, padding=1)
        self.conv3 = nn.Conv2d(64, 128, kernel_size=3, padding=1)
        self.conv4 = nn.Conv2d(128, 256, kernel_size=3, padding=1)
        self.relu = nn.ReLU()
        self.pool = nn.MaxPool2d(2)
        self.gap = nn.AdaptiveAvgPool2d(1)
        self.dropout = nn.Dropout(DROPOUT)
        self.fc = nn.Linear(256, num_classes)

    def forward(self, x):
        x = self.pool(self.relu(self.conv1(x)))
        x = self.pool(self.relu(self.conv2(x)))
        x = self.pool(self.relu(self.conv3(x)))
        x = self.pool(self.relu(self.conv4(x)))
        x = torch.flatten(self.gap(x), 1)
        return self.fc(self.dropout(x))


class BatchNormCNN(nn.Module):
    def __init__(self, num_classes=10):
        super().__init__()
        self.conv1 = nn.Conv2d(3, 32, kernel_size=3, padding=1)
        self.conv2 = nn.Conv2d(32, 64, kernel_size=3, padding=1)
        self.conv3 = nn.Conv2d(64, 128, kernel_size=3, padding=1)
        self.conv4 = nn.Conv2d(128, 256, kernel_size=3, padding=1)
        self.bn1 = nn.BatchNorm2d(32)
        self.bn2 = nn.BatchNorm2d(64)
        self.bn3 = nn.BatchNorm2d(128)
        self.bn4 = nn.BatchNorm2d(256)
        self.relu = nn.ReLU()
        self.pool = nn.MaxPool2d(2)
        self.gap = nn.AdaptiveAvgPool2d(1)
        self.dropout = nn.Dropout(DROPOUT)
        self.fc = nn.Linear(256, num_classes)

    def forward(self, x):
        x = self.pool(self.relu(self.bn1(self.conv1(x))))
        x = self.pool(self.relu(self.bn2(self.conv2(x))))
        x = self.pool(self.relu(self.bn3(self.conv3(x))))
        x = self.pool(self.relu(self.bn4(self.conv4(x))))
        x = torch.flatten(self.gap(x), 1)
        return self.fc(self.dropout(x))


def compute_mean_std(paths, batch_size=512):
    sums = np.zeros(3, dtype=np.float64)
    sumsq = np.zeros(3, dtype=np.float64)
    count = 0
    for start in range(0, len(paths), batch_size):
        batch = np.stack([
            np.asarray(Image.open(p).convert("RGB"), dtype=np.float32) / 255.0
            for p in paths[start:start + batch_size]
        ])
        flat = batch.reshape(-1, 3)
        sums += flat.sum(axis=0, dtype=np.float64)
        sumsq += (flat.astype(np.float64) ** 2).sum(axis=0)
        count += flat.shape[0]
    mean = sums / count
    std = np.sqrt(sumsq / count - mean ** 2)
    return mean, std


def main():
    class_names = sorted(p.name for p in DATA_DIR.iterdir() if p.is_dir())
    class_to_idx = {name: i for i, name in enumerate(class_names)}
    rows = []
    for name in class_names:
        for path in sorted((DATA_DIR / name).glob("*.jpg")):
            rows.append({"path": path, "label": name, "label_idx": class_to_idx[name]})
    images_df = pd.DataFrame(rows)
    records = []
    for path in images_df["path"]:
        with Image.open(path) as image:
            size, mode = image.size, image.mode
        records.append({"size": size, "mode": mode, "corrupt": False,
                        "md5": hashlib.md5(path.read_bytes()).hexdigest()})
    images_df = pd.concat(
        [images_df.reset_index(drop=True), pd.DataFrame(records)], axis=1
    )
    digest_groups = images_df.groupby("md5")["path"].apply(list)
    duplicate_groups = digest_groups[digest_groups.str.len() > 1]
    drop_paths = set()
    for paths in duplicate_groups:
        group_labels = images_df.loc[images_df["path"].isin(paths), "label"].unique()
        if len(group_labels) > 1:
            drop_paths.update(paths)
        else:
            drop_paths.update(paths[1:])
    images_df = images_df[~images_df["path"].isin(drop_paths)].reset_index(drop=True)

    indices = np.arange(len(images_df))
    labels = images_df["label_idx"].to_numpy()
    train_idx, temp_idx = train_test_split(
        indices, test_size=0.30, stratify=labels, random_state=SPLIT_SEED
    )
    val_idx, test_idx = train_test_split(
        temp_idx, test_size=0.5, stratify=labels[temp_idx], random_state=SPLIT_SEED
    )
    split_of = np.empty(len(images_df), dtype=object)
    split_of[train_idx] = "train"
    split_of[val_idx] = "validation"
    split_of[test_idx] = "test"
    images_df["split"] = split_of

    train_df = images_df[images_df["split"] == "train"].reset_index(drop=True)
    test_df = images_df[images_df["split"] == "test"].reset_index(drop=True)
    mean, std = compute_mean_std(train_df["path"].tolist())
    test_ds = EuroSATDataset(test_df, mean, std)
    test_y = test_df["label_idx"].to_numpy()
    print(f"test images: {len(test_ds)}; mean {np.round(mean, 4).tolist()}; std {np.round(std, 4).tolist()}")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    loader = DataLoader(test_ds, batch_size=256, shuffle=False, num_workers=NUM_WORKERS)
    models = {"baseline": (BaselineCNN, "Baseline CNN"), "batchnorm": (BatchNormCNN, "BatchNorm CNN")}
    results = {}
    for name, (model_class, label) in models.items():
        model = model_class()
        state = torch.load(CKPT_DIR / f"{name}_seed42.pt", map_location="cpu", weights_only=True)
        model.load_state_dict(state)
        model.to(device)
        model.eval()
        logits_all = []
        with torch.no_grad():
            for images, _ in loader:
                logits_all.append(model(images.to(device)).cpu())
        logits = torch.cat(logits_all)
        preds = logits.argmax(dim=1).numpy()
        results[name] = {
            "label": label,
            "confusion": confusion_matrix(test_y, preds, labels=list(range(len(class_names)))),
            "accuracy": accuracy_score(test_y, preds),
            "macro_f1": f1_score(test_y, preds, average="macro"),
        }
        print(f"{name}: test accuracy {results[name]['accuracy']:.4f}, macro F1 {results[name]['macro_f1']:.4f}")

    fig, axes = plt.subplots(2, 1, figsize=(7.0, 8.2))
    for ax, name in zip(axes, ["baseline", "batchnorm"]):
        result = results[name]
        sns.heatmap(
            result["confusion"], annot=True, fmt="d", cmap="Blues", cbar=False,
            ax=ax, xticklabels=class_names, yticklabels=class_names,
            annot_kws={"fontsize": 9},
        )
        ax.set_title(
            f"{result['label']}: accuracy {result['accuracy']:.4f}, macro F1 {result['macro_f1']:.4f}",
            fontsize=11,
        )
        ax.set_xlabel("Predicted class", fontsize=10)
        ax.set_ylabel("True class", fontsize=10)
        ax.tick_params(axis="both", labelsize=8.5)
        ax.tick_params(axis="x", rotation=45)
        for tick in ax.get_xticklabels():
            tick.set_ha("right")
    fig.tight_layout()
    fig.savefig(OUT_PATH, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"Wrote {OUT_PATH}")


if __name__ == "__main__":
    main()
