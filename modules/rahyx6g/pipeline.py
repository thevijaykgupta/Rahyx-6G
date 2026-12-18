"""End-to-end RAHYX-6G message pipeline: encrypt -> embed -> PNG -> network -> extract -> decrypt.

Stego coders:
  "api"    best_* checkpoints, whitened 3-copy framing (stego_payload/assets; same format as the AI Steganography API)
  "robust" attack-aware fine-tuned checkpoints (robust_w50 epoch 4, stego_payload/assets) with the
           block-2 repetition code (modules/ai_steganography/robust_coding.py)
Failure stages are reported separately: network (packets missing / hash mismatch),
image (decode error), stego (frame/CRC), crypto (password / MAC).
"""
import os
import sys
import time

import cv2
import numpy as np
import torch

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
# Local, isolated adapter (own codec, models, checkpoints and test covers; see stego_payload/__init__.py)
from modules.rahyx6g import stego_payload as api  # noqa: E402
from modules.rahyx6g.stego_payload import robust_coding as rc  # noqa: E402

ROBUST_BLOCK = 2


def _robust_models():
    """robust_w50 epoch-4 (encoder, decoder), loaded from stego_payload/assets."""
    return api.load_models("robust")


def load_cover(idx):
    g = cv2.imread(os.path.join(api.COVERS, f"{idx}.pgm"), cv2.IMREAD_GRAYSCALE)
    return cv2.cvtColor(cv2.resize(g, (64, 64)), cv2.COLOR_GRAY2RGB) / 255.0


def _t(img01):
    return torch.tensor(img01, dtype=torch.float32).permute(2, 0, 1)[None]


def sender(cover, message: str, password: str, coder="api"):
    """Returns (png_bytes, info)."""
    t0 = time.perf_counter()
    body = api.encode_message(message.encode(), password)
    t_crypto = time.perf_counter() - t0
    if coder == "api":
        bits = torch.tensor(api.whiten(api.frame_payload(body)), dtype=torch.float32).view(1, 1, 64, 64)
        E = api.encoder
    else:
        bits = torch.tensor(rc.encode(body, ROBUST_BLOCK), dtype=torch.float32)[None, None]
        E = _robust_models()[0]
    t1 = time.perf_counter()
    with torch.no_grad():
        st = E(_t(cover), bits).clamp(0, 1)[0].permute(1, 2, 0).numpy()
    u8 = (st * 255).round().astype(np.uint8)
    t_embed = time.perf_counter() - t1
    png = cv2.imencode(".png", cv2.cvtColor(u8, cv2.COLOR_RGB2BGR))[1].tobytes()
    q = u8 / 255.0
    return png, {"body_bytes": len(body), "png_bytes": len(png), "crypto_s": t_crypto, "embed_s": t_embed,
                 "psnr_db": float(10 * np.log10(1 / np.mean((cover - q) ** 2)))}


def receiver(png: bytes, password: str, coder="api", transcode_quality=None):
    """Returns (stage, message or None, info). stage: ok | image | stego:<status> | crypto:<status>."""
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        return "image", None, {}
    if transcode_quality:  # image-domain distortion at a gateway (e.g. platform recompression)
        img = cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, transcode_quality])[1], cv2.IMREAD_COLOR)
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB) / 255.0
    t0 = time.perf_counter()
    if coder == "api":
        with torch.no_grad():
            raw = (api.decoder(_t(rgb)).squeeze().numpy() > 0.5).astype(int).flatten()
        body, status = api.decode_frame(api.whiten(raw))
    else:
        with torch.no_grad():
            prob = _robust_models()[1](_t(rgb))[0, 0].numpy()
        body, status = rc.decode(prob, ROBUST_BLOCK)
    t_extract = time.perf_counter() - t0
    if status != "ok":
        return f"stego:{status}", None, {"extract_s": t_extract}
    t1 = time.perf_counter()
    payload, cstatus, _ = api.decode_message(body, password)
    info = {"extract_s": t_extract, "crypto_s": time.perf_counter() - t1}
    if payload is None:
        return f"crypto:{cstatus}", None, info
    return "ok", payload.decode("utf-8", errors="replace"), info


def make_payloads(seed, n, password, coder, cover_start=9001):
    """Test-split covers only. Returns (png_list, messages, sender_infos)."""
    pngs, msgs, infos = [], [], []
    for i in range(n):
        msg = f"RAHYX6G s{seed} m{i:03d}"
        png, info = sender(load_cover(cover_start + (seed * 97 + i) % 1000), msg, password, coder)
        pngs.append(png); msgs.append(msg); infos.append(info)
    return pngs, msgs, infos
