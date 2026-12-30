"""Sincronia labial: palavra -> sons do português -> instante exato no áudio -> forma da boca em cada quadro."""
import re
import numpy as np

# som: (abertura 0-8, forma 0 larga .. 3 redonda, energia esperada, chiado esperado, duração típica em s)
SONS = {
    "a": (7.2, .9, 1., 0, .10), "A": (5.0, 1.0, .85, 0, .08), "é": (5.6, .3, .95, 0, .10), "e": (3.6, .2, .85, 0, .08), "i": (2.2, 0, .75, 0, .07),
    "ó": (6.0, 2.4, .95, 0, .10), "o": (4.0, 2.8, .85, 0, .08), "u": (3.2, 3.0, .7, 0, .07),
    "m": (0, 1.3, .5, 0, .07), "b": (0, 1.3, .25, 0, .06), "p": (0, 1.3, .08, 0, .07),
    "f": (.9, 1.1, .3, .8, .08), "v": (.9, 1.1, .45, .3, .06),
    "n": (2.0, 1.0, .55, 0, .06), "d": (1.8, 1.0, .35, .1, .05), "t": (1.6, 1.0, .12, .3, .06), "l": (2.8, 1.0, .65, 0, .06),
    "r": (2.6, 1.0, .5, .1, .05), "R": (3.0, 1.2, .4, .3, .07), "k": (2.4, 1.1, .1, .2, .07), "g": (2.4, 1.1, .3, 0, .06),
    "s": (1.3, .4, .35, 1., .09), "z": (1.3, .4, .45, .7, .07), "x": (1.7, 2.1, .4, 1., .09), "j": (1.7, 2.1, .5, .6, .07),
    "_": (0, 1.2, .0, 0, .05),
}
# palavras que não se leem como se escrevem
ESPECIAIS = {"shopee": "xopi", "tiktok": "tikitóki", "tiktokshop": "tikitókixópi", "tiktokshopping": "tikitókixópin", "instagram": "instagrAm",
             "youtube": "iutúbi", "whatsapp": "uótisapi", "max": "mékis", "pro": "pró", "ao": "au", "não": "nAu", "pra": "pra", "curiatelabs": "kriêitorlébis",
             "creatorlabs": "kriêitorlébis", "ok": "okêi", "que": "ki", "de": "ji", "te": "ti", "e": "i", "o": "u", "os": "us", "do": "du", "dos": "dus", "no": "nu", "se": "si", "me": "mi",
             "reel": "rriu", "reels": "rrius", "link": "linki", "online": "onlaini", "cupom": "kupõ"}
_U = "zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove".split()
_D = "_ _ vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split()
_C = "_ cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos".split()


def por_extenso(n):
    if n < 20: return _U[n]
    if n < 100: return _D[n // 10] + (" e " + _U[n % 10] if n % 10 else "")
    if n == 100: return "cem"
    if n < 1000: return _C[n // 100] + (" e " + por_extenso(n % 100) if n % 100 else "")
    if n < 1000000: return ("" if n < 2000 else por_extenso(n // 1000) + " ") + "mil" + (" e " + por_extenso(n % 1000) if n % 1000 else "")
    return str(n)


def sons(palavra):
    p = re.sub(r"[^a-zà-ú0-9A]", "", palavra.lower())
    if p.isdigit(): return [s for w in por_extenso(int(p)).split() for s in sons(w)]
    p = ESPECIAIS.get(p, p)
    p = re.sub(r"ões$", "oIs", p); p = re.sub(r"ães$", "AIs", p); p = re.sub(r"ão", "AU", p); p = re.sub(r"am$", "AU", p)
    for a, b in (("(?<=[aeiouáéíóúâêôãõA])s(?=[aeiouáéíóúâêôãõ])", "z"), ("lh", "li"), ("nh", "ni"), ("ch", "x"), ("sh", "x"), ("rr", "R"), ("ss", "s"), ("sc(?=[ei])", "s"), ("ç", "s"), ("qu(?=[eiéêí])", "k"), ("qu", "ku"),
                 ("gu(?=[eiéêí])", "g"), ("g(?=[eiéêí])", "j"), ("c(?=[eiéêí])", "s"), ("c", "k"), ("q", "k"), ("^r", "R"), ("ti|te$", "xi"), ("tes$", "xis"), ("di|de$", "ji"), ("des$", "jis"),
                 ("h", ""), ("w", "u"), ("y", "i"),
                 ("(?<=[aeiouáéíóúâêô])[mn](?=[tdkgszxjfvlrR]|$)", "~"), ("(?<=[aeiouáéíóúâêô])m(?=[pb])", "~"), ("l(?=[^aeiouáéíóúâêôãõA]|$)", "U"), ("e$", "i"), ("es$", "is"), ("o$", "u"), ("os$", "us")):
        p = re.sub(a, b, p)
    m = {"á": "a", "à": "a", "â": "A", "ã": "A", "ê": "e", "í": "i", "ô": "o", "õ": "o", "ú": "u", "I": "i", "U": "u", "~": ""}
    r = [m.get(c, c) for c in p]
    return [c for i, c in enumerate(r) if c in SONS and not (i and r[i - 1] == c and c not in "aeiou")] or ["A"]


def _medidas(x, sr, passo=.01):
    """Por 10 ms: energia de vogal (0-1) e proporção de chiado (0-1)."""
    n, h = 1024, int(sr * passo)
    q = np.lib.stride_tricks.sliding_window_view(np.pad(x, n // 2), n)[::h][:int(len(x) / h) + 1] * np.hanning(n)
    f = np.abs(np.fft.rfft(q)) ** 2; hz = np.fft.rfftfreq(n, 1 / sr)
    voz, alto = f[:, (hz > 180) & (hz < 3200)].sum(1), f[:, (hz > 4200) & (hz < 11000)].sum(1)
    db = 10 * np.log10(voz + 1e-9); topo, piso = np.percentile(db, 93), np.percentile(db, 93) - 32
    return np.clip((db - piso) / (topo - piso), 0, 1), np.clip(alto / (alto + voz * .35 + np.percentile(voz, 90) * .002), 0, 1)


def localizar(x, sr, unidades):
    """Alinhamento forçado: encaixa a sequência de sons no áudio, perto do tempo que o reconhecedor deu a cada palavra."""
    E, C = _medidas(x, sr); N = len(E); fim = N * .01
    ws = [(w, t) for u in unidades for w, t in u.palavras]
    fon, esp = [], []
    for i, (w, t) in enumerate(ws):
        s = sons(w); pre = [SONS[c][4] for c in s]
        t1 = ws[i + 1][1] if i + 1 < len(ws) else fim
        dur = min(max(.05 * len(s), t1 - t), sum(pre) * 1.7)
        k = dur / sum(pre); a = t
        fon.append("_"); esp.append(t)                      # silêncio opcional entre palavras
        for c, d in zip(s, pre): fon.append(c); esp.append(a + d * k / 2); a += d * k
    fon.append("_"); esp.append(fim)
    P = np.array([SONS[c][:5] for c in fon]); esp = np.array(esp); K = len(fon)
    mudo = np.array([c == "_" for c in fon])
    # custo de cada som em cada instante; o prior segura perto da palavra certa
    T = np.arange(N) * .01
    custo = np.full((K, N), 1e4, np.float32); JAN = .30
    for k in range(K):
        a, b = int(max(0, (esp[k] - JAN) * 100)), int(min(N, (esp[k] + JAN) * 100 + 1))
        if mudo[k]:
            a = int(max(0, (esp[max(0, k - 1)] - JAN) * 100)); b = int(min(N, (esp[min(K - 1, k + 1)] + JAN) * 100 + 1))
            custo[k, a:b] = 3.2 * E[a:b] + .06
        else: custo[k, a:b] = 2.4 * (E[a:b] - P[k, 2]) ** 2 + 1.3 * (C[a:b] - P[k, 3]) ** 2 + 2.2 * np.maximum(0, np.abs(T[a:b] - esp[k]) - .07) ** 2
    INF = 1e9; D = np.full((K, N), INF, np.float32); volta = np.zeros((K, N), np.int8)
    ac = np.cumsum(custo, 1); minimo = np.where(mudo, 1, 3)  # cada som dura ao menos 30 ms
    seg = lambda k, j, n: ac[k, j] - (ac[k, j - n] if j >= n else 0)
    D[0] = ac[0]
    for k in range(1, K):
        n = int(minimo[k]); entra = np.full(N, INF, np.float32); de = np.ones(N, np.int8)
        ant = D[k - 1].copy()
        if k > 1 and mudo[k - 1]:
            pula = D[k - 2] + .02; de = np.where(pula < ant, 2, 1).astype(np.int8); ant = np.minimum(ant, pula)
        acn = ac[k].astype(np.float64); entra[n:] = ant[:-n] + (acn[n:] - acn[:-n])
        if k == 1: entra[n - 1] = min(entra[n - 1], acn[n - 1])
        best, d = INF, 1
        for j in range(N):
            fica = best + custo[k, j]
            if entra[j] <= fica: best = entra[j]; volta[k, j] = de[j - n] if j >= n else 1
            else: best = fica; volta[k, j] = 0
            D[k, j] = best
    # volta pelo melhor caminho
    k, j = (K - 1, N - 1) if D[K - 1, N - 1] <= D[K - 2, N - 1] else (K - 2, N - 1); segs = []; f = j
    while k > 0 and j >= 0:
        v = volta[k, j]
        if v == 0: j -= 1; continue
        i = max(0, j - int(minimo[k]) + 1); segs.append((k, i * .01, (f + 1) * .01)); j = i - 1; f = j; k -= int(v)
    return [(fon[k], a, b) for k, a, b in segs[::-1]], E


def trilha(x, sr, unidades, fps, quadros):
    """Devolve [(abertura 0-8, forma 0-3)] por quadro, já com antecipação e transições suaves."""
    segs, E = localizar(x, sr, unidades)
    t = np.arange(int(quadros * 1000 / fps) + 200) / 1000           # trabalha a 1 ms
    ch = [(0, 0., 1.2)]
    for i, (c, a, b) in enumerate(segs):
        ab, fo, *_ = SONS[c]
        if c == "_":
            if b - a > .09: ch += [(a + .05, 0., 1.2), (b - .04, 0., 1.2)]      # pausa de verdade: boca fecha
            continue
        if SONS[c][2] >= .7:                                        # vogal: volume e duração mandam na abertura
            en = E[int(a * 100):max(int(a * 100) + 1, int(b * 100))].max()
            ab *= (.62 + .45 * en) * min(1, .72 + (b - a) * 3.2)
            if b - a > .13: ch += [(a + .045, ab, fo), (b - .045, ab * .9, fo)]; continue
        ch.append(((a + b) / 2, ab, fo))
    ch.append((t[-1] + 1, 0., 1.2)); ch.sort()
    T, A, F = map(np.array, zip(*ch))
    def curva(V, larg):
        i = np.clip(np.searchsorted(T, t, "right") - 1, 0, len(T) - 2); p = np.clip((t - T[i]) / np.maximum(T[i + 1] - T[i], 1e-3), 0, 1); p = p * p * (3 - 2 * p)
        v = V[i] * (1 - p) + V[i + 1] * p
        k = np.hanning(larg); return np.convolve(np.pad(v, larg // 2, "edge"), k / k.sum(), "valid")[:len(t)]
    ab, fo = curva(A, 41), curva(F, 101)                            # lábios arredondam mais devagar que o queixo
    for c, a, b in segs:                                            # M, B e P precisam encostar os lábios
        if c in "mbp":
            m = (a + b) / 2; w = np.clip(1 - (np.abs(t - m) - .022) / .035, 0, 1); ab = ab * (1 - w)
    q = np.clip(((np.arange(quadros) / fps + .5 / fps + .025) * 1000).astype(int), 0, len(t) - 1)   # boca antecipa o som ~25 ms
    r = [[float(ab[i]), float(fo[i])] for i in q]
    for c, a, b in segs:                                            # garante o fechamento em pelo menos 1 quadro
        if c in "mbp":
            n = int(round(((a + b) / 2 - .025) * fps - .5))
            if 0 <= n < quadros: r[n][0] = 0.
    for seq in (range(1, quadros), range(quadros - 2, -1, -1)):     # nada de salto brusco entre quadros
        ant = -1 if seq.step > 0 else 1
        for n in seq: r[n][0] = min(r[n][0], r[n + ant][0] + 3.0)
    return r, segs
