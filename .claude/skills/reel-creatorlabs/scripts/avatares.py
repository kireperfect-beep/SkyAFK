"""Anima um avatar a partir de UMA imagem recortada (PNG transparente, busto cortado reto embaixo).

assets/avatares/<nome>.png   imagem
assets/avatares/<nome>.json  onde ficam boca, olhos e pescoço, em pixels da imagem. Sem ele o avatar só balança.
Ver references/avatares.md para criar um novo."""
import json, math
from functools import lru_cache
import cv2
import numpy as np
from PIL import Image

MARGEM = 70
cv2.setNumThreads(0)     # threads do OpenCV travam os processos do render; um processo por núcleo já basta


def _suave(x, a, b):
    """0 antes de a, 1 depois de b, com curva suave."""
    p = np.clip((x - a) / (b - a), 0, 1)
    return p * p * (3 - 2 * p)


@lru_cache(None)
def _carregar(pasta, nome):
    im = np.array(Image.open(f"{pasta}/{nome}.png").convert("RGBA")).astype(np.float32)
    im = np.pad(im, ((MARGEM, 0), (MARGEM, MARGEM), (0, 0)))
    im[..., :3] *= im[..., 3:] / 255
    try: rig = json.load(open(f"{pasta}/{nome}.json", encoding="utf-8"))
    except FileNotFoundError: rig = None
    return im, rig


@lru_cache(260)
def _sprite(pasta, nome, boca, pisca, giro):
    """boca 0 (fechada) a 4 (bem aberta); giro da cabeça em passos de 0.8 grau."""
    im, rig = _carregar(pasta, nome)
    h, w = im.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    lash = None
    if rig:
        # cabeça gira em volta do pescoço; o peso cai até o ombro
        px, py = (v + MARGEM for v in rig["pescoco"])
        peso = 1 - _suave(y, py - 60, py + 90)
        a = math.radians(giro * .8) * peso
        dx, dy = x - px, y - py
        x, y = px + dx * np.cos(a) + dy * np.sin(a), py - dx * np.sin(a) + dy * np.cos(a)
        inc = math.radians(rig["inclinacao"]); c, s = math.cos(inc), math.sin(inc)
        # boca: comprime ou estica a abertura e leva o queixo junto
        b = rig["boca"]; bx, by = b["centro"][0] + MARGEM, b["centro"][1] + MARGEM
        u, d = (x - bx) * c + (y - by) * s, -(x - bx) * s + (y - by) * c
        d0 = d + b["curva"] * (u / b["largura"]) ** 2          # segue o arco do sorriso
        abre, f = b["altura"], (.22, .5, .78, 1.0, 1.2)[boca]
        desl = np.where(d0 < 0, 0, np.where(d0 < abre * f, d0 / f - d0, abre * (1 - f)))
        desl = desl * (1 - _suave(np.abs(u), b["largura"] * .95, b["largura"] * 1.9)) * (1 - _suave(d0, b["queixo"], b["queixo"] + 95))
        x, y = x - desl * s, y + desl * c
        if pisca:                                              # desce a pálpebra por cima do olho
            lash = np.zeros((h, w), np.float32)
            for ox, oy, rx, ry in rig["olhos"]:
                u, d = (x - ox - MARGEM) * c + (y - oy - MARGEM) * s, -(x - ox - MARGEM) * s + (y - oy - MARGEM) * c
                r = np.sqrt((u / rx) ** 2 + (d / ry) ** 2)
                m = 1 - _suave(r, .92, 1.12)
                novo = -ry * 1.02 - 12 + (d + ry) / (2 * ry) * 9     # faixa de pele logo acima do olho
                x, y = x - (novo - d) * m * s, y + (novo - d) * m * c
                arco = d - ry * .62 * np.sqrt(np.clip(1 - (u / rx) ** 2, 0, 1))
                lash = np.maximum(lash, (1 - _suave(np.abs(arco), 2, 5)) * (np.abs(u) < rx * .97))
    r = cv2.remap(im, x.astype(np.float32), y.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    if lash is not None: r[..., :3] = r[..., :3] * (1 - lash[..., None]) + np.array([38, 14, 18], np.float32) * lash[..., None]
    # brilho neon em volta: separa o cabelo escuro de qualquer fundo
    al = r[..., 3] / 255
    cheio = cv2.dilate((al > .5).astype(np.float32), np.ones((7, 7), np.uint8))
    perto, longe = cv2.GaussianBlur(cheio, (0, 0), 6), cv2.GaussianBlur(cheio, (0, 0), 26)
    a2 = np.clip(perto * .75 + longe * .5, 0, 1)
    cor = (np.array([240, 190, 255], np.float32) * perto[..., None] + np.array([170, 20, 255], np.float32) * (1 - perto)[..., None]) * a2[..., None]
    rgb = r[..., :3] + cor * (1 - al[..., None]); a = al + a2 * (1 - al)
    rgb = rgb / np.maximum(a, 1e-3)[..., None]
    return Image.fromarray(np.dstack([np.clip(rgb, 0, 255), a * 255]).astype(np.uint8))


def existe(pasta, nome): return (pasta / f"{nome}.png").exists()


def pose(nome, pasta, t, voz, impulso):
    """voz 0-4; impulso = segundos desde o último destaque (-1 se nenhum). Devolve (sprite, dy, esc, rot)."""
    fase = sum(map(ord, nome)) % 7
    soco = math.exp(-impulso * 5) if impulso >= 0 else 0
    pisca = t > .8 and (t + fase) % 2.7 < .12
    giro = round(3.2 * math.sin(t * 2.3 + fase) + 2 * math.sin(t * 5.1) * (voz > 0) - 5 * soco * math.cos(impulso * 14))
    dy = -abs(math.sin(t * 5.2 + fase)) * 9 - 46 * soco * abs(math.sin(min(impulso, .5) * 9))
    return _sprite(str(pasta), nome, voz, pisca, giro), dy, 1 + .035 * soco, .012 * math.sin(t * 1.9 + fase)
