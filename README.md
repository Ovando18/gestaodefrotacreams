# Gestão de Frota — Crea-MS

**Conselho Regional de Engenharia e Agronomia de Mato Grosso do Sul**

Aplicação web em **Python + Streamlit** para gestão da frota institucional do Crea-MS: cadastro de veículos,
solicitações de manutenção, registro de serviços com valores, alertas automáticos de **revisão (11 meses)** e
**troca de óleo (6 meses)**, histórico por veículo, dashboard gerencial e exportação de relatórios para **Excel (.xlsx)**.

Os dados ficam em um banco **SQLite** local (`data/frota_crea_ms.db`), criado automaticamente na primeira execução
com a carga inicial dos **23 veículos** da frota.

---

## Funcionalidades

| Página | O que faz |
|---|---|
| **Dashboard** | KPIs (veículos por departamento, tarefas abertas, revisões e trocas de óleo vencidas/próximas, valor gasto), tabela de alertas, gráficos de gastos por departamento, lotação, veículo, tipo de serviço e evolução mensal, com filtros rápidos. |
| **Veículos** | Lista filtrável da frota com situação dos alertas; inclusão, edição (responsável, lotação, departamento, KM, status), inativação/arquivamento e exclusão com confirmação em duas etapas; importação/sincronização de planilha `.xlsx`/`.csv`. |
| **Tarefas** | Solicitações de manutenção (veículo, título, categoria, prioridade, data, status *Pendente / Em andamento / Concluída / Cancelada*, solicitante e observações), com edição e exclusão. |
| **Serviços** | Lançamento de serviço vinculado a uma tarefa aberta (com opção de concluí-la) ou avulso: tipo, local, KM, data, valor em R$, nº de OS/NF e descrição detalhada. Lista filtrável com edição, exclusão e exportação. |
| **Histórico do Veículo** | Ficha completa, situação dos alertas, total gasto acumulado, média por serviço, gráfico do gasto acumulado, histórico cronológico (editável) e tarefas vinculadas. |
| **Relatórios** | Download dos três relatórios Excel descritos abaixo. |

### Regras de negócio

- **Placa:** normalizada para `AAA-9999` (padrão antigo) ou `AAA-9A99` (Mercosul); placas duplicadas são bloqueadas.
- **KM:** ao lançar um serviço com KM maior que o atual, o KM do veículo é atualizado automaticamente. Se o KM
  informado for **inferior** ao último registrado, o sistema exibe um alerta e exige confirmação explícita.
- **Valor:** armazenado em centavos (sem erro de arredondamento) e exibido como `R$ 1.250,00`. Valor `0,00` é aceito
  para cortesia/garantia.
- **Exclusão de veículo:** se houver histórico, recomenda-se **inativar** (preserva os registros). A exclusão
  definitiva exige marcar a confirmação, aceitar a perda do histórico e digitar a placa.
- **Revisão com troca de óleo:** ao lançar uma *Revisão*, é possível marcar que ela incluiu troca de óleo; o sistema
  registra também uma *Troca de óleo* na mesma data (R$ 0,00), reiniciando os dois contadores.

## Regras de alerta

As datas são calculadas em calendário com `dateutil.relativedelta` (ex.: 31/01 + 11 meses = 31/12; 31/08 + 6 meses = 28/02).

| Alerta | Base de cálculo | Próxima data |
|---|---|---|
| **Revisão** | Data do último serviço do tipo **Revisão** | última revisão **+ 11 meses** |
| **Troca de óleo** | Data do último serviço do tipo **Troca de óleo** | última troca **+ 6 meses** |

| Situação | Critério |
|---|---|
| **Revisão Vencida (Necessidade de Revisão)** / **Troca de Óleo Vencida** | a data prevista já passou |
| **Próxima do Vencimento** | vence em até **30 dias** (inclusive hoje) |
| **Em Dia** | vence em mais de 30 dias |
| **Sem Registro de Revisão** / **Sem Registro de Troca de Óleo** | ainda não há lançamento do tipo |

Os prazos (11 meses, 6 meses e 30 dias de aviso) ficam em `src/config.py` (`MESES_REVISAO`, `MESES_TROCA_OLEO`,
`DIAS_AVISO_PREVIO`). Veículos **Inativos** aparecem nos relatórios, mas não entram nas contagens de alertas do dashboard.

## Relatórios Excel (.xlsx)

Planilhas com cabeçalho institucional (logo, título, data de geração), colunas estilizadas, moeda `R$ #,##0.00`,
datas `DD/MM/AAAA`, largura automática, filtros, painéis congelados, linha de total e cores por situação de alerta.

1. **Relatório Geral da Frota e Alertas** — abas *Resumo*, *Frota e Alertas* e *Alertas Pendentes*.
2. **Histórico Completo de Serviços e Valores** — filtros por período, departamento, lotação, tipo e placa; abas
   *Serviços*, *Resumo por Veículo*, *Resumo por Tipo* e *Resumo Mensal*.
3. **Extrato do Veículo** — abas *Ficha do Veículo*, *Histórico de Serviços* e *Tarefas*.

---

## Instalação e execução

Pré-requisito: **Python 3.10 ou superior** ([python.org](https://www.python.org/downloads/)).

### 1. Obter o projeto

```bash
git clone https://github.com/<seu-usuario>/gestao-frota-crea-ms.git
```

```bash
cd gestao-frota-crea-ms
```

### 2. Criar e ativar um ambiente virtual

Windows (PowerShell):

```bash
python -m venv .venv
```

```bash
.venv\Scripts\Activate.ps1
```

Linux / macOS:

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

### 3. Instalar as dependências

```bash
pip install -r requirements.txt
```

### 4. Adicionar o logo oficial

Copie o arquivo **`logo fundo branco.png`** para a raiz do projeto **ou** para `assets/`. Se o arquivo não for
encontrado, a aplicação exibe um selo institucional provisório e um aviso discreto na barra lateral.

### 5. Executar

```bash
streamlit run app.py
```

O navegador abrirá em `http://localhost:8501`. Na primeira execução o banco `data/frota_crea_ms.db` é criado com os
23 veículos da carga inicial.

> Para usar outro arquivo de banco (ex.: em rede ou para testes), defina a variável de ambiente `FROTA_DB_PATH`.

### Testes automatizados

```bash
pip install -r requirements-dev.txt
```

```bash
python -m pytest -q
```

## Importação de planilha

Em **Veículos → Importar planilha**, envie um `.xlsx` ou `.csv` com as colunas (nomes flexíveis, com ou sem acento):
`Modelo`, `Placa`, `Ano/Modelo`, `Lotação`, `Departamento` (ou `Depto`), `Responsável`, `KM Atual`, `Status`.
A placa é a chave: veículos novos são incluídos e, se escolhido, os existentes são atualizados. Há um botão para
baixar a frota atual já no formato de importação.

## Estrutura do projeto

```
gestao-frota-crea-ms/
├── app.py                    # Ponto de entrada (navegação e layout)
├── logo fundo branco.png     # Logo oficial (adicionar) — ou em assets/
├── assets/
├── data/                     # Banco SQLite (gerado; ignorado pelo Git)
├── src/
│   ├── config.py             # Caminhos, cores, listas e prazos dos alertas
│   ├── database.py           # Esquema SQLite e operações (CRUD)
│   ├── seed.py               # Carga inicial (23 veículos) e importação de planilhas
│   ├── alerts.py             # Regras de revisão (11 meses) e troca de óleo (6 meses)
│   ├── exports.py            # Relatórios Excel formatados
│   ├── ui.py                 # Estilo institucional e componentes visuais
│   ├── ui_helpers.py         # Logo e auxiliares sem dependência do Streamlit
│   ├── utils.py              # Placas, moeda brasileira e datas
│   └── views/                # Páginas: dashboard, veículos, tarefas, serviços, histórico, relatórios
├── tests/test_core.py        # Testes das regras de negócio
├── .streamlit/config.toml    # Tema com a identidade visual do Crea-MS
├── requirements.txt
└── requirements-dev.txt
```

## Publicação no GitHub

1. Crie um repositório vazio no GitHub (ex.: `gestao-frota-crea-ms`), sem README.
2. Na pasta do projeto, execute:

```bash
git init -b main
```

```bash
git add .
```

```bash
git commit -m "Gestão de Frota — Crea-MS"
```

```bash
git remote add origin https://github.com/<seu-usuario>/gestao-frota-crea-ms.git
```

```bash
git push -u origin main
```

O `.gitignore` já impede o envio do banco (`data/*.db`), ambientes virtuais e planilhas geradas. **Faça backup
periódico do arquivo `data/frota_crea_ms.db`**, pois ele contém todo o histórico da frota.

> Caso publique no Streamlit Community Cloud, lembre-se de que o sistema de arquivos é temporário: o SQLite é
> reiniciado a cada nova implantação. Para uso institucional contínuo, execute em um servidor/estação interna.

## Tecnologias

Streamlit · pandas · SQLite · openpyxl · python-dateutil · Plotly
