#!/bin/bash
# Lab wrapper (Martinos filesystem): runs the tool with the lab's shared `lightning` conda env and the
# lab model registry models_lab.json (absolute checkpoint paths; nnunet switches to the shared `nnUNet`
# env automatically). Outside the lab, use `conda activate fiberseg` + `python segment.py` (see README).
# Usage: ./segment.sh --input <jp2 file(s) or folder(s)> --output_dir <folder> --model <model>
# Run ./segment.sh --help for all options.

PYTHON=/autofs/space/aspasia_002/users/code/miniforge3/envs/lightning/bin/python
TOOL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

# Unset PYTHONPATH so packages from other environments can't leak in.
# PYTHONDONTWRITEBYTECODE: never write __pycache__ files (e.g. into the shared conda envs).
# -u: unbuffered output, so a log file (nohup ... > log.txt) shows progress as it happens.
env -u PYTHONPATH PYTHONDONTWRITEBYTECODE=1 SEGMENTATION_MODELS_FILE="$TOOL_DIR/models_lab.json" \
    "$PYTHON" -u "$TOOL_DIR/segment.py" "$@"
