# Criar ou trocar um avatar

O vídeo usa rostos prontos (36 bocas, 5 estados de olho, poses de cabeça) em `assets/avatares/<nome>/`. `labial.py` escolhe a boca de cada quadro pelo som falado. Criar um conjunto novo leva uns 15 min de processamento em 4 núcleos e só é feito uma vez por personagem.

Só anime avatar do Erik, da marca ou de quem autorizou.

## Imagem
Rosto de frente ou 3/4, boca aberta com dentes aparecendo (o modelo precisa vê-los), sem texto nem objeto sobre o rosto, 1000 px ou mais.

## Preparar
Numa pasta de trabalho fora do repositório, copie `criador/` e baixe para `w/`, de `https://huggingface.co/KwaiVGI/LivePortrait/resolve/main/liveportrait/`: `base_models/{appearance_feature_extractor,motion_extractor,spade_generator,warping_module}.pth` e `retargeting_models/stitching_retargeting_module.pth` (precisa de acesso a `huggingface.co` e `us.aws.cdn.hf.co`). E também:
- `sr.pth`: `https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesr-general-x4v3.pth`
- recorte: `https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-portrait-epoch_150.onnx`
- PyTorch para CPU: `micromamba create -n t -c https://conda.anaconda.org/conda-forge --override-channels python=3.11 "pytorch=*=cpu_*" pyyaml numpy`, depois `pip install pillow opencv-python-headless` nesse ambiente.

## Gerar
1. Copie `config-skyzera.json` e meça na arte, em pixels: `centro` do rosto; `lado` do quadrado que pega cabeça e ombros (umas 2,2 vezes a altura do rosto); `inclinacao` da linha dos olhos em graus; `corte` do busto, acima de qualquer texto; retângulos `boca` (do nariz ao pescoço) e `olhos` (testa inteira até abaixo dos olhos, com folga: moldura apertada duplica a sobrancelha e deixa a pálpebra aberta).
2. `python gerar.py config.json 0`, depois a pose 1. Pose é [cima/baixo, lados, inclinação] em graus; passar de uns 14 deforma.
3. `python recorte.py out <birefnet.onnx> <arte> <corte x0> <corte y0> 1.25`, uma vez por pose.
4. Copie os `.webp` para `assets/avatares/<nome>/<pose>/` e crie `avatar.json`: `escala` 1.25, `poses`, e em pixels já multiplicados por 1.25 e descontado o corte: `pescoco` (ponto em que a cabeça gira) e os cantos superiores esquerdos de `boca` e `olhos`.

## Conferir
Monte uma folha com cada pose nas bocas fechada, A, O, U e I, piscando e com sobrancelha alta. Descarte a pose que tiver qualquer defeito. Depois veja uns 30 quadros seguidos de um vídeo: a boca precisa fechar em M, B e P, arredondar em O e U e abrir em A.

Pronúncia estranha de marca ou palavra em inglês: acrescente em `ESPECIAIS`, em `labial.py`.
