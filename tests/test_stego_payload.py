"""Local steganographic-payload adapter (modules/rahyx6g/stego_payload): framing, whitening, crypto,
checkpoints and BOSSBase test covers are all inside the RAHYX-6G directory."""
import os

import numpy as np
import pytest

from modules.rahyx6g import stego_payload as sp
from modules.rahyx6g.stego_payload import robust_coding as rc


@pytest.mark.parametrize("payload", [b"", b"A", b"hello world", bytes(range(40))])
def test_frame_round_trip(payload):
    bits = np.array([int(b) for b in sp.frame_payload(payload)])
    assert sp.unframe_bits(bits) == (payload, True)


def test_majority_vote_corrects_one_copy():
    bits = np.array([int(b) for b in sp.frame_payload(b"payload")])
    bits[0:sp.BLOCK] ^= 1
    assert sp.unframe_bits(bits) == (b"payload", True)


def test_whitening_is_self_inverse():
    bits = np.array([int(b) for b in sp.frame_payload(b"hello")])
    assert np.array_equal(sp.whiten(sp.whiten(bits)), bits)


def test_fernet_pbkdf2_round_trip_and_wrong_password():
    body = sp.encode_message(b"secret", "pw")
    assert sp.decode_message(body, "pw")[:1] == (b"secret",)
    assert sp.decode_message(body, "bad")[1] == "decryption_failed"
    assert sp.decode_message(body, None)[1] == "password_required"


def test_assets_are_inside_this_project():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for coder in sp.CHECKPOINTS.values():
        for f in coder:
            p = os.path.join(sp.ASSETS, f)
            assert os.path.isfile(p) and os.path.abspath(p).startswith(here)
    assert os.path.isfile(os.path.join(sp.COVERS, "9001.pgm")) and os.path.isfile(os.path.join(sp.COVERS, "10000.pgm"))


def test_checkpoints_load_for_both_coders():
    for coder in ("api", "robust"):
        E, D = sp.load_models(coder)
        assert not E.training and not D.training


def test_robust_coding_round_trip():
    body = sp.encode_message(b"robust", "pw")
    bits = rc.encode(body, 2)
    assert rc.decode(np.asarray(bits, dtype=float), 2) == (body, "ok")
