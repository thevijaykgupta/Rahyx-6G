"""Isolated steganographic-payload adapter used only by modules/rahyx6g/pipeline.py.

Presents the same names the pipeline used to take from the AI Steganography backend/api.py
(`encode_message`, `decode_message`, `frame_payload`, `decode_frame`, `whiten`, `encoder`, `decoder`),
backed entirely by files inside this directory: `codec.py`, `model.py`, `robust_coding.py`
and `assets/` (best_* and robust_w50-epoch4 checkpoints, BOSSBase test covers 9001-10000).
Nothing here imports from, or reads files of, the AI Steganography project.
`encoder` / `decoder` (torch models) are loaded lazily on first access, so the wireless API and
the PHY/network code never import torch.
"""
import os

from .codec import (  # noqa: F401
    BLOCK, IMG_SIZE, MAX_FRAME_BYTES, MAX_PAYLOAD_BYTES,
    decode_frame, decode_message, encode_message, frame_payload, unframe_bits, whiten,
)

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
COVERS = os.path.join(ASSETS, "covers")
CHECKPOINTS = {
    "api": ("best_encoder.pth", "best_decoder.pth"),
    "robust": ("robust_w50_encoder_epoch4.pth", "robust_w50_decoder_epoch4.pth"),
}

_models = {}


def load_models(coder: str):
    """(encoder, decoder) in eval mode for coder 'api' (best_*) or 'robust' (robust_w50 epoch 4)."""
    if coder not in _models:
        import torch
        from .model import Decoder, Encoder
        enc_f, dec_f = CHECKPOINTS[coder]
        E, D = Encoder(), Decoder()
        E.load_state_dict(torch.load(os.path.join(ASSETS, enc_f), map_location="cpu"))
        D.load_state_dict(torch.load(os.path.join(ASSETS, dec_f), map_location="cpu"))
        _models[coder] = (E.eval(), D.eval())
    return _models[coder]


def __getattr__(name):  # lazy `encoder` / `decoder` for the 'api' coder
    if name == "encoder":
        return load_models("api")[0]
    if name == "decoder":
        return load_models("api")[1]
    raise AttributeError(name)
