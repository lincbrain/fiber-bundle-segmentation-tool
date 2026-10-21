"""
Neurolucida ASCII (.ASC) export of a segmentation mask, together with an automatic tissue outline.

The ASC format, contour extraction and orientation follow Chiara's 1-zarr2ascii.py, and the tissue
outline follows histo_mask.py (both in /autofs/space/aglaea_001/users/projects/ascii-convert/chiara/).
The cv2 calls of histo_mask.py are replaced by scipy/numpy equivalents (checked to give identical
masks), so this also runs in the nnU-Net env, which has no OpenCV.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance
from scipy import ndimage
from scipy.ndimage import zoom
from skimage import measure
from skimage.draw import polygon2mask
from skimage.measure import approximate_polygon

RESOLUTION = 3.619546  # value used in Chiara's scripts (IMOD's neuro2imod.pl ignores it)
MIN_PIECE_FRACTION = 0.1  # outline pieces smaller than this fraction of the largest are dropped

# (label name, colour) of the two kinds of contour written to the ASC file
FIBERS = ("fibers", "Red")
OUTLINE = ("outline", "Green")


# ----------------------------------------------------------------------------
# Tissue outline (histo_mask.py, seperate_hemi=False)
# ----------------------------------------------------------------------------
def _enhance(img_array):
    img = Image.fromarray(img_array)

    pixel_values = img_array.flatten()
    std = np.std(pixel_values)

    param = 1.2 if std < 18 else 1.0
    enhancer = ImageEnhance.Contrast(img)
    enhanced_img = enhancer.enhance(param)
    clahe_array = np.array(enhanced_img).astype(np.int32)
    # histo_mask.py adds 140 in uint8, which wraps around: grey ~100-116 (e.g. around the bright
    # injection site) became ~0 and was treated as background. Clipped here instead.
    clahe_array = np.where(clahe_array > 0, np.minimum(clahe_array + 140, 255), 0).astype(np.uint8)
    return clahe_array


def _otsu(img):
    """cv2.threshold(img, 0, 255, THRESH_BINARY + THRESH_OTSU) for a uint8 image."""
    p = np.bincount(img.ravel(), minlength=256).astype(np.float64) / img.size
    w0 = np.cumsum(p)
    mu0 = np.cumsum(np.arange(256) * p)
    with np.errstate(divide='ignore', invalid='ignore'):
        between = (mu0[-1] * w0 - mu0) ** 2 / (w0 * (1 - w0))
    t = np.argmax(np.nan_to_num(between, nan=-1, posinf=-1))
    return np.where(img > t, 255, 0).astype(np.uint8)


def _generate_mask(arr, scalor):
    border_size = 20
    histo = np.pad(arr, border_size)
    histo = np.array(np.where(histo > 1, histo, 0), dtype=np.uint8)

    h, w = histo.shape[:2]
    enhanced_img = _enhance(histo)  # (histo_mask.py's `* 255` here only re-did the uint8 wrap-around)

    binary_mask = _otsu(enhanced_img)
    contours = sorted(measure.find_contours(binary_mask), key=len, reverse=True)
    if not contours:
        return None
    # the largest contour, plus the second one if it is comparably large (the other hemisphere)
    if len(contours) > 1 and len(contours[1]) / len(contours[0]) > 0.4:
        contours = contours[:2]
    else:
        contours = contours[:1]

    mask = sum(polygon2mask((h, w), c).astype(np.uint8) for c in contours)

    mask = mask[border_size: h - border_size, border_size: w - border_size]
    mask = (zoom(mask, scalor, order=1) > 0.7).astype(np.uint8)
    return mask


def _dilation(binary_mask):
    """histo_mask.py's dilation(): cv2.erode/cv2.dilate with a 3x3 kernel (cv2's default borders:
    outside the image counts as foreground for erosion, background for dilation)."""
    k = np.ones((3, 3), bool)
    m = binary_mask.astype(bool)
    m = ndimage.binary_erosion(m, k, iterations=2, border_value=1)
    m = ndimage.binary_dilation(m, k, iterations=2)
    m = ndimage.binary_erosion(m, k, iterations=4, border_value=1)
    m = ndimage.binary_dilation(m, k, iterations=2)
    m = ndimage.binary_erosion(m, k, iterations=4, border_value=1)
    return m.astype(np.uint8)


def tissue_outline(image: np.ndarray, scalor: int = 8) -> np.ndarray:
    """Binary tissue mask [H, W] for a uint8 RGB slide [H, W, 3] (at the resolution of the
    segmentation mask). As in histo_mask.py it is computed on the grayscale image downsampled
    scalor times, then upsampled back."""
    H, W = image.shape[:2]
    small = image[::scalor, ::scalor]
    gray = np.dot(small[..., :3], [0.299, 0.587, 0.114]).astype(np.uint8)  # as histo_slicer.py
    mask = _generate_mask(gray, scalor)
    if mask is None:
        return np.zeros((H, W), np.uint8)
    mask = _dilation(mask)
    # the erosions break small specks off the tissue edge: keep only the large pieces (the section,
    # or both hemispheres if separate), without holes
    labels, n = ndimage.label(mask, structure=np.ones((3, 3)))
    if n > 1:
        sizes = np.bincount(labels.ravel())[1:]
        mask = np.isin(labels, np.flatnonzero(sizes >= MIN_PIECE_FRACTION * sizes.max()) + 1)
    mask = ndimage.binary_fill_holes(mask).astype(np.uint8)
    out = np.zeros((H, W), np.uint8)  # upsampling can overshoot the original size by < scalor px
    out[:min(H, mask.shape[0]), :min(W, mask.shape[1])] = mask[:H, :W]
    return out


# ----------------------------------------------------------------------------
# ASC writing (1-zarr2ascii.py)
# ----------------------------------------------------------------------------
def coordinate_map(units: str, mask_height: int, factor: int, full_height: int = None,
                   pixel_size_um: float = None):
    """Function mapping mask pixel coordinates (col, row; row pointing down) to ASC (x, y), with
    y pointing up. The full-resolution image is factor times larger than the mask.
      'um':     micrometres (Neurolucida's unit), origin at the image's top-left corner, so the
                image lies at negative y. pixel_size_um is the full-resolution pixel size.
      'level4': mask pixels, y = mask_height - 1 - row, as in 1-zarr2ascii.py.
      'level0': full-resolution pixels, y = full_height - 1 - row. A mask pixel maps to the centre
                of the factor x factor block of full-resolution pixels it covers."""
    if units == 'um':
        size = pixel_size_um * factor
        return lambda col, row: ((col + 0.5) * size, -(row + 0.5) * size)
    if units == 'level4':
        return lambda col, row: (col, (mask_height - 1) - row)
    if units == 'level0':
        return lambda col, row: ((col + 0.5) * factor - 0.5, (full_height - 1) - ((row + 0.5) * factor - 0.5))
    raise ValueError(f"unknown units '{units}'")


def mask_contours(mask: np.ndarray, to_xy) -> list:
    """Closed contours of a binary mask as [N, 2] arrays of (x, y) = to_xy(col, row), where
    (col, row) are mask pixel coordinates (see coordinate_map)."""
    H = mask.shape[0]
    img = np.rot90(mask.astype(np.uint8), k=3)
    # zero border so that objects touching the image edge still give closed contours
    contours = measure.find_contours(np.pad(img, 1), level=0.5, fully_connected='high')
    out = []
    for c in contours:
        c = approximate_polygon(c - 1, tolerance=1)  # (col, H - 1 - row) in mask pixels
        out.append(np.stack(to_xy(c[:, 0], (H - 1) - c[:, 1]), axis=1))
    return out


def write_asc(path: Path, regions: list):
    """regions: list of ((name, colour), contours). Writes one Neurolucida V3 ASCII file (2D: z = 0)."""
    res_str = f"{RESOLUTION:.2f}".rjust(8)
    z = f"{0:.2f}".rjust(8)
    asc_text = ";\tV3 text file written for MicroBrightField products.\n(ImageCoords)\n"

    i = 0
    for (name, color), contours in regions:
        for coords in contours:
            i += 1
            asc_text += (f'\n("{name}"\n  (Color {color})\n  (Closed)\n  (FillDensity 0)\n  (MBFObjectType 5)\n  (Resolution {RESOLUTION})')

            for j, pt in enumerate(coords):
                x = f"{float(pt[0]):.4f}".rjust(8)
                y = f"{float(pt[1]):.4f}".rjust(8)
                asc_text += f"\n  ({x} {y} {z} {res_str})  ;  {i}, {j + 1}"

            asc_text += " Closure point\n)  ;  End of contour\n"

    with open(path, "w") as f:
        f.write(asc_text)


def export_asc(path: Path, mask: np.ndarray, image: np.ndarray, to_xy):
    """Write the fiber contours of mask plus the tissue outline of image (both at the mask's
    resolution) to an ASC file, with coordinates to_xy(col, row) (see coordinate_map).
    Returns the number of (fiber, outline) contours."""
    fibers = mask_contours(mask, to_xy)
    outline = mask_contours(tissue_outline(image), to_xy)
    write_asc(path, [(FIBERS, fibers), (OUTLINE, outline)])
    return len(fibers), len(outline)
