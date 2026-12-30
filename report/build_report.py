"""Build report/module_summary.docx from the untouched APA 7 Word template.

The script opens the template without modifying it, fills the title page,
replaces the template placeholders with the report sections, keeps the
template's own page breaks, and copies paragraph and run properties from the
template's sample paragraphs. Fonts, sizes, margins, spacing, line heights,
and headers are never set here; every paragraph style comes from the template.
Tables adopt the template's normal table style and default paragraph style,
with only the horizontal rules expected of an APA table.

Run from the repository root with:
    .venv\\Scripts\\python.exe report\\build_report.py
    .venv\\Scripts\\python.exe report\\italicize_symbols.py
"""

from copy import deepcopy
from datetime import date
from hashlib import sha256
from pathlib import Path
import re

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches
from docx.text.paragraph import Paragraph

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_PATH = REPO_ROOT / "report" / "template" / "apa-7-template-word-doc.docx"
OUTPUT_PATH = REPO_ROOT / "report" / "module_summary.docx"

# The template must be the untouched file supplied for the capstone.
EXPECTED_TEMPLATE_SHA256 = (
    "5d2911d31dc2fec3d31f98586e6e04cdbb9299a9606fe78d0001336fdda15398"
)

TITLE = (
    "Land Use and Land Cover Classification With a Baseline CNN and Batch "
    "Normalization on EuroSAT RGB"
)
AUTHOR = "Eduardo Claudio Nicacio"
INSTITUTION = "Udacity Institute of AI & Technology"
COURSE = "Master of Science in Artificial Intelligence"
INSTRUCTOR = "n/a"
BUILD_DATE = f"{date.today().strftime('%B')} {date.today().day}, {date.today().year}"

# Paragraph positions in the untouched template (0-based), verified from its XML.
TITLE_INDEX = 0
AUTHOR_INDEX = 2
INSTITUTION_INDEX = 3
COURSE_INDEX = 4
INSTRUCTOR_INDEX = 5
DUE_DATE_INDEX = 6
TITLE_PAGE_BREAK_INDEX = 7
REPEATED_TITLE_INDEX = 8
BODY_SAMPLE_INDEX = 9
HEADING_SAMPLE_INDEX = 10
REFERENCE_PAGE_BREAK_INDEX = 25
REFERENCE_HEADING_INDEX = 26
REFERENCE_SAMPLE_INDEX = 27
CLOSING_LINE_INDEX = 28

# Placeholder and spacer paragraphs that contain no page break and no section
# properties, so they can be removed outright. Paragraph 25 holds the page
# break before "References" and is kept; paragraph 29 is already empty.
REMOVED_PLACEHOLDER_INDICES = list(range(9, 25)) + [REFERENCE_SAMPLE_INDEX, CLOSING_LINE_INDEX]

# Placeholder strings that must not survive anywhere in the finished report.
FORBIDDEN_PLACEHOLDERS = (
    "Antioch",
    "AUSB",
    "Your Full Title",
    "Your Name Here",
    "goes here",
    "Input your references",
    "First Sub-heading",
    "See other",
)

# The nine report headings required by the project instructions, in order.
# "References" is the template's own heading and is kept in place by the builder.
EXPECTED_HEADINGS = [
    "Report Overview",
    "Dataset and Task Description",
    "Model Architecture and Design Decisions",
    "Experimental Comparison",
    "Results and Interpretation",
    "Limitations and Risks",
    "Ethical and Responsible Use",
    "Future Improvements",
]

# ---------------------------------------------------------------------------
# Citations and references. Every reference below was opened and verified
# during the build (see notes.md, Section 3). Each reference is matched to the
# in-text forms that cite it, so the guard can check both directions:
# every reference is cited, and no citation appears without a reference.
# ---------------------------------------------------------------------------
REFERENCE_CITATIONS = (
    ("Al-Emadi", ("Al-Emadi et al. (2025)", "Al-Emadi et al., 2025")),
    ("Helber", ("Helber et al., 2019",)),
    ("Huang", ("Huang et al., 2020", "Huang et al. (2020)")),
    ("Ioffe", ("Ioffe & Szegedy, 2015", "Ioffe and Szegedy (2015)")),
    ("Kingma", ("Kingma & Ba, 2015", "Kingma and Ba (2015)")),
    ("LeCun", ("LeCun et al., 1998",)),
    ("Paszke", ("Paszke et al., 2019",)),
    ("Pedregosa", ("Pedregosa et al., 2011",)),
    ("Roberts", ("Roberts et al., 2017",)),
    ("Santurkar", ("Santurkar et al., 2018",)),
    ("Srivastava", ("Srivastava et al., 2014",)),
    ("Zhu", ("Zhu et al., 2017",)),
)

# Reference entries in alphabetical order by first author's surname. Each entry
# is a list of (text, bold, italic) segments; None keeps the template value.
REFERENCES = [
    [
        ("Al-Emadi, S. A., Yang, Y., & Ofli, F. (2025). Analysing satellite imagery "
         "classification under spatial domain shift across geographic regions. ", None, None),
        ("International Journal of Computer Vision, 133", None, True),
        ("(11), 7672\u20137709. https://doi.org/10.1007/s11263-025-02518-z", None, None),
    ],
    [
        ("Helber, P., Bischke, B., Dengel, A., & Borth, D. (2019). EuroSAT: A novel "
         "dataset and deep learning benchmark for land use and land cover "
         "classification. ", None, None),
        ("IEEE Journal of Selected Topics in Applied Earth Observations and Remote "
         "Sensing, 12", None, True),
        ("(7), 2217\u20132226. https://doi.org/10.1109/JSTARS.2019.2918242", None, None),
    ],
    [
        ("Huang, B., Bradbury, K., Collins, L. M., & Malof, J. M. (2020). Do deep "
         "learning models generalize to overhead imagery from novel geographic "
         "domains? The xGD benchmark problem. In ", None, None),
        ("IGARSS 2020 \u2013 2020 IEEE International Geoscience and Remote Sensing "
         "Symposium", None, True),
        (" (pp. 1476\u20131479). IEEE. "
         "https://doi.org/10.1109/IGARSS39084.2020.9323080", None, None),
    ],
    [
        ("Ioffe, S., & Szegedy, C. (2015). Batch normalization: Accelerating deep "
         "network training by reducing internal covariate shift. In ", None, None),
        ("Proceedings of the 32nd International Conference on Machine Learning", None, True),
        (" (Vol. 37, pp. 448\u2013456). PMLR. "
         "https://proceedings.mlr.press/v37/ioffe15.html", None, None),
    ],
    [
        ("Kingma, D. P., & Ba, J. (2015). Adam: A method for stochastic "
         "optimization. In ", None, None),
        ("3rd International Conference on Learning Representations", None, True),
        (" (ICLR 2015). https://arxiv.org/abs/1412.6980", None, None),
    ],
    [
        ("LeCun, Y., Bottou, L., Bengio, Y., & Haffner, P. (1998). Gradient-based "
         "learning applied to document recognition. ", None, None),
        ("Proceedings of the IEEE, 86", None, True),
        ("(11), 2278\u20132324. https://doi.org/10.1109/5.726791", None, None),
    ],
    [
        ("Paszke, A., Gross, S., Massa, F., Lerer, A., Bradbury, J., Chanan, G., "
         "Killeen, T., Lin, Z., Gimelshein, N., Antiga, L., Desmaison, A., "
         "K\u00f6pf, A., Yang, E., DeVito, Z., Raison, M., Tejani, A., "
         "Chilamkurthy, S., Steiner, B., Fang, L., \u2026 Chintala, S. (2019). "
         "PyTorch: An imperative style, high-performance deep learning library. In ",
         None, None),
        ("Advances in Neural Information Processing Systems", None, True),
        (" (Vol. 32). Curran Associates. "
         "https://proceedings.neurips.cc/paper/2019/hash/"
         "bdbca288fee7f92f2bfa9f7012727740-Abstract.html", None, None),
    ],
    [
        ("Pedregosa, F., Varoquaux, G., Gramfort, A., Michel, V., Thirion, B., "
         "Grisel, O., Blondel, M., Prettenhofer, P., Weiss, R., Dubourg, V., "
         "Vanderplas, J., Passos, A., Cournapeau, D., Brucher, M., Perrot, M., "
         "& Duchesnay, \u00c9. (2011). Scikit-learn: Machine learning in Python. ",
         None, None),
        ("Journal of Machine Learning Research, 12", None, True),
        ("(85), 2825\u20132830. https://jmlr.org/papers/v12/pedregosa11a.html", None, None),
    ],
    [
        ("Roberts, D. R., Bahn, V., Ciuti, S., Boyce, M. S., Elith, J., "
         "Guillera-Arroita, G., Hauenstein, S., Lahoz-Monfort, J. J., "
         "Schr\u00f6der, B., Thuiller, W., Warton, D. I., Wintle, B. A., "
         "Hartig, F., & Dormann, C. F. (2017). Cross-validation strategies for "
         "data with temporal, spatial, hierarchical, or phylogenetic structure. ",
         None, None),
        ("Ecography, 40", None, True),
        ("(8), 913\u2013929. https://doi.org/10.1111/ecog.02881", None, None),
    ],
    [
        ("Santurkar, S., Tsipras, D., Ilyas, A., & Madry, A. (2018). How does batch "
         "normalization help optimization? In ", None, None),
        ("Advances in Neural Information Processing Systems", None, True),
        (" (Vol. 31). Curran Associates. "
         "https://proceedings.neurips.cc/paper/2018/hash/"
         "905056c1ac1dad141560467e0a99e1cf-Abstract.html", None, None),
    ],
    [
        ("Srivastava, N., Hinton, G., Krizhevsky, A., Sutskever, I., & "
         "Salakhutdinov, R. (2014). Dropout: A simple way to prevent neural "
         "networks from overfitting. ", None, None),
        ("Journal of Machine Learning Research, 15", None, True),
        ("(56), 1929\u20131958. https://jmlr.org/papers/v15/srivastava14a.html",
         None, None),
    ],
    [
        ("Zhu, X. X., Tuia, D., Mou, L., Xia, G.-S., Zhang, L., Xu, F., & "
         "Fraundorfer, F. (2017). Deep learning in remote sensing: A comprehensive "
         "review and list of resources. ", None, None),
        ("IEEE Geoscience and Remote Sensing Magazine, 5", None, True),
        ("(4), 8\u201336. https://doi.org/10.1109/MGRS.2017.2762307", None, None),
    ],
]

# ---------------------------------------------------------------------------
# APA tables. Each table is a tuple (number, italic title, columns, rows, note).
# Cells are either plain strings or lists of (text, bold, italic) segments.
# ---------------------------------------------------------------------------
TABLE_1 = (
    "Table 1",
    "Three-Seed Test Performance of the Baseline and BatchNorm CNNs",
    [
        "Model",
        "Test accuracy, M (SD)",
        "Macro F1, M (SD)",
        "Mean epoch time (s)",
        "Trainable parameters",
    ],
    [
        ["Baseline CNN", "0.9445 (0.0019)", "0.9431 (0.0016)", "25.98", "390,986"],
        ["BatchNorm CNN", "0.9514 (0.0040)", "0.9503 (0.0040)", "25.56", "391,946"],
    ],
    [
        ("Note. ", None, True),
        (
            "M = mean; SD = sample standard deviation across seeds 42, 43 and 44. "
            "Each seed was evaluated once on the 4,050-image test set with its "
            "lowest-validation-loss checkpoint. Epoch time is wall-clock time for "
            "one training epoch plus its validation pass, averaged over 25 epochs "
            "and the three seeds; wall-clock times vary between repeated runs.",
            None,
            None,
        ),
    ],
)

TABLE_2 = (
    "Table 2",
    "Seed-42 Test Results and Error Profile of the Two Models",
    ["Metric", "Baseline CNN", "BatchNorm CNN"],
    [
        ["Test accuracy", "0.9425", "0.9514"],
        ["Macro F1", "0.9415", "0.9500"],
        ["Misclassified images (of 4,050)", "233", "197"],
        ["Mean confidence on correct predictions", "0.9642", "0.9644"],
        ["Mean confidence on errors", "0.7381", "0.7250"],
        ["Errors with confidence \u2265 0.90", "53", "50"],
    ],
    [
        ("Note. ", None, True),
        (
            "Seed-42 checkpoints, evaluated once on the 4,050-image test set. "
            "Confidence is the softmax probability assigned to the predicted class.",
            None,
            None,
        ),
    ],
)

TABLES = {table[0]: table for table in (TABLE_1, TABLE_2)}

# Column widths in inches (each table spans the 6.5-inch text width).
TABLE_WIDTHS = {
    "Table 1": [1.45, 1.40, 1.35, 1.05, 1.25],
    "Table 2": [2.90, 1.80, 1.80],
}

# Body blocks in report order: ("heading", text), ("body", text),
# ("table", table number), or ("figure", (number, italic title, image path, width in inches)).
BODY_BLOCKS = [
    ("heading", "Report Overview"),
    (
        "body",
        "This report examines an image-classification model that assigns 64 \u00d7 64 "
        "RGB satellite image patches to one of ten land use and land cover classes. "
        "The data are EuroSAT RGB, a public dataset of 27,000 real Sentinel-2 images "
        "(Helber et al., 2019). A small convolutional neural network (CNN) trained "
        "from scratch is the baseline, and the same network with a batch "
        "normalization layer inserted after each convolution is the single "
        "experimental change. Both models are trained on one fixed stratified "
        "70/15/15 split with three random seeds and compared through test accuracy, "
        "macro F1, training curves, confusion matrices and concrete misclassified "
        "examples.",
    ),
    ("heading", "Dataset and Task Description"),
    (
        "body",
        "EuroSAT RGB contains 27,000 labelled, geo-referenced Sentinel-2 satellite "
        "image patches collected over 34 European countries, each 64 \u00d7 64 pixels "
        "and assigned to one of ten land use and land cover (LULC) classes (Helber "
        "et al., 2019). The original EuroSAT dataset provides 13 spectral bands; the "
        "RGB variant used here keeps the three visible red, green and blue bands as "
        "JPEG images and is distributed on Zenodo (record 7711810, DOI "
        "10.5281/zenodo.7711810) under the MIT licence. The ten classes are Annual "
        "Crop, Forest, Herbaceous Vegetation, Highway, Industrial, Pasture, Permanent "
        "Crop, Residential, River and Sea Lake. Class sizes range from 2,000 images "
        "(Pasture) to 3,000 images (Annual Crop, Forest, Herbaceous Vegetation, "
        "Residential and Sea Lake). The task is single-label, ten-class image "
        "classification: given the pixels of a patch, the model must return the most "
        "likely class. Land use and land cover mapping is a central remote sensing "
        "application, and deep convolutional networks have become a standard tool "
        "for it (Zhu et al., 2017).",
    ),
    (
        "body",
        "The dataset is not committed to the repository. A script in the project "
        "(scripts/fetch_data.py) downloads EuroSAT_RGB.zip from the Zenodo record, "
        "checks that its MD5 digest matches the value published on Zenodo "
        "(f46e308c4d50d4bf32fedad2d3d62f3b) and stops without extracting if it does "
        "not match. The downloaded archive yielded 27,000 readable JPEG files, all "
        "64 \u00d7 64 pixels in RGB colour mode. Before any split was drawn, the "
        "images were checked for byte-identical files; the policy fixed in advance "
        "was to keep one copy of an identical group and to remove every copy of a "
        "group whose identical bytes carried different labels. The check found 0 "
        "duplicate groups, so 0 images were removed and all 27,000 images were kept.",
    ),
    (
        "body",
        "One stratified 70/15/15 split with a fixed random seed (42) was drawn once "
        "and reused by every model and seed, producing 18,900 training, 4,050 "
        "validation and 4,050 test images with the same class proportions in each "
        "split (Pedregosa et al., 2011). Figure 1 shows the class counts in each "
        "split. Per-channel normalization mean and standard deviation were computed "
        "from the training split only (mean 0.3439, 0.3800 and 0.4075 for red, green "
        "and blue; SD 0.2024, 0.1367 and 0.1154) and applied unchanged to validation "
        "and test images. No data augmentation was used, and the test split was not "
        "used for any choice.",
    ),
    (
        "figure",
        (
            "Figure 1",
            "Class Counts in the Training, Validation and Test Splits of EuroSAT RGB",
            "figures/figure_2a.png",
            6.0,
        ),
    ),
    ("heading", "Model Architecture and Design Decisions"),
    (
        "body",
        "The baseline is a compact CNN trained from scratch with no pretrained "
        "weights (390,986 trainable parameters), implemented in PyTorch (Paszke et "
        "al., 2019). It has four convolutional blocks with 32, 64, 128 and 256 "
        "filters. In each block, a Conv2d layer with a 3 \u00d7 3 kernel and padding 1 "
        "is followed by a ReLU activation and a 2 \u00d7 2 max-pooling layer, which "
        "halves the spatial resolution. The feature maps therefore shrink from "
        "64 \u00d7 64 to 32 \u00d7 32, 16 \u00d7 16, 8 \u00d7 8 and finally 4 \u00d7 4 "
        "while their channel count doubles at each block. Global average pooling then "
        "collapses each of the 256 feature maps to a single number. A dropout layer "
        "with rate 0.2 is applied to these 256 pooled features, and a final linear "
        "layer maps them to 10 raw logits, one per class. Cross-entropy loss applies "
        "the log-softmax internally, so the network has no explicit softmax output "
        "layer; at inference the predicted class is the argmax of the logits, and "
        "the softmax probability of that class is reported as the model's confidence.",
    ),
    (
        "body",
        "The design choices reflect the structure of the data and the goal of a "
        "reasonable, transparent baseline. Convolutional layers share weights across "
        "the image and are the standard building block for grid-structured image data "
        "(LeCun et al., 1998); a 3 \u00d7 3 kernel with padding 1 keeps the spatial "
        "size unchanged before pooling, and halving the resolution while doubling the "
        "channels keeps the representation compact while giving deeper blocks a wider "
        "view of the patch. ReLU provides a cheap non-linearity, and max pooling adds "
        "small translation tolerance while reducing computation. Global average "
        "pooling avoids a large flatten layer and keeps the classifier head to 2,570 "
        "parameters, which limits overfitting. Dropout randomly disables 20% of the "
        "pooled features during training to reduce overfitting (Srivastava et al., "
        "2014). Each convolution keeps its bias term (PyTorch's default, bias=True); "
        "this is stated explicitly because the bias is redundant once batch "
        "normalization is added in the experimental model, but it was kept in both "
        "models so that normalization is the only difference between them. Training "
        "uses cross-entropy loss and the Adam optimizer with learning rate 0.001, "
        "batch size 64 and 25 epochs (Kingma & Ba, 2015); Adam is an adaptive "
        "first-order method that needs little tuning, which suits a baseline. No "
        "augmentation, learning-rate schedule or early stopping was used. After each "
        "epoch the model is evaluated on the validation split, and the state with the "
        "lowest validation loss is the one kept for testing.",
    ),
    ("heading", "Experimental Comparison"),
    (
        "body",
        "The single change is the insertion of a BatchNorm2d layer between each "
        "Conv2d layer and its ReLU activation in all four blocks (32, 64, 128 and 256 "
        "channels, affine=True, default eps and momentum). This adds 960 trainable "
        "parameters, two per channel (a scale and a shift), raising the total from "
        "390,986 to 391,946. Everything else is held constant: the data split, the "
        "four-block layout and head, the convolution bias, the loss, Adam at learning "
        "rate 0.001, batch size 64, 25 epochs, dropout 0.2, the absence of "
        "augmentation, scheduler and early stopping, the seed list (42, 43, 44), and "
        "the rule that selects the epoch with the lowest validation loss.",
    ),
    (
        "body",
        "Batch normalization re-centres and re-scales each convolution's output with "
        "mini-batch statistics during training and with running statistics at "
        "inference time, followed by a learned scale and shift (Ioffe & Szegedy, "
        "2015). It was introduced to reduce internal covariate shift and to allow "
        "higher learning rates and less careful initialization (Ioffe & Szegedy, "
        "2015); later analysis found that its main benefit comes from a smoother "
        "optimization landscape rather than from reduced covariate shift (Santurkar "
        "et al., 2018). On a small CNN trained from scratch with a fixed 25-epoch "
        "budget and a fixed learning rate, batch normalization is therefore a "
        "meaningful single-variable test: it changes how easily the same network "
        "optimizes without adding depth, width or data.",
    ),
    (
        "body",
        "The comparison is controlled at the level of initialization and data order. "
        "Before any training, both models were built under the same seed for each of "
        "the three seeds, and every convolution and linear weight and bias was "
        "compared tensor by tensor: 10 shared tensors covering 390,986 parameters "
        "matched with 0 mismatches, and the only extra parameters were the eight "
        "batch normalization tensors (960 values). Each epoch's batch order was drawn "
        "from a dedicated torch.Generator seeded with the run seed, independent of the "
        "generator that initializes weights and dropout, so both models saw identical "
        "batches in identical order in all 25 epochs for every seed. Each model was "
        "trained in its own pass with the seed reset beforehand, so the global random "
        "state starts identically. Three seeds (42, 43, 44) were trained per model; "
        "results are reported as the mean and sample standard deviation across seeds, "
        "and seed 42 provides the training curves, confusion matrices and "
        "misclassified examples. Every reported test number comes from the "
        "lowest-validation-loss checkpoint of a run, evaluated once on the "
        "4,050-image test split; the test set never influenced any choice.",
    ),
    ("heading", "Results and Interpretation"),
    (
        "body",
        "Table 1 reports the three-seed test results. The baseline CNN reached a "
        "mean test accuracy of 0.9445 (SD 0.0019) and a mean macro F1 of 0.9431 "
        "(SD 0.0016). The BatchNorm CNN reached 0.9514 (SD 0.0040) and 0.9503 "
        "(SD 0.0040), a mean gain of 0.0069 in accuracy (about 0.7 percentage points, "
        "roughly 28 more correctly classified images out of 4,050) and 0.0072 in "
        "macro F1. The ordering held in every seed: test accuracy per seed was 0.9425, "
        "0.9449 and 0.9462 for the baseline and 0.9514, 0.9553 and 0.9474 for the "
        "BatchNorm model, and macro F1 followed the same order. The lowest validation "
        "loss was also lower for the BatchNorm model in every seed (0.1477, 0.1412 "
        "and 0.1506 vs. 0.1766, 0.1790 and 0.1789), reached at epochs 22, 21 and 22 "
        "against 20, 25 and 19 for the baseline. The advantage is not free of "
        "caveats: the BatchNorm model varied more across seeds (SD 0.0040 vs. 0.0019 "
        "in accuracy; a spread of 0.0079 across the three seeds against 0.0037), and "
        "its margin in seed 44 was only 0.0012 in accuracy, smaller than the "
        "seed-to-seed standard deviation. The cost was small: 960 extra parameters "
        "(about 0.25% of the baseline) and no meaningful change in training time "
        "(mean epoch time 25.56 s for the BatchNorm model vs. 25.98 s for the "
        "baseline across the three seeds, a difference within the run-to-run "
        "variation of wall-clock timing on the laptop GPU used for the runs).",
    ),
    ("table", "Table 1"),
    (
        "body",
        "Figure 2 shows the training and validation curves of both models for seed "
        "42. Both runs optimize the training data steadily: by epoch 25 the training "
        "accuracy reached 0.9719 for the baseline and 0.9702 for the BatchNorm model, "
        "while the validation accuracy stayed lower (0.9437 and 0.9148), and the gap "
        "between validation and training loss at the last epoch was 0.1084 and "
        "0.1755. Both models therefore overfit: training loss kept falling (to 0.0789 "
        "and 0.0841) while validation performance was still improving into the final "
        "third of training. Across the six runs the lowest-validation-loss epochs fell "
        "between 19 and 25 of the 25-epoch budget (epochs 20 and 22 in this seed), and "
        "after those minima the validation loss rose while the training loss did not. "
        "The two runs differ in the shape of that behavior. The "
        "baseline's validation loss declined more gradually to its minimum of 0.1766 "
        "at epoch 20 and then moved within a narrow band to finish at 0.1873. The "
        "BatchNorm model learned faster at the start (after epoch 1 its training loss "
        "was 0.7843 against 1.0840 for the baseline, and validation accuracy 0.7914 "
        "against 0.7168), reached a lower validation-loss minimum of 0.1477 at epoch "
        "22 with validation accuracy 0.9516, but its validation loss was markedly "
        "less stable: it jumped to 0.8781 at epoch 2 and produced later spikes such "
        "as 0.4235 at epoch 9 and 0.4291 at epoch 17, and it ended at 0.2596 (0.1119 "
        "above its minimum), with final validation accuracy 0.9148. If the last epoch "
        "had been taken instead of the best-validation epoch, the BatchNorm model "
        "would have lost its advantage in this seed; the lowest-validation-loss rule "
        "is what turned its better minimum into the better test result. The faster "
        "early drop is consistent with the optimization benefit described for batch "
        "normalization (Ioffe & Szegedy, 2015; Santurkar et al., 2018), while the "
        "later volatility shows that normalization alone did not stabilize training "
        "at this learning rate and epoch budget.",
    ),
    (
        "figure",
        (
            "Figure 2",
            "Training and Validation Loss and Accuracy of the Baseline and BatchNorm "
            "CNNs for Seed 42",
            "figures/figure_5b.png",
            6.0,
        ),
    ),
    (
        "body",
        "Table 2 gives the seed-42 test results together with a simple error profile. "
        "The BatchNorm model made 197 errors on the 4,050 test images instead of 233 "
        "(accuracy 0.9514 vs. 0.9425, macro F1 0.9500 vs. 0.9415). The two models were "
        "equally confident when they were right (mean confidence 0.9644 vs. 0.9642), "
        "and neither was well calibrated when wrong: the mean confidence on errors "
        "was 0.7381 for the baseline and 0.7250 for the BatchNorm model, and 53 of the "
        "baseline's 233 errors (22.7%) and 50 of the BatchNorm model's 197 errors "
        "(25.4%) were made with confidence of at least 0.90. The gain thus comes from "
        "fewer errors rather than from better-calibrated uncertainty, and a high "
        "softmax confidence cannot be read as a guarantee of correctness in either "
        "model.",
    ),
    ("table", "Table 2"),
    (
        "body",
        "Figure 3 shows the two confusion matrices for seed 42. In the baseline, the "
        "largest error cells were Permanent Crop predicted as Herbaceous Vegetation "
        "(18 images), Forest predicted as Sea Lake (17) and Industrial predicted as "
        "Highway (17), followed by Herbaceous Vegetation predicted as Permanent Crop "
        "(13) and Industrial predicted as Residential (12). Permanent Crop had the "
        "lowest F1 score of the baseline (0.9056, recall 0.8827), followed by River "
        "(0.9162). The BatchNorm model changed both the total and the pattern of "
        "errors: its largest cells were Highway predicted as River (15), Permanent "
        "Crop predicted as Herbaceous Vegetation (14), Herbaceous Vegetation "
        "predicted as Pasture (12), Permanent Crop predicted as Annual Crop (11) and "
        "River predicted as Annual Crop (10). Most classes improved, with the largest "
        "F1 gains for Sea Lake (+0.021, from 0.9672 to 0.9878), Industrial (+0.019, "
        "from 0.9475 to 0.9663) and Forest (+0.017, from 0.9637 to 0.9809); the "
        "Forest-to-Sea Lake confusion of the baseline disappeared (17 errors to 0). "
        "The gains were not uniform: Pasture was the only class whose F1 fell "
        "(0.9482 to 0.9370, with precision dropping from 0.9498 to 0.9091 while "
        "recall rose from 0.9467 to 0.9667, driven by 12 Herbaceous Vegetation images "
        "predicted as Pasture), and Highway's recall fell from 0.9547 to 0.9120 even "
        "though its precision rose from 0.9109 to 0.9744 as errors moved into the "
        "Highway-to-River cell. Permanent Crop remained the weakest class for both "
        "models, and the roughly 0.01-scale per-class differences are of the same "
        "order as the seed-to-seed variation, so they describe this seed rather than "
        "a stable class ranking.",
    ),
    (
        "figure",
        (
            "Figure 3",
            "Test-Set Confusion Matrices of the Baseline and BatchNorm CNNs for Seed "
            "42 (n = 4,050)",
            "figures/figure_6b.png",
            6.2,
        ),
    ),
    (
        "body",
        "Figure 4 makes the high-confidence errors concrete using the 12 test images "
        "that the seed-42 baseline misclassified with the highest confidence. The "
        "worst case is test image 3464, a River patch that the baseline labelled "
        "Highway with confidence 1.0000; the next are River predicted as Annual Crop "
        "(0.9987), Highway predicted as River (0.9951), Permanent Crop predicted as "
        "Annual Crop (0.9942), Herbaceous Vegetation predicted as Highway (0.9931), "
        "Industrial predicted as Residential (0.9922) and River predicted as Forest "
        "(0.9904). Six of the 12 panels involve River, the class with the second "
        "lowest baseline F1. Visually, the panels pair classes that share colour and "
        "texture at 64 \u00d7 64 pixels: a narrow river channel resembles a highway or "
        "a crop line, a built-up industrial lot resembles a residential block, and "
        "permanent crop and annual crop differ mainly in subtle field patterns. The "
        "same pattern appears in the class-pair counts above. The batch-normalized "
        "model reduced the number of such confident mistakes slightly (50 errors "
        "above 0.90 confidence against 53) but did not remove them.",
    ),
    (
        "figure",
        (
            "Figure 4",
            "The 12 Most Confident Test Images Misclassified by the Baseline CNN for "
            "Seed 42",
            "figures/figure_8b.png",
            5.6,
        ),
    ),
    (
        "body",
        "In plain terms, the two models are asked to sort small satellite photographs "
        "into ten kinds of land cover, such as forest, river, highway or residential "
        "area. They learn from the same 18,900 training pictures, are adjusted using "
        "the same 4,050 validation pictures, and are finally tested on 4,050 pictures "
        "they have never seen. The baseline version places about 94 out of 100 test "
        "pictures in the right class; the version with batch normalization places "
        "about 95 out of 100, roughly 28 more correct pictures out of 4,050. In all "
        "three independent training runs the batch-normalized version was slightly "
        "more accurate, but the size of its lead moved between runs, from nearly 1 "
        "percentage point in the first two runs to about 0.1 in the third, so the "
        "honest summary is a small and consistent improvement rather than a large "
        "one. The price is about 1,000 extra numbers for the model to store and no "
        "meaningful difference in epoch time, both negligible. The main caution is "
        "behavior during training: the batch-normalized version's validation loss "
        "swung up and down late in training, and its final-epoch state was worse than "
        "the baseline's, so its best result depends on keeping the checkpoint with "
        "the lowest validation loss. Both versions also make confident mistakes on "
        "look-alike classes, such as a river that looks like a highway, which is a "
        "reminder that a high confidence score is not proof that an answer is right.",
    ),
    ("heading", "Limitations and Risks"),
    (
        "body",
        "The dataset limits what these results can mean. Each input is a "
        "64 \u00d7 64 RGB patch, so ten of EuroSAT's 13 Sentinel-2 bands (including "
        "near-infrared and short-wave infrared, which are informative for vegetation "
        "and water) are discarded; the River-Highway and Permanent Crop-Annual Crop "
        "confusions seen in Figure 4 are partly a consequence of relying on colour "
        "and coarse texture alone. The patches come from 34 European countries, and "
        "the split is random at the image level. Random cross-validation on spatially "
        "autocorrelated data is known to underestimate error on new locations, and "
        "blocked cross-validation has been recommended instead (Roberts et al., "
        "2017); the same concern applies to a random image-level split. CNNs trained "
        "on overhead imagery generalize poorly to geographic domains not represented "
        "in training (Huang et al., 2020), and spatial domain shift across geographic "
        "regions remains a major difficulty for satellite image classification, "
        "particularly for underrepresented regions (Al-Emadi et al., 2025). Because "
        "location was not held out here, the test accuracy of about 0.94 to 0.95 "
        "describes new images from the same pool of European scenes, not new regions "
        "or continents. The duplicate check also covered only byte-identical files; "
        "overlapping patches from the same acquisition or near-duplicates were not "
        "searched for.",
    ),
    (
        "body",
        "Several aspects of the evaluation limit the strength of the conclusion. All "
        "test numbers come from one fixed split of 4,050 images, and the only "
        "variability measured is across three training seeds; split-to-split "
        "variation, which affects the smaller classes with 300 to 450 test images "
        "each, is not captured. No confidence intervals or significance tests are "
        "reported, and the seed-44 accuracy difference (0.0012) is smaller than the "
        "seed standard deviation of either model, so the mean gain of 0.0069 is "
        "better described as consistent in direction than as precisely estimated. The "
        "per-class differences discussed for seed 42 are single-seed values; for "
        "example, the Pasture F1 drop of 0.011 is within the range that the three-seed "
        "spread suggests could move under a different seed or split. The test "
        "evaluation itself was done once per run on the checkpoint with the lowest "
        "validation loss; the selection on the 4,050-image validation split is "
        "standard, but it means the test score inherits a small optimistic bias from "
        "choosing among 25 epochs.",
    ),
    (
        "body",
        "The models and training setup are also deliberately simple. The baseline is "
        "a small four-block CNN trained from scratch, and both models overfit: "
        "training accuracy reached about 0.97 while validation accuracy stayed at "
        "0.94 (baseline) and 0.91 (BatchNorm at the last epoch), and no augmentation, "
        "weight decay, learning-rate schedule or early stopping was used to address "
        "this. Hyperparameters were kept at the baseline's operating point for both "
        "models, so the experiment tests batch normalization as a drop-in replacement "
        "at a learning rate of 0.001 and a 25-epoch budget, not whether it would "
        "allow a larger learning rate or fewer epochs, which is one of its claimed "
        "benefits (Ioffe & Szegedy, 2015). The BatchNorm model's validation loss was "
        "also noticeably noisier after its best epoch (final 0.2596 against its "
        "0.1477 minimum in seed 42), so the reported test accuracy of that run "
        "reflects one selected epoch, not the typical state of the model at the end "
        "of training. The epoch budget itself may also have been tight: baseline seed "
        "43 reached its lowest validation loss only at the final, 25th epoch, so that "
        "run may still have been improving when training stopped, and the comparison "
        "fixes the budget rather than letting each run train to convergence. Timing "
        "was measured on one laptop GPU and includes validation "
        "and data loading, so it indicates overhead rather than a precise efficiency "
        "comparison. Finally, the two architectures differ only on one dataset with "
        "one input size and three seeds; the results do not establish that batch "
        "normalization helps CNNs in general.",
    ),
    ("heading", "Ethical and Responsible Use"),
    (
        "body",
        "The first concern is that confident errors can cause harm when the model is "
        "used for decisions. In the seed-42 baseline, 53 of 233 mistakes were made "
        "with confidence of at least 0.90, including a River patch labelled Highway "
        "with confidence 1.0000. If such predictions were used in automated land "
        "monitoring, agricultural subsidy checks, crop insurance, flood-risk mapping "
        "or urban planning, a confident confusion between Permanent Crop and Annual "
        "Crop, or between River and Highway, could directly affect payments, permits "
        "or safety assessments. The softmax confidence of either model is not a "
        "calibrated risk score, and the 50 to 53 high-confidence errors show that a "
        "confidence threshold alone would not catch the worst mistakes. Responsible "
        "use would treat the classifier as one uncertain input, keep human review for "
        "decisions with financial or legal consequences, and report uncertainty "
        "rather than a single label.",
    ),
    (
        "body",
        "The second concern is geographic and representation bias. The data cover 34 "
        "European countries, and the images and labels follow a European land-cover "
        "scheme; regions that are underrepresented in remote sensing datasets are "
        "known to suffer larger degradation under domain shift (Al-Emadi et al., "
        "2025), and overhead-imagery models have been shown to generalize poorly to "
        "locations absent from training (Huang et al., 2020). A model trained on this "
        "dataset could therefore perform systematically worse in Africa, Oceania or "
        "other regions not represented, and because errors would track land-cover "
        "types and geographies, they could disadvantage the communities and sectors "
        "that depend on accurate mapping of those areas. Even within Europe, small "
        "classes such as Pasture (2,000 images, 300 in test) are more fragile than "
        "large ones. Any deployment should document the training geography, monitor "
        "per-class and per-region error rates on local validation data, and avoid "
        "presenting the model as universally accurate.",
    ),
    (
        "body",
        "A third concern is accountability and misuse. The labels come from an "
        "external land-cover reference rather than from field verification by the "
        "project, so the model learns that scheme's conventions (for example, how "
        "Pasture is separated from Herbaceous Vegetation) and inherits any labelling "
        "disagreements; the model should not be used to adjudicate boundary cases "
        "without expert review. Satellite land-cover classification does not identify "
        "people, but its outputs can be used to monitor settlements, enforce zoning "
        "or target enforcement at specific areas, which raises concerns about "
        "surveillance and fairness even when no personal data are used. Clear "
        "documentation of intended use, known failure modes, the checklist of error "
        "examples in Figure 4 and a path for correcting mistakes are the minimum "
        "safeguards; the model should not be described as fair or reliable outside "
        "the setting in which it was evaluated.",
    ),
    ("heading", "Future Improvements"),
    (
        "body",
        "The most direct improvement is to give the model more of the information "
        "that the RGB patch throws away. EuroSAT also distributes the full 13-band "
        "Sentinel-2 version, and adding near-infrared and short-wave infrared bands, "
        "or multi-season composites, would help separate classes that look alike in "
        "visible colour, such as River and Highway or Permanent Crop and Annual Crop. "
        "Data augmentation (rotations by 90 degrees, flips and small brightness "
        "changes) and a learning-rate schedule are inexpensive additions that would "
        "address the overfitting visible in Figure 2, and a wider epoch budget with "
        "early stopping would let the lowest-validation-loss rule be tested against a "
        "longer training horizon. With more time, batch normalization could be "
        "re-tested at a higher learning rate or with a different dropout rate, which "
        "would check whether its optimization benefit can be turned into a larger "
        "gain than the 0.7 percentage points observed here at the baseline's "
        "operating point (Ioffe & Szegedy, 2015).",
    ),
    (
        "body",
        "The evaluation could be strengthened without changing the model. Training 10 "
        "or more seeds and reporting bootstrap confidence intervals would make the "
        "accuracy comparison more precise; evaluating on repeated splits and, more "
        "importantly, on spatially blocked splits grouped by acquisition tile or "
        "country would test whether the model transfers to new places rather than "
        "only new images from the same places (Roberts et al., 2017). Testing "
        "geographic transfer directly, for example by training on a subset of "
        "countries and testing on held-out ones, would follow the benchmark approach "
        "of Huang et al. (2020) and the spatial domain-shift analysis of Al-Emadi et "
        "al. (2025). Comparing the baseline with a deeper batch-normalized network "
        "and with a pretrained backbone would show whether the small gain from batch "
        "normalization is larger in models with more capacity, and calibrated "
        "confidence methods such as temperature scaling or an abstention option "
        "would turn the error profile of Table 2 and Figure 4 into a safer decision "
        "rule. A short error-focused study of the most frequent confusions "
        "(Permanent Crop with Herbaceous Vegetation, Highway with River, Forest with "
        "Sea Lake) could also show whether those patches are genuinely ambiguous "
        "under the current label scheme.",
    ),
]


def remove_paragraph(paragraph):
    """Remove a paragraph's XML element from the document body."""
    element = paragraph._p
    element.getparent().remove(element)


def fill_single_run(paragraph, text):
    """Put ``text`` into the first run of a template paragraph and empty any extra runs."""
    if not paragraph.runs:
        paragraph.add_run(text)
        return
    paragraph.runs[0].text = text
    for extra_run in paragraph.runs[1:]:
        extra_run.text = ""


def strip_runs(paragraph_element):
    """Remove every run and other content from a copied paragraph, keeping its paragraph properties."""
    for child in list(paragraph_element):
        if child.tag != qn("w:pPr"):
            paragraph_element.remove(child)


def strip_paragraph_ids(paragraph_element):
    """Drop duplicated revision identifiers so cloned paragraphs do not share template ids."""
    for attribute in (
        "{http://schemas.microsoft.com/office/word/2010/wordml}paraId",
        "{http://schemas.microsoft.com/office/word/2010/wordml}textId",
    ):
        if attribute in paragraph_element.attrib:
            del paragraph_element.attrib[attribute]


def template_run_properties(template_element):
    """Return a copy of the first run's properties in a template paragraph, or None when it has none."""
    for run_element in template_element.findall(qn("w:r")):
        run_properties = run_element.find(qn("w:rPr"))
        if run_properties is not None:
            return deepcopy(run_properties)
    return None


def paragraph_has_page_break(paragraph):
    """Return True when a paragraph carries an explicit page break or starts on a new page."""
    for br in paragraph._p.findall(".//" + qn("w:br")):
        if br.get(qn("w:type")) == "page":
            return True
    pPr = paragraph._p.find(qn("w:pPr"))
    return pPr is not None and pPr.find(qn("w:pageBreakBefore")) is not None


def add_cloned_paragraph(anchor, template_element, segments, parent, *, drop_indent=False):
    """Insert a copy of a template paragraph after ``anchor`` and fill it with text segments.

    Each segment is a tuple ``(text, bold, italic)`` where ``bold`` and
    ``italic`` are ``True``, ``False``, or ``None`` to keep the template value.
    Paragraph and run properties are copied from the template paragraph. When
    ``drop_indent`` is True the template's first-line indent is removed (used
    for table notes, which APA sets flush left); nothing else is changed.
    Returns the inserted paragraph element so it can serve as the next anchor.
    """
    new_element = deepcopy(template_element)
    strip_runs(new_element)
    strip_paragraph_ids(new_element)
    if drop_indent:
        pPr = new_element.find(qn("w:pPr"))
        if pPr is not None:
            ind = pPr.find(qn("w:ind"))
            if ind is not None:
                pPr.remove(ind)
    run_properties = template_run_properties(template_element)
    paragraph = Paragraph(new_element, parent)
    for text, bold, italic in segments:
        run = paragraph.add_run(text)
        if run_properties is not None:
            run._r.insert(0, deepcopy(run_properties))
        if bold is not None:
            run.bold = bold
        if italic is not None:
            run.italic = italic
    anchor.addnext(new_element)
    return new_element


def add_caption(anchor, number, title, heading_template, parent):
    """Insert a caption with a bold number and an italic title (above tables and figures)."""
    new_element = deepcopy(heading_template)
    strip_runs(new_element)
    strip_paragraph_ids(new_element)
    run_properties = template_run_properties(heading_template)
    paragraph = Paragraph(new_element, parent)
    number_run = paragraph.add_run(number)
    if run_properties is not None:
        number_run._r.insert(0, deepcopy(run_properties))
    number_run.bold = True
    number_run.add_break()
    title_run = paragraph.add_run(title)
    if run_properties is not None:
        title_run._r.insert(0, deepcopy(run_properties))
    title_run.bold = False
    title_run.italic = True
    # APA 7 sets table and figure numbers and titles flush left.
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    paragraph.paragraph_format.keep_with_next = True
    anchor.addnext(new_element)
    return new_element


def add_centered_picture(document, anchor, image_path, centered_template, width_inches):
    """Insert a centered picture paragraph after ``anchor`` using the template's centered layout."""
    picture_paragraph = document.add_paragraph()
    picture_paragraph.add_run().add_picture(str(image_path), width=Inches(width_inches))
    template_paragraph_properties = centered_template.find(qn("w:pPr"))
    if template_paragraph_properties is not None:
        picture_paragraph._p.insert(0, deepcopy(template_paragraph_properties))
    picture_paragraph.paragraph_format.keep_together = True
    anchor.addnext(picture_paragraph._p)
    return picture_paragraph._p


def _set_border(parent, edge, value, size=None):
    """Append one border element (single rule or nil) to a table border container."""
    element = OxmlElement(f"w:{edge}")
    element.set(qn("w:val"), value)
    if value != "nil":
        element.set(qn("w:sz"), size or "8")
        element.set(qn("w:space"), "0")
        element.set(qn("w:color"), "auto")
    parent.append(element)


def style_table_rules(table):
    """Give a table APA-style horizontal rules: top, bottom, and one below the header row.

    No fonts, sizes, cell margins, or spacing are set; only border lines.
    """
    tblPr = table._tbl.tblPr
    borders = OxmlElement("w:tblBorders")
    for edge, value in (
        ("top", "single"),
        ("left", "nil"),
        ("bottom", "single"),
        ("right", "nil"),
        ("insideH", "nil"),
        ("insideV", "nil"),
    ):
        _set_border(borders, edge, value)
    tblPr.append(borders)
    for cell in table.rows[0].cells:
        tcPr = cell._tc.get_or_add_tcPr()
        cell_borders = OxmlElement("w:tcBorders")
        _set_border(cell_borders, "bottom", "single")
        tcPr.append(cell_borders)
    for row in table.rows:
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))


def fill_cell(cell, value, alignment):
    """Write one value (string or list of (text, bold, italic) segments) into a table cell."""
    paragraph = cell.paragraphs[0]
    paragraph.alignment = alignment
    segments = value if isinstance(value, list) else [(value, None, None)]
    for text, bold, italic in segments:
        run = paragraph.add_run(text)
        if bold is not None:
            run.bold = bold
        if italic is not None:
            run.italic = italic


def add_table_block(document, anchor, table_spec, heading_template, body_template):
    """Insert a caption, the table itself, and the table note after ``anchor``.

    Returns the note paragraph element so it can serve as the next anchor.
    APA alignment only: column headings are centered, the stub column (the
    leftmost one) is left-aligned, and the remaining data cells are centered.
    """
    number, title, columns, rows, note = table_spec
    caption = add_caption(anchor, number, title, heading_template, document)

    table = document.add_table(rows=1 + len(rows), cols=len(columns))
    caption.addnext(table._tbl)
    style_table_rules(table)
    table.autofit = False
    for column, width in zip(table.columns, TABLE_WIDTHS[number]):
        column.width = Inches(width)
        for cell in column.cells:
            cell.width = Inches(width)

    for column_index, value in enumerate(columns):
        fill_cell(table.rows[0].cells[column_index], value, WD_ALIGN_PARAGRAPH.CENTER)
    for row_index, row_values in enumerate(rows, start=1):
        for column_index, value in enumerate(row_values):
            alignment = WD_ALIGN_PARAGRAPH.LEFT if column_index == 0 else WD_ALIGN_PARAGRAPH.CENTER
            fill_cell(table.rows[row_index].cells[column_index], value, alignment)

    # Keep every table row (and its note) on the same page as the caption so a
    # table is never split across a page break.
    for row in table.rows:
        for cell in row.cells:
            for paragraph in cell.paragraphs:
                paragraph.paragraph_format.keep_with_next = True

    note_paragraph = add_cloned_paragraph(
        table._tbl, body_template, note, document, drop_indent=True
    )
    # Keep the note itself unsplit so the table and its complete note share a page.
    Paragraph(note_paragraph, document).paragraph_format.keep_together = True
    return note_paragraph


def check_structure_before_build():
    """Fail early if the content plan does not match the project contract."""
    template_digest = sha256(TEMPLATE_PATH.read_bytes()).hexdigest()
    if template_digest != EXPECTED_TEMPLATE_SHA256:
        raise RuntimeError(
            "The APA template has changed; expected SHA-256 "
            f"{EXPECTED_TEMPLATE_SHA256}, found {template_digest}."
        )

    headings = [payload for block_type, payload in BODY_BLOCKS if block_type == "heading"]
    if headings != EXPECTED_HEADINGS:
        raise RuntimeError(f"Report headings do not match the required order: {headings}")

    table_count = sum(1 for block_type, _ in BODY_BLOCKS if block_type == "table")
    figure_count = sum(1 for block_type, _ in BODY_BLOCKS if block_type == "figure")
    if (table_count, figure_count) != (2, 4):
        raise RuntimeError(
            f"Expected 2 tables and 4 figures, found {table_count} tables and {figure_count} figures."
        )

    reference_keys = [key for key, _ in REFERENCE_CITATIONS]
    if len(REFERENCES) != len(reference_keys):
        raise RuntimeError(
            f"{len(REFERENCES)} reference entries but {len(reference_keys)} citation keys."
        )
    for segments, key in zip(REFERENCES, reference_keys):
        if not segments[0][0].startswith(key):
            raise RuntimeError(f"Reference entry does not start with its key {key!r}: {segments[0][0][:40]!r}")

    figure_titles = [
        f"Figure {index}"
        for index, (block_type, payload) in enumerate(
            (block for block in BODY_BLOCKS if block[0] == "figure"), start=1
        )
    ]
    if figure_titles != [f"Figure {n}" for n in range(1, 5)]:
        raise RuntimeError(f"Figure captions are not numbered 1-4 in order: {figure_titles}")
    for block_type, payload in BODY_BLOCKS:
        if block_type == "figure":
            image_path = REPO_ROOT / payload[2]
            if not image_path.is_file():
                raise RuntimeError(f"Figure image not found: {image_path}")


def build_report():
    """Fill the APA template and save the completed report to report/module_summary.docx."""
    check_structure_before_build()

    document = Document(str(TEMPLATE_PATH))
    paragraphs = list(document.paragraphs)

    # The two breaks that separate the title page, body, and references must
    # survive deletion, so confirm where they live before touching anything.
    if not paragraph_has_page_break(paragraphs[TITLE_PAGE_BREAK_INDEX]):
        raise RuntimeError("Expected a page break paragraph after the title page.")
    if not paragraph_has_page_break(paragraphs[REFERENCE_PAGE_BREAK_INDEX]):
        raise RuntimeError("Expected a page break paragraph before the References heading.")
    if any(paragraph_has_page_break(paragraphs[i]) for i in REMOVED_PLACEHOLDER_INDICES):
        raise RuntimeError("A placeholder scheduled for removal contains a page break.")

    # Title page and repeated body title, written into the template's own runs.
    fill_single_run(paragraphs[TITLE_INDEX], TITLE)
    fill_single_run(paragraphs[AUTHOR_INDEX], AUTHOR)
    fill_single_run(paragraphs[INSTITUTION_INDEX], INSTITUTION)
    fill_single_run(paragraphs[COURSE_INDEX], COURSE)
    fill_single_run(paragraphs[INSTRUCTOR_INDEX], INSTRUCTOR)
    fill_single_run(paragraphs[DUE_DATE_INDEX], BUILD_DATE)
    fill_single_run(paragraphs[REPEATED_TITLE_INDEX], TITLE)

    # Copy the template paragraph properties before removing the sample paragraphs.
    body_template = deepcopy(paragraphs[BODY_SAMPLE_INDEX]._p)
    heading_template = deepcopy(paragraphs[HEADING_SAMPLE_INDEX]._p)
    centered_template = deepcopy(paragraphs[REPEATED_TITLE_INDEX]._p)
    reference_template = deepcopy(paragraphs[REFERENCE_SAMPLE_INDEX]._p)

    for index in REMOVED_PLACEHOLDER_INDICES:
        remove_paragraph(paragraphs[index])

    # Insert the report body after the repeated title on the first body page.
    anchor = paragraphs[REPEATED_TITLE_INDEX]._p
    for block_type, payload in BODY_BLOCKS:
        if block_type == "heading":
            anchor = add_cloned_paragraph(anchor, heading_template, [(payload, None, None)], document)
            Paragraph(anchor, document).paragraph_format.keep_with_next = True
        elif block_type == "body":
            anchor = add_cloned_paragraph(anchor, body_template, [(payload, None, None)], document)
        elif block_type == "table":
            anchor = add_table_block(document, anchor, TABLES[payload], heading_template, body_template)
        elif block_type == "figure":
            number, figure_title, image_path, width_inches = payload
            anchor = add_caption(anchor, number, figure_title, heading_template, document)
            anchor = add_centered_picture(
                document, anchor, REPO_ROOT / image_path, centered_template, width_inches
            )
        else:
            raise ValueError(f"Unknown block type: {block_type}")

    # Insert the References entries after the template's "References" heading.
    reference_anchor = paragraphs[REFERENCE_HEADING_INDEX]._p
    for segments in REFERENCES:
        reference_anchor = add_cloned_paragraph(reference_anchor, reference_template, segments, document)

    # The template ends with an empty reference-style paragraph. Once the
    # reference list reaches the bottom of the page, that blank paragraph can
    # spill onto a blank extra page, so drop trailing empty paragraphs.
    for paragraph in reversed(document.paragraphs):
        if paragraph.text.strip():
            break
        remove_paragraph(paragraph)

    # Guard against template placeholders leaking into the finished report.
    full_text = "\n".join(paragraph.text for paragraph in document.paragraphs)
    table_text = "\n".join(
        cell.text for table in document.tables for row in table.rows for cell in row.cells
    )
    leftover = [token for token in FORBIDDEN_PLACEHOLDERS if token in full_text or token in table_text]
    if leftover:
        raise RuntimeError(f"Template placeholders still present: {leftover}")

    # Split the finished report into body text (before the References heading)
    # and the reference list, then guard the citation skeleton in both directions.
    all_paragraphs = list(document.paragraphs)
    reference_heading_positions = [
        index for index, paragraph in enumerate(all_paragraphs) if paragraph.text.strip() == "References"
    ]
    if len(reference_heading_positions) != 1:
        raise RuntimeError(f"Expected one References heading, found {len(reference_heading_positions)}.")
    reference_heading_position = reference_heading_positions[0]
    # The report body starts after the repeated title that follows the title page.
    title_positions = [
        index for index, paragraph in enumerate(all_paragraphs) if paragraph.text == TITLE
    ]
    if len(title_positions) != 2:
        raise RuntimeError(f"Expected the title twice (title page and body), found {len(title_positions)}.")
    body_paragraph_texts = [
        paragraph.text
        for paragraph in all_paragraphs[title_positions[1] + 1 : reference_heading_position]
    ]
    body_text = "\n".join(body_paragraph_texts) + "\n" + table_text

    # Direction 1: every verified reference must be cited in the body.
    for key, in_text_forms in REFERENCE_CITATIONS:
        if not any(form in body_text for form in in_text_forms):
            raise RuntimeError(f"Reference entry is never cited in the report body: {key}")

    # Direction 2: every author-year citation in the body must belong to a known
    # reference. Mask all known in-text forms, then look for leftover citation
    # markers (years or "et al.") that would point at an unlisted source.
    masked = body_text
    for _, in_text_forms in REFERENCE_CITATIONS:
        for form in in_text_forms:
            masked = masked.replace(form, " ")
    if "et al" in masked:
        raise RuntimeError("Found 'et al.' in the report body outside a verified citation.")
    # A year token must not be part of a decimal number such as the SD 0.2024.
    stray_years = re.findall(r"(?<![\d.])(?:19|20)\d{2}\b", masked)
    if stray_years:
        raise RuntimeError(f"Found year-like tokens outside verified citations: {stray_years}")
    if "&" in masked:
        raise RuntimeError("Found an ampersand outside a verified parenthetical citation.")
    narrative_forms = ("Al-Emadi et al. (2025)", "Huang et al. (2020)", "Ioffe and Szegedy (2015)",
                       "Kingma and Ba (2015)")
    if any(form in body_text for form in narrative_forms):
        pass  # narrative forms are listed in REFERENCE_CITATIONS and were masked above.

    # Check the headings survived in the right order and References is last.
    heading_texts = [paragraph.text for paragraph in all_paragraphs[:reference_heading_position]]
    positions = []
    for heading in EXPECTED_HEADINGS:
        matches = [index for index, text in enumerate(heading_texts) if text == heading]
        if len(matches) != 1:
            raise RuntimeError(f"Expected exactly one {heading!r} heading, found {len(matches)}.")
        positions.append(matches[0])
    if positions != sorted(positions):
        raise RuntimeError(f"Report headings are out of order: {list(zip(EXPECTED_HEADINGS, positions))}")
    if len(document.tables) != 2:
        raise RuntimeError(f"Expected 2 tables in the report, found {len(document.tables)}.")
    if len(document.inline_shapes) != 4:
        raise RuntimeError(f"Expected 4 figures in the report, found {len(document.inline_shapes)}.")

    document.core_properties.title = TITLE
    document.core_properties.author = AUTHOR
    document.save(str(OUTPUT_PATH))
    print(
        f"Wrote {OUTPUT_PATH} with {len(document.tables)} tables, "
        f"{len(document.inline_shapes)} figures and {len(REFERENCES)} references"
    )


if __name__ == "__main__":
    build_report()
