# Cronômetro e banco de horas

Uma janelinha com o cronômetro, o banco de horas do dia e o tempo que o PC está ligado. Ela faz parte do mesmo programa do
limitador (veja o **README.md**). Cada vez que você para o cronômetro, o tempo fica guardado no PC e, se você configurar o
Notion, também é enviado para uma base sua.

**Sem configurar nada, o cronômetro já funciona:** o histórico, o banco de horas e a meta ficam no PC. Notion e Google
Agenda são opcionais.

## Configuração (opcional)

Ao abrir o programa pela primeira vez, ele cria `%APPDATA%\LimitadorDeTempo\cronometro.json`. Para abrir depois, aperte
Win + R, digite `%APPDATA%\LimitadorDeTempo` e dê Enter. Salve e **reabra o programa** depois de editar.

| Campo | Para quê |
|---|---|
| `notion_chave` | Chave da integração do Notion. Crie em notion.so/my-integrations. **Nunca** a coloque no GitHub nem a envie a alguém. |
| `notion_base_id` | Id da base do Notion que recebe os registros (a parte longa do endereço da base). |
| `notion_fontes` | Bases do Notion cujos itens com data de hoje entram na lista do play. Cada uma tem `nome`, `base_id`, `titulo` (coluna de título) e `data` (coluna de data). |
| `ical_url` | Link secreto do iCal do Google Calendar (opcional): calendar.google.com > Configurações > seu calendário > "Endereço secreto no formato iCal". Dá só leitura, mas também não deve ser compartilhado. |
| `metas_min` | Meta de um dia específico, em minutos. A meta de hoje se muda pela janelinha com **−** e **+**. A meta padrão é 120 minutos. |

### Como preparar a base do Notion

Crie uma base (database) com estas colunas, com estes nomes e tipos:

| Coluna | Tipo |
|---|---|
| `Atividade` | Título |
| `Data` | Data |
| `Duração (h)` | Número |
| `Tarefa` | Texto |
| `Evento do calendário` | Texto |

Abra a base, clique em **•••**, **Connections** e adicione a sua integração. Copie o id da base para `notion_base_id`.
Sem a conexão liberada, o cronômetro continua funcionando e o motivo fica no `erro.log` (procure "código 404").

## Como usar

- **▶** começa a contar. Na primeira vez de uma sessão, mostra a lista de hoje (eventos da agenda e itens do Notion com data
  de hoje, se configurados). Escolha um, ou "nenhuma", e clique em **Iniciar**.
- **⏸** pausa. O tempo pausado não conta.
- **⏹** para e pergunta a atividade. **Gravar** guarda o registro; **Descartar** não grava; **Continuar** volta a contar.
- **✕** esconde a janelinha. Se houver tempo no cronômetro, pergunta a atividade antes, para o tempo não se perder.
- **−** e **+** mudam a meta de hoje. A seta recolhe a janelinha numa pílula.

## Banco de horas

Mostra o que foi **feito**, a **meta** e o que **falta** hoje, com a porcentagem e, se passar, a hora extra. Com a sincronia ligada
(Ajustes), soma também as sessões de hoje dos outros computadores.

## Se algo der errado

- **Sem internet ou chave errada:** o registro fica no PC (`pendentes.json`) e é enviado na próxima vez que houver conexão.
- **Erro inesperado:** o detalhe fica em `%APPDATA%\LimitadorDeTempo\erro.log`. A chave e o link secreto nunca são escritos lá.

## Limitações

- Não lê eventos que se repetem no Google Agenda, só os avulsos.
- Do Notion entram só os itens com data de hoje.
- Os registros ficam em cada PC. O banco de horas só soma os de outro aparelho com a sincronia ligada, e só os de hoje.
- Os dados de agenda e do Notion são buscados em segundo plano quando você dá play.
