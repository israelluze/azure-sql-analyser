# SQL Analyser — Análise de Acoplamento SQL

Aplicação web desenvolvida com **Streamlit** que analisa os Pull Requests de um repositório no **Azure DevOps**, detectando violações de acoplamento: comandos SQL ou acessos diretos a dados presentes em camadas de código onde isso é proibido.

---

## Funcionalidades

- Busca Pull Requests por status (abertos, mergeados ou ambos) e por data de criação
- Analisa os commits de cada PR e os arquivos modificados (`.vb`, `.cs`, `.aspx`, `.ascx`)
- Detecta padrões SQL (`SELECT`, `INSERT`, `UPDATE`, `DELETE`, `SqlCommand`, `DbContext`, etc.) em camadas proibidas
- Filtra por:
  - Tipo de alteração nos arquivos (adicionados, alterados ou ambos)
  - Percentual mínimo de modificação no arquivo
  - Texto presente na mensagem do commit
- Exibe um relatório interativo com detalhamento por PR
- Permite exportar o relatório completo em formato **CSV**

---

## Pré-requisitos

- **Python 3.10+**
- Acesso a uma organização **Azure DevOps** com um **Personal Access Token (PAT)** com permissão de leitura em repositórios Git

---

## Instalação

### 1. Clone o repositório

```bash
git clone <url-do-repositorio>
cd sqlAnalyser
```

### 2. Crie e ative um ambiente virtual

```bash
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Linux / macOS
python -m venv .venv
source .venv/bin/activate
```

### 3. Instale as dependências

```bash
pip install -r requirements.txt
```

---

## Configuração

Crie um arquivo **`.env`** na raiz do projeto com as seguintes variáveis:

```env
AZURE_ORG=https://dev.azure.com/sua-organizacao
AZURE_PROJECT=NomeDoProjeto
AZURE_REPO=NomeDoRepositorio
AZURE_PAT=seu_personal_access_token
```

| Variável        | Descrição                                                   |
|-----------------|-------------------------------------------------------------|
| `AZURE_ORG`     | URL base da organização no Azure DevOps                     |
| `AZURE_PROJECT` | Nome do projeto dentro da organização                       |
| `AZURE_REPO`    | Nome do repositório Git a ser analisado                     |
| `AZURE_PAT`     | Personal Access Token com permissão de leitura no repositório |

> **Como gerar um PAT:** no Azure DevOps, acesse **User Settings → Personal access tokens → New Token**. Conceda a permissão **Code (Read)**.

---

## Executando a aplicação

Com o ambiente virtual ativado e o arquivo `.env` configurado, execute:

```bash
streamlit run app.py
```

A aplicação abrirá automaticamente no navegador em `http://localhost:8501`.

---

## Como usar

1. Na barra lateral, configure os filtros:
   - **Data de início** — PRs criados a partir desta data serão analisados
   - **Status dos PRs** — Abertos, Mergeados ou Ambos
   - **Tipo de alteração** — Arquivos adicionados, alterados ou ambos
   - **Percentual mínimo de alteração** — Ignora arquivos com baixo percentual de mudança
   - **Filtro por texto no commit** — Opcional; restringe a commits que contenham o texto informado
2. Clique em **🔎 Analisar PRs**
3. Aguarde a análise e visualize as violações encontradas
4. Utilize o botão **⬇️ Exportar relatório CSV** para salvar os resultados

---

## Camadas monitoradas

### 🚫 Camadas proibidas (não devem conter SQL ou acesso a dados)

| Camada             |
|--------------------|
| Modulos            |
| Web                |
| AR.Forms           |
| AR.Controlador     |
| Configurador       |
| Integracao         |
| IntegracaoCartorio |
| AR.Dominio         |

### ✅ Camadas permitidas (acesso a dados liberado)

| Camada      |
|-------------|
| AR.Negocio  |
| AR.Comum    |
| Componentes |

---

## Padrões SQL detectados

```
INSERT INTO        UPDATE ... SET      DELETE FROM
ALTER TABLE        DROP TABLE          SELECT ... FROM
SqlCommand         OdbcCommand         DbContext
LoadFromRecordset  funIntegracaoExecutaSQL
supExecutaSQL      LoadFromSQL         supExisteSQL
supConsultaSQL     supRetornaDataSQL   supValorSQL
```

---

## Estrutura do projeto

```
sqlAnalyser/
├── app.py            # Lógica principal e interface Streamlit
├── config.py         # Configurações: camadas, padrões SQL, variáveis de ambiente
├── requirements.txt  # Dependências Python
├── .env              # Variáveis de ambiente (não versionar)
└── README.md
```

---

## Dependências

| Pacote          | Versão  |
|-----------------|---------|
| streamlit       | 1.32.0  |
| requests        | 2.31.0  |
| python-dotenv   | 1.0.0   |
| pandas          | 2.2.0   |

---

## Observações

- O arquivo `.env` contém credenciais sensíveis; **não o versione** no repositório (adicione ao `.gitignore`).
- A análise consome chamadas à API do Azure DevOps por PR/commit/arquivo; em repositórios com muitos PRs, o tempo de processamento pode ser elevado.
- O percentual de alteração é calculado comparando as linhas do arquivo atual com a versão do commit anterior. Arquivos recém-adicionados são sempre tratados como 100% alterados.
