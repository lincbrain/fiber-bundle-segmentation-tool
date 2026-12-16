# Installing the fiber bundle segmentation tool on your own Linux computer

This guide is for people who want to run the tool on **their own Linux computer** and have never
installed Python, conda or any programming tools. You do this **once**. It takes about
30–60 minutes, most of it waiting for downloads. You don't need administrator (sudo) rights.

After installing, the [README](README.md) explains how to choose a model, the options and the
results.

---

## What you need

| | |
|---|---|
| Computer | Linux, 64-bit. Check by typing `uname -m` in a terminal: it should print `x86_64`. |
| Graphics card | An **NVIDIA GPU** is strongly recommended. Check by typing `nvidia-smi`: you should see a table with your GPU. Without one, the tool still works but is much slower (up to ~30 min per large slide instead of 1–7 min). |
| Memory (RAM) | At least **16 GB free** while it runs (32 GB total in the computer is comfortable). |
| Disk space | About **10 GB** for the software, plus **0.2–1.8 GB per model** you download (5.4 GB for all five). |
| Internet | During installation and to download the models. |

> **How to type the commands below:** open a terminal (on most Linux desktops: right-click on the
> desktop → *Open Terminal*, or search for "Terminal"). Copy each grey block, paste it into the
> terminal (`Ctrl+Shift+V`), and press `Enter`. Wait until it finishes, meaning the prompt
> (`$`) comes back, before pasting the next one.

---

## Step 1: Install Miniforge (once)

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

## Step 2: Download the tool (once)

The tool's code is on GitHub. Download it with `git` into your home folder:

```bash
cd ~
git clone https://github.com/lincbrain/fiber-bundle-segmentation-tool.git
```

This creates the folder `~/fiber-bundle-segmentation-tool`. If it says `git: command not found`,
install git with conda first, then run the two commands above again:

```bash
conda install -n base -c conda-forge git
```

Check it:

```bash
ls ~/fiber-bundle-segmentation-tool
```

You should see `segment.py`, `environment.yml`, `README.md`, `INSTALL.md` and a few other files.

---

## Step 3: Install the tool's software (once)

This downloads Python, PyTorch (the deep-learning library) and the rest, about 4 GB.
It takes 10–30 minutes, depending on your internet connection:

```bash
cd ~/fiber-bundle-segmentation-tool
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

## Step 4: Download the trained models (once per model)

The trained models ("weights") are on Hugging Face:
[huggingface.co/lincbrain/fiber-bundle-segmentation-tool](https://huggingface.co/lincbrain/fiber-bundle-segmentation-tool).
You only need the models you want to use. To start, download the `synthetic` model (0.2 GB):

```bash
conda activate fiberseg
cd ~/fiber-bundle-segmentation-tool
hf download lincbrain/fiber-bundle-segmentation-tool --include "synthetic/*" --local-dir weights
```

Other models, later, the same way: replace `synthetic` with `nnunet`, `dino`, `unet` or
`unet_pretrained` (1.2–1.8 GB each). To download all five at once (5.4 GB), leave out
`--include "synthetic/*"`. If a download is interrupted, run the same command again: finished files
are skipped. See [README, section 2](README.md#2-download-the-model-weights) for details.

Check it:

```bash
ls ~/fiber-bundle-segmentation-tool/weights
```

You should see a folder for each model you downloaded (e.g. `synthetic`).

---

## Step 5: Check that everything works

```bash
conda activate fiberseg
cd ~/fiber-bundle-segmentation-tool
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

## Step 6: Using the tool (every time)

Every time you open a new terminal, first activate the environment:

```bash
conda activate fiberseg
```

Then run the tool:

```bash
python ~/fiber-bundle-segmentation-tool/segment.py \
    --input       WHAT_TO_SEGMENT \
    --output_dir  WHERE_TO_SAVE_RESULTS \
    --model       WHICH_MODEL \
    --ascii
```

- `--input`: a folder of `.jp2` slides (all are processed), one `.jp2` file, or several.
- `--output_dir`: a folder for the results (created if it doesn't exist).
- `--model`: one of `synthetic`, `unet`, `unet_pretrained`, `nnunet`, `dino` (download its weights
  first, step 4).
- `--ascii`: also save the Neurolucida `.ASC` files. Leave it out if you only want the PNG masks.
  They are in micrometres, like contours drawn in Neurolucida. (`--ascii_units level4` or
  `level0` gives pixel coordinates instead, e.g. for IMOD.)

To see all options: `python ~/fiber-bundle-segmentation-tool/segment.py --help`. The
[README](README.md) explains how to choose a model (section 4), long runs that continue after you
close the terminal (section 5), the results (section 6), checking the masks by eye (section 7), the
options (section 8) and error messages (section 9).

---

## Updating to a new version

```bash
cd ~/fiber-bundle-segmentation-tool
git pull
conda activate fiberseg
conda env update -f environment.yml --prune
```

`git pull` downloads the new version of the code. The second command updates the software (only
needed if `environment.yml` changed, but always safe). If the weights changed too, rerun the
`hf download` command from step 4: only the changed files are downloaded.

## Uninstalling

```bash
conda env remove -n fiberseg                 # removes the tool's software
rm -rf ~/fiber-bundle-segmentation-tool      # removes the tool and the downloaded weights
```

To also remove conda itself, delete the `~/miniforge3` folder and remove the
`# >>> conda initialize >>>` block from the file `~/.bashrc`.

---

## Troubleshooting

| Problem | What to do |
|---|---|
| `conda: command not found` | Close the terminal and open a new one. If it still happens, run `~/miniforge3/bin/conda init bash`, then open a new terminal. |
| `curl: command not found` (step 1) | Use `wget` instead: `wget "https://github.com/conda-forge/miniforge/releases/latest/download/Miniforge3-$(uname)-$(uname -m).sh"` |
| `git: command not found` (step 2) | Run `conda install -n base -c conda-forge git`, then repeat step 2. |
| Step 3 fails with `CondaHTTPError: HTTP 000 CONNECTION FAILED` for `conda.anaconda.org` | Your network blocks Anaconda's download servers (some institutions do). Tell conda to use a mirror, then run step 3 again: `conda config --set channel_alias https://repo.prefix.dev` |
| Step 3 says `prefix already exists` | A previous attempt was interrupted. Remove it with `conda env remove -n fiberseg` and run step 3 again. |
| `hf: command not found` (step 4) | You forgot `conda activate fiberseg` in this terminal. |
| Step 4 fails with a connection or timeout error | Run the same command again: it continues where it stopped. If your network blocks `huggingface.co`, download on another network or ask your IT support. |
| `GPU available: False` although the computer has an NVIDIA GPU | The NVIDIA driver is missing or too old. `nvidia-smi` must work and show a **driver version of 525 or newer** (top of its table). Ask your IT support to install or update the NVIDIA driver. |
| `python: command not found`, `No module named torch`, or `opj_decompress not found` | You forgot `conda activate fiberseg` in this terminal. |
| `ERROR: Model '...': checkpoint not found: .../weights/...` | That model's weights aren't downloaded, or the download was interrupted. Run its `hf download` command from step 4 (again). |
| The run is `Killed`, or the computer freezes | Not enough RAM. Close other programs (especially web browsers) and try again. Large slides need ~16 GB free. |
| Anything else | Open an issue on the GitHub repository (**Issues** tab) with the command you ran and the last ~20 lines it printed. |
