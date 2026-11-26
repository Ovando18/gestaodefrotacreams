"""Tarefas / solicitações de manutenção."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from src import config
from src import database as db
from src import ui
from src.utils import ValidationError, de_iso, formatar_brl, formatar_data


def _form_tarefa(prefixo: str, t: dict | None = None) -> dict:
    t = t or {}
    c1, c2 = st.columns([2, 1])
    titulo = c1.text_input("Solicitação / título *", value=t.get("titulo", ""), key=f"{prefixo}_tit",
                           placeholder="Ex.: Barulho na suspensão dianteira")
    cat_atual = t.get("categoria", config.TIPOS_SERVICO[0])
    categoria = c2.selectbox("Categoria / tipo de serviço", config.TIPOS_SERVICO,
                             index=config.TIPOS_SERVICO.index(cat_atual) if cat_atual in config.TIPOS_SERVICO else 0,
                             key=f"{prefixo}_cat")
    c3, c4, c5, c6 = st.columns(4)
    prioridade = c3.selectbox("Prioridade", config.PRIORIDADES,
                              index=config.PRIORIDADES.index(t.get("prioridade", "Média")), key=f"{prefixo}_pri")
    data_sol = c4.date_input("Data da solicitação", value=de_iso(t.get("data_solicitacao")) or date.today(),
                             format="DD/MM/YYYY", key=f"{prefixo}_data", max_value=date.today())
    status = c5.selectbox("Status", config.STATUS_TAREFA, index=config.STATUS_TAREFA.index(t.get("status", "Pendente")),
                          key=f"{prefixo}_st")
    solicitante = c6.text_input("Solicitante", value=t.get("solicitante", "") or "", key=f"{prefixo}_sol")
    data_conc = None
    if status in ("Concluída", "Cancelada"):
        data_conc = st.date_input("Data de conclusão / encerramento",
                                  value=de_iso(t.get("data_conclusao")) or date.today(), format="DD/MM/YYYY",
                                  key=f"{prefixo}_dconc", max_value=date.today())
    obs = st.text_area("Observações", value=t.get("observacoes", "") or "", key=f"{prefixo}_obs", height=90)
    return {"titulo": titulo, "categoria": categoria, "prioridade": prioridade, "data_solicitacao": data_sol,
            "status": status, "solicitante": solicitante, "observacoes": obs, "data_conclusao": data_conc}


def _aba_nova() -> None:
    vid = ui.seletor_veiculo("Veículo *", key="tn_veic", incluir_inativos=False)
    if vid is None:
        return
    dados = _form_tarefa("tn")
    if st.button("Registrar solicitação", type="primary", key="tn_btn"):
        try:
            tid = db.inserir_tarefa({**dados, "veiculo_id": vid})
            ui.flash(f"Solicitação nº {tid} registrada.")
            for k in [k for k in st.session_state if str(k).startswith("tn_") and k != "tn_veic"]:
                del st.session_state[k]
            st.rerun()
        except ValidationError as exc:
            st.error(str(exc))


def _aba_lista() -> None:
    c1, c2, c3 = st.columns([1.3, 1, 1.6])
    sts = c1.multiselect("Status", config.STATUS_TAREFA, default=config.STATUS_TAREFA_ABERTOS, placeholder="Todos", key="tl_st")
    pri = c2.multiselect("Prioridade", config.PRIORIDADES, placeholder="Todos", key="tl_pri")
    busca = c3.text_input("Buscar (placa ou solicitação)", key="tl_busca").strip().lower()
    df = db.listar_tarefas(status=sts or None)
    if pri and not df.empty:
        df = df[df["prioridade"].isin(pri)]
    if busca and not df.empty:
        df = df[(df["placa"] + " " + df["titulo"]).str.lower().str.contains(busca, regex=False)]
    if df.empty:
        st.info("Nenhuma solicitação encontrada para os filtros selecionados.")
        return
    st.caption(f"{len(df)} solicitação(ões)")
    st.dataframe(
        pd.DataFrame({
            "Nº": df["id"],
            "Data": df["data_solicitacao"].apply(formatar_data),
            "Placa": df["placa"],
            "Modelo": df["modelo"],
            "Solicitação": df["titulo"],
            "Categoria": df["categoria"],
            "Prioridade": df["prioridade"],
            "Status": df["status"],
            "Serviços": df["qtd_servicos"],
            "Valor vinculado": df["valor"].apply(formatar_brl),
            "Conclusão": df["data_conclusao"].apply(formatar_data),
        }),
        hide_index=True,
        height=min(36 * (len(df) + 1) + 4, 480),
    )

    ui.titulo_secao("Editar ou excluir solicitação")
    opcoes = {int(r["id"]): f"#{r['id']} — {r['placa']} — {r['titulo']} ({r['status']})" for _, r in df.iterrows()}
    tid = st.selectbox("Solicitação", list(opcoes), format_func=lambda i: opcoes[i], key="tl_sel")
    t = db.obter_tarefa(tid)
    if not t:
        return
    with st.container(border=True):
        vid = ui.seletor_veiculo("Veículo", key=f"te_veic_{tid}", index_id=int(t["veiculo_id"]))
        dados = _form_tarefa(f"te_{tid}", t)
        c1, c2 = st.columns([1, 1])
        if c1.button("Salvar alterações", type="primary", key=f"te_salvar_{tid}"):
            try:
                db.atualizar_tarefa(tid, {**dados, "veiculo_id": vid})
                ui.flash(f"Solicitação nº {tid} atualizada.")
                st.rerun()
            except ValidationError as exc:
                st.error(str(exc))
        with c2:
            conf = st.checkbox("Confirmo a exclusão desta solicitação", key=f"te_conf_{tid}",
                               help="Serviços vinculados serão mantidos como avulsos.")
            if st.button("Excluir solicitação", disabled=not conf, key=f"te_del_{tid}"):
                db.excluir_tarefa(tid)
                ui.flash(f"Solicitação nº {tid} excluída.", "warning")
                st.rerun()


def render() -> None:
    ui.cabecalho("Tarefas", "Solicitações de manutenção")
    ui.mostrar_flash()
    abas = st.tabs([":material/list_alt: Solicitações", ":material/add_task: Nova solicitação"])
    with abas[0]:
        _aba_lista()
    with abas[1]:
        _aba_nova()
