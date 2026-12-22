# garmin-connect-mcp

Servidor MCP local, via stdio, para consultar o Garmin Connect. Serve para acompanhar treino de endurance (corrida, ciclismo e natação) e recuperação diária.

Autor: **Henrique Zambon**  
Licença: MIT

Qualquer pessoa com uma conta Garmin Connect pode instalar e usar este pacote. Não há caminho, usuário ou conta pré-configurados.

Este projeto é um pacote Python de linha de comando. Ele não é um aplicativo web.

O acesso ao Garmin Connect usa a biblioteca [`garminconnect`](https://pypi.org/project/garminconnect/). Este projeto não é afiliado à Garmin.

## Requisitos

- Python 3.12 ou superior
- Uma conta Garmin Connect
- Um destes instaladores: [`uv`](https://docs.astral.sh/uv/) ou `venv` com `pip`

## Instalação

Clone o repositório e entre na pasta do projeto:

```bash
git clone <url-do-repositorio>
cd garmin-connect-mcp
```

### uv tool install

Instala os comandos no ambiente de ferramentas do `uv`, sem ativar um venv manualmente:

```bash
uv tool install .
```

Depois disso, `garmin-connect-mcp` e `garmin-connect-mcp-auth` ficam disponíveis no `PATH` do `uv` (`uv tool dir` mostra onde).

Para instalar a partir de um clone já publicado:

```bash
uv tool install git+<url-do-repositorio>
```

### uv com ambiente virtual

```bash
uv venv
source .venv/bin/activate
uv pip install -e .
```

Para também rodar os testes:

```bash
uv pip install -e ".[dev]"
```

### pip e venv

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .
```

Com testes:

```bash
pip install -e ".[dev]"
```

No Windows, ative o ambiente com `.venv\Scripts\activate`.

Os comandos instalados são:

- `garmin-connect-mcp`: inicia o servidor MCP em stdio
- `garmin-connect-mcp-auth`: faz o login e grava os tokens

Confira a instalação:

```bash
garmin-connect-mcp --version
garmin-connect-mcp --list-tools
```

## Autenticação

O servidor não pede senha. Ele reutiliza os tokens OAuth salvos no disco. Na primeira vez, ou quando a sessão expirar, autentique no terminal.

### Passo a passo

1. Copie o exemplo de ambiente, se quiser definir variáveis locais:

```bash
cp .env.example .env
```

2. Execute o login interativo:

```bash
garmin-connect-mcp-auth
```

3. Informe o e-mail da conta Garmin, a senha e, se a conta pedir, o código MFA.

A senha é lida com entrada oculta. Ela não aparece na tela, não entra nos logs e não é gravada em disco. O que fica salvo são os tokens OAuth.

4. Confirme que o arquivo de tokens existe e está restrito ao seu usuário:

```bash
ls -l ~/.garminconnect/garmin_tokens.json
```

A permissão esperada do arquivo é `0600`. O diretório fica com `0700`.

### Diretório de tokens

O padrão é `~/.garminconnect`. Para usar outro diretório:

```bash
garmin-connect-mcp-auth --token-dir /caminho/absoluto/para/tokens-garmin
```

Ou defina a variável antes do login e na configuração do cliente MCP:

```bash
export GARMIN_TOKEN_DIR=/caminho/absoluto/para/tokens-garmin
garmin-connect-mcp-auth
```

`--token-dir` tem prioridade sobre `GARMIN_TOKEN_DIR`.

### Login com variáveis de ambiente

Se `GARMIN_EMAIL` e `GARMIN_PASSWORD` estiverem definidas, o comando usa esses valores e não pergunta de novo. A senha continua só na memória do processo de login.

```bash
export GARMIN_EMAIL="seu-email@exemplo.com"
export GARMIN_PASSWORD="sua-senha"
garmin-connect-mcp-auth
unset GARMIN_PASSWORD
```

Não coloque a senha na configuração do cliente MCP. O servidor não precisa dela.

Se a conta exigir MFA e o terminal não for interativo, defina `GARMIN_MFA_CODE` só durante o login e remova a variável em seguida.

### Sessão já existente

Se `garmin_tokens.json` ainda for válido, `garmin-connect-mcp-auth` reutiliza a sessão. Para entrar de novo:

```bash
garmin-connect-mcp-auth --force
```

Tokens antigos no formato garth (`oauth1_token.json` e `oauth2_token.json`) não são convertidos pela versão atual do `garminconnect`. Nesse caso, rode o login uma vez para gerar `garmin_tokens.json`.

## Variáveis de ambiente

| Variável | Uso |
| --- | --- |
| `GARMIN_TOKEN_DIR` | Diretório dos tokens. Padrão: `~/.garminconnect`. |
| `GARMIN_EMAIL` | E-mail usado só pelo comando de login, se definido. |
| `GARMIN_PASSWORD` | Senha usada só pelo comando de login, se definida. Nunca é gravada. |
| `GARMIN_MFA_CODE` | Código MFA opcional para login sem prompt. |
| `GARMIN_ENABLED_TOOLS` | Lista, separada por vírgulas, das únicas ferramentas a expor. |
| `GARMIN_DISABLED_TOOLS` | Lista, separada por vírgulas, das ferramentas a ocultar. |

O comando de login lê um `.env` no diretório atual, se o arquivo existir, sem sobrescrever variáveis já definidas. O servidor MCP também pode ler `GARMIN_TOKEN_DIR` e o filtro de ferramentas a partir desse arquivo, mas ignora e-mail, senha e código MFA.

## Filtrar ferramentas

Por padrão, todas as ferramentas são expostas. Para um cliente que só deve ler recuperação:

```bash
export GARMIN_ENABLED_TOOLS=get_daily_summary,get_sleep,get_hrv,get_body_battery,get_training_readiness
```

Para ocultar ações de escrita e manter o restante:

```bash
export GARMIN_DISABLED_TOOLS=rename_activity,create_running_workout,schedule_workout
```

Se as duas variáveis existirem, a lista de habilitadas é aplicada primeiro e a de desabilitadas remove itens desse conjunto. Nomes desconhecidos geram aviso em stderr. Se nenhuma ferramenta restar, o servidor não inicia.

Veja os nomes ativos com:

```bash
garmin-connect-mcp --list-tools
```

## Configurar o cliente MCP

Use o transporte stdio. Troque os caminhos de exemplo pelo caminho real da sua instalação. Prefira o caminho absoluto do executável, porque clientes gráficos nem sempre herdam o `PATH` do terminal.

Não redirecione a saída padrão do processo: o protocolo MCP usa stdout. Diagnósticos vão para stderr.

### Cursor e Grok Bot

No Cursor, a configuração fica em `.cursor/mcp.json` do projeto ou na configuração global de MCP. No Grok Bot, use o mesmo bloco de servidor stdio na configuração de MCP do cliente.

Instalação com `uv tool` ou com o comando já no `PATH`:

```json
{
  "mcpServers": {
    "garmin-connect": {
      "command": "garmin-connect-mcp",
      "env": {
        "GARMIN_TOKEN_DIR": "/caminho/absoluto/para/.garminconnect"
      }
    }
  }
}
```

Instalação em um venv do projeto:

```json
{
  "mcpServers": {
    "garmin-connect": {
      "command": "/caminho/absoluto/para/garmin-connect-mcp/.venv/bin/garmin-connect-mcp",
      "env": {
        "GARMIN_TOKEN_DIR": "/caminho/absoluto/para/.garminconnect",
        "GARMIN_DISABLED_TOOLS": "rename_activity,create_running_workout,schedule_workout"
      }
    }
  }
}
```

Com `uv run`, sem ativar o venv:

```json
{
  "mcpServers": {
    "garmin-connect": {
      "command": "uv",
      "args": [
        "run",
        "--directory",
        "/caminho/absoluto/para/garmin-connect-mcp",
        "garmin-connect-mcp"
      ],
      "env": {
        "GARMIN_TOKEN_DIR": "/caminho/absoluto/para/.garminconnect"
      }
    }
  }
}
```

### Claude Desktop

Edite o arquivo de configuração:

- macOS: `~/Library/Application Support/Claude/claude_desktop_config.json`
- Windows: `%APPDATA%\Claude\claude_desktop_config.json`
- Linux: `~/.config/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "garmin-connect": {
      "command": "/caminho/absoluto/para/garmin-connect-mcp/.venv/bin/garmin-connect-mcp",
      "env": {
        "GARMIN_TOKEN_DIR": "/caminho/absoluto/para/.garminconnect"
      }
    }
  }
}
```

Reinicie o Claude Desktop depois de salvar.

### OpenCode

No OpenCode 2, declare o servidor em `opencode.json` ou em `~/.config/opencode/opencode.json`:

```json
{
  "$schema": "https://opencode.ai/config.json",
  "mcp": {
    "servers": {
      "garmin-connect": {
        "type": "local",
        "command": [
          "/caminho/absoluto/para/garmin-connect-mcp/.venv/bin/garmin-connect-mcp"
        ],
        "environment": {
          "GARMIN_TOKEN_DIR": "/caminho/absoluto/para/.garminconnect"
        }
      }
    }
  }
}
```

Também é possível adicionar pela linha de comando:

```bash
opencode mcp add garmin-connect -- /caminho/absoluto/para/garmin-connect-mcp/.venv/bin/garmin-connect-mcp
```

## Ferramentas

Datas usam `YYYY-MM-DD`. Quando a ferramenta aceita data e ela é omitida, o padrão é hoje.

As respostas são dicionários curtos. Distâncias saem em km, durações em `H:MM:SS` ou `M:SS`, e ritmos de corrida em `M:SS/km`.

| Ferramenta | Grupo | O que faz |
| --- | --- | --- |
| `list_activities` | Atividades | Lista as atividades mais recentes (`limit`, `start`). |
| `get_activities_by_date` | Atividades | Lista atividades entre `start_date` e `end_date`, com `activity_type` opcional. |
| `get_activity_summary` | Atividades | Distância, duração, tempo em movimento, ritmo, FC, potência, cadência, elevação, efeito de treino, carga e calorias. |
| `get_activity_splits` | Atividades | Parciais por km ou volta, com ritmo, FC e elevação. |
| `get_activity_hr_zones` | Atividades | Tempo em cada zona de frequência cardíaca. |
| `get_activity_weather` | Atividades | Clima registrado na atividade. |
| `rename_activity` | Atividades | Altera o nome da atividade. |
| `get_daily_summary` | Saúde | Passos, FC de repouso, FC média e máxima, estresse, Body Battery e calorias. |
| `get_sleep` | Saúde | Sono total, fases, pontuação e, quando houver, HRV e respiração noturnas. |
| `get_hrv` | Saúde | Média da noite, média semanal, faixa de base e status. |
| `get_body_battery` | Saúde | Body Battery no intervalo, com mínimo e máximo do dia. |
| `get_stress` | Saúde | Estresse médio, máximo e tempo em cada faixa. |
| `get_body_composition` | Saúde | Peso, IMC, gordura, água, músculo e osso. |
| `get_training_readiness` | Treino | Prontidão para treinar. |
| `get_training_status` | Treino | Status, equilíbrio de carga e VO2 máx. |
| `get_lactate_threshold` | Treino | Limiar de lactato mais recente: FC, ritmo e potência. |
| `get_personal_records` | Treino | Recordes pessoais. |
| `get_race_predictions` | Treino | Previsões para 5 km, 10 km, meia maratona e maratona. |
| `get_endurance_score` | Treino | Pontuação de endurance. |
| `list_gear` | Treino | Tênis e bikes, com distância acumulada quando disponível. |
| `list_workouts` | Treinos | Lista treinos da biblioteca. |
| `get_workout` | Treinos | Detalha um treino e seus passos. |
| `create_running_workout` | Treinos | Cria um treino estruturado de corrida. |
| `schedule_workout` | Treinos | Agenda um treino em uma data. |

### Como montar `create_running_workout`

Parâmetros: `name`, `steps` e `description` opcional.

Cada passo é um objeto:

- `type`: `warmup`, `interval`, `recovery`, `rest`, `cooldown` ou `repeat`
- duração: `duration_seconds`, `duration_minutes` ou `duration` (`MM:SS`)
- distância: `distance_meters` ou `distance_km`
- alvo opcional, um por passo: `pace` (`5:10/km` ou `5:00-5:20/km`), `hr_zone` (1 a 5), ou `hr_min` e `hr_max`
- `repeat`: `iterations` e a lista interna `steps`

Exemplo:

```json
{
  "name": "Tiros 6x800",
  "description": "Sessão de ritmo forte",
  "steps": [
    {"type": "warmup", "duration_minutes": 15},
    {
      "type": "repeat",
      "iterations": 6,
      "steps": [
        {"type": "interval", "distance_meters": 800, "pace": "4:20/km"},
        {"type": "recovery", "duration_seconds": 120}
      ]
    },
    {"type": "cooldown", "duration_minutes": 10}
  ]
}
```

## Solução de problemas

### O servidor diz que a sessão expirou ou que não há tokens

Rode o login de novo:

```bash
garmin-connect-mcp-auth --force
```

Se o cliente MCP usa `GARMIN_TOKEN_DIR`, autentique com o mesmo diretório:

```bash
garmin-connect-mcp-auth --token-dir /caminho/absoluto/para/tokens-garmin --force
```

### A conta pede MFA

O código é solicitado no terminal durante `garmin-connect-mcp-auth`. Use o código atual do aplicativo autenticador ou o código enviado pela Garmin. Se o login foi iniciado sem terminal, defina `GARMIN_MFA_CODE` apenas durante esse comando.

### E-mail ou senha recusados

Confira a conta em [connect.garmin.com](https://connect.garmin.com). O comando não mostra a senha nem o motivo detalhado da recusa, para não vazar credencial. Tente de novo com `garmin-connect-mcp-auth --force`.

### Muitas tentativas

O Garmin Connect pode limitar logins seguidos. Espere alguns minutos antes de tentar outra vez.

### O cliente MCP não encontra o comando

Use o caminho absoluto do executável. Com venv, o caminho termina em `.venv/bin/garmin-connect-mcp` no Linux e no macOS, ou em `.venv\Scripts\garmin-connect-mcp.exe` no Windows. Com `uv tool install`, confira `uv tool dir` e o `PATH` do usuário.

### O cliente inicia, mas nenhuma ferramenta aparece

Rode `garmin-connect-mcp --list-tools` no mesmo ambiente e com as mesmas variáveis `GARMIN_ENABLED_TOOLS` e `GARMIN_DISABLED_TOOLS`. Um nome digitado errado pode zerar a lista.

### Tokens antigos

Se a pasta só contém `oauth1_token.json` e `oauth2_token.json`, faça um login novo. Esses arquivos não são reaproveitados.

### Python abaixo de 3.12

A versão atual do `garminconnect` exige Python 3.12 ou superior. `python3 --version` precisa mostrar 3.12 ou mais recente.

## Segurança

- Nunca commite `~/.garminconnect`, `garmin_tokens.json`, `.env` nem qualquer arquivo de token.
- O `.gitignore` deste repositório já ignora `.env`, tokens, venvs e caches. Mesmo assim, confira `git status` antes de publicar.
- Trate `garmin_tokens.json` como uma senha: quem tiver o arquivo pode acessar a conta até a sessão ser revogada.
- Mantenha o arquivo com permissão `0600` e o diretório com `0700`. O login aplica essas permissões.
- Não coloque `GARMIN_PASSWORD` na configuração do cliente MCP, em prints de tela nem em issues.
- Depois de um login com `GARMIN_PASSWORD`, remova a variável do shell.
- Se um token vazar, troque a senha da Garmin, encerre sessões da conta e rode `garmin-connect-mcp-auth --force`.
- Este servidor é local e stdio. Não o exponha como serviço HTTP.

## Testes

```bash
pytest
```

Os testes simulam o cliente Garmin. Eles não fazem login e não chamam a rede.

## Estrutura

```text
src/garmin_connect_mcp/
  server.py         servidor FastMCP e registro das ferramentas
  client.py         sessão, tokens e erros
  auth.py           login interativo, MFA e variáveis de ambiente
  formatters.py     respostas curtas para o modelo
  tool_filter.py    filtro GARMIN_ENABLED_TOOLS / GARMIN_DISABLED_TOOLS
  envfile.py        leitura opcional de .env
  dates.py          validação de datas
  tools/
    activities.py
    health.py
    training.py
    workouts.py
```

## Licença

MIT. Veja o arquivo [LICENSE](LICENSE).
