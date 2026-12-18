"""Reed-Solomon RS(n, k) over GF(2^8) (primitive polynomial 0x11d, generator roots alpha^0..alpha^{n-k-1}),
systematic, errors-only decoding: syndromes -> Berlekamp-Massey -> Chien search -> Forney.
Corrects up to t = (n-k)//2 byte errors per codeword. Messages longer than k bytes are split into
blocks of k data bytes (each with its own parity). This is a textbook RS code, not the
specific RS variant of any standard.
"""
PRIM = 0x11D
EXP, LOG = [0] * 512, [0] * 256
_x = 1
for _i in range(255):
    EXP[_i] = _x
    LOG[_x] = _i
    _x <<= 1
    if _x & 0x100:
        _x ^= PRIM
for _i in range(255, 512):
    EXP[_i] = EXP[_i - 255]


def gmul(a, b):
    return 0 if a == 0 or b == 0 else EXP[LOG[a] + LOG[b]]


def gdiv(a, b):
    if b == 0:
        raise ZeroDivisionError
    return 0 if a == 0 else EXP[(LOG[a] - LOG[b]) % 255]


def gpow(a, p):
    return EXP[(LOG[a] * p) % 255]


def poly_mul(p, q):
    r = [0] * (len(p) + len(q) - 1)
    for j, qj in enumerate(q):
        for i, pi in enumerate(p):
            r[i + j] ^= gmul(pi, qj)
    return r


def poly_eval(p, x):
    y = p[0]
    for c in p[1:]:
        y = gmul(y, x) ^ c
    return y


_GEN = {}


def generator(nsym):
    if nsym not in _GEN:
        g = [1]
        for i in range(nsym):
            g = poly_mul(g, [1, EXP[i]])
        _GEN[nsym] = g
    return _GEN[nsym]


def encode_block(msg, nsym):
    gen = generator(nsym)
    out = list(msg) + [0] * nsym
    for i in range(len(msg)):
        c = out[i]
        if c:
            for j in range(1, len(gen)):
                out[i + j] ^= gmul(gen[j], c)
    return bytes(msg) + bytes(out[len(msg):])


def _syndromes(cw, nsym):
    return [0] + [poly_eval(cw, EXP[i]) for i in range(nsym)]   # leading 0: synd_shift = 1


def _poly_add(p, q):
    r = [0] * max(len(p), len(q))
    for i, c in enumerate(p):
        r[i + len(r) - len(p)] = c
    for i, c in enumerate(q):
        r[i + len(r) - len(q)] ^= c
    return r


def _poly_scale(p, x):
    return [gmul(c, x) for c in p]


def _poly_div(dividend, divisor):
    out = list(dividend)
    for i in range(len(dividend) - (len(divisor) - 1)):
        coef = out[i]
        if coef:
            for j in range(1, len(divisor)):
                if divisor[j]:
                    out[i + j] ^= gmul(divisor[j], coef)
    sep = -(len(divisor) - 1)
    return out[:sep], out[sep:]


def _error_locator(synd, nsym):
    """Berlekamp-Massey; polynomials highest degree first."""
    err_loc, old_loc = [1], [1]
    shift = len(synd) - nsym
    for i in range(nsym):
        k = i + shift
        delta = synd[k]
        for j in range(1, len(err_loc)):
            delta ^= gmul(err_loc[-(j + 1)], synd[k - j])
        old_loc = old_loc + [0]
        if delta:
            if len(old_loc) > len(err_loc):
                new_loc = _poly_scale(old_loc, delta)
                old_loc = _poly_scale(err_loc, gdiv(1, delta))
                err_loc = new_loc
            err_loc = _poly_add(err_loc, _poly_scale(old_loc, delta))
    while err_loc and err_loc[0] == 0:
        del err_loc[0]
    if (len(err_loc) - 1) * 2 > nsym:
        raise ValueError("too many errors")
    return err_loc


def _find_errors(err_loc_rev, n):
    """Chien search on the reversed locator; returns byte positions in the codeword."""
    pos = [n - 1 - i for i in range(n) if poly_eval(err_loc_rev, gpow(2, i)) == 0]
    if len(pos) != len(err_loc_rev) - 1:
        raise ValueError("Chien search failed")
    return pos


def _correct(cw, synd, err_pos):
    """Forney algorithm (fcr = 0)."""
    coef_pos = [len(cw) - 1 - p for p in err_pos]
    e_loc = [1]
    for i in coef_pos:
        e_loc = poly_mul(e_loc, _poly_add([1], [gpow(2, i), 0]))
    _, rem = _poly_div(poly_mul(synd[::-1], e_loc), [1] + [0] * len(e_loc))
    err_eval = rem[::-1]
    xs = [gpow(2, -(255 - c) % 255) for c in coef_pos]
    e = [0] * len(cw)
    for i, xi in enumerate(xs):
        xi_inv = gdiv(1, xi)
        prime = 1
        for j, xj in enumerate(xs):
            if j != i:
                prime = gmul(prime, 1 ^ gmul(xi_inv, xj))
        if prime == 0:
            raise ValueError("Forney failed")
        y = gmul(xi, poly_eval(err_eval[::-1], xi_inv))
        e[err_pos[i]] = gdiv(y, prime)
    return _poly_add(cw, e)


def decode_block(cw, nsym):
    """Returns (data_bytes, n_corrected) or raises ValueError if uncorrectable."""
    cw = list(cw)
    synd = _syndromes(cw, nsym)
    if max(synd) == 0:
        return bytes(cw[:-nsym]), 0
    err_loc = _error_locator(synd, nsym)
    pos = _find_errors(err_loc[::-1], len(cw))
    cw = _correct(cw, synd, pos)
    if max(_syndromes(cw, nsym)):
        raise ValueError("residual syndrome")
    return bytes(cw[:-nsym]), len(pos)


def encode(data: bytes, nsym=16, k=223):
    return b"".join(encode_block(data[i:i + k], nsym) for i in range(0, len(data), k)) if data else b""


def decode(coded: bytes, nsym=16, k=223):
    """Returns (data, total_corrected) or raises ValueError."""
    out, tot, n = [], 0, k + nsym
    for i in range(0, len(coded), n):
        d, c = decode_block(coded[i:i + n], nsym)
        out.append(d)
        tot += c
    return b"".join(out), tot


def coded_len(data_len, nsym=16, k=223):
    return data_len + nsym * -(-data_len // k)
