# Adicionar ou trocar um avatar

O motor anima uma imagem só. Precisa de um PNG transparente do busto, corte reto embaixo, uns 1000 px de largura.

1. **Recorte:** rode o modelo BiRefNet-portrait (`https://github.com/danielgatis/rembg/releases/download/v0.0.0/BiRefNet-portrait-epoch_150.onnx`, 930 MB) com `onnxruntime`: entrada 1024x1024 normalizada pela ImageNet, sigmoide na última saída. Foi o que melhor preservou cabelo com neon. Corte acima de qualquer texto da arte e salve em `assets/avatares/<nome>.png`.
2. **Pontos:** abra a imagem, meça em pixels e salve `assets/avatares/<nome>.json`, no formato de `skyzera.json`:
   - `inclinacao`: ângulo da linha dos olhos, em graus (positivo se o olho direito da imagem está mais baixo).
   - `pescoco`: ponto em que a cabeça gira.
   - `boca`: `centro` na linha do lábio de cima, `largura` do centro ao canto, `altura` da abertura, `curva` do sorriso, `queixo` (distância do lábio ao queixo).
   - `olhos`: `[x, y, raio x, raio y]` de cada um.
   A boca precisa estar aberta na imagem. Se estiver fechada, deixe `altura` perto de 0 e o avatar só mexe cabeça e olhos.
3. **Confira** desenhando `_sprite(pasta, nome, boca, pisca, giro)` com boca de 0 a 4 e pisca 0 e 1.

Anime só avatar do Erik, da marca ou de quem autorizou.
