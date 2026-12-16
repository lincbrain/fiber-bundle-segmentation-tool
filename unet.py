"""
FlexibleUNet architecture, inference only.

Copied from model.py of the training code (synthetic-tracer-histology-segmentation); the same
architecture as the UNet of the Unets_and_MAEs training code.
The training-only parts (Lightning module, losses, metrics, wandb, optimizers) are removed so
the tool only needs torch. The layer names are unchanged, so the original Lightning
checkpoints load directly (see load_checkpoint).
"""
import torch
import torch.nn as nn
import torch.nn.functional as F


class DoubleConv_Flexible(nn.Module):
    def __init__(self, in_channels, out_channels):
        super().__init__()
        self.double_conv = nn.Sequential(
            nn.Conv2d(in_channels, out_channels, kernel_size=3, padding=1, bias=True),
            nn.InstanceNorm2d(out_channels, eps=1e-5, affine=True),
            nn.LeakyReLU(inplace=True),
            nn.Conv2d(out_channels, out_channels, kernel_size=3, padding=1, bias=True),
            nn.InstanceNorm2d(out_channels, eps=1e-5, affine=True),
            nn.LeakyReLU(inplace=True)
        )

    def forward(self, x):
        return self.double_conv(x)


class FlexibleUNet(nn.Module):
    def __init__(self, min_features=32, max_features=512):
        super().__init__()

        # Features per stage as specified in nnUNet
        self.features = [
            min(max_features, min_features * (2**i))
            for i in range(9)
        ]

        # Ensure last few stages maintain max_features as in nnUNet
        for i in range(-4, 0):
            self.features[i] = max_features

        # Encoder
        self.encoder_blocks = nn.ModuleList()
        in_channels = 3  # Input channels

        for feature in self.features:
            self.encoder_blocks.append(DoubleConv_Flexible(in_channels, feature))
            in_channels = feature

        # Decoder
        self.decoder_blocks = nn.ModuleList()
        self.upconvs = nn.ModuleList()

        for i in range(len(self.features)-1, 0, -1):
            self.upconvs.append(
                nn.ConvTranspose2d(self.features[i], self.features[i-1], kernel_size=2, stride=2)
            )
            self.decoder_blocks.append(
                DoubleConv_Flexible(self.features[i-1] * 2, self.features[i-1])
            )

        # Final layer
        self.final_conv = nn.Conv2d(self.features[0], 1, kernel_size=1)

    def forward(self, x):
        # Calculate how many pooling operations we can do
        h, w = x.shape[2:]
        num_pools = 0
        curr_h, curr_w = h, w
        for i in range(len(self.features)-1):  # -1 because we don't pool after last encoder
            if curr_h >= 2 and curr_w >= 2:
                curr_h, curr_w = curr_h // 2, curr_w // 2
                num_pools += 1
            else:
                break

        # Encoder path with dynamic pooling
        encoder_outputs = []
        x = self.encoder_blocks[0](x)
        encoder_outputs.append(x)

        for i in range(1, num_pools + 1):
            x = F.max_pool2d(x, 2)
            x = self.encoder_blocks[i](x)
            encoder_outputs.append(x)

        # Decoder path
        encoder_outputs = encoder_outputs[:-1]  # Remove last encoder output
        encoder_outputs = encoder_outputs[::-1]  # Reverse for easier indexing

        for i in range(len(encoder_outputs)):
            x = self.upconvs[i](x)

            # Handle cases where dimensions don't match exactly
            if x.shape[2:] != encoder_outputs[i].shape[2:]:
                x = F.interpolate(x, encoder_outputs[i].shape[2:], mode='bilinear', align_corners=True)

            x = torch.cat([x, encoder_outputs[i]], dim=1)
            x = self.decoder_blocks[i](x)

        return self.final_conv(x)


def load_checkpoint(checkpoint_path, device):
    """Load a FlexibleUNet from a Lightning checkpoint.

    Training-only entries (e.g. the loss's 'criterion.bce.pos_weight' buffer) are dropped and the
    remaining weights are loaded strictly, so a wrong or incompatible checkpoint fails loudly
    instead of silently running with random weights.
    """
    checkpoint = torch.load(checkpoint_path, map_location=device, weights_only=False)
    state_dict = {k: v for k, v in checkpoint["state_dict"].items()
                  if not k.startswith(("criterion.", "metric_"))}
    model = FlexibleUNet()
    model.load_state_dict(state_dict, strict=True)
    return model.to(device).eval()
