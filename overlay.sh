#!/bin/bash
# Lab wrapper (Martinos filesystem), like segment.sh: same shared `lightning` conda env and models_lab.json.
# Draws the outlines of segment.sh's masks on the slides, as PNGs to check by eye (overlay.py).
# Usage: ./overlay.sh --input <jp2 file(s) or folder(s)> --output_dir <segment.sh's output folder> --model <model>
# Outside the lab: `conda activate fiberseg` + `python overlay.py` (see README).

PYTHON=/autofs/space/aspasia_002/users/code/miniforge3/envs/lightning/bin/python
TOOL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# See segment.sh for these settings.
env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 SEGMENTATION_MODELS_FILE="$TOOL_DIR/models_lab.json" \
    "$PYTHON" -u "$TOOL_DIR/overlay.py" "$@"
