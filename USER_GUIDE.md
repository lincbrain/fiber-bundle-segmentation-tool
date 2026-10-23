# Fiber bundle segmentation: user guide

This tool finds tracer-labeled fiber bundles in dark-field histology slides automatically. You give
it one or more `.jp2` slide images. For each slide, it gives back a black-and-white image (a
**mask**) where the fiber bundles are white and, if you ask for it, a Neurolucida `.ASC` file with
the bundle contours and the tissue outline (section 5).

**Questions or problems:** `Kyriaki-Margarita Bintsi`

> This guide is for **lab members working on the Martinos filesystem**, where everything is
> already installed. On your own Linux computer: first follow [INSTALL.md](INSTALL.md), then type
> `python ~/segmentation_tool/segment.py` instead of the long `.../segment.sh` path used below
> (and `python ~/segmentation_tool/run_test.py` / `overlay.py` for `run_test.sh` / `overlay.sh`).

---

## Cheat sheet

```bash
TOOL=/autofs/space/atropos_003/users/kb1049/fiber_bundle_segmentation_tool/segment.sh

# whole folder, keeps running after you log out
nohup $TOOL --input /path/to/slides --output_dir /path/to/results --model synthetic > /path/to/results_log.txt 2>&1 &

# watch progress
tail -f /path/to/results_log.txt

# one slide, quick test
$TOOL --input /path/to/slide.jp2 --output_dir /path/to/test --model synthetic --no_mirroring

# also save Neurolucida .ASC files (bundle contours + tissue outline)
$TOOL --input /path/to/slides --output_dir /path/to/results --model synthetic --ascii

# all options
$TOOL --help

TOOLDIR=/autofs/space/atropos_003/users/kb1049/fiber_bundle_segmentation_tool

# try all 5 models on one slide -> NAME_model_comparison.png (to choose a model)
$TOOLDIR/run_test.sh --input /path/to/slide.jp2 --output_dir /path/to/test

# masks outlined on the slides -> NAME_<model>_overlay.png (after a segmentation run)
$TOOLDIR/overlay.sh --input /path/to/slides --output_dir /path/to/results --model synthetic
```
---

## 1. Before you start

You need:
- **An account on a lab Linux machine with an NVIDIA GPU.** To check that a machine has a free
  GPU, type `nvidia-smi` in its terminal. You should see a table listing the GPU.
- **Read access** to the slides, and a folder **you can write to** for the results.

You don't need to install anything. Everything runs from this folder:

```
/autofs/space/atropos_003/users/kb1049/fiber_bundle_segmentation_tool
```

---

## 2. The command

Open a terminal on the GPU machine and type this, all on one line (or use `\` at the end of a line
to continue it on the next one, as below):

```bash
/autofs/space/atropos_003/users/kb1049/fiber_bundle_segmentation_tool/segment.sh \
    --input       WHAT_TO_SEGMENT \
    --output_dir  WHERE_TO_SAVE_RESULTS \
    --model       WHICH_MODEL
```

Replace the three capitalized parts:

| Part | What to write | Example |
|---|---|---|
| `--input` | A **folder** of `.jp2` slides (segments all of them), **one `.jp2` file**, or several of either separated by spaces | `/autofs/space/nyx_002/users/vsundaresan/MN_121FR` |
| `--output_dir` | A folder for the results. It is created if it doesn't exist. Use a different folder per subject/model to keep things tidy | `/autofs/space/mylab/users/me/results/MN121_synthetic` |
| `--model` | One of `nnunet`, `dino`, `synthetic`, `unet`, `unet_pretrained` (see section 3) | `synthetic` |

### Ready-to-copy examples

**A whole subject (every slide in the folder):**
```bash
/autofs/space/atropos_003/users/kb1049/fiber_bundle_segmentation_tool/segment.sh \
    --input /autofs/space/nyx_002/users/vsundaresan/MN_121FR \
    --output_dir /path/to/my/results/MN121_synthetic \
    --model synthetic
```

**A single slide:**
```bash
/autofs/space/atropos_003/users/kb1049/fiber_bundle_segmentation_tool/segment.sh \
    --input /autofs/space/nyx_002/users/vsundaresan/MN_121FR/mn121FR_c06_s22nDF.jp2 \
    --output_dir /path/to/my/results/MN121_synthetic \
    --model synthetic
```

**A few chosen slides:**
```bash
/autofs/space/atropos_003/users/kb1049/fiber_bundle_segmentation_tool/segment.sh \
    --input /path/to/slides/slide_10.jp2 /path/to/slides/slide_20.jp2 /path/to/slides/slide_30.jp2 \
    --output_dir /path/to/my/results/test \
    --model unet
```

> **Tips**
> - If a path contains spaces, put it in quotes: `--input "/path/with spaces/slides"`.
> - To see every option: `.../segment.sh --help`
> - To stop a run: press `Ctrl+C`. Masks that were already saved are kept.

---

## 3. Which model?

| `--model` | What it is | Time per large slide |
|---|---|---|
| `nnunet` | nnU-Net, a widely used self-configuring segmentation method (combines 5 models). **Usually more conservative.** Trained on Dataset301 | ~1 min |
| `dino` | Built on a large general-purpose image model (DINOv3), with training that favors connected bundles (combines 5 models). **Usually finds more bundle, but also more false detections.** Trained on Dataset301 | ~7 min |
| `synthetic` | "Syntract": trained on synthetic, tractography-based images plus the annotated slides of **one brain only (MF191)**. **Usually finds more bundle, but also more false detections.** | a few minutes |
| `unet` | A standard UNet (combines 5 models). Trained on Dataset301 | ~7 min |
| `unet_pretrained` | Like `unet`, but first pre-trained on many unlabeled slides, then trained on Dataset301 (combines 5 models) | ~7 min |

**What each model learned from** (section numbers = section index in each brain):

| | `nnunet`, `dino`, `unet`, `unet_pretrained` ("Dataset301") | `synthetic` (Syntract) |
|---|---|---|
| **Training: annotated slides** | 59 sections from 3 brains: **MR256** sections 1–32 (whole brain), **MF191** sections 1–16 (front half), **MN115** sections 17–27 (back half) | **MF191** sections 1–30 (whole brain) only |
| **Training: other data** | `unet_pretrained` only: unlabeled slides of the LINC brains (no annotations) | Synthetic images made from **MF278** tractography (70% of the training images) |
| **Validation** | Each of the 5 models is checked on a different ~12 of the 59 sections (5-fold cross-validation), then the 5 are combined | 27 sections of **MR256** (1–32 except 5, 10, 15, 20, 26) |

The models make different trade-offs, and no single one is best on every brain. A good approach:

1. Pick 1–3 representative slides and run **all 5 models** on them with `run_test.sh` (section 3a).
2. Look at the comparison picture(s) and choose the model that works best for your subject.
3. Run that model on the whole subject (section 4), and check the results with `overlay.sh`
   (section 5a).

### 3a. Try all models on one slide

```bash
/autofs/space/atropos_003/users/kb1049/fiber_bundle_segmentation_tool/run_test.sh \
    --input /autofs/space/nyx_002/users/vsundaresan/MN_121FR/mn121FR_c06_s22nDF.jp2 \
    --output_dir /path/to/my/results/MN121_test
```

This runs the 5 models one after the other (~25 min for a large slide; add `--no_mirroring` for a
faster, slightly less accurate look) and saves **`NAME_model_comparison.png`** in the output folder:
six pictures of the slide, the first one alone and the others with the bundles found by each model
**outlined in cyan** (only the outline, so you can see the tissue inside). The slide is brightened
so it's visible at this size. Each model's mask is also saved, so if you rerun the command, only
the picture is redone. You can give several slides after `--input`: you get one picture per slide.

---

## 4. Long runs: keep going after you close the terminal

A whole subject can take **several hours** with the 5-model options. If you close the terminal or
your connection drops, a normal run stops. To avoid that, start it with `nohup` and send the
messages to a log file:

```bash
nohup /autofs/space/atropos_003/users/kb1049/fiber_bundle_segmentation_tool/segment.sh \
    --input /autofs/space/nyx_002/users/vsundaresan/MN_121FR \
    --output_dir /path/to/my/results/MN121_unet \
    --model unet \
    > /path/to/my/results/MN121_unet_log.txt 2>&1 &
```

The only changes from a normal run are `nohup` at the start and `> LOGFILE 2>&1 &` at the end. You
can now close the terminal.

- **Check progress** (`Ctrl+C` stops watching, not the run):
  `tail -f /path/to/my/results/MN121_unet_log.txt`
- **Finished?** The last lines of the log say `Done: X/Y slides processed.`
- **Interrupted?** Run **exactly the same command** again. Slides that already have a mask are
  skipped, so it continues where it stopped.

---

## 5. Understanding the results

For every slide `NAME.jp2`, you get **`NAME_<model>_mask.png`** in your output folder, for example
`mn121FR_c06_s22nDF_synthetic_mask.png`.

- **White = fiber bundle, black = everything else.**
- **The mask is 16 times smaller** than the original slide in each direction (1 pixel ≈ 7 µm).
  It covers the whole slide with the same layout, just smaller. To find a mask pixel on the
  full-resolution slide, multiply its row and column by 16.
- If you work with the OME-Zarr version of the data, the mask has the resolution of **level 4**.
- You can open the PNGs in any image viewer, or in Fiji/ImageJ.
- **An all-black mask** means no bundles were found. That is expected for sections without labeled
  fibers (e.g. far from the injection), but check the slide if it surprises you.

**Neurolucida files.** Add `--ascii` to the command to also get **`NAME_<model>.ASC`** for every
slide. This is a Neurolucida text file with two kinds of closed contour:
- `fibers` (red): the outline of each detected fiber bundle;
- `outline` (green): the outline of the tissue section, found automatically.

The `.ASC` coordinates are in **micrometres**, like contours drawn in Neurolucida, so the
contours have the right size on the original slide. Open it on top of the original slide in
Neurolucida and use it as a starting point for the manual annotation. Its origin is the top-left
corner of the slide image, so if your Neurolucida session uses a different origin, the contours
appear shifted (not resized): move them onto the slide once. For pixel coordinates instead (e.g.
for IMOD), add `--ascii_units level4` (pixels of the mask) or `--ascii_units level0` (pixels of
the original slide); those files are called `NAME_<model>_level4.ASC` / `_level0.ASC`. Already ran the segmentation
without `--ascii`? Run the same command again with `--ascii` added: only the `.ASC` files are
made, without segmenting again (it still takes a little time per slide to read it for the outline).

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

### 5a. Look at the masks on top of the slides

The masks alone are hard to judge. To see them on the slide, run `overlay.sh` with **the same
`--input`, `--output_dir` and `--model`** as the segmentation:

```bash
/autofs/space/atropos_003/users/kb1049/fiber_bundle_segmentation_tool/overlay.sh \
    --input /autofs/space/nyx_002/users/vsundaresan/MN_121FR \
    --output_dir /path/to/my/results/MN121_synthetic \
    --model synthetic
```

For every slide that has a mask, this saves **`NAME_<model>_overlay.png`** next to it: the slide
(brightened so it's visible, ~2500 pixels wide) with each detected bundle **outlined in cyan**.
Only the outline is drawn, so you can see the tissue inside. It takes ~30 s per slide and needs no
GPU.

---

## 6. Optional settings

Add these to the command only if you need them:

| Option | What it does | Example |
|---|---|---|
| `--threshold` | How confident the model must be before it marks a pixel as bundle. **Lower** = more bundle (catches faint fibers, but more false detections). **Higher** = less. Defaults: 0.5 (dino: 0.2) | `--threshold 0.3` |
| `--min_size` | Removes detected spots smaller than this many mask pixels (1 pixel ≈ 7×7 µm). Raise it if you get many small specks. Defaults: 200 (unet, unet_pretrained, dino), 800 (synthetic), 0 = off (nnunet) | `--min_size 1500` |
| `--no_mirroring` | Faster, slightly less accurate. Good for a quick test | `--no_mirroring` |
| `--ascii` | Also save a Neurolucida `.ASC` file per slide (see section 5) | `--ascii` |
| `--ascii_units` | Units of the `.ASC`: `um` = micrometres, for Neurolucida (default); `level4` = pixels of the mask; `level0` = pixels of the original full-resolution slide | `--ascii_units level4` |
| `--overwrite` | Recompute masks (and `.ASC` files) that already exist (e.g. after changing `--threshold`). Without it, existing ones are skipped | `--overwrite` |
| `--device` | Which GPU to use, if the machine has several and one is busy (`cuda:0`, `cuda:1`, ...) | `--device cuda:1` |

If you change `--threshold` or `--min_size`, use a **new output folder** (or add `--overwrite`).
Otherwise slides that already have a mask are skipped and nothing changes.

---

## 7. If something goes wrong

| Message | What it means / what to do |
|---|---|
| `FAILED: ... could not decode jp2 (file truncated or corrupt?)` | That slide file is damaged, usually from an incomplete copy. The other slides are still processed, and the failed ones are listed at the end. Ask whoever provided the data for a fresh copy. |
| `No .jp2 files found in the given input(s).` | The folder has no files ending in `.jp2`. Check the path. |
| `Input not found: ...` | Typo in the path, or a path with spaces that isn't in quotes. |
| `invalid choice: ...` after `--model` | Model name misspelled. Use exactly `nnunet`, `dino`, `synthetic`, `unet` or `unet_pretrained`. |
| `Permission denied` | You can't write to the output folder (pick one in your own space), or you don't have access to the slides or the tool. Ask for access. |
| `CUDA out of memory` | Someone else is using the GPU. Check with `nvidia-smi`, then try later or use another GPU with `--device cuda:1`. |
| The computer becomes very slow, or the run is `Killed` | Not enough memory (RAM). Large slides need ~16 GB free. Run when the machine is less busy, or on a bigger machine. |

When you ask for help, include the **command you ran** and the **last ~20 lines of the output or
log file**.

---

