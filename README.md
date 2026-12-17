# Fiber bundle segmentation tool

Automatically segments tracer-labeled fiber bundles in dark-field histology slides (`.jp2`).
You give it one or more slide images. For each slide, it gives back a black-and-white image (a
**mask**) where the fiber bundles are white and, if you ask for it, a Neurolucida `.ASC` file with
the bundle contours and the tissue outline. Five trained models are available: nnU-Net, DINOv3,
a synthetic-data UNet ("Syntract"), a UNet and a pretrained UNet.

> **New to Linux, conda or the command line?** Follow the step-by-step [INSTALL.md](INSTALL.md)
> first. It covers everything from installing conda to segmenting your first slide.

## Contents

- [Quick start](#quick-start)
- [1. Installation](#1-installation)
- [2. Download the model weights](#2-download-the-model-weights)
- [3. Running the tool](#3-running-the-tool)
- [4. Which model?](#4-which-model)
- [5. Long runs: keep going after you close the terminal](#5-long-runs-keep-going-after-you-close-the-terminal)
- [6. Understanding the results](#6-understanding-the-results)
- [7. Check the masks by eye](#7-check-the-masks-by-eye)
- [8. Options](#8-options)
- [9. Troubleshooting](#9-troubleshooting)
- [10. Updating](#10-updating)
- [Models and citations](#models-and-citations)
- [Authors and contact](#authors-and-contact)
- [License](#license)
- [For developers](#for-developers)

---

## Quick start

```bash
git clone https://github.com/lincbrain/tracer-fiberseg.git
cd tracer-fiberseg
conda env create -f environment.yml          # once
conda activate fiberseg                      # in every new terminal

# weights of the model(s) you want (here: synthetic; see section 2)
hf download lincbrain/tracer-fiberseg --include "synthetic/*" --local-dir weights

# every .jp2 in a folder; add --ascii for Neurolucida files
python segment.py --input /path/to/slides --output_dir /path/to/results --model synthetic

# try all 5 models on one slide -> NAME_model_comparison.png (to choose a model)
python run_test.py --input /path/to/slide.jp2 --output_dir /path/to/test

# masks outlined on the slides -> NAME_<model>_overlay.png (after a segmentation run)
python overlay.py --input /path/to/slides --output_dir /path/to/results --model synthetic

python segment.py --help                     # all options
```

---

## 1. Installation

**You need:**

| | |
|---|---|
| Computer | Linux, 64-bit (`uname -m` prints `x86_64`) |
| Graphics card | An **NVIDIA GPU** is strongly recommended (`nvidia-smi` shows it; driver 525 or newer). Without one the tool runs on the CPU, which is much slower (up to ~30 min per large slide instead of 1–7 min). |
| Memory (RAM) | At least **16 GB free** while it runs. Decoding a large slide uses ~14 GB. |
| Disk space | ~10 GB for the software, plus 0.2–1.8 GB per model's weights (5.4 GB for all five) |
| Software | `git` and [conda](https://conda-forge.org/download/) (Miniforge recommended, or Anaconda) |

**Install** (once):

```bash
git clone https://github.com/lincbrain/tracer-fiberseg.git
cd tracer-fiberseg
conda env create -f environment.yml     # creates the `fiberseg` environment (~4 GB download, 10–30 min)
```

Then, **in every new terminal**, activate the environment before running the tool:

```bash
conda activate fiberseg
```

Check that the GPU is found: `python -c "import torch; print('GPU available:', torch.cuda.is_available())"`.
Step-by-step instructions, including installing conda and git, and installation troubleshooting:
[INSTALL.md](INSTALL.md).

---

## 2. Download the model weights

The trained weights are on Hugging Face:
**[huggingface.co/lincbrain/tracer-fiberseg](https://huggingface.co/lincbrain/tracer-fiberseg)**.
Download them into a folder named `weights/` inside the repository folder. You only need the models
you want to use. With the `fiberseg` environment active, from the repository folder:

```bash
# one model (replace synthetic with nnunet, dino, unet or unet_pretrained)
hf download lincbrain/tracer-fiberseg --include "synthetic/*" --local-dir weights

# several models: repeat --include
hf download lincbrain/tracer-fiberseg --include "nnunet/*" --include "dino/*" --local-dir weights

# all five models (5.4 GB)
hf download lincbrain/tracer-fiberseg --local-dir weights
```

| Model | Download size |
|---|---|
| `synthetic` | 0.2 GB |
| `nnunet`, `unet`, `unet_pretrained` | 1.2 GB each |
| `dino` | 1.8 GB |

If a download is interrupted, run the same command again: finished files are skipped. Afterwards,
`weights/` looks like this:

```
weights/
├── unet/                 best_fold_1-*.ckpt ... best_fold_5-*.ckpt
├── unet_pretrained/      best_fold_1-*.ckpt ... best_fold_5-*.ckpt
├── synthetic/            best*.ckpt
├── nnunet/Dataset301_FiberBundle/nnUNetTrainer__nnUNetPlans__2d/
│                         plans.json, dataset.json, fold_0 ... fold_4/checkpoint_final.pth
└── dino/                 fold0.ckpt ... fold4.ckpt
```

**Weights somewhere else** (e.g. a shared disk): add `--weights_dir /path/to/weights` to the
commands, or set it once with `export SEGMENTATION_WEIGHTS_DIR=/path/to/weights`.

---

## 3. Running the tool

With the environment active (`conda activate fiberseg`), from the repository folder:

```bash
python segment.py \
    --input       WHAT_TO_SEGMENT \
    --output_dir  WHERE_TO_SAVE_RESULTS \
    --model       WHICH_MODEL
```

The `\` at the end of a line continues the command on the next one; you can also type it all on one
line. To run it from another folder, give the full path to the script, e.g.
`python ~/tracer-fiberseg/segment.py ...`.

| Part | What to write | Example |
|---|---|---|
| `--input` | A **folder** of `.jp2` slides (segments all of them), **one `.jp2` file**, or several of either separated by spaces | `/data/MN121/slides` |
| `--output_dir` | A folder for the results. It is created if it doesn't exist. Use a different folder per subject/model to keep things tidy | `/data/results/MN121_synthetic` |
| `--model` | One of `nnunet`, `dino`, `synthetic`, `unet`, `unet_pretrained` (see section 4) | `synthetic` |

**A whole subject (every slide in the folder):**
```bash
python segment.py --input /data/MN121/slides --output_dir /data/results/MN121_synthetic --model synthetic
```

**A single slide:**
```bash
python segment.py --input /data/MN121/slides/mn121FR_c06_s22nDF.jp2 \
    --output_dir /data/results/MN121_synthetic --model synthetic
```

**A few chosen slides:**
```bash
python segment.py --input /data/slides/slide_10.jp2 /data/slides/slide_20.jp2 /data/slides/slide_30.jp2 \
    --output_dir /data/results/test --model unet
```

> **Tips**
> - If a path contains spaces, put it in quotes: `--input "/path/with spaces/slides"`.
> - To stop a run, press `Ctrl+C`. Masks that were already saved are kept.
> - Masks that already exist are skipped, so rerunning the same command resumes an interrupted run.
> - `python segment.py --help` lists all options (section 8).

What you see while it runs:

```
Model 'synthetic': ...                        <- the model you chose
[3/45] mn121FR_c06_s03nDF.jp2                 <- slide 3 of 45
  image 6410x7245: 598 windows x 1 model(s)
    300/598 windows (7s)                      <- progress within the slide
  saved .../mn121FR_c06_s03nDF_synthetic_mask.png (28s)
...
Done: 45/45 slides processed.
```

---

## 4. Which model?

| `--model` | What it is | Trained on | Time per large slide (GPU) |
|---|---|---|---|
| `nnunet` | nnU-Net 2D, a widely used self-configuring segmentation method (ensemble of 5 folds). **Usually more conservative.** | Dataset301 | ~1 min |
| `dino` | DINOv3 foundation-model encoder + UNet decoder, with topology-aware training that favors connected bundles (ensemble of 5 models). **Usually finds more bundle, but also more false detections.** | Dataset301 | ~7 min |
| `synthetic` | "Syntract": UNet trained on tractography-based synthetic images plus the annotated slides of **one brain only (MF191)** (MICCAI 2026). **Usually finds more bundle, but also more false detections.** | Synthetic images + MF191 | ~3 min |
| `unet` | A standard UNet (ensemble of 5 models) | Dataset301 | ~7 min |
| `unet_pretrained` | Like `unet`, but first pretrained on many unlabeled slides (ensemble of 5 models) | Unlabeled slides (pretraining), then Dataset301 | ~7 min |

The models make different trade-offs, and no single one is best on every brain. A good approach:

1. Pick 1–3 representative slides and run **all 5 models** on them with `run_test.py` (section 4b).
2. Look at the comparison picture(s) and choose the model that works best for your subject.
3. Run that model on the whole subject (sections 3 and 5), and check the results with `overlay.py`
   (section 7).

### 4a. Training and validation data

| | `nnunet`, `dino`, `unet`, `unet_pretrained` (Dataset301) | `synthetic` (Syntract) |
|---|---|---|
| **Annotated training sections** | 59 sections from 3 brains: **MR256** 1–32 (whole brain), **MF191** 1–16 (front half), **MN115** 17–27 (back half) | **MF191** 1–30 (whole brain) only |
| **Other training data** | `unet_pretrained` only: unlabeled LINC slides (pretraining, no annotations) | Synthetic images from **MF278** tractography (70% of each batch) |
| **Validation** | 5-fold cross-validation over the 59 sections (~12 per fold, the 3 brains mixed), then the 5 models are combined | **MR256**: 27 sections (1–32 except 5, 10, 15, 20, 26) |

Section numbers are the section index within each brain. All annotations are the LINC dense,
moderate and light bundle masks merged into one "bundle" label, at OME-Zarr level 4 (~7 µm/px).

Details:
- **Folds:** each of the 5 models of an ensemble is trained on ~47 of the 59 sections and validated
  on the other ~12; the tool averages all 5. Each method made its own random split: nnU-Net its
  `splits_final.json`, the UNets scikit-learn `KFold` (shuffled, seed 42), DINO its own `make_folds`
  (seed 0).
- `dino` read the same sections directly from the LINC OME-Zarrs (`MR256v3:1-32;MN115v3:17-27;MF191:1-16`),
  so its labels may include annotation edits made after Dataset301 was built (2025-03).
- `unet_pretrained` was first pretrained without labels (image reconstruction) on the LINC OME-Zarr
  stacks of dataset 000003 (the first 15 subject folders for training, the rest for validation). The
  exact list of brains wasn't recorded, and LINC has grown since then.
- `synthetic` is a single model (no folds). Its real data are `Dataset503_WholeMF191` (30% of each
  batch) and its validation set `Dataset502_ValidationShot` (real data only). The synthetic images
  are rendered on the fly by Syntract from 95 MF278 tractography bundles (`.trk`) registered to the
  MF278 blockface.

### 4b. Try all models on one slide

```bash
python run_test.py --input /data/MN121/slides/mn121FR_c06_s22nDF.jp2 --output_dir /data/results/MN121_test
```

This runs `segment.py` with each of the 5 models, one after the other, in the order of the table
above. That takes the time of all 5 together: ~25 min for a large slide, or add `--no_mirroring`
for a faster, slightly less accurate look. It needs the weights of all 5 models (section 2).

It saves **`NAME_model_comparison.png`** in the output folder: six panels of the slide (~1500 px
each), the first one alone and the others with the bundles found by each model **outlined in
cyan**. Only the outline is drawn, so you can see the tissue inside. The slide is brightened so it's
visible at this size. Each model's mask is also saved, so if you rerun the command, only the picture
is redone. You can give several slides after `--input`: you get one picture per slide. Other options
(e.g. `--device cuda:1`) are passed on to `segment.py`.

---

## 5. Long runs: keep going after you close the terminal

A whole subject can take **several hours** with the 5-model ensembles. If you close the terminal or
your connection drops, a normal run stops. To avoid that, start it with `nohup` and send the messages
to a log file:

```bash
nohup python -u segment.py \
    --input /data/MN121/slides \
    --output_dir /data/results/MN121_unet \
    --model unet \
    > /data/results/MN121_unet_log.txt 2>&1 &
```

The only changes from a normal run are `nohup` and `-u` at the start (`-u` makes the progress appear
in the log as it happens) and `> LOGFILE 2>&1 &` at the end. You can now close the terminal.

- **Check progress** (`Ctrl+C` stops watching, not the run):
  `tail -f /data/results/MN121_unet_log.txt`
- **Finished?** The last lines of the log say `Done: X/Y slides processed.`
- **Interrupted?** Run **exactly the same command** again. Slides that already have a mask are
  skipped, so it continues where it stopped.

---

## 6. Understanding the results

### Masks

For every slide `NAME.jp2`, you get **`NAME_<model>_mask.png`** in your output folder, for example
`mn121FR_c06_s22nDF_synthetic_mask.png`.

- **White (255) = fiber bundle, black (0) = everything else.**
- **The mask is 16 times smaller** than the original slide in each direction (≈7.0 µm per pixel for
  0.44 µm/px scans). This is the resolution the models work at. It covers the whole slide with the
  same layout, just smaller: to map a mask pixel `(row, col)` back to the full-resolution slide,
  multiply both coordinates by 16.
- If you work with the OME-Zarr version of the data, the mask matches **level 4** of the pyramid.
- You can open the PNGs in any image viewer, or in Fiji/ImageJ.
- **An all-black mask** means no bundles were found. That is expected for sections without labeled
  fibers (e.g. far from the injection), but check the slide if it surprises you.

### Neurolucida files (`--ascii`)

Add `--ascii` to the command to also get **`NAME_<model>.ASC`** for every slide: a Neurolucida V3
text file to open on top of the original slide, as a starting point for manual annotation. It
contains two kinds of closed contour:
- `"fibers"` (red): one contour per detected bundle (and per hole in a bundle);
- `"outline"` (green): the outline of the tissue section, found automatically from the slide image.

Already ran the segmentation without `--ascii`? Run the same command again with `--ascii` added:
only the `.ASC` files are made, without segmenting again (the slide is still decoded once for the
outline, which takes a little time).

**Coordinates.** By default (`--ascii_units um`) they are in **micrometres**, Neurolucida's unit,
so the contours have the same size as ones drawn by hand in Neurolucida.
- The pixel size is read from each jp2's own metadata (`xmp:PixelWidth`, e.g. 0.4397 µm for the
  MF275 scans). If it is missing, 0.44 µm is used, with a warning.
- The origin is the image's top-left corner and y points up, so the slide lies at negative y: a mask
  pixel `(row, col)` has its centre at `x = (col + 0.5) * 16 * pixel_size`,
  `y = -(row + 0.5) * 16 * pixel_size`.
- If your Neurolucida session uses a different origin, the contours appear shifted (not resized):
  move them onto the slide once. (Checked on MF275 s22 against a partial outline traced by hand in
  Neurolucida: same scale to within 1%; the two files differed only by a shift.)

For **pixel coordinates** instead (e.g. for IMOD):
- `--ascii_units level4`: pixels of the mask, like the PNG (`x` = column, `y` = `height - 1 - row`).
  Saved as `NAME_<model>_level4.ASC`.
- `--ascii_units level0`: pixels of the original full-resolution jp2. Each mask pixel maps to the
  centre of the 16×16 block of original pixels it covers, and y is flipped with the full height from
  the jp2 header. Saved as `NAME_<model>_level0.ASC`.

In every case the contours are traced on the mask, so they have its detail (~7 µm); only the units
differ. `z` is 0 (one 2D file per slide).

---

## 7. Check the masks by eye

The masks alone are hard to judge. To see them on the slide, run `overlay.py` with **the same
`--input`, `--output_dir` and `--model`** as the segmentation:

```bash
python overlay.py --input /data/MN121/slides --output_dir /data/results/MN121_synthetic --model synthetic
```

For every slide that has a mask, this saves **`NAME_<model>_overlay.png`** next to it: the slide
(brightened so it's visible, ~2500 pixels wide, ~14 µm/px) with each detected bundle **outlined in
cyan**. Only the outline is drawn, so you can see the tissue inside. It takes ~30 s per slide and
needs no GPU.

To compare all models on the same slide, use `run_test.py` (section 4b).

---

## 8. Options

Add these to the `segment.py` command only if you need them:

| Option | Default | What it does |
|---|---|---|
| `--threshold` | 0.5 (dino: 0.2) | How confident the model must be before it marks a pixel as bundle. **Lower** = more bundle (catches faint fibers, but more false detections); **higher** = less. |
| `--min_size` | 200 (unet, unet_pretrained, dino), 800 (synthetic), 0 = off (nnunet) | Removes detected spots smaller than this many mask pixels (1 pixel ≈ 7×7 µm ≈ 49 µm²). Raise it if you get many small specks, e.g. `--min_size 1500`. |
| `--no_mirroring` | off | Faster (~4×), slightly less accurate. Good for a quick test. Not used by `dino`. |
| `--ascii` | off | Also save a Neurolucida `.ASC` file per slide (section 6). |
| `--ascii_units` | `um` | `.ASC` coordinates in micrometres (`um`, for Neurolucida), or in pixels of the mask (`level4`) or of the original full-resolution jp2 (`level0`). |
| `--overwrite` | off | Recompute masks (and `.ASC` files) that already exist. Without it, existing ones are skipped. |
| `--weights_dir` | `./weights` | Where the model weights are (section 2). Also settable with `SEGMENTATION_WEIGHTS_DIR`. |
| `--device` | `cuda` if available | Which GPU to use if the machine has several and one is busy (`cuda:0`, `cuda:1`, ...), or `cpu`. |
| `--reduce` | 4 | Decode the jp2 at 1/2^reduce resolution. Leave at 4 for scans at 0.44 µm/px; only change it if your scans have a different native pixel size. |
| `--stride_ratio` | 0.25 | Sliding-window step as a fraction of the 1024 px patch. nnU-Net always uses its own setting (0.5). |

If you change `--threshold` or `--min_size`, use a **new output folder** (or add `--overwrite`).
Otherwise slides that already have a mask are skipped and nothing changes.

---

## 9. Troubleshooting

| Message | What it means / what to do |
|---|---|
| `ERROR: Model '...': checkpoint not found: ...` | That model's weights aren't in the weights folder. Download them (section 2), or check that `--weights_dir` points to the right place. |
| `FAILED: ... could not decode jp2 (file truncated or corrupt?)` | That slide file is damaged, usually from an incomplete copy. The other slides are still processed, and the failed ones are listed at the end. Get a fresh copy of the file. |
| `No .jp2 files found in the given input(s).` | The folder has no files ending in `.jp2`. Check the path. |
| `Input not found: ...` | Typo in the path, or a path with spaces that isn't in quotes. |
| `invalid choice: ...` after `--model` | Model name misspelled. Use exactly `nnunet`, `dino`, `synthetic`, `unet` or `unet_pretrained`. |
| `python: command not found`, `No module named torch`, `opj_decompress not found` or `hf: command not found` | The environment isn't active in this terminal: run `conda activate fiberseg`. |
| `Permission denied` | You can't write to the output folder (pick one in your own space), or you can't read the slides. |
| `CUDA out of memory` | Another program is using the GPU. Check with `nvidia-smi`, then try later or use another GPU with `--device cuda:1`. |
| `Killed`, or the computer becomes very slow | Not enough memory (RAM). Large slides need ~16 GB free. Close other programs, or use a bigger machine. |
| All-black mask | Can be correct (no labeled bundles in that section, e.g. far from the injection), but check the slide by eye (section 7). |

More installation problems (conda, GPU driver, network): see the troubleshooting table in
[INSTALL.md](INSTALL.md). When you ask for help, include the **command you ran** and the **last ~20
lines of the output or log file**.

---

## 10. Updating

From the repository folder:

```bash
git pull                                      # new version of the code
conda activate fiberseg
conda env update -f environment.yml --prune   # only needed if environment.yml changed, but always safe
```

If the release notes say the weights changed, rerun your `hf download` command from section 2: only
the changed files are downloaded.

---

## Models and citations

Each model comes from published work. If you use this tool, please cite the paper(s) of the model(s)
you used.

| Model | Paper | Training code |
|---|---|---|
| `unet`, `unet_pretrained` | Bintsi et al., *Fully Automated Segmentation of Fiber Bundles in Anatomic Tracing Data*, CDMRI, MICCAI 2025 ([arXiv:2508.12942](https://arxiv.org/abs/2508.12942)). These are the paper's final models, without and with self-supervised pretraining. | [lincbrain/fiber-bundle-segmentation](https://github.com/lincbrain/fiber-bundle-segmentation) |
| `synthetic` | Bintsi et al., *Tractography-Driven Synthetic Data Generation for Fiber Bundle Segmentation in Tracer Histology*, MICCAI 2026 ([arXiv:2606.26898](https://arxiv.org/abs/2606.26898)) | [lincbrain/synthetic-tracer-histology-segmentation](https://github.com/lincbrain/synthetic-tracer-histology-segmentation); synthetic images made with [Syntract](https://github.com/Sparsh57/Syntract) |
| `dino` | Romero Avila et al., *Topology-Aware Training and Spatial Diagnostics for Fiber Bundle Segmentation in Tracer Histology*, CDMRI Workshop, MICCAI 2026 ([arXiv:2609.04454](https://arxiv.org/abs/2609.04454)). Built on DINOv3 (Siméoni et al., 2025) and trained with the Topograph loss (Lux et al., ICLR 2025). | [jromero158486/topology-aware-fiber-bundle-segmentation](https://github.com/jromero158486/topology-aware-fiber-bundle-segmentation) |
| `nnunet` | nnU-Net (Isensee et al., *Nature Methods* 2021), trained on Dataset301, the dataset split of the CDMRI 2025 paper above | [MIC-DKFZ/nnUNet](https://github.com/MIC-DKFZ/nnUNet) (nnU-Net v2) |

<details>
<summary>BibTeX</summary>

```bibtex
@misc{bintsi2025fiberbundles,
  title         = {Fully Automated Segmentation of Fiber Bundles in Anatomic Tracing Data},
  author        = {Bintsi, Kyriaki-Margarita and Balbastre, Ya{\"e}l and Wu, Jingjing and Lehman, Julia F. and Haber, Suzanne N. and Yendiki, Anastasia},
  year          = {2025},
  eprint        = {2508.12942},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CV},
  note          = {Accepted at CDMRI, MICCAI 2025}
}

@article{bintsi2026tractography,
  title   = {Tractography-Driven Synthetic Data Generation for Fiber Bundle Segmentation in Tracer Histology},
  author  = {Bintsi, Kyriaki-Margarita and Makharia, Sparsh and Balbastre, Ya{\"e}l and Avila, Joselyn Romero and Lehman, Julia F and Haber, Suzanne N and Yendiki, Anastasia},
  journal = {arXiv preprint arXiv:2606.26898},
  year    = {2026}
}

@inproceedings{romeroavila2026topology,
  title     = {Topology-Aware Training and Spatial Diagnostics for Fiber Bundle Segmentation in Tracer Histology},
  author    = {Romero Avila, Joselyn and Bintsi, Kyriaki-Margarita and Habte, Ermias and Lehman, Julia F. and Haber, Suzanne N. and Yendiki, Anastasia},
  booktitle = {International Workshop on Computational Diffusion MRI},
  year      = {2026},
  eprint    = {2609.04454},
  archivePrefix = {arXiv}
}

@article{isensee2021nnunet,
  title   = {nnU-Net: a self-configuring method for deep learning-based biomedical image segmentation},
  author  = {Isensee, Fabian and Jaeger, Paul F. and Kohl, Simon A. A. and Petersen, Jens and Maier-Hein, Klaus H.},
  journal = {Nature Methods},
  volume  = {18},
  number  = {2},
  pages   = {203--211},
  year    = {2021},
  doi     = {10.1038/s41592-020-01008-z}
}

@misc{simeoni2025dinov3,
  title         = {DINOv3},
  author        = {Sim{\'e}oni, Oriane and Vo, Huy V. and Seitzer, Maximilian and others},
  year          = {2025},
  eprint        = {2508.10104},
  archivePrefix = {arXiv},
  primaryClass  = {cs.CV}
}

@inproceedings{lux2025topograph,
  title     = {Topograph: An Efficient Graph-Based Framework for Strictly Topology Preserving Image Segmentation},
  author    = {Lux, Laurin and Berger, Alexander H. and Weers, Alexander and Stucki, Nico and Rueckert, Daniel and Bauer, Ulrich and Paetzold, Johannes},
  booktitle = {International Conference on Learning Representations (ICLR)},
  year      = {2025}
}
```

</details>

Publications using the `dino` model must also acknowledge DINOv3, as its license requires (see
[License](#license)).

---

## Authors and contact

Developed by [Kyriaki-Margarita Bintsi](https://github.com/bintsi).

Questions and bug reports: open an issue on the GitHub repository (**Issues** tab).

---

## License

The code is released under the [MIT License](LICENSE). `dinov3_unet.py` is copied from
[topology-aware-fiber-bundle-segmentation](https://github.com/jromero158486/topology-aware-fiber-bundle-segmentation),
also under the MIT License; its copyright notice is included in [LICENSE](LICENSE).

The model weights are on [Hugging Face](https://huggingface.co/lincbrain/tracer-fiberseg):

| Model | License |
|---|---|
| `nnunet`, `synthetic`, `unet`, `unet_pretrained` | MIT License |
| `dino` | [DINOv3 License](https://github.com/facebookresearch/dinov3/blob/main/LICENSE.md) (Meta): the checkpoints contain Meta's original DINOv3 encoder weights. Redistribution must follow its terms, and publications using the `dino` model must acknowledge DINOv3. |

---

## For developers

- `segment.py`: CLI and inference: jp2 decoding (OpenJPEG `opj_decompress`, reduced resolution),
  Z-score normalization with the training statistics, 1024 px sliding window with Gaussian blending,
  mirroring TTA and ensembling, then thresholding and small-component removal. The UNet inference
  logic follows `predict.py` of the training code (`synthetic-tracer-histology-segmentation`), and
  was checked to give a pixel-identical mask on a test image.
- `unet.py`: inference-only copy of `FlexibleUNet` from the training code's `model.py`.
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
  none is applied, and `min_size` defaults to 0. Checked against the stored nnU-Net predictions
  for MR243 (bundle_005: 9 of 8.5M pixels differ, GPU numerical noise), and a black border around
  the input gives identical probabilities, so the uncropped jp2 can be fed directly.
- `ascii_export.py`: the `--ascii` export. Contour extraction and the ASC format follow the lab's
  `1-zarr2ascii.py`, and the tissue outline follows its `histo_mask.py` (grayscale slide downsampled
  8x, contrast enhancement, Otsu, the 1–2 largest contours filled, upsampled, then the script's
  erode/dilate sequence). Its cv2 calls are replaced by numpy/scipy, so OpenCV isn't needed
  (checked to give identical masks to cv2). Changes from the scripts: (0) coordinates are in µm
  (or, with `--ascii_units`, mask or full-resolution pixels) instead of `1-zarr2ascii.py`'s
  `0.0105 * 2**level` units (same orientation and file format); (1) masks are zero-padded before
  contouring, so objects touching the image edge still give closed contours; (2) `histo_mask.py`'s
  contrast step wrapped around in uint8 (`+ 140`, `* 255`), so grey values ~100-116, e.g. around
  the bright injection site, were cut out of the tissue; it is clipped instead; (3) outline pieces
  smaller than 10% of the largest (specks broken off by the final erosions) are dropped and holes
  filled, so each section gets one outline (two if the hemispheres are separate).
- `overlay.py` / `run_test.py`: the PNGs for checking masks by eye. The slide is decoded at
  `--reduce` + 1 (half the masks' resolution; faster and enough for display), scaled so its 99.9th
  percentile is white, and the masks' outlines are matplotlib contours of the full-resolution mask.
  `run_test.py` runs `segment.py` once per model in a subprocess and passes unknown options on to it.
- `models.json`: the model registry. Checkpoint paths are glob patterns relative to `--weights_dir`
  (absolute paths are also accepted), and each must match exactly one file. Per-model `threshold`
  and `min_size` are the defaults for `--threshold` and `--min_size`. Another registry can be used
  with `--models_file` or the `SEGMENTATION_MODELS_FILE` environment variable. An entry may also
  have a `"python"` key: the path of another environment's python (e.g. one where nnunetv2 is
  installed), with which `segment.py` then restarts itself for that model; the jp2 decoder found in
  the first environment is handed over in `OPJ_DECOMPRESS`.

**DINO model files.** The `dino` entry needs only `"checkpoints"`: one checkpoint per fold. These
can be the original Lightning checkpoints (`fold0.ckpt` … `fold4.ckpt` of
`dinov3_frozen_bce_topograph_5fold`) or `best.pt` files from that repo's `train.py`. No Hugging Face
account or backbone download is needed (see `dinov3_unet.py` above).

**Updating the DINO code** after changes in that repo: clone it, then run
`python update_dinov3_unet.py /path/to/topology-aware-fiber-bundle-segmentation`. It regenerates
`dinov3_unet.py` by copying the classes and functions verbatim. Don't edit `dinov3_unet.py` by hand.
Afterwards, re-check that the tool still matches that repo's `predict.py` exactly.

**Adding another model:** add an entry to `models.json` and upload its weights to the Hugging Face
repository in their own folder. A model with the same `FlexibleUNet` architecture only needs the
entry. A different architecture needs a new `"architecture"` value, plus loading and inference code
for it in `segment.py` (see how `dinov3_unet` is handled).
