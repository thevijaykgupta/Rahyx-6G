"""Held-out baseline of the legacy models (read-only) on BOSSBase test 9001-10000, 64x64.

Writes only to results/stage1/baseline/: per-image CSV, raw decoder predictions (uint8-quantised prob maps),
config/hashes/seed, summary table. Refuses to overwrite.
Usage: python experiments/stage1/baseline_legacy.py [--n 1000]
"""
import argparse, csv, os, sys, time
import numpy as np
from skimage.metrics import structural_similarity

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from rahyx2 import attacks, common, legacy

CONFIGS = [("best", "api"), ("robust_w50", "api"), ("robust_w50", "block2"), ("robust_w50", "block4")]
PAYLOADS = {"5B": 5, "20B": 20}
SEED = 0


def message(i, n):
    return np.random.default_rng(10_000 + i).integers(32, 127, n).astype(np.uint8).tobytes()


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--n", type=int, default=1000)
    a = ap.parse_args()
    out = os.path.join(common.RESULTS, "baseline")
    csvf = os.path.join(out, "per_image.csv")
    if os.path.exists(csvf):
        sys.exit("refusing to overwrite " + csvf)
    os.makedirs(os.path.join(out, "raw_predictions"), exist_ok=True)
    ids, covers = common.load_split("test", 64, "linear")
    ids, covers = ids[:a.n], covers[:a.n]
    atk = attacks.ATTACKS | attacks.ATTACKS_CORRECT
    common.write_json(os.path.join(out, "config.json"), {
        "created": common.now(), "seed": SEED, "split": "BOSSBase test 9001-10000 (fixed by legacy scripts/train_robust.py)",
        "n_images": len(ids), "resolution": 64, "resize": "cv2 INTER_LINEAR (legacy)", "configs": CONFIGS,
        "payload_message_bytes": PAYLOADS, "payload_mode": "MODE_PLAIN (no encryption) to isolate the channel",
        "attacks": list(atk), "checkpoint_hashes": legacy.checkpoint_hashes(), "git": common.git_info(),
        "note": "legacy 'best' was trained with a random 80/20 split of all 10000 images (train.py), so test covers 9001-10000 "
                "overlap its training set; robust_w50 trained on 1-8000 only."})
    cols = ["image", "config", "payload", "attack", "ok", "status", "map_ber", "block_ber", "psnr", "ssim", "stego_bytes"]
    rows = []
    preds = {}
    t0 = time.time()
    for k, (model, scheme) in enumerate(CONFIGS):
        c = legacy.LegacyCoder(model, scheme)
        for pl, nb in PAYLOADS.items():
            if nb + 1 > c.capacity():
                continue
            P = np.zeros((len(ids), len(atk), 64, 64), np.uint8)
            for j, (i, g) in enumerate(zip(ids, covers)):
                cover = common.gray_to_rgb01(g)
                msg = message(i, nb)
                body = bytes([0]) + msg
                st, m = c.embed(cover, body)
                mse = np.mean((cover - st / 255.0) ** 2)
                psnr = float(10 * np.log10(1 / mse)) if mse > 0 else 99.0
                ssim = float(structural_similarity(cover, st / 255.0, channel_axis=2, data_range=1.0))
                for ai, (an, fn) in enumerate(atk.items()):
                    y = fn(st, i)
                    p = c.probs(y)
                    P[j, ai] = np.round(p * 255)
                    b, status = c.extract_from_probs(p)
                    ok = status == "ok" and b == body
                    mber = float(((p > 0.5) != (m > 0.5)).mean())
                    bb = c.block or 1
                    n = 64 // bb
                    pb = p.reshape(n, bb, n, bb).mean((1, 3)) > 0.5 if c.scheme != "api" else p > 0.5
                    mb = m.reshape(n, bb, n, bb).mean((1, 3)) > 0.5 if c.scheme != "api" else m > 0.5
                    rows.append([i, c.name, pl, an, int(ok), status, mber, float((pb != mb).mean()), psnr, ssim, len(st.tobytes())])
            np.savez_compressed(os.path.join(out, "raw_predictions", f"{model}_{scheme}_{pl}.npz"),
                                image_ids=np.array(ids), attacks=np.array(list(atk)), probs_u8=P)
            print(f"{c.name} {pl} done {time.time()-t0:.0f}s", flush=True)
    with open(csvf, "w", newline="") as f:
        w = csv.writer(f); w.writerow(cols); w.writerows(rows)
    # summary
    import pandas as pd
    df = pd.read_csv(csvf)
    s = df.groupby(["config", "payload", "attack"]).agg(recovery=("ok", "mean"), map_ber=("map_ber", "mean"),
                                                         block_ber=("block_ber", "mean"), psnr=("psnr", "mean"),
                                                         ssim=("ssim", "mean"), n=("ok", "size")).reset_index()
    s.to_csv(os.path.join(out, "summary.csv"), index=False)
    piv = s.pivot_table(index=["config", "payload"], columns="attack", values="recovery")
    with open(os.path.join(out, "baseline_table.md"), "w") as f:
        f.write("# Legacy baseline, BOSSBase test 9001-10000 (64x64): exact-recovery rate per attack\n\n")
        f.write(common.md_table(piv) + "\n\n## PSNR/SSIM (clean, stego vs cover)\n\n")
        f.write(common.md_table(s[s.attack == "none"][["config", "payload", "psnr", "ssim"]], index=False) + "\n\n## Mean pixel BER of secret map\n\n")
        f.write(common.md_table(s.pivot_table(index=["config", "payload"], columns="attack", values="map_ber"), nd=4) + "\n")
    print(open(os.path.join(out, "baseline_table.md")).read())


if __name__ == "__main__":
    main()
