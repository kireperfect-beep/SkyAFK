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


def mixar(voz, eventos, musica=None):
    """eventos: [(segundo, 'impacto'|'clique'|'passagem'|'notificacao')]. Devolve (mix, só efeitos)."""
    fx = np.zeros(len(voz), np.float32)
    for t, nome in eventos:
        s = globals()[nome](); i = int(max(0, t) * SR); s = s[:len(fx) - i]
        fx[i:i + len(s)] += s
    mix = voz * 1.6 + fx * 0.6
    if musica:
        m = decodificar(musica)
        m = np.resize(m, len(voz)); m *= 0.1 / max(1e-6, np.sqrt(np.mean(m ** 2)))
        j = SR // 5
        env = np.sqrt(np.convolve(voz ** 2, np.ones(j) / j, "same"))
        mix += m * np.where(env > 0.02, 0.22, 0.5)      # abaixa a música enquanto a voz fala
    return np.tanh(mix).astype(np.float32), fx
