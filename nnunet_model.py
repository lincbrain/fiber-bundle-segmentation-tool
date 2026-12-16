"""
nnU-Net v2 (2D) inference on an in-memory slide, without writing any PNG/input files.

Uses nnU-Net's own predictor (nnUNetPredictor.predict_single_npy_array), so preprocessing (crop to
non-zero region, per-image Z-score), sliding window (Gaussian, step 0.5), mirroring and fold
ensembling are exactly nnU-Net's, as with:
    nnUNetv2_predict -d Dataset301_FiberBundle -f 0 1 2 3 4 -tr nnUNetTrainer -c 2d -p nnUNetPlans
The image is passed in the layout nnU-Net's NaturalImage2DIO produces when it reads a PNG
(float32, (channels, 1, H, W), spacing (999, 1, 1)).

Requires nnunetv2 (installed in the fiberseg env from environment.yml). If nnunetv2 lives in a
separate conda env instead, a "python" key in the model registry makes segment.py switch to it.
"""
import os
import warnings
from pathlib import Path
from typing import List

import numpy as np
import torch


def load_predictor(model_folder: str, folds: List[int], checkpoint_name: str, device: torch.device,
                   use_mirroring: bool = True):
    for fold in folds:
        checkpoint = Path(model_folder) / f"fold_{fold}" / checkpoint_name
        if not checkpoint.exists():
            raise FileNotFoundError(
                f"nnU-Net checkpoint not found: {checkpoint}\n"
                f"Download this model's weights (README.md, section 2), or point --weights_dir to the "
                f"folder that contains them.")
        print(f"  loading {checkpoint}")

    from nnunetv2.inference.predict_from_raw_data import nnUNetPredictor

    predictor = nnUNetPredictor(
        tile_step_size=0.5,  # nnUNetv2_predict default
        use_gaussian=True,
        use_mirroring=use_mirroring,
        perform_everything_on_device=device.type == 'cuda',
        device=device,
        verbose=False,
        allow_tqdm=True,
    )
    # nnU-Net 2.5.1 calls torch.load without weights_only. From torch 2.6 that defaults to True and
    # its checkpoints (which contain pickled training metadata) fail to load; this env variable
    # restores torch's previous behavior. Older torch versions instead emit a FutureWarning, which
    # is harmless for our own checkpoints but alarming in the users' terminal, so it's silenced.
    os.environ.setdefault("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD", "1")
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=FutureWarning, message=".*weights_only.*")
        warnings.filterwarnings("ignore", category=UserWarning, message=".*TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD.*")
        predictor.initialize_from_trained_model_folder(model_folder, use_folds=tuple(folds),
                                                       checkpoint_name=checkpoint_name)
    return predictor


def predict_slide(image: np.ndarray, predictor) -> np.ndarray:
    """Foreground (bundle) probability map [H, W] for a uint8 RGB image [H, W, 3].

    nnU-Net's own output is the argmax over {background, bundle}, i.e. `probability > 0.5`.
    """
    print(f"  image {image.shape[0]}x{image.shape[1]}: nnU-Net, {len(predictor.list_of_parameters)} fold(s)")
    data = image.transpose(2, 0, 1)[:, None].astype(np.float32)  # (3, 1, H, W) like NaturalImage2DIO
    _, probabilities = predictor.predict_single_npy_array(
        data, {'spacing': (999, 1, 1)}, None, None, save_or_return_probabilities=True)
    return np.asarray(probabilities[1, 0], dtype=np.float32)  # class 1 = bundle, z = 0
