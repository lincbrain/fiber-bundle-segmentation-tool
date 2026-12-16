"""
Fiber bundle segmentation of dark-field tracer histology slides (.jp2).

Each slide is decoded at reduced resolution (default 1/16 of the native 0.44 um/px, i.e. ~7 um/px,
the resolution the models were trained at), segmented with a sliding window (Gaussian-weighted
patch blending + nnUNet-style mirroring test-time augmentation + ensemble over the model's
checkpoints), thresholded, cleaned of small components and saved as a binary PNG mask. With
--ascii, the bundle contours and an automatic tissue outline are also written as a Neurolucida
ASCII (.ASC) file (ascii_export.py).

The UNet inference logic follows predict.py of the training code (synthetic-tracer-histology-segmentation). The DINOv3 model uses its
own inference code (dinov3_unet.py), copied from topology-aware-fiber-bundle-segmentation/predict.py.

Example:
    python segment.py --input /path/to/slides/ --output_dir /path/to/masks/ --model synthetic
"""
import argparse
import glob
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import List, Tuple

import numpy as np
import tifffile
import torch
from PIL import Image
from scipy import ndimage
from scipy.ndimage import gaussian_filter

from ascii_export import coordinate_map, export_asc
from unet import load_checkpoint

TOOL_DIR = Path(__file__).resolve().parent

# Z-score statistics of the training data (nnUNet plans.json), used by all models
MEANS = [26.370181406062926, 28.796625947529606, 25.990918044351993]
STDS = [31.776848516250062, 28.548426642727726, 16.703267170423146]

PATCH_SIZE = (1024, 1024)


def load_registry(models_file: Path) -> dict:
    with open(models_file) as f:
        return json.load(f)


def resolve_checkpoints(name: str, entry: dict) -> List[str]:
    """Each pattern in the registry must match exactly one checkpoint file."""
    paths = []
    for pattern in entry["checkpoints"]:
        matches = sorted(glob.glob(pattern))
        if not matches:
            raise FileNotFoundError(
                f"Model '{name}': checkpoint not found: {pattern}\n"
                f"Download this model's weights (README.md, section 2), or point --weights_dir to the "
                f"folder that contains them.")
        if len(matches) != 1:
            raise FileNotFoundError(
                f"Model '{name}': checkpoint pattern must match exactly one file, "
                f"found {len(matches)}: {pattern}")
        paths.append(matches[0])
    return paths


def load_models(name: str, entry: dict, device: torch.device, use_mirroring: bool = True) -> list:
    architecture = entry["architecture"]
    if architecture not in ("flexible_unet", "dinov3_unet", "nnunet"):
        raise ValueError(f"Model '{name}': unsupported architecture '{architecture}'")
    if architecture == "nnunet":
        import nnunet_model  # imported here so the other models don't need nnunetv2
        return [nnunet_model.load_predictor(entry["model_folder"], entry["folds"], entry["checkpoint_name"],
                                            device, use_mirroring)]
    models = []
    for path in resolve_checkpoints(name, entry):
        print(f"  loading {path}")
        if architecture == "flexible_unet":
            models.append(load_checkpoint(path, device))
        else:
            import dinov3_unet  # imported here so the UNet models don't need transformers
            models.append(dinov3_unet.load_checkpoint(path, device))
    return models


def find_opj_decompress() -> str:
    """OpenJPEG's decoder: the one handed over when switching conda envs (OPJ_DECOMPRESS), else the
    one shipped in the same conda env as this python, else the one on PATH."""
    if os.environ.get('OPJ_DECOMPRESS'):
        return os.environ['OPJ_DECOMPRESS']
    candidate = Path(sys.executable).parent / 'opj_decompress'
    if candidate.exists():
        return str(candidate)
    found = shutil.which('opj_decompress')
    if found is None:
        sys.exit("opj_decompress not found. Install OpenJPEG (e.g. `conda install -c conda-forge openjpeg`).")
    return found


def read_jp2(path: Path, reduce: int) -> np.ndarray:
    """Decode a JPEG2000 slide at 1/2**reduce resolution as uint8 RGB [H, W, 3].

    Uses OpenJPEG's opj_decompress, which decodes directly at reduced resolution (JPEG2000 wavelet
    levels) without ever building the full-resolution image. Pillow is not used here because it
    fails ("broken data stream") on the larger (>1 GB) slides that opj_decompress reads fine.
    """
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / 'slide.tif'
        result = subprocess.run(
            [find_opj_decompress(), '-i', str(path), '-o', str(out), '-r', str(reduce),
             '-threads', 'ALL_CPUS', '-quiet'],
            capture_output=True, text=True)
        if result.returncode != 0 or not out.exists():
            errors = [l for l in (result.stderr + result.stdout).splitlines() if 'ERROR' in l]
            raise RuntimeError("could not decode jp2 (file truncated or corrupt?): "
                               + ("; ".join(errors) or f"opj_decompress exit code {result.returncode}"))
        image = tifffile.imread(out)
    if image.ndim != 3 or image.shape[2] != 3 or image.dtype != np.uint8:
        raise ValueError(f"expected an 8-bit RGB slide, got shape {image.shape}, dtype {image.dtype}")
    return image


def jp2_header(path: Path) -> Tuple[int, float]:
    """Full-resolution (level 0) height of a JPEG2000 file (its 'ihdr' box) and its pixel size in
    um (the scanner's XMP metadata, xmp:PixelWidth, which Neurolucida also uses; None if absent)."""
    with open(path, 'rb') as f:
        head = f.read(65536)
    i = head.find(b'ihdr')
    if i < 0:
        raise ValueError("no 'ihdr' box in the jp2 header")
    m = re.search(rb'xmp:PixelWidth="([0-9.]+)"', head)
    pixel_size = float(m.group(1)) if m and float(m.group(1)) > 0 else None
    return struct.unpack('>I', head[i + 4:i + 8])[0], pixel_size


def get_gaussian_importance_map(patch_size: Tuple[int, ...], sigma_scale: float = 1/8) -> np.ndarray:
    """Creates a Gaussian importance map for patch overlap handling."""
    tmp = np.zeros(patch_size)
    center_coords = [i // 2 for i in patch_size]
    tmp[tuple(center_coords)] = 1

    sigmas = [i * sigma_scale for i in patch_size]
    gaussian_importance_map = gaussian_filter(tmp, sigmas, 0, mode='constant', cval=0)

    gaussian_importance_map = gaussian_importance_map / np.max(gaussian_importance_map)
    return gaussian_importance_map


def window_starts(length: int, patch: int, stride: int) -> List[int]:
    """Window start positions covering [0, length); the last window is flush with the border."""
    if length <= patch:
        return [0]
    return list(range(0, length - patch, stride)) + [length - patch]


def predict_patch(model, patch_tensor, use_mirroring):
    """Sigmoid prediction for one patch, averaged over the 4 mirrorings (nnUNet style) if enabled.

    The mirrored copies are run as one batch; InstanceNorm is per-sample so this gives the same
    result as running them one by one.
    """
    if not use_mirroring:
        return torch.sigmoid(model(patch_tensor))[0]
    mirror_axes = [(), (2,), (3,), (2, 3)]  # (batch, channel, H, W)
    batch = torch.cat([torch.flip(patch_tensor, dims=a) if a else patch_tensor for a in mirror_axes])
    preds = torch.sigmoid(model(batch))
    preds = [torch.flip(preds[i:i+1], dims=a) if a else preds[i:i+1] for i, a in enumerate(mirror_axes)]
    return torch.cat(preds).mean(0)


def predict_slide(
    image: np.ndarray,
    models: List[torch.nn.Module],
    device: torch.device,
    stride_ratio: float = 0.25,
    use_mirroring: bool = True,
) -> np.ndarray:
    """Probability map [H, W] in [0, 1] for a uint8 RGB image [H, W, 3]."""
    image = np.transpose(image, (2, 0, 1)).astype(np.float32)
    normalized = np.zeros_like(image)
    for c in range(3):
        normalized[c] = (image[c] - MEANS[c]) / STDS[c]

    _, H, W = normalized.shape
    ph, pw = PATCH_SIZE

    # Images smaller than one patch are zero-padded (in normalized space) at the bottom/right
    pad_h, pad_w = max(0, ph - H), max(0, pw - W)
    if pad_h or pad_w:
        normalized = np.pad(normalized, ((0, 0), (0, pad_h), (0, pad_w)))
    Hp, Wp = normalized.shape[1:]

    gaussian_map = get_gaussian_importance_map(PATCH_SIZE).astype(np.float32)
    prediction_map = np.zeros((Hp, Wp), dtype=np.float32)
    weight_map = np.zeros((Hp, Wp), dtype=np.float32)

    hs = window_starts(Hp, ph, int(ph * stride_ratio))
    ws = window_starts(Wp, pw, int(pw * stride_ratio))
    n_windows = len(hs) * len(ws)
    print(f"  image {H}x{W}: {n_windows} windows x {len(models)} model(s)")

    t0 = time.time()
    done = 0
    with torch.inference_mode():
        for h in hs:
            for w in ws:
                patch = torch.from_numpy(normalized[:, h:h+ph, w:w+pw]).unsqueeze(0).to(device)
                for model in models:
                    pred = predict_patch(model, patch, use_mirroring).cpu().numpy().squeeze()
                    prediction_map[h:h+ph, w:w+pw] += pred * gaussian_map
                    weight_map[h:h+ph, w:w+pw] += gaussian_map
                done += 1
                if done % 50 == 0 or done == n_windows:
                    print(f"    {done}/{n_windows} windows ({time.time() - t0:.0f}s)", flush=True)

    prediction_map = prediction_map / np.maximum(weight_map, 1e-7)
    return np.clip(prediction_map[:H, :W], 0, 1)


def postprocess(prob: np.ndarray, threshold: float, min_size: int) -> np.ndarray:
    """Threshold and remove connected components smaller than min_size pixels."""
    binary = prob > threshold
    if min_size > 0:
        labels, num_features = ndimage.label(binary)
        if num_features > 0:
            component_sizes = np.bincount(labels.ravel())[1:]
            small_labels = np.where(component_sizes < min_size)[0] + 1  # labels start at 1
            binary[np.isin(labels, small_labels)] = False
    return binary.astype(np.uint8)


def collect_inputs(inputs: List[str]) -> List[Path]:
    files = []
    for item in inputs:
        p = Path(item)
        if p.is_dir():
            files.extend(sorted(f for f in p.iterdir() if f.suffix.lower() == '.jp2'))
        elif p.is_file():
            files.append(p)
        else:
            raise FileNotFoundError(f"Input not found: {item}")
    return files


def resolve_entry_paths(entry: dict, weights_dir: Path) -> dict:
    """Relative weight paths in the registry are relative to weights_dir; absolute ones are kept."""
    def resolve(p):
        return p if Path(p).is_absolute() else str(weights_dir / p)
    entry = dict(entry)
    if "checkpoints" in entry:
        entry["checkpoints"] = [resolve(p) for p in entry["checkpoints"]]
    if "model_folder" in entry:
        entry["model_folder"] = resolve(entry["model_folder"])
    return entry


def main():
    # models.json by default; SEGMENTATION_MODELS_FILE selects another registry (e.g. the Martinos lab wrappers)
    registry_default = Path(os.environ.get('SEGMENTATION_MODELS_FILE', TOOL_DIR / 'models.json'))
    registry = load_registry(registry_default) if registry_default.exists() else {}

    parser = argparse.ArgumentParser(
        description="Segment fiber bundles in dark-field tracer histology slides (.jp2).",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    parser.add_argument('--input', nargs='+', required=True,
                        help='One or more .jp2 files and/or folders containing .jp2 files')
    parser.add_argument('--output_dir', required=True, help='Folder where the masks are written')
    parser.add_argument('--model', required=True, choices=sorted(registry) or None,
                        help='Which segmentation model to use (see models.json)')
    parser.add_argument('--models_file', default=str(registry_default),
                        help='Model registry (JSON) listing checkpoints per model')
    parser.add_argument('--weights_dir', default=os.environ.get('SEGMENTATION_WEIGHTS_DIR', str(TOOL_DIR / 'weights')),
                        help='Folder with the model weights; relative paths in the registry are relative to it '
                             '(can also be set with the SEGMENTATION_WEIGHTS_DIR environment variable)')
    parser.add_argument('--reduce', type=int, default=4,
                        help='Decode the jp2 at 1/2**reduce resolution. 4 -> ~7 um/px for 0.44 um/px '
                             'scans, which is what the models were trained on. Only change this if '
                             'your scans have a different native pixel size.')
    parser.add_argument('--threshold', type=float, default=None,
                        help='Probability threshold. Default: the per-model value in models.json')
    parser.add_argument('--min_size', type=int, default=None,
                        help='Remove predicted components smaller than this (in output pixels). '
                             'Default: the per-model value in models.json')
    parser.add_argument('--stride_ratio', type=float, default=0.25,
                        help='Sliding-window step as a fraction of the 1024px patch '
                             '(nnunet always uses nnU-Net\'s own setting, 0.5)')
    parser.add_argument('--no_mirroring', action='store_true',
                        help='Disable mirroring test-time augmentation (4x faster, slightly worse). '
                             'UNet models only; the DINOv3 model never uses mirroring.')
    parser.add_argument('--ascii', action='store_true',
                        help='Also write a Neurolucida ASCII file (.ASC) per slide with the bundle contours '
                             '("fibers") and the automatic tissue outline ("outline"). For slides that '
                             'already have a mask, only the .ASC is made (no new segmentation).')
    parser.add_argument('--ascii_units', choices=['um', 'level4', 'level0'], default='um',
                        help='Units of the .ASC coordinates. um: micrometres, for Neurolucida (pixel size '
                             'from the jp2 metadata; origin at the top-left corner of the image, y up). '
                             'level4: pixels of the mask, like the PNG; level0: pixels of the original '
                             'full-resolution jp2 (e.g. for IMOD). The pixel versions are saved as '
                             'NAME_<model>_level4.ASC / _level0.ASC.')
    parser.add_argument('--device', default='cuda' if torch.cuda.is_available() else 'cpu')
    parser.add_argument('--overwrite', action='store_true', help='Recompute masks (and .ASC files) that already exist')
    args = parser.parse_args()

    if args.models_file != str(registry_default):
        registry = load_registry(Path(args.models_file))
        if args.model not in registry:
            parser.error(f"model '{args.model}' not in {args.models_file}; choose from {sorted(registry)}")
    entry = resolve_entry_paths(registry[args.model], Path(args.weights_dir))
    min_size = entry.get("min_size", 0) if args.min_size is None else args.min_size
    threshold = entry.get("threshold", 0.5) if args.threshold is None else args.threshold

    # A registry entry with a "python" key (a model that lives in its own conda env, e.g. nnU-Net in the
    # lab setup) restarts this script with that env's python. models.json has none: the fiberseg env has all.
    # The jp2 decoder found here is handed over, since the other env may not ship one.
    python = entry.get("python")
    if python and Path(sys.executable).resolve() != Path(python).resolve():
        os.environ["OPJ_DECOMPRESS"] = find_opj_decompress()
        os.execv(python, [python, "-u", str(Path(__file__).resolve())] + sys.argv[1:])

    try:
        files = collect_inputs(args.input)
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
    except OSError as e:  # missing input, or output folder not writable
        sys.exit(f"ERROR: {e}")
    if not files:
        sys.exit("No .jp2 files found in the given input(s).")

    device = torch.device(args.device)
    print(f"Model '{args.model}': {entry['description']}")
    print(f"Device: {device} | reduce: {args.reduce} | threshold: {threshold} | min_size: {min_size}")
    try:
        models = load_models(args.model, entry, device, not args.no_mirroring)
    except FileNotFoundError as e:
        sys.exit(f"ERROR: {e}")

    failed = []
    for i, path in enumerate(files, 1):
        out_path = output_dir / f"{path.stem}_{args.model}_mask.png"
        asc_suffix = '' if args.ascii_units == 'um' else f'_{args.ascii_units}'
        asc_path = output_dir / f"{path.stem}_{args.model}{asc_suffix}.ASC"
        print(f"[{i}/{len(files)}] {path.name}")
        need_mask = args.overwrite or not out_path.exists()
        need_asc = args.ascii and (args.overwrite or not asc_path.exists())
        if not (need_mask or need_asc):
            print(f"  exists, skipping: {out_path}")
            continue
        try:
            t0 = time.time()
            image = read_jp2(path, args.reduce)
            if not need_mask:
                print(f"  using existing mask {out_path}")
                mask = (np.array(Image.open(out_path)) > 0).astype(np.uint8)
            elif entry["architecture"] == "dinov3_unet":
                import dinov3_unet
                prob, mask = dinov3_unet.predict(models, image, None, device=device, stride_ratio=args.stride_ratio,
                                                 threshold=threshold, min_size=min_size)
                mask = mask.astype(np.uint8)
            elif entry["architecture"] == "nnunet":
                import nnunet_model
                prob = nnunet_model.predict_slide(image, models[0])
                mask = postprocess(prob, threshold, min_size)
            else:
                prob = predict_slide(image, models, device, args.stride_ratio, not args.no_mirroring)
                mask = postprocess(prob, threshold, min_size)
            if need_mask:
                Image.fromarray(mask * 255).save(out_path)
                print(f"  saved {out_path} ({time.time() - t0:.0f}s)")
            if need_asc:
                full_height = pixel_size = None
                if args.ascii_units != 'level4':
                    full_height, pixel_size = jp2_header(path)
                if args.ascii_units == 'um' and pixel_size is None:
                    pixel_size = 0.44
                    print("  WARNING: no pixel size in the jp2 metadata, assuming 0.44 um/px for the .ASC")
                to_xy = coordinate_map(args.ascii_units, mask.shape[0], 2 ** args.reduce, full_height, pixel_size)
                n_fibers, n_outline = export_asc(asc_path, mask, image, to_xy)
                print(f"  saved {asc_path} ({n_fibers} bundle + {n_outline} outline contours)")
        except Exception as e:  # keep going so one bad slide doesn't stop a batch
            print(f"  FAILED: {type(e).__name__}: {e}")
            failed.append(path.name)

    print(f"\nDone: {len(files) - len(failed)}/{len(files)} slides processed.")
    if failed:
        print("Failed (check that these files are complete/readable):")
        for name in failed:
            print(f"  {name}")
        sys.exit(1)


if __name__ == '__main__':
    main()
