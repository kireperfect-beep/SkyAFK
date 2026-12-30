"""Gera a narração e descobre em que instante cada palavra é dita."""
import difflib, json, os, subprocess, time, urllib.request
from pathlib import Path
import numpy as np
from instalar import CACHE
from roteiro import normalizar

SR = 48000
KOKORO = {"alex": 43, "dora": 42, "santa": 44}
_cache = {}


def decodificar(arquivo, filtro="anull"):
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(arquivo), "-af", filtro, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def _kokoro(texto, cfg, tmp):
    import sherpa_onnx as so, soundfile as sf
    if "tts" not in _cache:
        d = str(CACHE / "kokoro-multi-lang-v1_0") + "/"
        _cache["tts"] = so.OfflineTts(so.OfflineTtsConfig(model=so.OfflineTtsModelConfig(
            kokoro=so.OfflineTtsKokoroModelConfig(model=d + "model.onnx", voices=d + "voices.bin", tokens=d + "tokens.txt",
                                                  data_dir=d + "espeak-ng-data", lang="pt-br"), num_threads=4)))
    g = _cache["tts"].generate(texto, sid=KOKORO[cfg.get("nome", "alex")], speed=cfg.get("velocidade", 1.1))
    sf.write(tmp, np.array(g.samples, np.float32), g.sample_rate)


def _edge(texto, cfg, tmp):
    import asyncio, edge_tts    # pip install edge-tts
    ritmo = f"{round((cfg.get('velocidade', 1.1) - 1) * 100):+d}%"
    for tentativa in range(3):      # o serviço grátis derruba a conexão de vez em quando
        try:
            return asyncio.run(edge_tts.Communicate(texto, cfg.get("nome", "pt-BR-AntonioNeural"), rate=ritmo,
                                                    proxy=os.environ.get("HTTPS_PROXY")).save(str(tmp)))
        except edge_tts.exceptions.EdgeTTSException:
            if tentativa == 2: raise
            time.sleep(2 + 3 * tentativa)


def _elevenlabs(texto, cfg, tmp):
    # chave na variável ELEVENLABS_API_KEY; cfg["nome"] é o voice_id (pode ser a voz clonada do próprio dono do perfil)
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{cfg['nome']}?output_format=mp3_44100_128",
        json.dumps({"text": texto, "model_id": "eleven_multilingual_v2",
                    "voice_settings": {"stability": 0.35, "similarity_boost": 0.8, "style": 0.5}}).encode(),
        {"xi-api-key": os.environ.get("ELEVENLABS_API_KEY", "via-proxy"), "Content-Type": "application/json"})
    Path(tmp).write_bytes(urllib.request.urlopen(req, timeout=90).read())


MOTORES = {"kokoro": _kokoro, "edge": _edge, "elevenlabs": _elevenlabs}


def aparar(x, limiar=0.012):
    """Corta silêncio das pontas: é o que dá o ritmo de corte seco."""
    j = SR // 100
    e = np.sqrt(np.convolve(x ** 2, np.ones(j) / j, "same"))
    idx = np.flatnonzero(e > limiar * max(1e-6, e.max()) * 4)
    return x[max(0, idx[0] - j * 2): idx[-1] + j * 5] if len(idx) else x


def tratar_gravacao(arquivo, max_pausa=.22):
    """Áudio de celular: tira ronco e chiado, nivela o volume e encurta pausas longas."""
    x = aparar(decodificar(arquivo, "highpass=f=80,afftdn=nr=12:tn=1,acompressor=threshold=-24dB:ratio=3:attack=5:release=120"))
    j = SR // 100
    e = np.sqrt(np.mean(x[:len(x) // j * j].reshape(-1, j) ** 2, axis=1))
    piso, voz = np.percentile(e, 5), np.percentile(e, 90)
    mudo = e < piso + .08 * (voz - piso)
    pedacos, i, lim = [], 0, int(max_pausa * 100)
    while i < len(e):
        k = i
        while k < len(e) and mudo[k] == mudo[i]: k += 1
        y = x[i * j:k * j]
        if mudo[i] and k - i > lim:             # guarda o começo e o fim da pausa, com emenda suave
            m = lim * j // 2
            r = np.linspace(0, 1, m, dtype=np.float32)
            y = y[:m] * (1 - r) + y[-m:] * r
        pedacos.append(y); i = k
    x = np.concatenate(pedacos)
    return x * (.1 / max(1e-6, np.sqrt(np.mean(x ** 2))))


def alinhar(x, unidades):
    """Preenche u.t (segundos). Compara letra a letra o roteiro com o que o reconhecedor ouviu,
    então um erro de reconhecimento numa palavra não tira as outras do lugar."""
    import sherpa_onnx as so
    if "asr" not in _cache:
        d = str(CACHE / "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8") + "/"
        _cache["asr"] = so.OfflineRecognizer.from_transducer(
            encoder=d + "encoder.int8.onnx", decoder=d + "decoder.int8.onnx", joiner=d + "joiner.int8.onnx",
            tokens=d + "tokens.txt", model_type="nemo_transducer", num_threads=4)
    s = _cache["asr"].create_stream()
    s.accept_waveform(16000, np.interp(np.arange(0, len(x), SR / 16000), np.arange(len(x)),
                                       np.convolve(x, np.ones(3) / 3, "same")).astype(np.float32))
    _cache["asr"].decode_stream(s)
    dur, res = len(x) / SR, s.result
    ouvido, tempos, ts = "", [], list(res.timestamps) + [dur]
    for i, tok in enumerate(res.tokens):
        letras = normalizar(tok)
        fim = min(ts[i + 1], ts[i] + 0.4)
        ouvido += letras
        tempos += [ts[i] + (fim - ts[i]) * k / len(letras) for k in range(len(letras))]
    alvo, inicios = "", []
    for u in unidades:
        inicios.append(len(alvo))
        alvo += normalizar(u.fala)
    px, py = [], []
    for a, b, n in difflib.SequenceMatcher(None, alvo, ouvido, autojunk=False).get_matching_blocks():
        if n >= 2:
            px += range(a, a + n); py += tempos[b:b + n]
    cobertura = len(px) / max(1, len(alvo))
    # antes da 1ª letra casada e depois da última, completa com as pontas do áudio
    if not px or px[0] > 0: px.insert(0, 0); py.insert(0, 0.0)
    if px[-1] < len(alvo): px.append(len(alvo)); py.append(dur)
    ant = 0.0
    for u, i in zip(unidades, inicios):
        u.t = ant = max(ant, float(np.interp(i, px, py)))
        # tempo de cada palavra dentro da unidade, para a sincronia da boca
        u.palavras, k = [], i
        for w in u.fala.split():
            u.palavras.append((w, max(ant, float(np.interp(k, px, py))))); k += len(normalizar(w))
    return cobertura, res.text


def narrar(r, pasta):
    """Devolve (áudio, fim). Marca c['t0'] em cada cena e u.t em cada unidade, em segundos do vídeo."""
    cfg = r.get("voz", {})
    motor = cfg.get("motor", "kokoro")
    todas = lambda c: [u for p in c["paginas"] for u in p]
    if motor == "gravacao":
        x = tratar_gravacao(Path(pasta) / cfg["arquivo"])
        cob, ouvido = alinhar(x, [u for c in r["cenas"] for u in todas(c)])
        if cob < 0.8:
            print(f"AVISO: a gravação bate só {cob:.0%} com o roteiro. Ouvido: {ouvido}")
    else:
        partes, t = [], 0.0
        for i, c in enumerate(r["cenas"], 1):
            tmp = Path(pasta) / ("_voz.wav" if motor == "kokoro" else "_voz.mp3")
            MOTORES[motor](c["falado"], cfg, tmp)
            y = aparar(decodificar(tmp))
            tmp.unlink()
            y *= 0.1 / max(1e-6, np.sqrt(np.mean(y ** 2)))     # todas as frases no mesmo volume
            cob, ouvido = alinhar(y, todas(c))
            print(f"  cena {i}: {len(y)/SR:.1f}s, confere {cob:.0%}" + ("" if cob > 0.85 else f"  <- CONFIRA (número em algarismo é normal), soou como: {ouvido}"))
            for u in todas(c): u.t += t; u.palavras = [(w, z + t) for w, z in u.palavras]
            y = np.concatenate([y, np.zeros(int(SR * c.get("pausa", 0.12)), np.float32)])
            partes.append(y); t += len(y) / SR
        x = np.concatenate(partes)
    x = np.concatenate([x, np.zeros(int(SR * 0.9), np.float32)])   # respiro para ler o CTA
    for c in r["cenas"]: c["t0"] = c["paginas"][0][0].t
    return x, len(x) / SR
