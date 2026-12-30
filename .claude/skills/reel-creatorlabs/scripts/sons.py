"""Efeitos sonoros sintetizados (sem direito autoral) e mixagem."""
import numpy as np
from voz import SR, decodificar

_rng = np.random.default_rng(7)
_t = lambda d: np.arange(int(SR * d)) / SR


def impacto():
    t = _t(0.9)
    grave = np.sin(2 * np.pi * (42 * t + 90 * (1 - np.exp(-t * 14)) / 14)) * np.exp(-t * 5)
    estalo = _rng.standard_normal(len(t)) * np.exp(-t * 45) * 0.5
    return np.tanh((grave + estalo) * 1.6) * 0.75


def clique():
    t = _t(0.06)
    return (np.sin(2 * np.pi * 2300 * t) * np.exp(-t * 130) + _rng.standard_normal(len(t)) * np.exp(-t * 320) * 0.7) * 0.4


def passagem():
    t = _t(0.22)
    r = np.convolve(_rng.standard_normal(len(t)), np.ones(12) / 12, "same")
    return r * np.sin(np.pi * t / 0.22) ** 2 * 0.3


def notificacao():
    t = _t(0.9)
    nota = lambda f, a: np.where(t > a, np.sin(2 * np.pi * f * (t - a)) * np.exp(-np.clip(t - a, 0, None) * 7), 0)
    return (nota(1175, 0) + nota(1760, 0.11) + 0.3 * nota(3520, 0.11)) * 0.32


def pancada():
    t = _t(0.35)
    return np.tanh(np.sin(2 * np.pi * (55 * t + 5 * (1 - np.exp(-t * 30)))) * np.exp(-t * 13) * 1.8 + _rng.standard_normal(len(t)) * np.exp(-t * 90) * .5) * .5


def corte():
    """Vento rápido da transição: começa antes e termina no corte seguinte."""
    t = _t(0.3); r = _rng.standard_normal(len(t)); r = np.diff(np.convolve(r, np.ones(5) / 5, "same"), prepend=0)
    return r * np.sin(np.pi * t / .3) ** 3 * .75


def pop():
    t = _t(0.09)
    return np.sin(2 * np.pi * (380 * t + 3200 * t * t)) * np.exp(-t * 32) * .5


def erro():
    t = _t(0.2)
    return np.sign(np.sin(2 * np.pi * 135 * t)) * np.exp(-t * 11) * .16


def subida():
    t = _t(0.7)
    return (np.sin(2 * np.pi * (220 * t + 450 * t * t)) * .18 + _rng.standard_normal(len(t)) * .12) * (t / .7) ** 2


def batida(n, bpm=112):
    """Base instrumental original e discreta: bumbo, chimbal, palma e baixo em lá menor."""
    b = 60 / bpm; x = np.zeros(n + SR, np.float32)
    def soma(t, s):
        i = int(t * SR)
        if i < n: x[i:i + len(s)] += s[:len(x) - i]
    tk = _t(.28); bumbo = np.sin(2 * np.pi * (48 * tk + 6 * (1 - np.exp(-tk * 28)))) * np.exp(-tk * 11)
    th = _t(.05); chim = np.diff(_rng.standard_normal(len(th) + 1)) * np.exp(-th * 85) * .11
    tp = _t(.16); palma = np.diff(_rng.standard_normal(len(tp) + 1)) * np.exp(-tp * 26) * .2
    tb = _t(b * .46)
    for k in range(int(n / SR / b) + 1):
        soma(k * b, bumbo); soma((k + .5) * b, chim); soma((k + .75) * b, chim * .6)
        if k % 2: soma(k * b, palma)
        f = (55, 43.65, 65.41, 49)[k // 4 % 4] * 2
        for m in (.5, .75 if k % 2 else .5):
            soma((k + m) * b, np.tanh(np.sin(2 * np.pi * f * tb) * 1.6 + .3 * np.sin(4 * np.pi * f * tb)) * np.exp(-tb * 6) * .3)
    return x[:n]


def mixar(voz, eventos, musica=None, com_batida=False):
    """eventos: [(segundo, 'impacto'|'clique'|'passagem'|'notificacao')]. Devolve (mix, só efeitos)."""
    fx = np.zeros(len(voz), np.float32)
    for t, nome in eventos:
        s = globals()[nome](); i = int(max(0, t) * SR); s = s[:len(fx) - i]
        fx[i:i + len(s)] += s
    mix = voz * 1.6 + fx * 0.6
    if musica or com_batida:
        m = np.resize(decodificar(musica), len(voz)) if musica else batida(len(voz)); m *= 0.1 / max(1e-6, np.sqrt(np.mean(m ** 2)))
        j = SR // 5
        env = np.sqrt(np.convolve(voz ** 2, np.ones(j) / j, "same"))
        mix += m * np.where(env > 0.02, 0.2, 0.42)      # abaixa a música enquanto a voz fala
    return np.tanh(mix).astype(np.float32), fx
