"""Local steganographic-payload codec for RAHYX-6G (isolated adapter).

Verbatim copy of the framing / whitening / password-encryption functions of the AI Steganography
project's backend/api.py (lines 36-109 and 123-142 of that file at separation time, 2026-12-04):
3 x 1365-bit redundant copies, 32-bit length header, CRC32, PRNG whitening, Fernet + PBKDF2-SHA256.
Kept byte-for-byte compatible so the saved RAHYX-6G experiment results remain reproducible.
RAHYX-6G does not import anything from the AI Steganography directory.
"""
import base64
import os
import random as _random
import zlib

import numpy as np
from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

IMG_SIZE = 64
BLOCK = (IMG_SIZE * IMG_SIZE) // 3      # 1365 bits per redundant copy
HEADER_BITS = 32                        # 4-byte big-endian length prefix
CRC_BITS = 32                           # CRC32 of the frame body (detects, does not correct, errors)
MAX_FRAME_BYTES = (BLOCK - HEADER_BITS - CRC_BITS) // 8   # 162
MAX_PAYLOAD_BYTES = MAX_FRAME_BYTES - 1                   # 161: message bytes after the mode byte
MODE_PLAIN = 0x00
MODE_FERNET_PBKDF2 = 0x01               # body = mode | salt(16) | raw Fernet token
KDF_ITERATIONS = 200_000
MAX_UPLOAD_BYTES = 16 * 1024 * 1024


def frame_payload(data: bytes) -> str:
    """Length-prefix + body + CRC32, repeated in 3 spatially distant blocks (4096 bits)."""
    if len(data) > MAX_FRAME_BYTES:
        raise ValueError("payload too long")
    framed = len(data).to_bytes(4, "big") + data + zlib.crc32(data).to_bytes(4, "big")
    binary = ''.join(format(b, '08b') for b in framed)
    binary = binary.ljust(BLOCK, '0')
    return (binary * 3).ljust(IMG_SIZE * IMG_SIZE, '0')


def decode_frame(raw_bits):
    """Majority-vote the 3 copies, strip the length prefix and check the CRC32.

    Returns (body, status) with status "ok", "corrupted_length_header" or "crc_mismatch".
    """
    raw_bits = np.asarray(raw_bits).astype(int).flatten()
    votes = raw_bits[0:BLOCK] + raw_bits[BLOCK:2 * BLOCK] + raw_bits[2 * BLOCK:3 * BLOCK]
    binary_str = ''.join('1' if v >= 2 else '0' for v in votes)
    data = bytes(int(binary_str[i:i + 8], 2) for i in range(0, len(binary_str) - 7, 8))
    length = int.from_bytes(data[:4], 'big')
    if length > MAX_FRAME_BYTES:
        return b"", "corrupted_length_header"
    body = data[4:4 + length]
    crc = int.from_bytes(data[4 + length:8 + length], 'big')
    return body, ("ok" if zlib.crc32(body) == crc else "crc_mismatch")


def unframe_bits(raw_bits):
    """(body, valid): valid only when the length header and CRC32 both check out."""
    body, status = decode_frame(raw_bits)
    return body, status == "ok"


def _password_fernet(password: str, salt: bytes) -> Fernet:
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=KDF_ITERATIONS)
    return Fernet(base64.urlsafe_b64encode(kdf.derive(password.encode("utf-8"))))


def encode_message(message: bytes, password=None) -> bytes:
    """Frame body: mode byte + plaintext, or mode byte + salt + raw Fernet token."""
    if not password:
        return bytes([MODE_PLAIN]) + message
    salt = os.urandom(16)
    token = base64.urlsafe_b64decode(_password_fernet(password, salt).encrypt(message))
    return bytes([MODE_FERNET_PBKDF2]) + salt + token


def decode_message(body: bytes, password=None):
    """Returns (message_bytes or None, status, encrypted)."""
    if not body or body[0] not in (MODE_PLAIN, MODE_FERNET_PBKDF2):
        return None, "unknown_payload_mode", False
    if body[0] == MODE_PLAIN:
        return body[1:], "crc_ok", False
    if not password:
        return None, "password_required", True
    try:
        token = base64.urlsafe_b64encode(body[17:])
        return _password_fernet(password, body[1:17]).decrypt(token), "crc_ok_mac_verified", True
    except (InvalidToken, ValueError):
        return None, "decryption_failed", True


def _prng_mask(num_bits: int, seed: int = 1234567) -> str:
    """Deterministic pseudorandom bitstring, same on embed and extract."""
    rng = _random.Random(seed)
    return ''.join(rng.choice('01') for _ in range(num_bits))


_MASK = np.array([int(b) for b in _prng_mask(IMG_SIZE * IMG_SIZE)])


def whiten(bits):
    """XOR the 4096-bit channel map with the fixed PRNG mask (self-inverse).

    Framed payloads are mostly zero padding and the decoder misreads sparse maps;
    whitening makes the embedded map ~50% ones. Applied after frame_payload on embed
    and before unframe_bits on extract. Stego images made before whitening was
    introduced do not decode with this version.
    """
    if isinstance(bits, str):
        bits = [int(b) for b in bits]
    return np.asarray(bits).astype(int).flatten() ^ _MASK
