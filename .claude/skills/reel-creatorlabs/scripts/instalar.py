"""Confere e instala o que o motor precisa. Rode: python instalar.py  (Windows, Mac ou Linux)"""
import os, shutil, subprocess, sys, tarfile, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

CACHE = Path(os.environ.get("REEL_CACHE", Path.home() / ".cache" / "reel-skyzera"))
BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
MODELOS = {
    "kokoro-multi-lang-v1_0": "tts-models/",                             # voz (~350 MB)
    "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8": "asr-models/",         # tempo de cada palavra (~480 MB)
}
# sherpa-onnx 2.x removeu o fonetizador embutido e para de falar português: manter < 2
PACOTES = ["sherpa-onnx<2", "soundfile", "numpy", "pillow", "opencv-python-headless"]


def baixar(nome):
    if (CACHE / nome / "tokens.txt").exists():
        return f"ok      {nome}"
    tmp = CACHE / f"{nome}.parcial"
    shutil.rmtree(tmp, ignore_errors=True)
    with urllib.request.urlopen(f"{BASE}{MODELOS[nome]}{nome}.tar.bz2") as r, tarfile.open(fileobj=r, mode="r|bz2") as t:
        t.extractall(tmp, filter="data")
    shutil.rmtree(CACHE / nome, ignore_errors=True)
    (tmp / nome).rename(CACHE / nome)
    tmp.rmdir()
    return f"baixado {nome}"


if __name__ == "__main__":
    if not shutil.which("ffmpeg"):
        sys.exit("FALTA o FFmpeg. Instale e rode de novo:\n"
                 "  Windows: winget install Gyan.FFmpeg   (feche e reabra o terminal)\n"
                 "  Mac:     brew install ffmpeg\n"
                 "  Linux:   sudo apt-get install -y ffmpeg")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", *PACOTES])
    CACHE.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor() as ex:
        for linha in ex.map(baixar, MODELOS):
            print(linha)
    print("Tudo pronto.")
