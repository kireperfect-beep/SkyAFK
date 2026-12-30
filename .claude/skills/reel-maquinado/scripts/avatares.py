"""Anima um avatar a partir do conjunto de rostos gerado por criador/ (ver references/avatares.md).

assets/avatares/<nome>/avatar.json         medidas
assets/avatares/<nome>/<pose>/base.webp    busto transparente
.../boca-<abertura 0-8>-<forma 0-3>.webp   36 bocas     .../olho-<estado>.webp   piscada e sobrancelha"""
import json, math
from functools import lru_cache
import cv2
import numpy as np
from PIL import Image

MARGEM = 80
cv2.setNumThreads(0)     # threads do OpenCV travam os processos do render; um processo por núcleo já basta


def _suave(x, a, b):
    """0 antes de a, 1 depois de b, com curva suave."""
    p = np.clip((x - a) / (b - a), 0, 1)
    return p * p * (3 - 2 * p)


@lru_cache(None)
def _meta(pasta): return json.load(open(f"{pasta}/avatar.json", encoding="utf-8"))


def _rgb(arq): return np.asarray(Image.open(arq).convert("RGB")).astype(np.float32)


@lru_cache(None)
def _pluma(w, h, borda):
    f = lambda n: np.clip(np.minimum(np.arange(n) + .5, n - np.arange(n) - .5) / borda, 0, 1)
    m = np.outer(f(h), f(w)).astype(np.float32)
    return (m * m * (3 - 2 * m))[..., None]


@lru_cache(8)
def _base(pasta, pose, olhos):
    b = np.asarray(Image.open(f"{pasta}/{pose}/base.webp").convert("RGBA")).astype(np.float32)
    rgb, al = b[..., :3].copy(), b[..., 3] / 255
    if olhos: _por(rgb, _rgb(f"{pasta}/{pose}/olho-{olhos}.webp"), _meta(pasta)["olhos"])
    # brilho neon em volta: separa o cabelo escuro de qualquer fundo
    al = np.pad(al, ((MARGEM, 0), (MARGEM, MARGEM)))
    cheio = cv2.dilate((al > .5).astype(np.float32), np.ones((7, 7), np.uint8))
    perto, longe = cv2.GaussianBlur(cheio, (0, 0), 7), cv2.GaussianBlur(cheio, (0, 0), 30)
    a2 = np.clip(perto * .75 + longe * .5, 0, 1)
    cor = (np.array([240, 190, 255], np.float32) * perto[..., None] + np.array([170, 20, 255], np.float32) * (1 - perto)[..., None]) * a2[..., None]
    return rgb, al, a2, cor


def _por(rgb, p, r):
    x0, y0 = r[:2]; h, w = p.shape[:2]; m = _pluma(w, h, 26)
    rgb[y0:y0 + h, x0:x0 + w] = rgb[y0:y0 + h, x0:x0 + w] * (1 - m) + p * m


@lru_cache(90)
def _rosto(pasta, pose, olhos, ab, fo):
    """Rosto completo com brilho, em cor pré-multiplicada."""
    rgb, al, a2, cor = _base(pasta, pose, olhos)
    rgb = rgb.copy(); _por(rgb, _rgb(f"{pasta}/{pose}/boca-{ab}-{fo}.webp"), _meta(pasta)["boca"])
    rgb = np.pad(rgb, ((MARGEM, 0), (MARGEM, MARGEM), (0, 0))); a = al[..., None]
    return np.dstack([rgb * a + cor * (1 - a), (al + a2 * (1 - al)) * 255]).clip(0, 255).astype(np.uint8)


def _mover(im, pasta, giro, dx, dy, resp):
    """Cabeça gira e assente em volta do pescoço, ombros respiram. Campo calculado em baixa resolução (é suave)."""
    h, w = im.shape[:2]; px, py = (v + MARGEM for v in _meta(pasta)["pescoco"])
    y, x = np.mgrid[0:h + 8:8, 0:w + 8:8].astype(np.float32)
    peso = 1 - _suave(y, py - 90, py + 130); a = np.radians(giro) * peso
    u, v = x - px - dx * peso, y - py - dy * peso + resp * _suave(y, py - 60, h)
    mx = px + u * np.cos(a) + v * np.sin(a); my = py - u * np.sin(a) + v * np.cos(a)
    M = np.array([[8, 0, 0], [0, 8, 0]], np.float32)
    mx, my = (cv2.warpAffine(k.astype(np.float32), M, (w, h), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) for k in (mx, my))
    return cv2.remap(im, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)


def existe(pasta, nome): return (pasta / nome / "avatar.json").exists()


def _piscada(t, fase):
    """Estado do olho; intervalos irregulares entre 2 e 4,5 s, 5 quadros por piscada."""
    ini = 1.1 + fase * .3; k = 0
    while ini + .17 < t: k += 1; ini += 2 + 2.5 * ((math.sin(k * 12.9898 + fase) * 43758.5453) % 1)
    d = t - ini
    return None if d < 0 else "meio" if d < .034 or d > .125 else "fechado"


def pose(nome, pasta, t, fala, forca, impulso, variante=0):
    """fala = (abertura, forma) da trilha labial; forca = volume suavizado 0-1; impulso = segundos desde o último destaque.
    Devolve (sprite, dy, escala, rotação)."""
    d = str(pasta / nome); fase = sum(map(ord, nome)) % 7
    soco = math.exp(-impulso * 4.5) * _suave(impulso, 0, .07) if impulso >= 0 else 0
    olhos = _piscada(t, fase) or (("alto" if soco > .45 else "cima" if soco > .16 else None))
    ab, fo = int(np.clip(round(fala[0]), 0, 8)), int(np.clip(round(fala[1]), 0, 3))
    if ab == 0: fo = min(max(fo, 1), 2)      # lábios encostados: nem sorriso com dentes, nem bico
    elif ab < 3: fo = min(fo, 2)
    r = _rosto(d, variante % _meta(d)["poses"], olhos, ab, fo)
    giro = 1.7 * math.sin(t * 1.15 + fase) + 1.1 * math.sin(t * 2.3 + 1) + 1.6 * (forca - .4) - 2.2 * soco
    r = _mover(r, d, giro, 7 * math.sin(t * .8 + fase), 9 * (forca - .4) - 16 * soco + 3 * math.sin(t * 1.9), 4 * math.sin(t * 1.5))
    sp = Image.new("RGBA", (1, 1)); sp = Image.fromarray(r); sp._pm = r        # já pré-multiplicado
    return sp, -20 * soco + 4 * math.sin(t * 1.5), (1 + .03 * soco) / _meta(d)["escala"], .006 * math.sin(t * 1.3 + fase)
