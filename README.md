# Limitador de Tempo

Um programa leve para Windows que fica ligado o dia inteiro e ajuda a perceber para onde o tempo vai:

1. **Limita o tempo** dos programas que você escolher e mostra um aviso por cima da tela quando o limite do dia acaba.
2. **Cronômetro com banco de horas**: uma janelinha que conta o tempo de cada atividade, mostra quanto da meta do dia
   você já fez e, se você quiser, grava cada sessão no Notion.
3. **PC ligado**: mostra há quanto tempo o computador está ligado hoje, numa linha do tempo, com vistas de dia, semana e mês.
4. **Vários computadores**: PC e notebook somam o uso pelo Google Drive, sem servidor.

## Começo rápido

1. Instale o [Python 3.11](https://www.python.org/downloads/) (marque **Add python.exe to PATH** no instalador).
2. Baixe este repositório (botão verde **Code > Download ZIP**) e extraia numa pasta.
3. Dê dois cliques em `Instalar.bat` e depois em `Criar atalhos.bat`.
4. Abra o atalho **Cronômetro** da área de trabalho. O botão de painel na janelinha abre o painel completo.

Sem configurar nada, ele já conta o tempo de PC ligado e o cronômetro. Para limitar um programa, abra o painel e vá em **Programas**.
Notion e Google Agenda são opcionais.

Os exemplos abaixo usam dados inventados. Eles são gerados por `python ferramentas\gerar_telas.py`.

![Painel, tela Hoje (tema claro)](docs/telas/painel-hoje-claro.png)
![Painel, tela Hoje (tema escuro)](docs/telas/painel-hoje-escuro.png)

## Telas

| | Claro | Escuro |
|---|---|---|
| **Janelinha**: cronômetro, banco de horas e PC ligado | ![](docs/telas/janelinha-claro.png) | ![](docs/telas/janelinha-escuro.png) |
| **Pílula**: a janelinha recolhida | ![](docs/telas/pilula-claro.png) | ![](docs/telas/pilula-escuro.png) |
| **Linha do tempo** do dia | ![](docs/telas/painel-linha-claro.png) | ![](docs/telas/painel-linha-escuro.png) |
| **Semana**: sete dias lado a lado | ![](docs/telas/painel-semana-claro.png) | ![](docs/telas/painel-semana-escuro.png) |
| **Mês**: a hora em que a meta foi batida e o tempo de tela | ![](docs/telas/painel-mes-claro.png) | ![](docs/telas/painel-mes-escuro.png) |
| **Programas**: o que é contado e o limite de cada um | ![](docs/telas/painel-programas-claro.png) | ![](docs/telas/painel-programas-escuro.png) |
| **Ajustes**: tema, vidro, início com o Windows e sincronia | ![](docs/telas/painel-ajustes-claro.png) | ![](docs/telas/painel-ajustes-escuro.png) |
| **Gravar tempo**: escolher a atividade ao parar | ![](docs/telas/registrar-tempo-claro.png) | ![](docs/telas/registrar-tempo-escuro.png) |

Avisos quando um limite se aproxima ou acaba:

| | Claro | Escuro |
|---|---|---|
| **Aviso prévio** (faltam 30 e 10 minutos) | ![](docs/telas/aviso-previo-claro.png) | ![](docs/telas/aviso-previo-escuro.png) |
| **Faixa no topo** (não pega cliques nem foco) | ![](docs/telas/aviso-faixa-claro.png) | ![](docs/telas/aviso-faixa-escuro.png) |
| **Caixa no centro** (limite atingido) | ![](docs/telas/aviso-centro-claro.png) | ![](docs/telas/aviso-centro-escuro.png) |

## Requisitos

Windows 10 ou 11, Python 3.11 ou mais novo e o PySide6 (instalado uma vez, cerca de 85 MB).

## Instalar (uma vez)

1. Dê dois cliques em **`Instalar.bat`**. Ele instala o PySide6.
2. Dê dois cliques em **`Criar atalhos.bat`**. Ele cria na área de trabalho o atalho **Cronômetro**, que abre a janelinha.
   O painel completo abre pelo botão da própria janelinha.

Também dá para rodar direto: `pythonw iniciar.pyw`.

## Primeiros passos

O programa começa **sem nenhum contador e com uma meta de 2 horas por dia**. Nada é limitado até você escolher.

1. Abra o painel e vá em **Programas**.
2. **Adicionar programa aberto** (o mais garantido): abra o programa e escolha na lista. Ou use **Arquivo .exe**.
3. Escolha **Novo contador** ou **Dividir o tempo com** um que já existe (útil quando um jogo ou aplicativo tem
   vários processos, como um lançador e o jogo em si).
4. **Alterar limite** muda as horas e minutos. **Remover** tira o contador.
5. A meta do dia do cronômetro muda na própria janelinha, com os botões **−** e **+** (de 15 em 15 minutos).

## Como abrir

Pelo atalho **Cronômetro** da área de trabalho, ou por **`Iniciar Limitador.bat`**. Se o programa já estiver rodando, abrir o atalho
só traz a janela para a frente. Nunca abre uma segunda cópia. Depois da primeira vez ele abre sozinho com o Windows
(veja **Ajustes**), só com a janelinha na tela.

## As janelas

- **Janelinha**: cronômetro, banco de horas e PC ligado. A seta recolhe numa pílula; arraste pelo número para mover.
  O botão do painel abre o painel completo. O ✕ esconde a janelinha (a contagem continua).
- **Painel**: seis telas: **Hoje**, **Linha do tempo**, **Semana**, **Mês**, **Programas** e **Ajustes**.
- **Avisos**: faixa no topo e caixa vermelha no centro quando o limite chega.

## Tema

Em **Ajustes**, escolha **Automático** (segue o Windows), **Claro** (Pedra) ou **Escuro** (Sálvia). O **vidro translúcido**
desfoca o que está atrás do painel; desligue se o seu Windows não oferecer o efeito.

## Jogos em tela cheia

Para o aviso aparecer por cima de um jogo, use o modo de janela **Sem bordas**. Em tela cheia exclusiva o Windows
não deixa nada aparecer por cima.

## Usar em mais de um computador

Instale o programa nos dois computadores e o **Google Drive para computador** (os dois com a mesma conta).
Em **Ajustes**, ligue **Sincronizar com o notebook** nos dois. O programa acha o "Meu Drive" sozinho; se não achar, pede
a pasta. Ele cria a subpasta `LimitadorDeTempo` e cada computador grava nela só o próprio arquivo.

- O **limite soma o uso dos dois**.
- A **linha do tempo, a semana e o mês** juntam os aparelhos (o tempo em que os dois estão ligados conta uma vez).
- As **sessões do cronômetro de hoje** também vão no arquivo, então o banco de horas soma o que foi feito nos dois.
- Sem internet, cada computador usa o último valor conhecido do outro. Se a pasta der problema, os Ajustes mostram o motivo.
- Os dois computadores precisam ter **nomes diferentes** no Windows.

## O que conta

- O tempo com o programa **aberto**, mesmo minimizado ou escondido perto do relógio.
- Pausa com a tela bloqueada ou o PC suspenso.
- O dia zera às **05:00**.
- O **PC ligado** conta enquanto o programa estiver rodando.

## Limitações

- Não fecha nenhum programa: só avisa.
- Aumentar o limite ou remover o contador faz o aviso sumir.
- Sair do programa, ou encerrá-lo no Gerenciador de Tarefas, para a contagem.
- Ele só olha a lista de processos e janelas. Não injeta nada em nenhum programa.

## Cronômetro e Notion (opcional)

O cronômetro funciona sem nenhuma conta. Para gravar as sessões no Notion e ver a agenda na lista de atividades, veja o
**[LEIA-ME-cronometro.md](LEIA-ME-cronometro.md)**.

## Onde ficam os dados

`%APPDATA%\LimitadorDeTempo`: `config.json`, `estado.json`, `linha.json` (guarda 60 dias), `cronometro.json`
(chaves e ajustes do cronômetro) e, se algo falhar, `erro.log`. **Nada disso vai para o GitHub.**

## Para mexer no código

```
pip install PySide6
python -m unittest discover -s tests -t .
python ferramentas\gerar_telas.py      # refaz as imagens de exemplo em docs\telas
python ferramentas\gerar_icones.py     # refaz os ícones
```

Os testes das janelas rodam sem tela. Verificação de tipos: `mypy limitador cronometro ferramentas`.

## Desinstalar

Desmarque **Iniciar com o Windows**, clique em **Sair do limitador** nos Ajustes, apague os atalhos, esta pasta e
`%APPDATA%\LimitadorDeTempo`.

## Licença

MIT. Veja o arquivo `LICENSE`.
