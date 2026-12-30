"""Monta o reel. python render.py reels/<slug>          vídeo final (exige "aprovado": true)
                python render.py reels/<slug> --folha   só voz + folha de quadros, para conferir rápido"""
import json, subprocess, sys, time
from multiprocessing import Pool, cpu_count
from pathlib import Path
import soundfile as sf
from PIL import Image
import roteiro, sons, visual, voz

FILME = None
def _ini(f): global FILME; FILME = f
def _q(n): return FILME.quadro(n).tobytes()


def folha(filme, arq, qtd=18):
    fim = int(filme.fim * visual.FPS) - 1
    ims = [filme.quadro(round(i * fim / (qtd - 1))).resize((270, 480)) for i in range(qtd)]
    s = Image.new("RGB", (6 * 280, -(-qtd // 6) * 490))
    for i, im in enumerate(ims): s.paste(im, (i % 6 * 280, i // 6 * 490))
    s.save(arq)


def main():
    pasta, so_folha = Path(sys.argv[1]), "--folha" in sys.argv
    r = roteiro.carregar(pasta)
    r.setdefault("voz", visual.MARCA["voz"])
    erros, avisos, _ = roteiro.validar(r, pasta)
    for a in avisos: print("AVISO:", a)
    if erros: sys.exit("ERRO: " + "; ".join(erros))
    if r.get("aprovado") is not True:
        sys.exit("Roteiro ainda não aprovado. Mostre o roteiro, espere o ok e só então ponha \"aprovado\": true.")
    ini = time.time()
    print("Voz:")
    x, fim = voz.narrar(r, pasta)
    filme = visual.Filme(r, pasta, fim, x, voz.SR)
    saida = pasta / "saida"; saida.mkdir(exist_ok=True)
    mix, fx = sons.mixar(x, filme.eventos(), pasta / r["musica"] if r.get("musica") else None, r.get("batida", False))
    for nome, a in (("voz", x), ("efeitos", fx), ("_mix", mix)): sf.write(saida / f"{nome}.wav", a, voz.SR)
    folha(filme, saida / "folha.png")
    ci = r.get("capa_imagem")
    visual.capa(r["capa"], saida / "capa.png", r.get("capa_tema", visual.MARCA["tema_capa"]), str(pasta / ci) if ci else None, r.get("capa_avatar"))
    # tempos de cada palavra: útil para reeditar em outro programa
    (saida / "tempos.json").write_text(json.dumps([[round(u.t, 2), u.tela] for c in r["cenas"] for p in c["paginas"] for u in p],
                                                  ensure_ascii=False), encoding="utf-8")
    if not so_folha:
        total = int(fim * visual.FPS)
        ff = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{visual.W}x{visual.H}",
             "-r", str(visual.FPS), "-i", "-", "-i", str(saida / "_mix.wav"), "-af", "loudnorm=I=-14:TP=-2:LRA=11",
             "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
             "-shortest", "-movflags", "+faststart", str(saida / "reel.mp4")], stdin=subprocess.PIPE)
        with Pool(cpu_count(), _ini, (filme,)) as pool:
            for b in pool.imap(_q, range(total), chunksize=4): ff.stdin.write(b)
        ff.stdin.close()
        if ff.wait(): sys.exit("FFmpeg falhou")
        # registra o gancho para não repetir a abertura nos próximos
        hist = pasta.parent / "historico.json"
        h = json.loads(hist.read_text(encoding="utf-8")) if hist.exists() else []
        h = [k for k in h if k["slug"] != pasta.resolve().name] + [
            {"slug": pasta.resolve().name, "tipo_gancho": r.get("tipo_gancho"), "gancho": r["cenas"][0]["falado"]}]
        hist.write_text(json.dumps(h, ensure_ascii=False, indent=1), encoding="utf-8")
    (saida / "_mix.wav").unlink()
    print(f"Pronto: {saida}  ({fim:.1f}s de vídeo, {time.time()-ini:.0f}s de render)")


if __name__ == "__main__": main()
