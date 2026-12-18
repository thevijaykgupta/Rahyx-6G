"""End-to-end RAHYX-6G pipeline: encrypt -> embed -> PNG -> simulated network -> extract -> decrypt."""
import random

from modules.rahyx6g import pipeline as pl
from modules.rahyx6g import scenario as sc
from modules.rahyx6g.sim import build_topology
from modules.rahyx6g import controller as ctl
from modules.rahyx6g.transport import Transfer
from modules.rahyx6g.trust import LinkEstimator, TrustModel


def _send(png, link_kw=None, down_node=None, fixed=None):
    net, src, dst = build_topology("grid", 16, seed=0, link_kw=link_kw or {"loss_good": 0, "loss_bad": 0})
    if down_node:
        for n in down_node:
            net.nodes[n].down = [(0, 1e9)]
    trust, est, log = TrustModel(), LinkEstimator(), []
    pol = ctl.make_policy("D", est, trust, log)
    saved = dict(ctl.FIXED)
    ctl.FIXED.update(fixed or {})
    try:
        tr = Transfer(net, src, dst, png, pol, trust, est, log, 1.0, 0)
        net.events.schedule(1.0, tr.start)
        net.events.run(until=30)
    finally:
        ctl.FIXED.clear(); ctl.FIXED.update(saved)
    return tr.result()


def _embed_recoverable(cover_id, message, password, coder="api", tries=10):
    """Fernet uses a random salt/IV and the CNN extractor is content-dependent, so a clean-channel
    embed->extract fails for ~10% of encrypted payloads (documented limitation). These tests target the
    network/crypto stages, so re-embed until the clean-channel round trip works."""
    for _ in range(tries):
        png, _ = pl.sender(pl.load_cover(cover_id), message, password, coder)
        if pl.receiver(png, password, coder)[:2] == ("ok", message):
            return png
    raise AssertionError("no recoverable embedding in %d tries" % tries)


def test_full_pipeline_success_through_network():
    png = _embed_recoverable(9001, "hello 6G", "pw")
    r = _send(png)
    assert r["delivered"]
    assert pl.receiver(r["data"], "pw", "api")[:2] == ("ok", "hello 6G")


def test_wrong_password_is_a_crypto_failure():
    png = _embed_recoverable(9002, "hello", "pw")
    assert pl.receiver(png, "nope", "api")[0] == "crypto:decryption_failed"


def test_no_route_is_reported_as_network_failure():
    png, _ = pl.sender(pl.load_cover(9003), "hello", "pw", "api")
    r = _send(png, down_node=["n0_1", "n1_0"])  # isolate the source
    assert not r["delivered"] and r["data"] is None


def test_incomplete_delivery_is_never_success():
    png, _ = pl.sender(pl.load_cover(9004), "hello", "pw", "api")
    r = _send(png, link_kw={"loss_good": 0.6, "loss_bad": 0.6}, fixed={"max_rounds": 1})
    assert not r["delivered"] and r["data"] is None


def test_garbage_image_bytes_fail_at_image_stage():
    assert pl.receiver(random.Random(0).randbytes(500), "pw", "api")[0] == "image"


def test_robust_coder_survives_resize_gateway():
    png, _ = pl.sender(pl.load_cover(9205), "hello", "pw", "robust")
    import cv2, numpy as np
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR)
    small = cv2.imencode(".png", cv2.resize(cv2.resize(img, (32, 32)), (64, 64)))[1].tobytes()
    assert pl.receiver(small, "pw", "robust")[:2] == ("ok", "hello")


def test_known_limitation_jpeg90_gateway_breaks_encrypted_payload():
    """Encrypted body (~90 B) leaves the block-2 code without repetitions; JPEG 90 at a gateway
    destroys it for most payloads. Characterisation, not a desired outcome.

    Fernet uses a random salt/IV, so every run embeds a different bit pattern and a single sample
    recovers with probability ~8% (measured 3/40 covers, 2026-12-04; 17/150 and 11/150 earlier). A
    one-sample assertion was therefore flaky; this checks the rate over 20 covers instead. With
    p~0.1 the chance of >8/20 recoveries is ~1e-4, so a failure signals a real change in behaviour."""
    n, ok = 20, 0
    for cover_id in range(9001, 9001 + n):
        png, _ = pl.sender(pl.load_cover(cover_id), "hello", "pw", "robust")
        ok += pl.receiver(png, "pw", "robust", transcode_quality=90)[0] == "ok"
    assert ok <= 8, f"JPEG90 recovered {ok}/{n} encrypted payloads; documented limitation is ~8%"
