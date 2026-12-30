"""Desenha cada quadro: fundo em movimento, palavras gigantes que estouram na tela, cartão do CTA, capa."""
import json, math
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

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
    else:
        dx, dy = (_xx + t * 90) % 120 - 60, (_yy - t * 130) % 120 - 60
        v = (27 - np.sqrt(dx * dx + dy * dy)) / 2.5
    im = _mistura(np.clip(v + 0.5, 0, 1), a, b)
    d, (c1, c2) = ImageDraw.Draw(im), FAIXAS[tema]
    for y, s in ((0, 1), (H - 90, -1)):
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
    x0, y0 = math.floor(cx - w / 2), math.floor(cy - h / 2)
    ox, oy = x0 - cx, y0 - cy
    a, b, d, e = c / esc, s / esc, -s / esc, c / esc
    r = sp.transform((math.ceil(w) + 1, math.ceil(h) + 1), Image.AFFINE,
                     (a, b, a * ox + b * oy + sp.width / 2, d, e, d * ox + e * oy + sp.height / 2), Image.BICUBIC)
    m = r.getchannel("A")
    if alfa < 1: m = m.point(lambda v: int(v * alfa))
    im.paste(r.convert("RGB"), (x0, y0), m)


@lru_cache(None)
def sprite(texto, tam, cor, caixa):
    f = fonte(tam)
    x0, y0, x1, y1 = f.getbbox(texto)
    # altura fixa pela fonte: acento e cedilha cabem, e as linhas ficam alinhadas
    topo, base = (y0 if caixa else f.getbbox("Á")[1]), f.getbbox("H")[3]
    px, py = (int(tam * .16), int(tam * .10)) if caixa else (8, 8)
    s = Image.new("RGBA", (x1 - x0 + 2 * px, max(base, y1) - topo + 2 * py), (0, 0, 0, 0))
    d = ImageDraw.Draw(s)
    if caixa: d.rounded_rectangle((0, 0, s.width - 1, s.height - 1), int(tam * .09), fill=caixa)
    d.text((px - x0, py - topo), texto, font=f, fill=cor)
    return s


def diagramar(pagina, tema, y0=TOPO, y1=BASE):
    """Testa quebras de linha e fica com a de letra maior. Devolve [(unidade, sprite, cx, cy)]."""
    return max((_diagramar(pagina, tema, y0, y1, m) for m in (6, 9, 11, 14)), key=lambda x: x[0])[1]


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
                sp = [sprite(u.tela, tam, cor_d if dest else cor, caixa if dest else None) for u in l]
                if larg(sp) <= LARG or tam < 60: break
                tam = min(tam - 2, int(tam * LARG / larg(sp)))
            saida.append((l, sp, tam, larg(sp)))
        return saida

    k, vao = 1.0, 26
    while True:
        ls = montar(k)
        alt = sum(max(s.height for s in sp) for _, sp, _, _ in ls) + vao * (len(ls) - 1)
        if alt <= y1 - y0 or k < .3: break
        k *= .94
    y, fora = (y0 + y1) / 2 - alt / 2, []
    for l, sp, tam, larg in ls:
        h, x = max(s.height for s in sp), W / 2 - larg / 2
        for u, s in zip(l, sp):
            fora.append((u, s, x + s.width / 2, y + h / 2))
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


class Filme:
    def __init__(self, r, pasta, fim):
        self.fim, self.telas = fim, []
        padroes = ["listras", "bolas", "raios"]
        ultimo = None
        for ci, c in enumerate(r["cenas"]):
            tipo = c.get("tipo", "normal")
            tema = c.get("tema", MARCA["tema_cta"] if tipo == "cta" else MARCA["ordem_temas"][ci % len(MARCA["ordem_temas"])])
            if tema == ultimo and "tema" not in c: tema = (tema + 1) % len(TEMAS)
            ultimo = tema
            cart = None
            if c.get("cartao"):
                ds = [u.t for p in c["paginas"] for u in p if u.destaque]
                cart = (cartao(c["cartao"].upper(), r.get("arroba") or MARCA["arroba"] or MARCA["nome"]), ds[0] if ds else c["t0"])
            img = foto(str(Path(pasta) / c["imagem"])) if c.get("imagem") else None
            for pi, p in enumerate(c["paginas"]):
                y0, y1 = (TOPO + 700, BASE) if img else (TOPO + 380, BASE) if cart else (TOPO, BASE)
                self.telas.append(dict(
                    t=0.0 if not self.telas else p[0].t - .05, cena=c["t0"] - .05, ci=ci, pi=pi, tema=tema,
                    padrao="raios" if tipo != "normal" else padroes[ci % 3], itens=diagramar(p, tema, y0, y1),
                    img=img, cart=cart, gancho=ci == 0 and pi == 0))
        for a, b in zip(self.telas, self.telas[1:] + [None]): a["fim"] = b["t"] if b else fim

    def eventos(self):
        ev, notif = [(0, "impacto")], set()
        for t in self.telas[1:]: ev.append((t["t"], "clique" if t["pi"] == 0 else "passagem"))
        for t in self.telas:
            if t["cart"]: notif.add(t["cart"][1])
        # CTA sem cartão também notifica, no destaque
        if not notif:
            ds = [u.t for u, *_ in self.telas[-1]["itens"]]
            notif.add(ds[0])
        return ev + [(n, "notificacao") for n in notif]

    def quadro(self, n):
        t = n / FPS
        i = max(k for k, s in enumerate(self.telas) if s["t"] <= t + 1e-6)
        s = self.telas[i]
        dt, dur = t - s["t"], s["fim"] - s["t"]
        im = fundo(s["padrao"], s["tema"], t)
        # câmera: soco no corte + zoom lento que alterna aproximar/afastar
        p = dt / max(dur, .4)
        zoom = (1 + .07 * p) if i % 2 == 0 else (1.07 - .07 * p)
        zoom += .10 * max(0, 1 - dt / .16) ** 2
        tx = ty = 0
        if s["gancho"] and dt < .45:
            f = 26 * (1 - dt / .45)
            tx, ty = f * math.sin(n * 2.7), f * math.cos(n * 3.9)
        bal = math.sin(t * 2.4)

        def por(sp, x, y, esc=1., rot=0.):
            colar(im, sp, W / 2 + (x - W / 2) * zoom + tx, 880 + (y - 880) * zoom + ty, esc * zoom, rot)

        if s["img"]:
            por(s["img"], W / 2, TOPO + 330 + 10 * bal, estouro(t - s["cena"], .28), .025 * bal)
        if s["cart"] and t >= s["cart"][1] - .05:
            q = t - s["cart"][1] + .05
            por(s["cart"][0], W / 2, TOPO + 170 - 500 * max(0, 1 - q / .18) ** 2 + 6 * bal,
                1 + .05 * math.exp(-q * 5) * math.sin(q * 26), .012 * bal)
        for u, sp, x, y in s["itens"]:
            q = 1 if s["gancho"] and u is s["itens"][0][0] else t - u.t + .05   # 1º quadro nunca vazio
            por(sp, x, y, estouro(q), (-.035 + .012 * bal) if u.destaque else 0)
        ImageDraw.Draw(im).rectangle((0, 90, int(W * t / self.fim), 106), fill=TEMAS[s["tema"]][3])
        if n in (1, 2): im = Image.blend(im, Image.new("RGB", im.size, BRANCO), .6 - .2 * n)    # quadro 0 fica limpo: vira miniatura
        return im


def capa(texto, arquivo, tema=1, imagem=None):
    """Título na faixa central 3:4, que é o que aparece na grade do perfil."""
    from roteiro import ler_fala
    unidades = [u for p in ler_fala(texto) for u in p]
    im = fundo("raios", tema, .4)
    if imagem: colar(im, foto(imagem), W / 2, 640, 1, -.04)
    for u, sp, x, y in diagramar(unidades, tema, 1000 if imagem else 340, 1580): colar(im, sp, x, y, 1, -.035 if u.destaque else 0)
    im.save(arquivo)
