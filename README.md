# Fiber bundle segmentation tool

Automatically segments tracer-labeled fiber bundles in dark-field histology slides (`.jp2`).
Several trained models are available (nnU-Net, DINOv3, synthetic-data UNet, UNet, pretrained UNet).
Each slide gets a black-and-white mask where the fiber bundles are white and, optionally, a
Neurolucida `.ASC` file with the bundle contours and the tissue outline.

> **Lab members (Martinos filesystem):** nothing to install. Use `segment.sh` and follow
> [USER_GUIDE.md](USER_GUIDE.md).
>
> **Your own Linux computer, never used conda?** Follow the step-by-step [INSTALL.md](INSTALL.md).

## 1. Install

You need Linux, an NVIDIA GPU (recommended; CPU works but is slow), ~16 GB of free RAM, and
[conda](https://conda-forge.org/download/) (Miniforge or Anaconda).

```bash
cd segmentation_tool
conda env create -f environment.yml     # once; creates the `fiberseg` environment
conda activate fiberseg                 # every time you open a new terminal
```

Step-by-step instructions, including installing conda and troubleshooting: [INSTALL.md](INSTALL.md).

## 2. Get the model weights

The trained weights are **not public yet**. If you received this folder from us, they are
already in `weights/`. Otherwise ask the authors for them (see Contact) and put them in a folder
named `weights/` next to `segment.py`, laid out like this. You only need the models you want to
use:

```
weights/
├── unet/                 best_fold_1-*.ckpt ... best_fold_5-*.ckpt
├── unet_pretrained/      best_fold_1-*.ckpt ... best_fold_5-*.ckpt
├── synthetic/            best*.ckpt
├── nnunet/Dataset301_FiberBundle/nnUNetTrainer__nnUNetPlans__2d/
│                         plans.json, dataset.json, fold_0 ... fold_4/checkpoint_final.pth
└── dino/                 fold0.ckpt ... fold4.ckpt
```

If the weights are somewhere else, add `--weights_dir /path/to/weights` to the command, or set
it once with `export SEGMENTATION_WEIGHTS_DIR=/path/to/weights`.

## 3. Run

```bash
conda activate fiberseg

# every .jp2 in a folder
python segment.py --input /path/to/slides/ --output_dir /path/to/results/ --model synthetic

# one slide, or several files/folders
python segment.py --input slide_a.jp2 slide_b.jp2 --output_dir /path/to/results/ --model nnunet
```

For a long run that keeps going after you close the terminal (progress goes to the log file):

```bash
nohup python -u segment.py --input /path/to/slides/ --output_dir /path/to/results/ --model unet \
    > /path/to/results_log.txt 2>&1 &
tail -f /path/to/results_log.txt        # watch progress (Ctrl+C stops watching, not the run)
```

Masks that already exist are skipped, so rerunning the same command resumes an interrupted run.
`python segment.py --help` lists all options.

## Models

| `--model`         | What it is                                                                 | Trained on | Time per large slide (GPU) |
|-------------------|----------------------------------------------------------------------------|------------|--------------------------|
| `nnunet`          | nnU-Net 2D, all bundle densities (ensemble of 5 folds). Usually more conservative. | Dataset301 | ~1 min |
| `dino`            | DINOv3 foundation-model encoder + UNet decoder, topology-aware training (ensemble of 5 models). Usually predicts more bundle, but also more false positives. | Dataset301 | ~7 min |
| `synthetic`       | Syntract: UNet trained on tractography-based synthetic + real data (MICCAI 2026). Usually predicts more bundle, but also more false positives. | Synthetic images + one brain only (MF191) | ~3 min |
| `unet`            | UNet (ensemble of 5 models)                                                | Dataset301 | ~7 min                   |
| `unet_pretrained` | Same, but first pretrained on unlabeled histology (ensemble of 5 models)   | Unlabeled slides (pretraining), then Dataset301 | ~7 min |

### Training and validation data

| | `nnunet`, `dino`, `unet`, `unet_pretrained` (Dataset301) | `synthetic` (Syntract) |
|---|---|---|
| **Annotated training sections** | MR256 1–32, MF191 1–16, MN115 17–27 (59 sections) | MF191 1–30 (whole brain) |
| **Other training data** | `unet_pretrained` only: unlabeled LINC slides (pretraining) | Synthetic images from MF278 tractography (70% of each batch) |
| **Validation** | 5-fold cross-validation over the 59 sections (~12 per fold, the 3 brains mixed) | MR256: 27 sections (1–32 except 5, 10, 15, 20, 26) |

Section numbers are the section index within each brain. All annotations are the LINC dense, moderate
and light bundle masks merged into one "bundle" label, at OME-Zarr level 4 (~7 µm/px).

Details:
- **Folds:** each of the 5 models of an ensemble is trained on ~47 of the 59 sections and validated on
  the other ~12; the tool averages all 5. Each method made its own random split: nnU-Net its
  `splits_final.json`, the UNets scikit-learn `KFold` (shuffled, seed 42), DINO its own `make_folds` (seed 0).
- `dino` read the same sections directly from the LINC OME-Zarrs (`MR256v3:1-32;MN115v3:17-27;MF191:1-16`),
  so its labels may include annotation edits made after Dataset301 was built (2025-03).
- `unet_pretrained` was first pretrained without labels (image reconstruction) on the LINC OME-Zarr
  stacks in `/space/aspasia/2/users/linc/000003/rawdata/` (the first 15 subject folders for training,
  the rest for validation). The exact list of brains wasn't recorded, and LINC has grown since then.
- `synthetic` is a single model (no folds). Its real data are `Dataset503_WholeMF191` (30% of each
  batch) and its validation set `Dataset502_ValidationShot` (real data only). The synthetic images are
  rendered on the fly by Syntract from 95 MF278 tractography bundles (`.trk`) registered to the MF278 blockface.

It's worth trying more than one model on a few slides and comparing the results by eye: `run_test.py`
does this for you (see "Compare the models / check the masks by eye" below).

## Compare the models / check the masks by eye

```bash
# all 5 models on one section -> NAME_model_comparison.png
python run_test.py --input /path/to/slide.jp2 --output_dir /path/to/test/

# outlines of one model's masks on the slides -> NAME_<model>_overlay.png (after segment.py)
python overlay.py --input /path/to/slides/ --output_dir /path/to/results/ --model nnunet
```

`run_test.py` runs `segment.py` with each model (in the order of the table above) and saves the masks
plus `NAME_model_comparison.png`: the slide alone and one panel per model, ~1500 px each. It takes
the time of all 5 models together (~25 min per large slide; add `--no_mirroring` for a faster first
look). Other options are passed on to `segment.py`. `overlay.py` takes the same `--input`,
`--output_dir` and `--model` as the `segment.py` run and saves `NAME_<model>_overlay.png` (~2500 px)
next to each mask. In both, the masks are drawn as **cyan outlines** (not filled, so the tissue inside
stays visible) on the slide, which is shown at ~14 µm/px and brightened, since dark-field slides
are very dark at this size.

## Output

For each slide `NAME.jp2`, the tool writes `NAME_<model>_mask.png` to `--output_dir`:
a black-and-white image where **white (255) = fiber bundle**, **black (0) = background**.

**Resolution:** masks are **16x smaller** than the original jp2 in each direction (≈7.0 µm per
pixel for 0.44 µm/px scans). This is the resolution the models work at. To map a mask pixel
`(row, col)` back to the full-resolution slide, multiply both coordinates by 16. The mask matches
level 4 of an OME-Zarr pyramid of the slide.

**Neurolucida ASCII (`--ascii`):** also writes `NAME_<model>.ASC`, a Neurolucida V3 text file
to open on top of the original slide as a starting point for manual annotation. It contains:
- `"fibers"` (red): one closed contour per detected bundle (and per hole in a bundle);
- `"outline"` (green): the tissue outline, found automatically from the slide image.

Coordinates are in **micrometres** by default (`--ascii_units um`), Neurolucida's unit, so the
contours have the same size as ones drawn by hand in Neurolucida. The pixel size is read from each
jp2's own metadata (`xmp:PixelWidth`, 0.4397 µm for the MF275 scans; 0.44 µm with a warning if
missing). The origin is the image's top-left corner and y points up, so the slide lies at negative
y: a mask pixel `(row, col)` has its centre at `x = (col + 0.5) * 16 * pixel_size`,
`y = -(row + 0.5) * 16 * pixel_size`. (Checked on MF275 s22 against a partial outline traced by
hand in Neurolucida: same scale to within 1%; the two files differ only by a shift, since the
hand-traced one used an origin set in Neurolucida.)

For pixel coordinates (e.g. for IMOD), use `--ascii_units level4` (pixels of the mask, like the
PNG; `x` = column, `y` = `height - 1 - row`, as in `1-zarr2ascii.py`) or `--ascii_units level0`
(pixels of the original full-resolution jp2; each mask pixel maps to the centre of the 16x16 block
of original pixels it covers, and y is flipped with the full height from the jp2 header). These
are saved as `NAME_<model>_level4.ASC` / `NAME_<model>_level0.ASC`. In every case the contours are
traced on the mask, so they have its detail (~7 µm), only the units differ. `z` is 0 (one 2D file
per slide). If the mask PNG already
exists, `--ascii` only creates the missing `.ASC` (the slide is decoded again for the outline,
but not re-segmented).

## Useful options

| Option | Default | Meaning |
|---|---|---|
| `--threshold` | 0.5 (dino: 0.2) | Lower → more (and less certain) bundle pixels; higher → fewer. |
| `--min_size` | 200 (unet models and dino), 800 (synthetic), 0 (nnunet) | Removes detections smaller than this many mask pixels (1 pixel ≈ 49 µm²). |
| `--no_mirroring` | off | Faster, slightly less accurate. Good for a quick first look. Not used by `dino`. |
| `--ascii` | off | Also write a Neurolucida `.ASC` file per slide (see Output). |
| `--ascii_units` | um | `.ASC` coordinates in micrometres (`um`, for Neurolucida), or in pixels of the mask (`level4`) or of the original full-resolution jp2 (`level0`). |
| `--overwrite` | off | Recompute masks (and `.ASC` files) that already exist (e.g. after changing `--threshold`). |
| `--weights_dir` | `./weights` | Where the model weights are (see section 2). |
| `--device` | `cuda` if available | e.g. `cuda:1` for a second GPU, `cpu` without a GPU. |
| `--reduce` | 4 | Decode at 1/2^reduce resolution. Leave at 4 for scans at 0.44 µm/px. |

## Troubleshooting

- **`FAILED: ... could not decode jp2 (file truncated or corrupt?)`**: the file can't be read,
  usually because it was cut off during copying. The rest of the batch still runs, and the failed
  files are listed at the end.
- **`ERROR: Model '...': checkpoint not found: ...`**: that model's weights aren't in the weights
  folder (section 2), or `--weights_dir` points to the wrong place.
- **`Killed`, or the machine becomes very slow**: not enough RAM. Decoding a large slide uses
  ~14 GB.
- **Empty mask**: this can be correct (no labeled bundles in that section, e.g. sections far from
  the injection), but check the slide by eye.

## Contact

Kyriaki-Margarita Bintsi

---

## For lab members (Martinos filesystem)

`segment.sh` (and `run_test.sh`, `overlay.sh` for the scripts above) runs the tool with the lab's shared conda envs and `models_lab.json`, which points
to the original checkpoint locations (`Unets_and_MAEs/`, `data_synthesis/`, `nnunet_segmentation/`, nothing
copied). For `nnunet`, the `"python"` key in `models_lab.json` makes `segment.py` restart itself
with the shared `nnUNet` env's python, since nnunetv2 isn't installed in the `lightning` env. The
jp2 decoder path is passed on in `OPJ_DECOMPRESS`. Step-by-step instructions: [USER_GUIDE.md](USER_GUIDE.md).

## For developers

- `segment.py`: CLI and inference: jp2 decoding (OpenJPEG `opj_decompress`, reduced
  resolution), Z-score normalization with the training statistics, 1024px sliding window with
  Gaussian blending, mirroring TTA and ensembling, then thresholding and small-component removal.
  The UNet inference logic follows `data_synthesis/synthetic-tracer-histology-segmentation/predict.py`. It was checked to give
  a pixel-identical mask on `imagesTs_MR243fixed/bundle_001_0000.png`.
- `unet.py`: inference-only copy of `FlexibleUNet` from `data_synthesis/synthetic-tracer-histology-segmentation/model.py`.
  Checkpoints are loaded strictly (only the loss's `criterion.*` buffer is dropped).
- `dinov3_unet.py`: **generated** verbatim copy of the DINOv3 model and its inference from
  [topology-aware-fiber-bundle-segmentation](https://github.com/jromero158486/topology-aware-fiber-bundle-segmentation)
  (commit ae53b76; `model.py`, `predict.py`, `utils.py`, `datamodules/datasets.py`; MIT license).
  The tool calls that repo's `predict()`. For the original frozen-fusion Lightning checkpoints
  (`foldN.ckpt`), that means ImageNet normalization, Gaussian-weighted logit blending (stride
  0.25), no mirroring, `prob > 0.20`, and 4-connected components of at least 200 pixels kept. With
  all 5 folds of `dinov3_frozen_bce_topograph_5fold`, it gives identical probabilities and masks to
  that repo's `predict.py` (MN121 s01). **Differences:** (1) `predict()` is called without the
  annotated brain `Outline` (new slides have none), so the whole slide is processed, as the
  original does when no Outline is given; (2) the DINOv3 encoder is built from the bundled
  `dinov3_vitb16_config/config.json` instead of downloading the gated `facebook/dinov3-vitb16-pretrain-lvd1689m`
  from Hugging Face. The checkpoints contain every encoder weight (loaded strictly), so the result
  is identical (checked: same weights, max probability difference 0). That config was rebuilt
  from the published ViT-B/16 settings, and strict loading confirms everything that has weights.
  **Still to confirm:** the three settings without weights (`rope_theta` 100, `layer_norm_eps`
  1e-5, `hidden_act` gelu) against the official `config.json`.
- `nnunet_model.py`: nnU-Net v2 inference on the in-memory slide via
  `nnUNetPredictor.predict_single_npy_array`. No PNGs or other input files are written. All
  preprocessing (crop to non-zero, per-image Z-score), sliding window, mirroring and fold
  ensembling is nnU-Net's own code, with the `nnUNetv2_predict` defaults (`checkpoint_final.pth`,
  step 0.5). Dataset301's saved postprocessing is empty (`postprocessing.pkl` = `([], [])`), so
  none is applied, and `min_size` defaults to 0. Checked against the stored
  `nnUNet_prediction/Dataset301_FiberBundle/MR243` predictions (bundle_005: 9 of 8.5M pixels
  differ, GPU numerical noise), and a black border around the input gives identical
  probabilities, so the uncropped jp2 can be fed directly.
- `ascii_export.py`: the `--ascii` export. Contour extraction and the ASC format follow
  `1-zarr2ascii.py`, and the tissue outline follows `histo_mask.py` (grayscale slide downsampled
  8x, contrast enhancement, Otsu, the 1–2 largest contours filled, upsampled, then the script's
  erode/dilate sequence), both from `/autofs/space/aglaea_001/users/projects/ascii-convert/chiara/`.
  Its cv2 calls are replaced by numpy/scipy, so it also runs in the nnU-Net env (checked to give
  identical masks to cv2). Changes from the scripts: (0) coordinates are in µm (or, with `--ascii_units`,
  mask or full-resolution pixels) instead of `1-zarr2ascii.py`'s `0.0105 * 2**level` units (same orientation and file format); (1) masks are
  zero-padded before contouring, so
  objects touching the image edge still give closed contours; (2) `histo_mask.py`'s contrast step
  wrapped around in uint8 (`+ 140`, `* 255`), so grey values ~100-116, e.g. around the bright
  injection site, were cut out of the tissue; it is clipped instead; (3) outline pieces smaller
  than 10% of the largest (specks broken off by the final erosions) are dropped and holes filled,
  so each section gets one outline (two if the hemispheres are separate).
- `overlay.py` / `run_test.py`: the PNGs for checking masks by eye. The slide is decoded at
  `--reduce` + 1 (half the masks' resolution; faster and enough for display), scaled so its 99.9th
  percentile is white, and the masks' outlines are matplotlib contours of the full-resolution mask.
  `run_test.py` runs `segment.py` once per model in a subprocess (so the nnU-Net env switch still
  works) and passes unknown options on to it.
- `models.json` (portable, paths relative to `--weights_dir`) and `models_lab.json` (lab,
  absolute paths): model registries. Each checkpoint glob pattern must match exactly one file.
  Per-model `threshold` and `min_size` are the defaults for `--threshold` and `--min_size`. The
  registry used by default is `models.json`, or the file named in the `SEGMENTATION_MODELS_FILE`
  environment variable (set by `segment.sh`).

**DINO model files.** The `dino` entry needs only `"checkpoints"`: one checkpoint per fold. These
can be the original Lightning checkpoints (`fold0.ckpt` … `fold4.ckpt` of
`dinov3_frozen_bce_topograph_5fold`) or `best.pt` files from `train.py`. The lab config points to
the student's repo in place. No Hugging Face account or backbone download is needed (see
`dinov3_unet.py` above).

**Updating the DINO code** after changes in the student's repo: run
`python update_dinov3_unet.py`. It regenerates `dinov3_unet.py` by copying her classes and
functions verbatim. Don't edit `dinov3_unet.py` by hand. Afterwards, re-check that the tool still
matches her `predict.py` exactly.

**Adding another model:** add an entry to `models.json` (and `models_lab.json`). A model with the
same `FlexibleUNet` architecture only needs the entry. A different architecture needs a new
`"architecture"` value, plus loading and inference code for it in `segment.py` (see how
`dinov3_unet` is handled).
