#!/bin/bash
# Lab wrapper (Martinos filesystem), like segment.sh: same shared `lightning` conda env and models_lab.json.
# Runs all 5 models on one or a few slides and saves a PNG per slide comparing their masks (run_test.py).
# Usage: ./run_test.sh --input <jp2 file(s)> --output_dir <folder>   [other segment.sh options, e.g. --no_mirroring]
# Outside the lab: `conda activate fiberseg` + `python run_test.py` (see README).

PYTHON=/autofs/space/aspasia_002/users/code/miniforge3/envs/lightning/bin/python
TOOL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# See segment.sh for these settings.
env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 SEGMENTATION_MODELS_FILE="$TOOL_DIR/models_lab.json" \
    "$PYTHON" -u "$TOOL_DIR/run_test.py" "$@"
