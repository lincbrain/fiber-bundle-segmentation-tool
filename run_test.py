"""
Try every model on one section (or a few) and compare them side by side, to choose a model by eye.

Runs segment.py with each model (nnunet, dino, synthetic, unet, unet_pretrained) on the given
slide(s), saving the masks in --output_dir (masks that already exist there are reused), then writes
NAME_model_comparison.png per slide: the slide alone plus one panel per model with the outline of
its mask (see overlay.py). Any other option (--no_mirroring, --device, --weights_dir, ...) is passed
on to segment.py.

Example:
    python run_test.py --input /path/to/slide.jp2 --output_dir /path/to/test/
"""
import argparse
import subprocess
import sys
from pathlib import Path

from overlay import display_image, draw_figure, load_mask
from segment import TOOL_DIR, collect_inputs

MODELS = ['nnunet', 'dino', 'synthetic', 'unet', 'unet_pretrained']
PANEL_SIZE = 1500  # longest side of each panel, in pixels


def main():
    parser = argparse.ArgumentParser(
        description="Run all models on one or a few .jp2 slides and save a PNG per slide comparing their masks.",
        epilog="Other options are passed on to segment.py (see segment.py --help), e.g. --no_mirroring "
               "or --device cuda:1.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument('--input', nargs='+', required=True, help='One or a few .jp2 files (or folders of them)')
    parser.add_argument('--output_dir', required=True, help='Folder where the masks and comparison PNGs are written')
    parser.add_argument('--reduce', type=int, default=4, help="Passed on to segment.py (see its --help)")
    args, segment_args = parser.parse_known_args()

    try:
        files = collect_inputs(args.input)
    except OSError as e:
        sys.exit(f"ERROR: {e}")
    if not files:
        sys.exit("No .jp2 files found in the given input(s).")

    for i, model in enumerate(MODELS, 1):
        print(f"\n===== model {i}/{len(MODELS)}: {model} =====", flush=True)
        # A model that fails is reported by segment.py; its panel then says so.
        subprocess.run([sys.executable, '-u', str(TOOL_DIR / 'segment.py'), '--input', *map(str, files),
                        '--output_dir', args.output_dir, '--model', model, '--reduce', str(args.reduce),
                        *segment_args])

    print("\n===== comparison figures =====", flush=True)
    output_dir = Path(args.output_dir)
    failed = []
    for path in files:
        out_path = output_dir / f"{path.stem}_model_comparison.png"
        panels = {f"{path.stem} (slide only)": None}
        for model in MODELS:
            mask = load_mask(output_dir / f"{path.stem}_{model}_mask.png")
            panels[model if mask is not None else f"{model}: FAILED (see messages above)"] = mask
        try:
            draw_figure(out_path, display_image(path, args.reduce), panels, ncols=3, panel_size=PANEL_SIZE)
            print(f"saved {out_path}")
        except Exception as e:
            print(f"FAILED: {path.name}: {type(e).__name__}: {e}")
            failed.append(path.name)
    if failed:
        sys.exit(1)


if __name__ == '__main__':
    main()
