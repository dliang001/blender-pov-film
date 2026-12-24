"""Lens and print kernels from Zambrini's MIT Squirrel View post.py; see LICENSE."""
import numpy as np, cv2, os, OpenEXR, numba as nb, scipy.fft as fft
W=H=0
K=0.
STORE={}
PSF=None

def ss(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)

def rays(w, h):
    k = W / w; y, x = np.mgrid[0:h, 0:w].astype(np.float32); X, Y = (x + .5) * k - W / 2, H / 2 - (y + .5) * k; r = np.hypot(X, Y) + 1e-6; s = r / K; c = np.sqrt(1 - s * s); return np.stack([2 * s * c * X / r, 2 * s * c * Y / r, 2 * s * s - 1], -1).astype(np.float32)

def load(d, i):
    """Beauty (linear) and distance in metres."""
    if i not in STORE:
        p = f'{d}/f{i:04d}.exr'; q = None
        if os.path.exists(p):
            q = {}
            for part in OpenEXR.File(p).parts:
                n = part.name()
                if 'Combined' in n: q['c'] = np.nan_to_num(np.asarray(next(iter(part.channels.values())).pixels, np.float32)[..., :3], posinf=1200).clip(0, 4000)
                elif 'Mist' in n: q['m'] = np.asarray(next(iter(part.channels.values())).pixels, np.float32) * 250.
            q = (q['c'], q['m'])
        STORE[i] = q
        for k in [k for k in STORE if abs(k - i) > 4]: del STORE[k]
    return STORE[i]

@nb.njit(cache=True)
def warp(cam, m, e, Ri, ej, Rj, mx, my, dd):
    h, w = m.shape; M = Rj.T.astype(np.float32) @ Ri.astype(np.float32); o = (Rj.T @ (e - ej)).astype(np.float32); k = np.float32(K)
    for y in range(h):
        for x in range(w):
            a, b, c = cam[y, x]; z = m[y, x]; X = (M[0, 0] * a + M[0, 1] * b + M[0, 2] * c) * z + o[0]; Y = (M[1, 0] * a + M[1, 1] * b + M[1, 2] * c) * z + o[1]; Z = (M[2, 0] * a + M[2, 1] * b + M[2, 2] * c) * z + o[2]
            d = np.sqrt(X * X + Y * Y + Z * Z) + 1e-9; q = k * np.sqrt(max(0., .5 * (1 + Z / d))) / (np.sqrt(X * X + Y * Y) + 1e-12); mx[y, x] = W*.5 + q * X - .5; my[y, x] = H*.5 - q * Y - .5; dd[y, x] = d

def squash(c): return cv2.GaussianBlur(c / (c + .25), (0, 0), 1.4)

def hg(c, g): return (1 - g * g) / (4 * np.pi * (1 + g * g - 2 * g * c) ** 1.5)

@nb.njit(cache=True)
def dab(img, m, x, y, d, r, I, col):
    """Light I spread as the eye would see a grain out of focus by r px: a soft point when sharp, a disc with a melting rim when not; hidden by anything nearer."""
    h, w = m.shape; s2 = .42 + r * r / 4; g0 = 1 / (6.28319 * s2); b = min(1., max(0., (r - 1.2) / 1.8)); b = b * b * (3 - 2 * b); s = 1. + .24 * r; d0 = 1 / (3.14159 * (r * r + s * s / 5)); q = max(3.2 * np.sqrt(s2) * (b < 1), (r + s) * (b > 0))
    for v in range(max(0, int(y - q)), min(h - 1, int(y + q) + 1) + 1):
        for u in range(max(0, int(x - q)), min(w - 1, int(x + q) + 1) + 1):
            a2 = (u + .5 - x) ** 2 + (v + .5 - y) ** 2
            if a2 > q * q: continue
            k = 0.
            if b < 1: k += (1 - b) * g0 * np.exp(-a2 / (2 * s2))
            if b > 0: e = min(1., max(0., (r + s - np.sqrt(a2)) / (2 * s))); k += b * d0 * e * e * (3 - 2 * e) * (.84 + .32 * min(1.3, a2 / (r * r)))
            z = m[v, u]
            if z < d: k *= max(0., 1 - (d - z) / (.12 * d + .002))
            for c in range(3): img[v, u, c] += I * k * col[c]

@nb.njit(cache=True)
def grains(img, m, X, Y, D, R, L, col):
    """Every grain drawn out along its way through the open shutter (X Y D R L: [moment, grain]) without gaps, fading at both ends."""
    h, w = m.shape; ns, n = X.shape
    for i in range(n):
        if L[:, i].max() <= 0: continue
        r = R[:, i].max() + 4
        if X[:, i].max() < -r or X[:, i].min() > w + r or Y[:, i].max() < -r or Y[:, i].min() > h + r: continue
        for k in range(ns - 1):
            dx, dy = X[k + 1, i] - X[k, i], Y[k + 1, i] - Y[k, i]; q = max(1, int(np.ceil(np.sqrt(dx * dx + dy * dy) / max(.5, .22 * R[k, i]))))
            for j in range(q):
                f = (j + .5) / q; u = (k + f) / (ns - 1); t = min(1., min(u, 1 - u) / .25); I = (L[k, i] * (1 - f) + L[k + 1, i] * f) * t * t * (3 - 2 * t) / .75 / (ns - 1) / q
                if I > 0: dab(img, m, X[k, i] + dx * f, Y[k, i] + dy * f, D[k, i] * (1 - f) + D[k + 1, i] * f, R[k, i] * (1 - f) + R[k + 1, i] * f, I, col)

def psf(h, w, seed=8):
    """Glare of a very bright point: 1 / r^2 skirt with the fine uneven rays an eye draws round the sun."""
    y, x = np.mgrid[0:h, 0:w].astype(np.float32); y -= h // 2; x -= w // 2; r2 = x * x + y * y; a = np.arctan2(y, x); g = np.random.default_rng(seed); ray = np.zeros_like(a)
    for n in (7, 11, 17, 26, 41, 63, 90): ray += np.cos(n * a + g.uniform(0, 6.28)) * g.uniform(.5, 1.)
    ray = np.exp(.55 * ray / ray.std() * np.clip(np.sqrt(r2) / 14, 0, 1)); return np.fft.ifftshift(.030 / (r2 + 60.) * ray / ray.mean() * np.exp(-np.sqrt(r2) / 420))

def glare(c):
    global PSF; h2, w2 = H // 2, W // 2; s = cv2.resize(c, (w2, h2), interpolation=cv2.INTER_AREA); hot = np.clip(s - 22, 0, 900); out = np.zeros_like(s)
    if hot.max() > 0:
        fh, fw = fft.next_fast_len(h2 + 700), fft.next_fast_len(w2 + 700)
        if PSF is None: PSF = fft.rfft2(psf(fh, fw))
        for k in range(3): out[..., k] = np.maximum(fft.irfft2(fft.rfft2(hot[..., k], (fh, fw)) * PSF, (fh, fw))[:h2, :w2], 0)
        out *= np.array([1.0, .86, .68], np.float32)
    q = np.minimum(s, 60); lo = cv2.resize(q, (W // 8, H // 8), interpolation=cv2.INTER_AREA); b = .016 * cv2.GaussianBlur(q, (0, 0), 1.6) + .012 * cv2.GaussianBlur(q, (0, 0), 6) + cv2.resize(.011 * cv2.GaussianBlur(lo, (0, 0), 6.5) + .011 * cv2.GaussianBlur(lo, (0, 0), 24, borderType=cv2.BORDER_REPLICATE), (w2, h2), interpolation=cv2.INTER_LINEAR)
    return c * (1 - .05) + cv2.resize(out + b, (W, H), interpolation=cv2.INTER_LINEAR)

@nb.njit(cache=True)
def agx(c, lut, lo, hi, gain):
    h, w, _ = c.shape; out = np.empty_like(c); n = lut.shape[0] - 1; f0 = np.float32(n / (hi - lo)); mn = np.float32(2. ** lo)
    for y in range(h):
        for x in range(w):
            p = [0., 0., 0.]; q = [0, 0, 0]
            for k in range(3): v = (np.log2(max(c[y, x, k] * gain, mn)) - lo) * f0; v = min(max(v, 0.), n - 1e-3); q[k] = int(v); p[k] = v - q[k]
            i, j, k = q; a, b, d = p
            for z in range(3):
                e = (lut[i, j, k, z] * (1 - a) + lut[i + 1, j, k, z] * a) * (1 - b) + (lut[i, j + 1, k, z] * (1 - a) + lut[i + 1, j + 1, k, z] * a) * b; g = (lut[i, j, k + 1, z] * (1 - a) + lut[i + 1, j, k + 1, z] * a) * (1 - b) + (lut[i, j + 1, k + 1, z] * (1 - a) + lut[i + 1, j + 1, k + 1, z] * a) * b; out[y, x, z] = e * (1 - d) + g * d
    return out

def fringe(c, a=.00055):
    out = c.copy()
    for k, s in ((0, 1 - a), (2, 1 + a)): out[..., k] = cv2.warpAffine(c[..., k], np.float32([[s, 0, (1 - s) * W / 2], [0, s, (1 - s) * H / 2]]), (W, H), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP, borderMode=cv2.BORDER_REPLICATE)
    return np.maximum(out, 0)

def grade(x):
    """x: display values 0..1. A breath of warmth in the lights, cool in the depths, slightly richer colour."""
    l = (x @ np.array([.2627, .678, .0593], np.float32))[..., None]; x = l + (x - l) * 1.07; return x + (np.array([.010, .002, -.012], np.float32) * ss(.35, .95, l) + np.array([-.006,.009,.024], np.float32) * (1 - ss(.0, .40, l))).astype(np.float32)