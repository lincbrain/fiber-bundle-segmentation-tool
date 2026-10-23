"""
Show the segmentation masks as outlines on the slide, to check them by eye.

For each slide NAME.jp2 that has a mask NAME_<model>_mask.png in --output_dir (made by segment.py with
the same --output_dir and --model), writes NAME_<model>_overlay.png next to it: the slide with the
outline of every detected bundle drawn on top, so the tissue inside each bundle stays visible.
The slide is shown at half the masks' resolution (~14 um/px) and brightened, since dark-field
slides are too dark to see at this size. The outlines are traced on the full-resolution mask.

draw_figure() is also used by run_test.py for the side-by-side comparison of all models.

Example:
    python overlay.py --input /path/to/slides/ --output_dir /path/to/masks/ --model synthetic
"""
import argparse
import sys
from pathlib import Path
from typing import Dict, Optional

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from segment import collect_inputs, read_jp2

OUTLINE_COLOR = 'cyan'
LINE_WIDTH = 0.8         # points; at DPI 100, ~1 pixel of the PNG
DPI = 100
OVERLAY_SIZE = 2500      # longest side of the slide in NAME_<model>_overlay.png, in pixels


def load_mask(path: Path) -> Optional[np.ndarray]:
    return np.array(Image.open(path)) > 0 if path.exists() else None


def display_image(path: Path, reduce: int) -> np.ndarray:
    """The slide at half the masks' resolution (decoded at 1/2**(reduce+1)), brightened for display:
    scaled so that its 99.9th percentile becomes white, with the same factor for all channels so the
    colors are kept."""
    image = read_jp2(path, reduce + 1).astype(np.float32)
    return np.clip(image * 255 / max(np.percentile(image, 99.9), 1), 0, 255).astype(np.uint8)


def draw_figure(out_path: Path, image: np.ndarray, panels: Dict[str, Optional[np.ndarray]],
                ncols: int, panel_size: int):
    """Save a figure with one panel per entry of `panels` (title -> mask, None for the slide alone).

    `image` is the display_image() of the slide, at half the masks' resolution: its pixel (i, j)
    covers mask pixels [2i, 2i+2) x [2j, 2j+2), so the masks' outlines are drawn in mask pixel
    coordinates on top of it.
    """
    H, W = 2 * image.shape[0], 2 * image.shape[1]  # in mask pixels
    pw, ph = panel_size * W / max(H, W), panel_size * H / max(H, W)
    nrows = -(-len(panels) // ncols)
    fig, axes = plt.subplots(nrows, ncols, squeeze=False, layout='constrained', facecolor='black', dpi=DPI,
                             figsize=(ncols * pw / DPI, nrows * (ph + 40) / DPI))
    for ax in axes.flat:
        ax.axis('off')
    for ax, (title, mask) in zip(axes.flat, panels.items()):
        ax.imshow(image, extent=(0, W, H, 0), interpolation='antialiased')
        if mask is not None and (abs(mask.shape[0] - H) > 1 or abs(mask.shape[1] - W) > 1):
            raise ValueError(f"mask {mask.shape} does not match the slide ({H}, {W}): different --reduce?")
        if mask is not None and mask.any():
            # the mask's pixel (r, c) covers [c, c+1) x [r, r+1), so its centre is at (c + 0.5, r + 0.5)
            ax.contour(np.arange(mask.shape[1]) + 0.5, np.arange(mask.shape[0]) + 0.5, mask.astype(np.uint8),
                       levels=[0.5], colors=OUTLINE_COLOR, linewidths=LINE_WIDTH)
        ax.set_xlim(0, W)
        ax.set_ylim(H, 0)
        ax.set_title(title, color='white', fontsize=16)
    fig.savefig(out_path, facecolor='black')
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(
        description="Draw the outlines of segment.py's masks on the slides, as PNGs to check by eye.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument('--input', nargs='+', required=True,
                        help='The .jp2 files and/or folders given to segment.py')
    parser.add_argument('--output_dir', required=True,
                        help="segment.py's --output_dir, with the masks; the overlays are saved there too")
    parser.add_argument('--model', required=True, help='The --model given to segment.py')
    parser.add_argument('--reduce', type=int, default=4, help='The --reduce given to segment.py')
    args = parser.parse_args()

    try:
        files = collect_inputs(args.input)
    except OSError as e:
        sys.exit(f"ERROR: {e}")
    if not files:
        sys.exit("No .jp2 files found in the given input(s).")

    output_dir = Path(args.output_dir)
    failed = []
    for i, path in enumerate(files, 1):
        print(f"[{i}/{len(files)}] {path.name}", flush=True)
        mask_path = output_dir / f"{path.stem}_{args.model}_mask.png"
        out_path = output_dir / f"{path.stem}_{args.model}_overlay.png"
        if not mask_path.exists():
            print(f"  FAILED: no mask {mask_path} (run segment.py with this --output_dir and --model first)")
            failed.append(path.name)
            continue
        try:
            image = display_image(path, args.reduce)
            draw_figure(out_path, image, {f"{path.stem}  |  {args.model}": load_mask(mask_path)},
                        ncols=1, panel_size=OVERLAY_SIZE)
            print(f"  saved {out_path}")
        except Exception as e:  # keep going so one bad slide doesn't stop a batch
            print(f"  FAILED: {type(e).__name__}: {e}")
            failed.append(path.name)

    print(f"\nDone: {len(files) - len(failed)}/{len(files)} overlays saved.")
    if failed:
        print("Failed:")
        for name in failed:
            print(f"  {name}")
        sys.exit(1)


if __name__ == '__main__':
    main()
