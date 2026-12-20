# SkyAFK 2.4 · Central do treinador para pokeAFK.io

Feito por **Skyzera1** · [YouTube @Skyzeraa](https://www.youtube.com/@Skyzeraa) · [Kick skyzera1](https://kick.com/skyzera1)

App de desktop para Windows 10/11 (Electron). Ferramenta independente, sem ligação com a equipe do pokeAFK.

## Instalar
- **Instalador:** `dist/SkyAFK Setup 2.4.0.exe`. Ele não é assinado, então o Windows pode mostrar "O Windows protegeu o computador": clique em *Mais informações → Executar assim mesmo*.
- **Sem instalar:** extraia `dist/SkyAFK-2.4.0-win.zip` e abra `SkyAFK.exe`.

Os dados (apelidos, sessões, alertas, histórico) ficam em `%APPDATA%\SkyAFK\skyafk-dados.json`. Os logins ficam nas sessões do próprio app, uma por conta.

## O que tem
| Aba | O que faz |
|---|---|
| **Contas** | 4 contas ao mesmo tempo, cada uma com sessão isolada. Grade 2×2 ou uma ampliada; ⧉ abre a conta em janela própria (fechar a janela devolve à grade). Zoom por conta. O jogo continua rodando em segundo plano. Se a página fechar, travar por 45 s, falhar ao carregar ou a conexão cair e não voltar em 2 min, o app reabre o jogo sozinho. |
| **⇆ Sincronizar** (em cada conta) | A conta onde você liga vira LÍDER: cliques, rolagem e teclas de atalho dela se repetem nas outras contas abertas, no mesmo ponto da tela. Não repete cliques em comprar, vender, anunciar, trocar, enviar, pagar ou confirmar, nem digitação no chat. Ctrl+Shift+S ou o mesmo botão desliga. Use a grade 2×2 com o mesmo zoom em todas. |
| **Mute jogo / Mute all** (topo) | Mute jogo silencia o som das contas e mantém os avisos do SkyAFK (shiny, radar). Mute all silencia tudo. O app lembra a escolha. |
| **ATUALIZAR TODAS** (topo) | Abre as contas fechadas, recarrega todas juntas, iguala o zoom pela Conta 1 e relê o time e o PC. |
| **NOVA VERSÃO** (topo) | Aparece quando há atualização; baixa sozinha e instala ao reiniciar. |
| **☰** (topo) | Esconde ou mostra a barra lateral; o jogo ocupa a largura toda. |
| **Hunts** | Simula o seu Pokémon (espécie, nível, IVs, natureza, golpes) em todas as caçadas, com as funções do próprio cliente do jogo: atributos, dano, recarga, bandos, golpes em área e XP. Filtra por nível do treinador, regiões, passes, insígnias e risco. Mostra XP/h, abates/h, dano por abate e tempo até o próximo nível e até a meta. Lista todos os seus Pokémon (time e PC, lidos do jogo) e o botão "Comparar todos os meus Pokémon" mostra qual rende mais e onde. Insígnias, VIP e nível do treinador vêm do jogo. "Caçando agora" mostra a hunt atual e o XP/h real do Analisador do jogo; sessões de 5 min ou mais viram histórico sozinhas e entram na coluna "Medido". |
| **Calculadora** | Dois Pokémon lado a lado com os atributos finais calculados pela fórmula do jogo, total, resistência e comparação nas melhores hunts de cada um. |
| **Farm XP** | Registra sessões (ou importa o texto do Analisador do jogo: H → COPIAR) com minutos caçando, minutos parado, abates e desmaios. Calcula o XP/h real contando o tempo parado, compara caçadas e compara o real com o modelo para mostrar onde está a perda. |
| **Radar** | Alertas por espécie, shiny, preço máximo em ₽ ou gemas, IV e nível mínimos. Toca som e mostra notificação do Windows. **Nunca compra**. |
| **Guia** | Guia do iniciante tirado da Poképédia oficial e dos Termos: começo, farm de XP, farm de ₽, contas alts dentro das regras, tier list calculada pelo motor (378 espécies, Nv. 100 e Nv. 150), naturezas, calculadora de tipos (2×, 4×, imune) com a tabela dos 19 tipos e as mecânicas do jogo. |
| **Histórico** | Por conta: capturas, fugas e shinies que apareceram, com data e hora, espécie, nível, IV, natureza, bola e local (filtros, totais e exportação em CSV; aviso com som quando aparece shiny); gráfico de XP do treinador, sessões e eventos. |
| **Ajustes** | Reabertura automática, notificações, som, abrir contas ao iniciar, sair da conta (apaga o login salvo daquela conta), estado do motor. |

## Segurança e regras do jogo
- O login é feito na página oficial, dentro da sessão de cada conta. O SkyAFK não lê, não pede e não guarda senhas.
- O app só **lê** as mensagens que o jogo já recebe do servidor. Não envia comandos, não clica e não compra. Compra automática no Mercado dá bloqueio permanente do comércio pelos Termos.
- Termos do jogo: até 4 contas por pessoa e 4 online por rede, uma aba por perfil. Não passe ₽, gemas, Pokémon ou itens entre as suas contas.
- Downloads ficam bloqueados nas contas, e links de fora do jogo abrem no navegador padrão.

## Como as contas funcionam
- **Motor de cálculo:** uma página pública do pokeafk.io, aberta escondida e sem login, carrega as funções do jogo. Ao iniciar, o app confere o resultado com um caso de referência (Blastoise 133 no Magcargo = 1.385 abates/h). Se o jogo mudar as fórmulas, o indicador no topo avisa.
- **Risco:** é o dano que o time leva por abate, em proporção do HP. Até 25% é o que o jogo chama de seguro. Até 50% vale o "perigo" da cura automática do jogo. Na faixa alta, o desconto por desmaios é uma estimativa do SkyAFK; o histórico medido substitui essa estimativa.
- **Radar e time:** o app procura anúncios (Pokémon com preço) e o time (`party`) nas mensagens. O radar só vê anúncios quando o Mercado está aberto em alguma conta.

## Testes
- `npm test`: 15 testes de unidade (leitura das mensagens, radar, contas de farm, curva de XP, importação do Analisador, gravação) e o autoteste do app.
- `npx electron . --selftest` (e `SkyAFK.exe --selftest` no app empacotado): 44 verificações de ponta a ponta. Cobre o motor contra a referência, Hunts, Calculadora, Farm XP, radar com mensagens sintéticas, sessões isoladas, grade e janela própria. Grava capturas em `test-output/`.

## Limites conhecidos
- Time, PC (120 Pokémon) e nível do treinador foram conferidos com uma conta logada. O formato dos anúncios do Mercado ainda não: confira o primeiro alerta.
- O radar não atualiza o Mercado sozinho: deixe a lista aberta numa conta.
- O login com Google pode ser recusado dentro de apps; use e-mail e senha ou Discord.
- Se o pokeAFK atualizar o cliente, o motor pode parar até ser ajustado (`src/engine/inject.js`).

## Desenvolvimento
```
npm install
npm start
npm test
npm run dist
```
