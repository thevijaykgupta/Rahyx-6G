"""Controlled experiments: why robust_w50 shows ~0 BER under JPEG q90 in training validation (4x4 random block
secret, legacy-JPEG) but 0/20 exact recovery in the pipeline (2x2 block coder, framed payload, PNG -> JPEG).

One factor is varied at a time: block size, secret type (i.i.d. random vs framed/whitened payload), JPEG colour
handling (legacy RGB-as-BGR / colour-correct cv2 / PIL 4:2:0 / PIL 4:4:4), success metric (block BER vs exact CRC).
Also calls the real pipeline sender/receiver. Writes results/stage1/discrepancy/. Refuses to overwrite.
"""
import csv, os, sys
import numpy as np
import torch
import torch.nn.functional as F

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from rahyx2 import attacks, common, legacy
from modules.rahyx6g.stego_payload import robust_coding as rc

N = 200
JPEGS = {
    "none": lambda u: u,
    "jpeg_legacy(RGB-as-BGR)": lambda u: attacks.jpeg_legacy(u, 90),
    "jpeg_cv2(colour-correct)": lambda u: attacks.jpeg_cv2(u, 90),
    "jpeg_pil(4:2:0)": lambda u: attacks.jpeg_pil(u, 90),
    "jpeg_pil(4:4:4)": lambda u: attacks.jpeg_pil(u, 90, subsampling=0),
}


def block_bits(rng, block):
    n = 64 // block
    return np.kron((rng.random((n, n)) > 0.5).astype(int), np.ones((block, block), int))


def main():
    out = os.path.join(common.RESULTS, "discrepancy")
    if os.path.exists(os.path.join(out, "factor_table.csv")):
        sys.exit("refusing to overwrite")
    os.makedirs(out, exist_ok=True)
    E, D = legacy.load("robust_w50")
    rows = []
    for split, start in (("val", 8001), ("test", 9001)):
        ids, cov = common.load_split(split, 64, "linear")
        ids, cov = ids[:N], cov[:N]
        for secret in ("random_b4", "random_b2", "framed_b4", "framed_b2"):
            block = int(secret[-1])
            stats = {k: {"ber": [], "ok": [], "pix": []} for k in JPEGS}
            for j, (i, g) in enumerate(zip(ids, cov)):
                rng = np.random.default_rng(i)
                body = bytes([0]) + rng.integers(32, 127, 5).astype(np.uint8).tobytes()
                m = block_bits(rng, block) if secret.startswith("random") else rc.encode(body, block)
                with torch.no_grad():
                    st = E(legacy.t(common.gray_to_rgb01(g)), torch.tensor(m, dtype=torch.float32)[None, None]).clamp(0, 1)
                u8 = (st[0].permute(1, 2, 0).numpy() * 255).round().astype(np.uint8)
                n = 64 // block
                mb = m.reshape(n, block, n, block).mean((1, 3)) > 0.5
                for k, fn in JPEGS.items():
                    p = D(legacy.t(fn(u8) / 255.0))[0, 0].detach().numpy()
                    pb = p.reshape(n, block, n, block).mean((1, 3)) > 0.5
                    stats[k]["ber"].append(float((pb != mb).mean()))
                    stats[k]["pix"].append(float(((p > 0.5) != (m > 0.5)).mean()))
                    if secret.startswith("framed"):
                        b, status = rc.decode(p, block)
                        stats[k]["ok"].append(int(status == "ok" and b == body))
            for k, s in stats.items():
                rows.append({"split": split, "secret": secret, "block": block, "jpeg_q90_variant": k, "n": N,
                             "block_ber": np.mean(s["ber"]), "pixel_ber": np.mean(s["pix"]),
                             "exact_recovery": np.mean(s["ok"]) if s["ok"] else ""})
            print(split, secret, "done", flush=True)
    with open(os.path.join(out, "factor_table.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

    # exact pipeline path (modules/rahyx6g/pipeline.py): sender -> PNG -> receiver(transcode_quality=90)
    from modules.rahyx6g import pipeline as pl
    pipe = []
    for coder, tq in (("robust", None), ("robust", 90), ("api", None), ("api", 90)):
        ok = 0
        for i in range(20):
            png, _ = pl.sender(pl.load_cover(9001 + i), f"RAHYX6G m{i:03d}", None, coder)
            stage, msg, _ = pl.receiver(png, None, coder, tq)
            ok += stage == "ok"
        pipe.append({"coder": coder, "transcode_q": tq, "recovered_of_20": ok})
    common.write_json(os.path.join(out, "pipeline_reproduction.json"), pipe)
    print(pipe)


if __name__ == "__main__":
    main()
