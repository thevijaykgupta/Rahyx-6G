"""Optional spatial-redundancy channel code for the 64x64 secret map (not used by the API).

Frame = 4-byte length | body | CRC32 (same as backend/api.py). The frame bits are
repeated to fill the 64x64/b^2 block slots, XOR-whitened per slot, and each slot is
written to a b x b pixel block. Decoding averages the decoder's probabilities over
each block and over all repetitions of a bit (soft combining), then checks the CRC.
b=1 with a single repetition is NOT the API format (the API uses 3 fixed copies).
"""
import random
import zlib

import numpy as np

SIZE = 64


def _mask(n, seed=1234567):
    rng = random.Random(seed)
    return np.array([rng.randint(0, 1) for _ in range(n)])


def frame_bits(body: bytes) -> np.ndarray:
    framed = len(body).to_bytes(4, "big") + body + zlib.crc32(body).to_bytes(4, "big")
    return np.array([int(b) for byte in framed for b in format(byte, "08b")])


def capacity_bytes(block: int) -> int:
    return (SIZE // block) ** 2 // 8 - 8


def encode(body: bytes, block: int = 4) -> np.ndarray:
    """Return a 64x64 {0,1} map carrying `body` with block x block spatial redundancy."""
    bits = frame_bits(body)
    slots = (SIZE // block) ** 2
    if len(bits) > slots:
        raise ValueError(f"payload too long for block={block}: max {capacity_bytes(block)} bytes")
    reps = slots // len(bits)
    seq = np.zeros(slots, dtype=int)
    seq[: reps * len(bits)] = np.tile(bits, reps)
    seq ^= _mask(slots)
    grid = seq.reshape(SIZE // block, SIZE // block)
    return np.kron(grid, np.ones((block, block), dtype=int))


def decode(prob_map: np.ndarray, block: int = 4):
    """prob_map: decoder output in [0, 1], shape 64x64. Returns (body, status)."""
    n = SIZE // block
    soft = prob_map.reshape(n, block, n, block).mean(axis=(1, 3)).flatten()
    m = _mask(n * n)
    soft = np.where(m == 1, 1 - soft, soft)                 # undo whitening on soft values
    # The repetition period depends on the unknown length, so try every length and keep
    # the one whose soft-combined header agrees with it and whose CRC matches.
    weights = 1 << np.arange(31, -1, -1, dtype=np.int64)
    for length in range(capacity_bytes(block) + 1):
        nbits = 64 + 8 * length
        reps = len(soft) // nbits
        header = (soft[: reps * nbits].reshape(reps, nbits)[:, :32].mean(axis=0) > 0.5).astype(np.int64)
        if int(header @ weights) != length:
            continue
        bits = _combine(soft, nbits)
        data = bytes(int("".join(map(str, bits[i:i + 8])), 2) for i in range(0, nbits, 8))
        body, crc = data[4:4 + length], int.from_bytes(data[4 + length:], "big")
        if zlib.crc32(body) == crc:
            return body, "ok"
    header_len = int("".join(map(str, (soft[:32] > 0.5).astype(int))), 2)
    return b"", ("corrupted_length_header" if header_len > capacity_bytes(block) else "crc_mismatch")


def _combine(soft, frame_len):
    reps = len(soft) // frame_len
    stacked = soft[: reps * frame_len].reshape(reps, frame_len)
    return (stacked.mean(axis=0) > 0.5).astype(int)
