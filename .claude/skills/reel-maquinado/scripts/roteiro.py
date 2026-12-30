"""Lê e valida o roteiro.json. Rode: python roteiro.py reels/<slug>  para validar e ver a prévia em texto."""
import json, re, sys, unicodedata
from pathlib import Path

MAX_PALAVRAS_TELA = 4
LIGACAO = set("a o e as os um uma de do da dos das no na nos nas em que pra pro por com ao se te eu ele ela seu teu sua tua mas ou é já ainda não".split()) | {"nao", "ja"}
PALAVRAS_POR_SEG = 3.1   # medido na voz padrão a 1.1x


class Unidade:
    """Bloco que entra junto na tela: uma palavra, ou um *destaque* de várias."""
    def __init__(self, tela, fala, destaque):
        self.tela, self.fala, self.destaque, self.t = tela.upper(), fala, destaque, None


def normalizar(s):
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if c.isalnum())


def _custo(tela):
    """Quão ruim é esta tela: ideal 3 palavras, sem terminar em preposição e sem misturar frases."""
    n = sum(len(u.tela.split()) for u in tela)
    if n > MAX_PALAVRAS_TELA and len(tela) > 1: return 1000 * n
    c = (n - 3) ** 2
    if n == 1 and not tela[0].destaque: c += 6
    if normalizar(tela[-1].fala) in LIGACAO: c += 8
    c += 9 * sum(u.fala[-1] in ".?!:" for u in tela[:-1]) + 5 * sum(u.fala[-1] in ",;" for u in tela[:-1])
    return c


def _dividir(us):
    melhor = [(0, [])]
    for j in range(1, len(us) + 1):
        melhor.append(min(((melhor[i][0] + _custo(us[i:j]) + .5, melhor[i][1] + [us[i:j]])
                           for i in range(max(0, j - 5), j)), key=lambda x: x[0]))
    return melhor[-1][1]


def ler_fala(texto):
    """'Teu *salário* cai | e {R$ 50=cinquenta reais} some' -> telas de Unidades.
    *x* destaca, | força troca de tela, {tela=fala} mostra uma coisa e fala outra."""
    trechos = [[]]
    for m in re.finditer(r"\*([^*]+)\*([^\s|*{]*)|(\|)|(\{[^}]*\}[^\s|*]*)|([^\s|*{]+)", texto):
        dest, cauda, quebra, chave, palavra = m.groups()
        if quebra:
            trechos.append([])
            continue
        bruto = (dest + cauda) if dest else (chave or palavra)
        tela = re.sub(r"\{([^=}]*)=([^}]*)\}", r"\1", bruto)
        fala = re.sub(r"\{([^=}]*)=([^}]*)\}", r"\2", bruto)
        if normalizar(fala):       # ignora travessão/pontuação solta
            trechos[-1].append(Unidade(tela.replace("_", " ").strip("\"“”").rstrip(".,;:"), fala, bool(dest)))
    return [t for us in trechos if us for t in _dividir(us)]


def carregar(pasta):
    r = json.loads((Path(pasta) / "roteiro.json").read_text(encoding="utf-8"))
    for c in r["cenas"]:
        c["paginas"] = ler_fala(c["fala"])
        for k in c.get("cartas", []):       # palavra dita que faz o cartão cair
            alvo = normalizar(k.get("quando", k["texto"]))
            c.setdefault("_c", []).append(next((u for p in c["paginas"] for u in p if alvo in normalizar(u.fala) and u not in c.get("_c", [])), None))
        c["cartas_u"] = c.pop("_c", [])
        c["todas"] = [u for p in c["paginas"] for u in p]
        c["falado"] = " ".join(u.fala for p in c["paginas"] for u in p)
    return r


def validar(r, pasta):
    erros, avisos = [], []
    cenas = r["cenas"]
    if cenas[0].get("tipo") != "gancho": erros.append("a primeira cena precisa ter tipo 'gancho'")
    if cenas[-1].get("tipo") != "cta": erros.append("a última cena precisa ter tipo 'cta'")
    n = [len(c["falado"].split()) for c in cenas]
    seg = sum(n) / PALAVRAS_POR_SEG
    if not 20 <= seg <= 40: avisos.append(f"duração estimada {seg:.0f}s, fora de 20-40s")
    if n[0] / PALAVRAS_POR_SEG > 3.5: avisos.append(f"gancho com {n[0]} palavras (~{n[0]/PALAVRAS_POR_SEG:.1f}s); corte para até 10")
    for i, c in enumerate(cenas, 1):
        if not c["paginas"]: erros.append(f"cena {i} sem fala"); continue
        if not any(u.destaque for p in c["paginas"] for u in p): avisos.append(f"cena {i} sem palavra em *destaque*")
        if r.get("voz", {}).get("motor") != "gravacao" and re.search(r"\d|[$%]", c["falado"]): avisos.append(f"cena {i}: número/símbolo na fala; use {{R$ 50=cinquenta reais}}")
        for p in c["paginas"]:
            for u in p:
                if len(u.tela) > 16 and u not in c["cartas_u"]: avisos.append(f"cena {i}: '{u.tela}' é longo e vai ficar pequeno")
        if c.get("imagem") and not (Path(pasta) / c["imagem"]).exists(): erros.append(f"cena {i}: imagem {c['imagem']} não existe")
    for i, c in enumerate(cenas, 1):
        for k, u in zip(c.get("cartas", []), c["cartas_u"]):
            if u is None: erros.append(f"cena {i}: cartão '{k['texto']}' não casa com nenhuma palavra; use 'quando'")
    if not r.get("capa"): erros.append("falta 'capa'")
    return erros, avisos, seg


if __name__ == "__main__":
    pasta = sys.argv[1]
    r = carregar(pasta)
    erros, avisos, seg = validar(r, pasta)
    for i, c in enumerate(r["cenas"], 1):
        print(f"{i:2} [{c.get('tipo', 'normal')}] " + "  /  ".join(" ".join(f"*{u.tela}*" if u.destaque else u.tela for u in p) for p in c["paginas"]))
    print(f"\n~{seg:.0f}s estimados")
    for a in avisos: print("AVISO:", a)
    for e in erros: print("ERRO:", e)
    sys.exit(bool(erros))
