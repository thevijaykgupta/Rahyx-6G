"""Second discrepancy experiment: exact recovery vs body length for the 2x2 and 4x4 block coders under JPEG q90 variants,
including a real Fernet-encrypted payload (the pipeline's real payload; ~90 B body, no repetition headroom at 2x2,
does not fit at 4x4). Writes results/stage1/discrepancy/payload_length.csv. Refuses to overwrite."""
import csv, os, sys
import numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from rahyx2 import attacks, common, legacy
from modules.rahyx6g import stego_payload as api
from modules.rahyx6g.stego_payload import robust_coding as rc

N = 100
V = {"none": lambda u: u, "jpeg_legacy": lambda u: attacks.jpeg_legacy(u, 90), "jpeg_pil420": lambda u: attacks.jpeg_pil(u, 90),
     "jpeg_pil444": lambda u: attacks.jpeg_pil(u, 90, 0), "jpeg70_pil420": lambda u: attacks.jpeg_pil(u, 70)}
out = os.path.join(common.RESULTS, "discrepancy", "payload_length.csv")
if os.path.exists(out):
    sys.exit("refusing to overwrite")
E, D = legacy.load("robust_w50")
ids, cov = common.load_split("test", 64, "linear")
rows = []
for block in (2, 4):
    cases = [("plain", L) for L in (5, 20, 40, 80, 110)] + [("fernet(hello)", None)]
    for kind, L in cases:
        for variant, fn in V.items():
            ok = n = 0; bers = []; reps = None
            for i, g in zip(ids[:N], cov[:N]):
                if kind == "plain":
                    body = bytes([0]) + np.random.default_rng(i).integers(32, 127, L).astype(np.uint8).tobytes()
                else:
                    body = api.encode_message(b"hello", "pw")          # random salt/IV each time
                if len(body) > rc.capacity_bytes(block):
                    break
                m = rc.encode(body, block)
                reps = (64 // block) ** 2 // (8 * len(body) + 64)
                with torch.no_grad():
                    st = E(legacy.t(common.gray_to_rgb01(g)), torch.tensor(m, dtype=torch.float32)[None, None]).clamp(0, 1)
                u8 = (st[0].permute(1, 2, 0).numpy() * 255).round().astype(np.uint8)
                p = D(legacy.t(fn(u8) / 255.0))[0, 0].detach().numpy()
                b, s = rc.decode(p, block)
                ok += (s == "ok" and b == body); n += 1
                nb = 64 // block
                bers.append(((p.reshape(nb, block, nb, block).mean((1, 3)) > .5) != (m.reshape(nb, block, nb, block).mean((1, 3)) > .5)).mean())
            if n:
                rows.append({"block": block, "payload": kind, "body_bytes": len(body), "repetitions": reps, "variant": variant,
                             "n": n, "exact_recovery": ok / n, "block_ber": float(np.mean(bers))})
            elif variant == "none":
                rows.append({"block": block, "payload": kind, "body_bytes": "", "repetitions": 0, "variant": "DOES NOT FIT",
                             "n": 0, "exact_recovery": "", "block_ber": ""})
    print("block", block, "done", flush=True)
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
for r in rows:
    if r["variant"] in ("jpeg_legacy", "jpeg_pil444", "DOES NOT FIT", "none"):
        print(r)
