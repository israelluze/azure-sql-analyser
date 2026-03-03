import streamlit as st
import requests
import base64
import re
import pandas as pd
from datetime import datetime, date
from config import (
    ORG, PROJECT, REPO, PAT,
    CAMADAS_PROIBIDAS, CAMADAS_PERMITIDAS,
    PADROES_SQL, EXTENSOES_VALIDAS,
    DIFF_FILTER_MAP
)

# Implementado por: Israel Moreira
# Descrição: Esta aplicação analisa os Pull Requests do projeto AR no Azure DevOps para detectar possíveis violações de acoplamento relacionadas
#  a comandos SQL em camadas indevidas. Ela busca por padrões SQL em arquivos modificados, 
# considerando o tipo de alteração e o percentual de mudança no arquivo para filtrar os resultados.

# ─── Autenticação ───────────────────────────────────────────
def get_headers():
    token = base64.b64encode(f":{PAT}".encode()).decode()
    return {
        "Authorization": f"Basic {token}",
        "Content-Type": "application/json"
    }

# ─── Azure DevOps API ───────────────────────────────────────
def buscar_pull_requests(status: str, desde: date):
    url = (
        f"{ORG}/{PROJECT}/_apis/git/repositories/{REPO}/pullrequests"
        f"?searchCriteria.status={status}"
        f"&searchCriteria.queryTimeRangeType=created"
        f"&searchCriteria.minTime={desde.isoformat()}"
        f"&$top=100"
        f"&api-version=7.1"
    )
    resp = requests.get(url, headers=get_headers())
    if resp.status_code != 200:
        st.error(f"Erro ao buscar PRs: {resp.status_code} - {resp.text}")
        return []
    return resp.json().get("value", [])

def buscar_commits_pr(pr_id: int):
    url = (
        f"{ORG}/{PROJECT}/_apis/git/repositories/{REPO}"
        f"/pullrequests/{pr_id}/commits?api-version=7.1"
    )
    resp = requests.get(url, headers=get_headers())
    if resp.status_code != 200:
        return []
    return resp.json().get("value", [])

def buscar_diff_commit(commit_id: str):
    url = (
        f"{ORG}/{PROJECT}/_apis/git/repositories/{REPO}"
        f"/commits/{commit_id}/changes?api-version=7.1"
    )
    resp = requests.get(url, headers=get_headers())
    if resp.status_code != 200:
        return []
    return resp.json().get("changes", [])

def buscar_conteudo_arquivo(path: str, commit_id: str):
    url = (
        f"{ORG}/{PROJECT}/_apis/git/repositories/{REPO}/items"
        f"?path={path}"
        f"&versionDescriptor.version={commit_id}"
        f"&versionDescriptor.versionType=commit"
        f"&api-version=7.1"
    )
    resp = requests.get(url, headers=get_headers())
    if resp.status_code != 200:
        return ""
    return resp.text

# ─── Análise ────────────────────────────────────────────────
def detectar_camada_violada(path: str):
    for camada in CAMADAS_PROIBIDAS:
        if camada.lower() in path.lower():
            return camada
    return None

def analisar_conteudo(conteudo: str):
    violacoes_encontradas = []
    for padrao in PADROES_SQL:
        matches = re.finditer(padrao, conteudo, re.IGNORECASE)
        for match in matches:
            inicio = max(0, match.start() - 60)
            fim = min(len(conteudo), match.end() + 60)
            trecho = conteudo[inicio:fim].replace("\n", " ").strip()
            violacoes_encontradas.append({
                "padrao": padrao,
                "trecho": trecho
            })
    return violacoes_encontradas

def analisar_pr(pr: dict, tipos_diff: list, texto_commit: str, percentual_minimo: int):
    pr_id     = pr["pullRequestId"]
    pr_title  = pr["title"]
    pr_autor  = pr["createdBy"]["displayName"]
    pr_data   = pr["creationDate"][:10]
    pr_url    = f"{ORG}/{PROJECT}/_git/{REPO}/pullrequest/{pr_id}"
    pr_status = pr["status"]

    violacoes = []
    commits   = buscar_commits_pr(pr_id)

    for i, commit in enumerate(commits):
        commit_id  = commit["commitId"]
        commit_msg = commit.get("comment", "")

        if texto_commit and texto_commit.lower() not in commit_msg.lower():
            continue

        # Pega o commit anterior para calcular o diff
        commit_anterior_id = commits[i + 1]["commitId"] if i + 1 < len(commits) else None

        changes = buscar_diff_commit(commit_id)

        for change in changes:
            item        = change.get("item", {})
            path        = item.get("path", "")
            change_type = change.get("changeType", "").lower()

            if change_type not in tipos_diff:
                continue

            if not path.endswith(EXTENSOES_VALIDAS):
                continue

            camada_violada = detectar_camada_violada(path)
            if not camada_violada:
                continue

            conteudo_atual = buscar_conteudo_arquivo(path, commit_id)
            if not conteudo_atual:
                continue

            # Calcula percentual de alteração se houver commit anterior
            # Arquivos adicionados são sempre 100%
            if commit_anterior_id and change_type == "edit":
                conteudo_anterior = buscar_conteudo_arquivo_versao_anterior(
                    path, commit_anterior_id
                )
                percentual = calcular_percentual_alteracao(
                    conteudo_anterior, conteudo_atual
                )
            else:
                percentual = 100.0

            # Aplica o filtro de percentual mínimo
            if percentual < percentual_minimo:
                continue

            encontrados = analisar_conteudo(conteudo_atual)
            for v in encontrados:
                violacoes.append({
                    "PR ID"          : pr_id,
                    "PR Título"      : pr_title,
                    "Status"         : pr_status,
                    "Autor"          : pr_autor,
                    "Data"           : pr_data,
                    "Commit"         : commit_id[:8],
                    "Msg Commit"     : commit_msg[:80],
                    "Tipo Alteração" : change_type.capitalize(),
                    "% Alterado"     : f"{percentual}%",
                    "Arquivo"        : path,
                    "Camada"         : camada_violada,
                    "Padrão"         : v["padrao"],
                    "Trecho"         : v["trecho"],
                    "Link PR"        : pr_url,
                })

    return violacoes

def buscar_estatisticas_diff(commit_id: str, commit_anterior_id: str):
    url = (
        f"{ORG}/{PROJECT}/_apis/git/repositories/{REPO}/diffs/commits"
        f"?baseVersion={commit_anterior_id}"
        f"&baseVersionType=commit"
        f"&targetVersion={commit_id}"
        f"&targetVersionType=commit"
        f"&api-version=7.1"
    )
    resp = requests.get(url, headers=get_headers())
    if resp.status_code != 200:
        return {}

    changes = resp.json().get("changes", [])
    resultado = {}

    for change in changes:
        path = change.get("item", {}).get("path", "")
        # A API retorna contagens de linha no campo contentMetadata
        # mas para calcular % precisamos comparar os dois conteúdos
        resultado[path] = change

    return resultado


def calcular_percentual_alteracao(conteudo_anterior: str, conteudo_atual: str):
    linhas_antes = set(conteudo_anterior.splitlines())
    linhas_depois = set(conteudo_atual.splitlines())

    total = max(len(linhas_antes), 1)
    alteradas = len(linhas_antes.symmetric_difference(linhas_depois))

    return round((alteradas / total) * 100, 1)


def buscar_conteudo_arquivo_versao_anterior(path: str, commit_anterior_id: str):
    url = (
        f"{ORG}/{PROJECT}/_apis/git/repositories/{REPO}/items"
        f"?path={path}"
        f"&versionDescriptor.version={commit_anterior_id}"
        f"&versionDescriptor.versionType=commit"
        f"&api-version=7.1"
    )
    resp = requests.get(url, headers=get_headers())
    if resp.status_code != 200:
        return ""
    return resp.text

# ─── Interface ──────────────────────────────────────────────
st.set_page_config(
    page_title="Análise de Acoplamento SQL - AR",
    page_icon="🔍",
    layout="wide"
)

st.title("🔍 Análise de Acoplamento SQL")
st.caption("Detecta comandos SQL em camadas indevidas nos Pull Requests do projeto AR")

with st.sidebar:
    st.header("⚙️ Filtros")

    data_inicio = st.date_input(
        "Analisar PRs a partir de:",
        value=date(2026, 2, 1)
    )

    status_opcoes = {
        "Abertos"   : "active",
        "Mergeados" : "completed",
        "Ambos"     : "all"
    }
    status_sel = st.selectbox("Status dos PRs:", list(status_opcoes.keys()))

    # Novo filtro de tipo de alteração
    tipo_alteracao_sel = st.selectbox(
        "Tipo de alteração nos arquivos:",
        list(DIFF_FILTER_MAP.keys())
    )

    percentual_minimo = st.slider(
        "Percentual mínimo de alteração no arquivo:",
        min_value=0,
        max_value=100,
        value=10,
        step=5,
        help="Ignora arquivos com menos alteração que este percentual. Equivalente ao -M10% do git."
    )

    texto_commit = st.text_input(
    "Filtrar por texto no commit (opcional):",
    placeholder="Ex: fix, hotfix, SQL, SOL-123..."
    )

    st.divider()
    st.subheader("📋 Camadas monitoradas")
    st.error("🚫 Proibidas:\n" + "\n".join(f"- {c}" for c in CAMADAS_PROIBIDAS))
    st.success("✅ Permitidas:\n" + "\n".join(f"- {c}" for c in CAMADAS_PERMITIDAS))

    st.divider()
    analisar = st.button("🔎 Analisar PRs", use_container_width=True, type="primary")

# Área principal
if analisar:
    status_api  = status_opcoes[status_sel]
    tipos_diff  = DIFF_FILTER_MAP[tipo_alteracao_sel]

    with st.spinner("Buscando Pull Requests..."):
        if status_api == "all":
            prs = buscar_pull_requests("active", data_inicio) + \
                  buscar_pull_requests("completed", data_inicio)
        else:
            prs = buscar_pull_requests(status_api, data_inicio)

    if not prs:
        st.warning("Nenhum PR encontrado no período informado.")
    else:
        st.info(f"**{len(prs)} PRs** encontrados. Analisando commits e arquivos...")

        todas_violacoes = []
        barra      = st.progress(0)
        status_txt = st.empty()

        for i, pr in enumerate(prs):
            status_txt.text(f"Analisando PR #{pr['pullRequestId']}: {pr['title'][:60]}...")
            violacoes = analisar_pr(pr, tipos_diff, texto_commit, percentual_minimo)
            todas_violacoes.extend(violacoes)
            barra.progress((i + 1) / len(prs))

        barra.empty()
        status_txt.empty()

        st.divider()

        col1, col2, col3 = st.columns(3)
        col1.metric("PRs Analisados", len(prs))
        col2.metric("Violações Encontradas", len(todas_violacoes))
        col3.metric(
            "PRs com Violações",
            len(set(v["PR ID"] for v in todas_violacoes))
        )

        st.divider()

        if not todas_violacoes:
            st.success("✅ Nenhuma violação de acoplamento detectada!")
        else:
            st.error(f"🚨 {len(todas_violacoes)} violações encontradas!")

            df = pd.DataFrame(todas_violacoes)

            camadas_encontradas = df["Camada"].unique().tolist()
            camada_filtro = st.multiselect(
                "Filtrar por camada:",
                camadas_encontradas,
                default=camadas_encontradas
            )
            df_filtrado = df[df["Camada"].isin(camada_filtro)]

            st.dataframe(
                df_filtrado[[
                    "PR ID", "PR Título", "Status", "Autor", "Data",
                    "Tipo Alteração", "Camada", "Arquivo", "Padrão", "Trecho"
                ]],
                use_container_width=True,
                hide_index=True,
                column_config={
                    "PR ID"         : st.column_config.NumberColumn(width="small"),
                    "Status"        : st.column_config.TextColumn(width="small"),
                    "Data"          : st.column_config.TextColumn(width="small"),
                    "Tipo Alteração": st.column_config.TextColumn(width="small"),
                    "Camada"        : st.column_config.TextColumn(width="medium"),
                    "Arquivo"       : st.column_config.TextColumn(width="large"),
                    "Trecho"        : st.column_config.TextColumn(width="large"),
                }
            )

            st.subheader("📄 Detalhamento por PR")
            for pr_id in df_filtrado["PR ID"].unique():
                df_pr  = df_filtrado[df_filtrado["PR ID"] == pr_id]
                titulo = df_pr.iloc[0]["PR Título"]
                autor  = df_pr.iloc[0]["Autor"]
                link   = df_pr.iloc[0]["Link PR"]

                with st.expander(f"PR #{pr_id} — {titulo} ({len(df_pr)} violações)"):
                    st.write(f"**Autor:** {autor}")
                    st.write(f"**Link:** [{link}]({link})")
                    for _, row in df_pr.iterrows():
                        st.warning(
                            f"📁 `{row['Arquivo']}`\n\n"
                            f"**Tipo:** {row['Tipo Alteração']}  |  "
                            f"**Camada:** {row['Camada']}  |  "
                            f"**Padrão:** `{row['Padrão']}`\n\n"
                            f"```\n{row['Trecho']}\n```"
                        )

            csv = df_filtrado.to_csv(index=False).encode("utf-8")
            st.download_button(
                label="⬇️ Exportar relatório CSV",
                data=csv,
                file_name=f"relatorio_acoplamento_{date.today()}.csv",
                mime="text/csv",
                use_container_width=True
            )
else:
    st.info("Configure os filtros na barra lateral e clique em **Analisar PRs** para iniciar.")