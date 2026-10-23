# Installing the fiber bundle segmentation tool on your own Linux computer

This guide is for people who want to run the tool on **their own Linux computer** and have never
installed Python, conda or any programming tools. You do this **once**. It takes about
30 minutes, most of it waiting for downloads. You don't need administrator (sudo) rights.

After installing, [USER_GUIDE.md](USER_GUIDE.md) explains how to choose a model, the options and
the results. Section 6 below shows how its commands translate to your own computer.

---

## What you need

| | |
|---|---|
| Computer | Linux, 64-bit. Check by typing `uname -m` in a terminal: it should print `x86_64`. |
| Graphics card | An **NVIDIA GPU** is strongly recommended. Check by typing `nvidia-smi`: you should see a table with your GPU. Without one, the tool still works but is much slower (up to ~30 min per large slide instead of 1–7 min). |
| Memory (RAM) | At least **16 GB free** while it runs (32 GB total in the computer is comfortable). |
| Disk space | About **25 GB**: ~13 GB for the tool folder (mostly the trained models) and ~10 GB for the software. |
| Internet | Only during installation. |

From Margarita you get the **`segmentation_tool`** folder. It contains the program and, in its
`weights` subfolder, the trained models.

> **How to type the commands below:** open a terminal (on most Linux desktops: right-click on the
> desktop → *Open Terminal*, or search for "Terminal"). Copy each grey block, paste it into the
> terminal (`Ctrl+Shift+V`), and press `Enter`. Wait until it finishes, meaning the prompt
> (`$`) comes back, before pasting the next one.

---

## Step 1: Put the files in place

Put the `segmentation_tool` folder in your home folder. If you received it as a zip file, unzip
it there first (right-click → *Extract here*, or `unzip segmentation_tool.zip` in the terminal).

It should look like this:

```
/home/YOUR_NAME/segmentation_tool/
├── segment.py
├── environment.yml
├── INSTALL.md, USER_GUIDE.md, README.md
├── ... (other .py files and folders)
└── weights/
    ├── synthetic/        best_mixed_unet_BCE-....ckpt
    ├── unet/             best_fold_1-....ckpt ... best_fold_5-....ckpt
    ├── unet_pretrained/  best_fold_1-....ckpt ... best_fold_5-....ckpt
    ├── nnunet/           Dataset301_FiberBundle/...
    └── dino/             fold0.ckpt ... fold4.ckpt
```

Check it in the terminal:

```bash
ls ~/segmentation_tool/weights
```

You should see: `dino  nnunet  synthetic  unet  unet_pretrained`.

---

## Step 2: Install Miniforge (once)

Miniforge is a free installer for **conda**, which downloads the right versions of everything the
tool needs into one self-contained folder (`~/miniforge3`). It doesn't change anything else on
your computer.

Download the installer:

```bash
cd ~
curl -L -O "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"
```

Run it:

```bash
bash Miniforge3-$(uname)-$(uname -m).sh
```

It asks a few questions:
1. *"Please, press ENTER to continue"*: press `Enter`. A license appears: keep pressing the
   space bar (or `q`) until it asks to accept.
2. *"Do you accept the license terms?"*: type `yes` and press `Enter`.
3. *"Miniforge3 will now be installed into this location"*: just press `Enter` (keeps the
   suggested `~/miniforge3`).
4. *"Do you wish to update your shell profile to automatically initialize conda?"*: type `yes`
   and press `Enter`.

When it says *"Thank you for installing Miniforge3!"*, **close the terminal and open a new one.**
Check that it worked:

```bash
conda --version
```

It should print something like `conda 26.7.2`, and your prompt now starts with `(base)`.

---

## Step 3: Install the tool's software (once)

This downloads Python, PyTorch (the deep-learning library) and the rest, about 4 GB.
It takes 10–30 minutes, depending on your internet connection:

```bash
cd ~/segmentation_tool
conda env create -f environment.yml
```

It prints a lot of text. It is finished when the prompt comes back and the last lines say
something like:

```
# To activate this environment, use
#
#     $ conda activate fiberseg
```

---

## Step 4: Check that everything works

```bash
conda activate fiberseg
cd ~/segmentation_tool
python -c "import torch; print('GPU available:', torch.cuda.is_available())"
```

- `GPU available: True`: the tool will use your graphics card. 
- `GPU available: False`: it will run on the processor (CPU), which is much slower. If your
  computer **does** have an NVIDIA GPU, see "GPU available: False" in the troubleshooting below.

Then segment one slide as a test (replace the path with one of your `.jp2` files):

```bash
python segment.py --input /path/to/one_slide.jp2 --output_dir ~/segmentation_test --model synthetic --ascii
```

When it ends with `Done: 1/1 slides processed.`, open the folder `~/segmentation_test`. It
contains the mask (`..._synthetic_mask.png`) and the Neurolucida file (`..._synthetic.ASC`). The
installation is complete.

---

## Step 5: Using the tool (every time)

Every time you open a new terminal, first activate the environment:

```bash
conda activate fiberseg
```

Then run the tool:

```bash
python ~/segmentation_tool/segment.py \
    --input       WHAT_TO_SEGMENT \
    --output_dir  WHERE_TO_SAVE_RESULTS \
    --model       WHICH_MODEL \
    --ascii
```

- `--input`: a folder of `.jp2` slides (all are processed), one `.jp2` file, or several.
- `--output_dir`: a folder for the results (created if it doesn't exist).
- `--model`: one of `synthetic`, `unet`, `unet_pretrained`, `nnunet`, `dino`.
- `--ascii`: also save the Neurolucida `.ASC` files. Leave it out if you only want the PNG masks.
  They are in micrometres, like contours drawn in Neurolucida. (`--ascii_units level4` or
  `level0` gives pixel coordinates instead, e.g. for IMOD.)

To see all options: `python ~/segmentation_tool/segment.py --help`

---

## Step 6: Using USER_GUIDE.md on your own computer

[USER_GUIDE.md](USER_GUIDE.md) was written for the lab's shared computers. Everything in it
applies to you too. Only the start of the command differs: wherever it says

```
/autofs/space/atropos_003/users/kb1049/fiber_bundle_segmentation_tool/segment.sh
```

type instead

```
python ~/segmentation_tool/segment.py
```

after `conda activate fiberseg` (and likewise `run_test.sh` → `python ~/segmentation_tool/run_test.py`,
`overlay.sh` → `python ~/segmentation_tool/overlay.py`). Its sections on choosing a model (3), long runs that continue
after you close the terminal (4), the results (5), the options (6) and error messages (7) all
apply as written.

---

## Updating to a new version

When Margarita sends a new version of `segmentation_tool`, replace your old folder with the new
one. Then update the software (only needed if
`environment.yml` changed, but always safe):

```bash
cd ~/segmentation_tool
conda env update -f environment.yml --prune
```

## Uninstalling

```bash
conda env remove -n fiberseg      # removes the tool's software
rm -rf ~/segmentation_tool        # removes the tool and the weights
```

To also remove conda itself, delete the `~/miniforge3` folder and remove the
`# >>> conda initialize >>>` block from the file `~/.bashrc`.

---

## Troubleshooting

| Problem | What to do |
|---|---|
| `conda: command not found` | Close the terminal and open a new one. If it still happens, run `~/miniforge3/bin/conda init bash`, then open a new terminal. |
| `curl: command not found` (step 2) | Use `wget` instead: `wget "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"` |
| Step 3 fails with `CondaHTTPError: HTTP 000 CONNECTION FAILED` for `conda.anaconda.org` | Your network blocks Anaconda's download servers (some institutions do). Tell conda to use a mirror, then run step 3 again: `conda config --set channel_alias https://repo.prefix.dev` |
| Step 3 says `prefix already exists` | A previous attempt was interrupted. Remove it with `conda env remove -n fiberseg` and run step 3 again. |
| `GPU available: False` although the computer has an NVIDIA GPU | The NVIDIA driver is missing or too old. `nvidia-smi` must work and show a **driver version of 525 or newer** (top of its table). Ask your IT support to install or update the NVIDIA driver. |
| `python: command not found`, `No module named torch`, or `opj_decompress not found` | You forgot `conda activate fiberseg` in this terminal. |
| `ERROR: Model '...': checkpoint not found: .../weights/...` | The `weights` folder is missing or incomplete, e.g. the copy or unzip was interrupted. Check with `ls ~/segmentation_tool/weights/MODEL_NAME`, and ask Margarita for a fresh copy. |
| The run is `Killed`, or the computer freezes | Not enough RAM. Close other programs (especially web browsers) and try again. Large slides need ~16 GB free. |
| Anything else | Send Margarita the command you ran and the last ~20 lines it printed. |
