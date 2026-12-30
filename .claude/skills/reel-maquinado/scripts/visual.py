"""Desenha cada quadro: fundo, letras com efeito, partículas, cartões, avatares, transições e capa."""
import json, math
from functools import lru_cache
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps
import avatares
import labial
from roteiro import normalizar

W, H, FPS = 1080, 1920, 30
ASSETS = Path(__file__).parent.parent / "assets"
MARCA = json.loads((ASSETS / "marca.json").read_text(encoding="utf-8"))   # tudo que muda de uma marca para outra
FONTE = str(ASSETS / MARCA["fonte"])
# Área livre da interface do Instagram: nada importante fora daqui
TOPO, BASE, LARG = 260, 1500, 900
PRETO, BRANCO = (16, 16, 18), (255, 255, 255)
_cor = lambda h: tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))
# fundo, fundo claro do padrão, texto, caixa do destaque, texto do destaque
TEMAS = [tuple(_cor(h) for h in t["cores"]) for t in MARCA["temas"]]
FAIXAS = [tuple(_cor(h) for h in t["faixa"]) for t in MARCA["temas"]]
_yy, _xx = np.mgrid[0:H:2, 0:W:2].astype(np.float32)
_ang = np.arctan2(_yy - H * 0.46, _xx - W / 2)
_raio = np.hypot(_yy - H * 0.46, _xx - W / 2)
_rng = np.random.default_rng(3)
AVATARES = ASSETS / "avatares"


def _luz(c): return .3 * c[0] + .59 * c[1] + .11 * c[2]
def _sombra(tema):
    """Cor da profundidade 3D da letra: forte em fundo escuro, fechada em fundo claro."""
    f = TEMAS[tema][0]
    if _luz(TEMAS[tema][2]) < 90: return tuple(int(c * .55 + 255 * .0) for c in f)
    return FAIXAS[tema][1] if _luz(f) < 40 else tuple(int(c * .32) for c in f)


_rng_linhas = _rng.random((8, 180)).astype(np.float32)


@lru_cache(None)
def fonte(tam): return ImageFont.truetype(FONTE, tam)


def _mistura(m, a, b):
    m = m[..., None]
    img = np.uint8(np.array(a, np.float32) * (1 - m) + np.array(b, np.float32) * m)
    return Image.fromarray(img).resize((W, H), Image.BILINEAR)


def fundo(padrao, tema, t):
    a, b = TEMAS[tema][:2]
    if padrao == "raios": v = np.sin(_ang * 11 + t * 1.3) * 14
    elif padrao == "listras": v = np.sin((_xx + _yy) / 38 - t * 5) * 9
    elif padrao == "grade":      # chão de neon correndo na direção da câmera
        z = 260 / np.maximum(np.abs(_yy - H * .42), 6)
        u, w = (_xx - W / 2) * z / 190, z * 2.2 + t * 2.2
        v = np.maximum(.06 * (1 + z * .4) - np.abs(u - np.round(u)), .06 * (1 + z) - np.abs(w - np.round(w))) * 26
        v = np.minimum(v, .8) * np.clip(np.abs(_yy - H * .42) / 260, 0, 1)
    elif padrao == "velocidade":  # linhas de mangá
        g = _rng_linhas[int(t * 12) % 8][((_ang + np.pi) * 28).astype(int) % 180]
        v = (g - .62) * 9 * np.clip((_raio - 330 - 260 * g) / 160, 0, 1) - .5
    else:
        dx, dy = (_xx + t * 90) % 120 - 60, (_yy - t * 130) % 120 - 60
        v = (27 - np.sqrt(dx * dx + dy * dy)) / 2.5
    im = _mistura(np.clip(v + 0.5, 0, 1), a, b)
    return faixa(im, tema, t)


def faixa(im, tema, t, so_baixo=False):
    d, (c1, c2) = ImageDraw.Draw(im), FAIXAS[tema]
    for y, s in ((0, 1), (H - 90, -1))[so_baixo:]:
        d.rectangle((0, y, W, y + 90), fill=c1)
        if MARCA["estilo_faixa"] == "seguranca":     # listras de fábrica
            passo = 120
            o = (t * 160 * s) % passo
            for x in range(-2 * passo, W + passo, passo):
                d.polygon([(x + o, y + 90), (x + o + 60, y + 90), (x + o + 150, y), (x + o + 90, y)], fill=c2)
        else:                                        # "onda": barras de áudio de uma timeline de edição
            for k in range(36):
                h = 10 + 28 * abs(math.sin(t * 5 * s + k * .9) * math.cos(t * 3.1 + k * .37))
                d.rounded_rectangle((k * 30 + 7, y + 45 - h, k * 30 + 23, y + 45 + h), 8, fill=c2)
    return im


def colar(im, sp, cx, cy, esc=1.0, rot=0.0, alfa=1.0):
    """Cola com escala/rotação em posição fracionária (zoom lento sem tremer)."""
    if esc <= 0.02 or alfa <= 0: return
    c, s = math.cos(rot), math.sin(rot)
    w = (abs(sp.width * c) + abs(sp.height * s)) * esc + 4
    h = (abs(sp.width * s) + abs(sp.height * c)) * esc + 4
    # só a parte visível, em cor pré-multiplicada (sem borda escura)
    x0, y0 = max(0, math.floor(cx - w / 2)), max(0, math.floor(cy - h / 2))
    x1, y1 = min(W, math.ceil(cx + w / 2) + 1), min(H, math.ceil(cy + h / 2) + 1)
    if x1 <= x0 or y1 <= y0: return
    if not hasattr(sp, "_pm"):
        a = np.array(sp); a[..., :3] = (a[..., :3].astype(np.uint16) * a[..., 3:] + 127) // 255; sp._pm = a
    m = np.array([[c * esc, -s * esc, cx - x0 - (c * sp.width - s * sp.height) * esc / 2],
                  [s * esc, c * esc, cy - y0 - (s * sp.width + c * sp.height) * esc / 2]])
    r = cv2.warpAffine(sp._pm, m, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    if alfa < 1: r = cv2.convertScaleAbs(r, alpha=alfa)
    inv = cv2.cvtColor(cv2.bitwise_not(r[..., 3]), cv2.COLOR_GRAY2RGB)
    base = cv2.multiply(np.asarray(im.crop((x0, y0, x1, y1))), inv, scale=1 / 255)
    im.paste(Image.fromarray(cv2.add(base, r[..., :3])), (x0, y0))


@lru_cache(None)
def sprite(texto, tam, cor, caixa, sombra=None):
    f = fonte(tam)
    x0, y0, x1, y1 = f.getbbox(texto)
    # altura fixa pela fonte: acento e cedilha cabem, e as linhas ficam alinhadas
    topo, base = (y0 if caixa else f.getbbox("Á")[1]), f.getbbox("H")[3]
    px, py = (int(tam * .16), int(tam * .10)) if caixa else (8, 8)
    z = int(tam * .055) if sombra else 0
    w, h = x1 - x0 + 2 * px, max(base, y1) - topo + 2 * py
    s = Image.new("RGBA", (w + z, h + z), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    for k in range(z, -1, -1):
        c = sombra if k else None
        if caixa: d.rounded_rectangle((k, k, w - 1 + k, h - 1 + k), int(tam * .09), fill=c or caixa)
        if not caixa or not k: d.text((px - x0 + k, py - topo + k), texto, font=f, fill=c or cor)
    return s


_tintos = {}
def tingir(sp, cor):
    k = (id(sp), cor)
    if k not in _tintos: _tintos[k] = _tingir(sp, cor)     # sprites ficam vivos no cache de sprite()
    return _tintos[k]


def _tingir(sp, cor):
    s = Image.new("RGBA", sp.size, cor + (0,)); s.putalpha(sp.getchannel("A")); return s


@lru_cache(None)
def letras(texto, tam, cor, sombra):
    """Cada letra separada, com o deslocamento em relação ao centro da palavra."""
    f = fonte(tam); tot = f.getlength(texto); r = []
    for i, ch in enumerate(texto):
        if ch != " ": r.append((sprite(ch, tam, cor, None, sombra), f.getlength(texto[:i]) + f.getlength(ch) / 2 - tot / 2))
    return r


def diagramar(pagina, tema, y0=TOPO, y1=BASE):
    """Testa quebras de linha e fica com a de letra maior. Devolve [(unidade, sprite, cx, cy)]."""
    return max((_diagramar(pagina, tema, y0, y1, m) for m in (6, 9, 11, 14, 20)), key=lambda x: x[0])[1]


def _diagramar(pagina, tema, y0, y1, max_letras):
    linhas = []
    for u in pagina:
        if not linhas or u.destaque or linhas[-1][-1].destaque or sum(len(k.tela) + 1 for k in linhas[-1]) + len(u.tela) > max_letras:
            linhas.append([u])
        else: linhas[-1].append(u)
    _, _, cor, caixa, cor_d = TEMAS[tema]

    def montar(k):
        saida = []
        for l in linhas:
            dest = l[0].destaque
            tam = int((420 if dest else 350) * k)
            larg = lambda s: sum(x.width for x in s) + tam * .16 * (len(s) - 1)
            while True:
                sp = [sprite(u.tela, tam, cor_d if dest else cor, caixa if dest else None, _sombra(tema)) for u in l]
                if larg(sp) <= LARG or tam < 60: break
                tam = min(tam - 2, int(tam * LARG / larg(sp)))
            saida.append((l, sp, tam, larg(sp)))
        return saida

    k, vao = 1.0, 26
    while True:
        ls = montar(k)
        alt = sum(max(s.height for s in sp) for _, sp, _, _ in ls) + vao * (len(ls) - 1)
        if alt <= y1 - y0 or k < .12: break
        k *= .94
    y, fora = (y0 + y1) / 2 - alt / 2, []
    for l, sp, tam, larg in ls:
        h, x = max(s.height for s in sp), W / 2 - larg / 2
        for u, s in zip(l, sp):
            fora.append((u, s, x + s.width / 2, y + h / 2, tam))
            x += s.width + tam * .16
        y += h + vao
    nota = min(tam for _, _, tam, _ in ls)
    if any(len(l) == 1 and len(l[0].tela) <= 2 for l in linhas): nota *= .7    # "O" ou "A" sozinho na linha
    return nota, fora


def estouro(dt, d=.2):
    """0 -> passa de 1 -> assenta em 1."""
    if dt <= 0: return 0
    if dt >= d: return 1
    p = dt / d - 1
    return 1 + 2.9 * p ** 3 + 1.9 * p ** 2


@lru_cache(None)
def cartao(texto, arroba):
    """Comentário grande que cai na tela junto com o som de notificação."""
    s = Image.new("RGBA", (960, 330), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    d.rounded_rectangle((8, 14, 959, 329), 60, fill=(0, 0, 0, 110))
    d.rounded_rectangle((0, 0, 950, 316), 60, fill=BRANCO)
    d.ellipse((44, 68, 224, 248), fill=_cor(MARCA["cor_avatar"]))
    d.text((134, 158), arroba.strip("@")[:1].upper(), font=fonte(120), fill=BRANCO, anchor="mm")
    d.text((262, 88), "NOVO COMENTÁRIO", font=fonte(62), fill=(110, 110, 116), anchor="lm")
    tam = 150
    while fonte(tam).getlength(texto) > 650: tam -= 4
    d.text((262, 204), texto, font=fonte(tam), fill=PRETO, anchor="lm")
    return s


@lru_cache(None)
def foto(arq):
    im = ImageOps.exif_transpose(Image.open(arq)).convert("RGBA")
    if im.getchannel("A").getextrema()[0] < 250:           # PNG recortado: solto na tela
        return ImageOps.contain(im, (860, 640), Image.LANCZOS)
    im = ImageOps.contain(im, (820, 600), Image.LANCZOS)   # foto comum: moldura
    q = Image.new("RGBA", (im.width + 36, im.height + 36), BRANCO + (255,))
    q.paste(im, (18, 18))
    return q


@lru_cache(None)
def carta(texto, cor, marca, larg):
    """Cartão com o nome de plataforma, ano ou item. marca: 'x', 'ok' ou None."""
    h = 176; s = Image.new("RGBA", (larg + 14, h + 14), (0, 0, 0, 0)); d = ImageDraw.Draw(s)
    d.rounded_rectangle((14, 14, larg + 13, h + 13), 34, fill=(8, 6, 20))
    d.rounded_rectangle((0, 0, larg - 1, h - 1), 34, fill=cor, outline=(8, 6, 20), width=7)
    tinta = BRANCO if _luz(cor) < 150 else (14, 11, 31)
    x = 40
    if marca == "ok":
        d.ellipse((28, 40, 124, 136), fill=BRANCO); d.line([(50, 90), (70, 110), (104, 66)], fill=(16, 150, 90), width=15, joint="curve"); x = 146
    tam = 138
    while fonte(tam).getlength(texto) > larg - x - 36: tam -= 3
    if marca == "ok": d.text((x, h / 2), texto, font=fonte(tam), fill=tinta, anchor="lm")
    else: d.text((larg / 2, h / 2), texto, font=fonte(tam), fill=tinta, anchor="mm")
    return s


@lru_cache(None)
def xis(lado):
    s = Image.new("RGBA", (lado, lado), (0, 0, 0, 0)); d = ImageDraw.Draw(s); m = lado * .16
    for w, c in ((lado * .27, BRANCO), (lado * .17, (255, 45, 70))):
        for a, b in (((m, m), (lado - m, lado - m)), ((lado - m, m), (m, lado - m))): d.line([a, b], fill=c, width=int(w))
    return s


@lru_cache(None)
def botao(texto):
    s = Image.new("RGBA", (880, 214), (0, 0, 0, 0)); d = ImageDraw.Draw(s)
    d.rounded_rectangle((0, 18, 879, 213), 98, fill=(8, 6, 20)); d.rounded_rectangle((0, 0, 879, 190), 95, fill=(182, 255, 0), outline=(8, 6, 20), width=8)
    tam = 130
    while fonte(tam).getlength(texto) > 760: tam -= 3
    d.text((440, 95), texto, font=fonte(tam), fill=(10, 0, 20), anchor="mm"); return s


@lru_cache(None)
def seta():
    s = Image.new("RGBA", (190, 220), (0, 0, 0, 0))
    p = [(62, 8), (128, 8), (128, 108), (182, 108), (95, 210), (8, 108), (62, 108)]
    d = ImageDraw.Draw(s); d.polygon(p, fill=(182, 255, 0)); d.line(p + p[:2], fill=(8, 6, 20), width=11, joint="curve"); return s


EFEITOS = ["pancada", "letras", "lado", "giro", "maquina", "queda"]
TRANSICOES = ["diagonal", "chicote", "zoom", "persiana"]
SEQ_FUNDO = ["velocidade", "grade", "raios", "bolas", "listras"]
T_TRANS = .2


ks_ = lambda c: c.get("cartas", [])


class Filme:
    def __init__(self, r, pasta, fim, x=None, sr=48000):
        self.fim, self.telas, self.cenas = fim, [], []
        n = int(fim * FPS) + 2
        # boca: volume da voz em 5 níveis, um por quadro
        e = np.array([np.sqrt(np.mean(x[int(i * sr / FPS):int((i + 1) * sr / FPS) + 1] ** 2)) if x is not None and int(i * sr / FPS) < len(x) else 0 for i in range(n)])
        self.forca = np.convolve(np.clip(e / max(1e-6, np.percentile(e, 92)), 0, 1), np.hanning(11) / np.hanning(11).sum(), "same")   # move a cabeça
        us = [u for c in r["cenas"] for u in c["todas"]]
        self.fala = labial.trilha(x, sr, us, FPS, n)[0] if x is not None and any(c.get("avatar") for c in r["cenas"]) else [(0, 1)] * n
        ultimo, nu = None, 0
        for ci, c in enumerate(r["cenas"]):
            tipo = c.get("tipo", "normal")
            tema = c.get("tema", MARCA["tema_cta"] if tipo == "cta" else MARCA["ordem_temas"][ci % len(MARCA["ordem_temas"])])
            if tema == ultimo and "tema" not in c: tema = (tema + 1) % len(TEMAS)
            ultimo = tema
            cart = None
            if c.get("cartao"):
                ds = [u.t for u in c["todas"] if u.destaque]
                cart = (cartao(c["cartao"].upper(), r.get("arroba") or MARCA["arroba"] or MARCA["nome"]), ds[0] if ds else c["t0"])
            img = foto(str(Path(pasta) / c["imagem"])) if c.get("imagem") else None
            av = c.get("avatar", [])
            av = [av] if isinstance(av, str) else list(av)
            for a in av:
                if not avatares.existe(AVATARES, a): print(f"AVISO: falta assets/avatares/{a}.png; a cena {ci + 1} vai sem esse avatar")
            av = [a for a in av if avatares.existe(AVATARES, a)]
            perto = c.get("plano") == "perto" and av and not ks_(c)
            # cartões: 1 coluna até 3, 2 colunas acima
            cs, ks = [], c.get("cartas", [])
            col = 1 if len(ks) <= 3 else 2; lg = 880 if col == 1 else 450
            y0c = 620 if av else 760
            for i, (k, u) in enumerate(zip(ks, c["cartas_u"])):
                lin, co = divmod(i, col); solo = col == 2 and i == len(ks) - 1 and co == 0
                cx = W / 2 if col == 1 or solo else W / 2 + (co * 2 - 1) * 232
                cs.append((u.t, carta(k["texto"].upper(), _cor(k.get("cor", "#FFFFFF")), k.get("marca"), lg), cx, y0c + lin * 200, k.get("marca") == "x", i))
            y0, y1 = TOPO, BASE
            if img: y0 = TOPO + 700
            elif cart: y0 = TOPO + 380
            if av and not img: y1 = 800 if perto else 1000
            if cs: y0, y1 = 190, y0c - 115
            if c.get("botao"): y1 = 760
            cena = dict(t=c["t0"] - .05, tema=tema, img=img, cart=cart, av=av, cartas=cs, ci=ci, lado=c.get("lado", 0), pose=c.get("pose", ci % 2),
                        esc=.74 if cs else 1.3 if perto else .8 if c.get("botao") else 1.1 if len(av) < 2 else .7,
                        botao=botao(c["botao"].upper()) if c.get("botao") else None, trans=TRANSICOES[ci % len(TRANSICOES)],
                        padrao=c.get("fundo", "velocidade" if tipo == "gancho" else "raios" if tipo == "cta" else SEQ_FUNDO[(ci + 1) % 5]),
                        golpes=sorted([u.t for u in c["todas"] if u.destaque] + [k[0] for k in cs]))
            if ci == 0: cena["t"] = 0.0
            cena["entrou"] = {a: (self.cenas[-1]["entrou"][a] if self.cenas and a in self.cenas[-1]["av"] else cena["t"] if ci else -1) for a in av}
            self.cenas.append(cena)
            for pi, p in enumerate(c["paginas"]):
                vis = [u for u in p if u not in c["cartas_u"] and not (cs and normalizar(u.fala) in ("e", "a", "na", "pelas", "de"))]
                if cs and not vis: continue
                itens = []
                for it in diagramar(vis, tema, y0, y1):
                    ef = c.get("efeito") or ("impacto" if it[0].destaque else EFEITOS[(nu // 2) % len(EFEITOS)]); nu += 1
                    itens.append(it + (ef,))
                self.telas.append(dict(t=cena["t"] if pi == 0 else vis[0].t - .05, cena=cena, ci=ci, pi=pi, itens=itens, gancho=not self.telas))
            if not self.telas or self.telas[-1]["cena"] is not cena:
                self.telas.append(dict(t=cena["t"], cena=cena, ci=ci, pi=0, itens=[], gancho=not self.telas))
        for a, b in zip(self.telas, self.telas[1:] + [None]): a["fim"] = b["t"] if b else fim

    def eventos(self):
        ev = [(0, "impacto")]
        for s in self.telas[1:]:
            ev.append((s["t"], "passagem" if s["pi"] else "corte"))
            if s["pi"] == 0: ev.append((s["t"], "clique"))
        for c in self.cenas:
            for t in c["golpes"]:
                if t > .2 and t not in [k[0] for k in c["cartas"]]: ev.append((t - .02, "pancada"))
            for t, _, _, _, riscado, _ in c["cartas"]:
                ev.append((t, "pop"))
                if riscado: ev.append((t + .28, "erro"))
            if c["cart"]: ev.append((c["cart"][1], "notificacao"))
        u = self.cenas[-1]
        ev.append((u["t"] - .7, "subida"))
        if not u["cart"]: ev.append((u["golpes"][0] if u["golpes"] else u["t"], "notificacao"))
        return ev

    def quadro(self, n):
        t = n / FPS
        i = max(k for k, s in enumerate(self.telas) if s["t"] <= t + 1e-6)
        s = self.telas[i]
        im = self._tela(i, n, t)
        q = (t - s["cena"]["t"]) / T_TRANS
        if s["ci"] and 0 <= q < 1:                      # transição sobre a cena anterior, que continua viva
            ant = max(k for k in range(i + 1) if self.telas[k]["ci"] < s["ci"])
            im = self._transicao(self._tela(ant, n, t), im, s["cena"]["trans"], 1 - (1 - q) ** 2.2, s["cena"]["tema"])
        ImageDraw.Draw(im).rectangle((0, 90, int(W * t / self.fim), 106), fill=TEMAS[s["cena"]["tema"]][3])
        if n in (1, 2): im = Image.blend(im, Image.new("RGB", im.size, BRANCO), .6 - .2 * n)    # quadro 0 fica limpo: vira miniatura
        return im

    def _transicao(self, a, b, tipo, p, tema):
        cor = TEMAS[tema][3]
        if tipo == "chicote":
            d = int(W * p); r = Image.new("RGB", (W, H)); r.paste(a, (-d, 0)); r.paste(b, (W - d, 0))
            g = r.resize((W // 24, H // 2), Image.BOX).resize((W, H), Image.BILINEAR)       # borrão de movimento
            return Image.blend(r, g, .75 * (1 - p))
        if tipo == "zoom":
            k = 1 + 1.4 * p; w, h = int(W / k), int(H / k)
            z = a.resize((W, H), Image.BILINEAR, box=((W - w) / 2, (H - h) / 2, (W + w) / 2, (H + h) / 2))
            return Image.blend(z, b, min(1, p * 1.15))
        m = Image.new("L", (W, H), 0); f = Image.new("L", (W, H), 0); dm, df = ImageDraw.Draw(m), ImageDraw.Draw(f)
        if tipo == "diagonal":
            x = -500 + (W + 1000) * p
            dm.polygon([(-900, 0), (x + 250, 0), (x - 250, H), (-900, H)], fill=255)
            df.polygon([(x + 250, 0), (x + 420, 0), (x - 80, H), (x - 250, H)], fill=255)
        else:
            for k in range(6):
                q = min(1, max(0, p * 1.7 - k * .14)); y = k * H // 6; w = W * q; e = min(W, w + 130 * (q > 0))
                bx = (lambda l, r_: (l, r_)) if k % 2 else (lambda l, r_: (W - r_, W - l))
                l, r_ = bx(0, w); dm.rectangle((l, y, r_, y + H // 6), fill=255 if q else 0)
                l, r_ = bx(w, e); df.rectangle((l, y, r_, y + H // 6), fill=255 if 0 < q < 1 else 0)
        a.paste(b, (0, 0), m); a.paste(cor, (0, 0, W, H), f)
        return a

    def _tela(self, i, n, t):
        s = self.telas[i]; c = s["cena"]; tema = c["tema"]
        dt, dur = t - s["t"], s["fim"] - s["t"]
        im = fundo(c["padrao"], tema, t); d = ImageDraw.Draw(im)
        # câmera: soco no corte + zoom lento que alterna aproximar/afastar + tremida nos golpes
        p = min(1.3, dt / max(dur, .4))
        zoom = (1 + .06 * p) if i % 2 == 0 else (1.06 - .06 * p)
        zoom += .10 * max(0, 1 - dt / .16) ** 2
        passados = [g for g in c["golpes"] if g <= t + .05]
        imp = t - passados[-1] + .05 if passados else -1
        f = 30 * max(0, 1 - dt / .45) if s["gancho"] else 22 * math.exp(-imp * 11) if imp >= 0 else 0
        tx, ty = f * math.sin(n * 2.7), f * math.cos(n * 3.9)
        bal = math.sin(t * 2.4)
        px = lambda x: W / 2 + (x - W / 2) * zoom + tx
        py = lambda y: 880 + (y - 880) * zoom + ty

        def por(sp, x, y, esc=1., rot=0., alfa=1.): colar(im, sp, px(x), py(y), esc * zoom, rot, alfa)

        for it in s["itens"]: self._estilhacos(im, px, py, it, t, tema)
        # personagens atrás do texto
        for k, nome in enumerate(c["av"]):
            x = W / 2 + 130 * c["lado"] if len(c["av"]) == 1 else (290, 800)[k]
            sp, dy, ex, rot = avatares.pose(nome, AVATARES, t, self.fala[min(n, len(self.fala) - 1)], float(self.forca[min(n, len(self.forca) - 1)]), imp, c["pose"])
            q, e = t - c["entrou"][nome], c["esc"] * ex
            por(sp, x, 1900 - sp.height * e / 2 + dy * c["esc"] + 900 * (1 - estouro(q, .3)), e, rot)
        if c["av"]: faixa(im, tema, t, True); d = ImageDraw.Draw(im)
        if c["img"]: por(c["img"], W / 2, TOPO + 330 + 10 * bal, estouro(t - c["t"], .28), .025 * bal)
        if c["cart"] and t >= c["cart"][1] - .05:
            q = t - c["cart"][1] + .05
            por(c["cart"][0], W / 2, TOPO + 170 - 500 * max(0, 1 - q / .18) ** 2 + 6 * bal, 1 + .05 * math.exp(-q * 5) * math.sin(q * 26), .012 * bal)
        for tk, sp, x, y, riscado, k in c["cartas"]:
            q = t - tk + .05
            if q <= 0: continue
            lado = 1 if k % 2 else -1
            v = max(0, 1 - q / .2) ** 2
            por(sp, x + lado * 760 * v, y + 5 * math.sin(t * 3 + k), 1 + .16 * math.exp(-q * 7) * math.sin(q * 28), lado * (.5 * v + .018) + .01 * bal)
            if riscado and q > .28:
                z = q - .28; por(xis(210), x + sp.width * .36, y, 1 + 1.6 * max(0, 1 - z / .13), .06 * math.sin(k * 5), min(1, z / .06))
        if c["botao"]:
            q = t - c["t"] - .15
            pul = 1 + .045 * max(0, math.sin(t * 7.5)) ** 2
            por(c["botao"], W / 2, 900, estouro(q, .26) * pul, .01 * bal)
            if q > .3:
                for xx in (125, 955): por(seta(), xx, 1130 + 38 * abs(math.sin(t * 6)), .95)
        for it in s["itens"]: self._palavra(im, por, px, py, it, t, bal, tema, s["gancho"] and it is s["itens"][0], n)
        return im

    def _estilhacos(self, im, px, py, it, t, tema):
        """Onda de choque e estilhaços do destaque. Ficam atrás do avatar para não cobrir o rosto."""
        u, _, x, y, _, ef = it
        q = t - u.t + .05
        if ef != "impacto" or q <= 0: return
        _, _, cor, caixa, _ = TEMAS[tema]
        d = ImageDraw.Draw(im)
        if q < .32:                         # onda de choque
            r = 120 + 1900 * q; w = int(46 * (1 - q / .32)) + 1
            d.ellipse((px(x) - r, py(y) - r, px(x) + r, py(y) + r), outline=caixa, width=w)
        if q < .75:                         # estilhaços
            g = np.random.default_rng(int(u.t * 1000))
            for a, v, tm, k in zip(g.uniform(0, 6.28, 26), g.uniform(700, 1700, 26), g.uniform(26, 62, 26), range(26)):
                xx, yy = px(x) + math.cos(a) * v * q * (1 - .4 * q), py(y) + math.sin(a) * v * q * (1 - .4 * q) + 900 * q * q
                e, b = tm * (1 - q / .75), a + q * 9
                d.polygon([(xx + e * math.cos(b + j * 1.571), yy + e * .6 * math.sin(b + j * 1.571)) for j in range(4)], fill=(caixa, cor, FAIXAS[tema][1])[k % 3])

    def _palavra(self, im, por, px, py, it, t, bal, tema, ja, n):
        u, sp, x, y, tam, ef = it
        q = 1 if ja else t - u.t + .05          # 1º quadro nunca vazio
        if q <= 0: return
        _, _, cor, caixa, _ = TEMAS[tema]
        if ef == "impacto":
            esc = 1 + 2.2 * max(0, 1 - q / .12) ** 2 - .07 * math.exp(-q * 9) * math.sin(q * 40) + .022 * math.sin(t * 7.5)
            rot = -.035 + .012 * bal
            if .06 < q < .34 or (q > .6 and int(t * 30) % 38 < 3):     # falha digital
                k = 16 * math.sin(n * 5.1)
                por(tingir(sp, (255, 0, 90)), x - 14 - k, y + 4, esc, rot, .75); por(tingir(sp, (0, 235, 255)), x + 14 + k, y - 4, esc, rot, .75)
            por(sp, x, y, esc, rot, min(1, q / .05)); return
        if ef == "letras" or ef == "maquina" or ef == "queda":
            ls = letras(u.tela, tam, cor, _sombra(tema)); passo = min(.035, .22 / len(ls))
            for k, (l, dx) in enumerate(ls):
                z = q - k * passo
                if z <= 0: continue
                if ef == "letras": por(l, x + dx, y + 8 * math.sin(t * 6 + k * .7) * min(1, z * 2), estouro(z, .16))
                elif ef == "queda": por(l, x + dx, y - 420 * max(0, 1 - z / .15) ** 2 - 34 * abs(math.sin(min(z, .4) * 7.85)) * math.exp(-z * 6), 1, (.5 if k % 2 else -.5) * max(0, 1 - z / .2))
                else: por(l, x + dx, y, 1 + .5 * max(0, 1 - z / .08))
            return
        if ef == "pancada": por(sp, x, y, 1 + 1.7 * max(0, 1 - q / .11) ** 2 - .05 * math.exp(-q * 10) * math.sin(q * 38), 0, min(1, q / .05))
        elif ef == "lado":
            lado = 1 if int(u.t * 100) % 2 else -1; v = max(0, 1 - q / .17) ** 2
            if v > .01:
                for k in (3, 2, 1): por(sp, x + lado * (900 * v + 90 * k * v ** .5), y, 1, 0, .16 * (4 - k) / 1.5)
            por(sp, x + lado * 900 * v - lado * 26 * math.exp(-q * 9) * math.sin(q * 30), y)
        else: por(sp, x, y, estouro(q), 1.1 * max(0, 1 - q / .2) ** 2 + .015 * bal)


def capa(texto, arquivo, tema=1, imagem=None, avatar=None):
    """Título na faixa central 3:4, que é o que aparece na grade do perfil."""
    from roteiro import ler_fala
    unidades = [u for p in ler_fala(texto) for u in p]
    im = fundo("raios", tema, .4)
    if imagem: colar(im, foto(imagem), W / 2, 640, 1, -.04)
    nomes = [n for n in (avatar or [])]
    for k, nome in enumerate(nomes):
        if not avatares.existe(AVATARES, nome): continue
        sp, _, ex, _ = avatares.pose(nome, AVATARES, .5, (6.5, .6), .4, -1); e = (.98 if len(nomes) == 1 else .7) * ex
        colar(im, sp, W / 2 if len(nomes) == 1 else (290, 800)[k], 1900 - sp.height * e / 2, e, 0)
    if nomes: faixa(im, tema, .4, True)
    for u, sp, x, y, _ in diagramar(unidades, tema, 1000 if imagem else 270, 1000 if nomes else 1580): colar(im, sp, x, y, 1, -.035 if u.destaque else 0)
    im.save(arquivo)
