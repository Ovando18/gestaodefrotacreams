"""Central de relatórios e exportações em Excel (.xlsx)."""

from __future__ import annotations

import streamlit as st

from src import alerts, exports
from src import database as db
from src import ui
from src.utils import formatar_brl
from src.views.servicos import filtros_servicos

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def render() -> None:
    ui.cabecalho("Relatórios", "Exportação para Excel (.xlsx)")

    # 1 ---------------------------------------------------------------------
    ui.titulo_secao("1. Relatório Geral da Frota e Alertas")
    with st.container(border=True):
        st.markdown(
            "Veículos, responsáveis, KM, datas da última revisão e troca de óleo, próximas datas e situação dos "
            "alertas (abas **Resumo**, **Frota e Alertas** e **Alertas Pendentes**)."
        )
        frota = alerts.tabela_frota_com_alertas()
        incluir_inativos = st.checkbox("Incluir veículos inativos", value=True, key="rel1_inat")
        df1 = frota if incluir_inativos else frota[frota["status"] != "Inativo"]
        st.download_button("Gerar e baixar relatório geral", exports.relatorio_geral_frota(df1),
                           exports.nome_arquivo("relatorio_geral_frota"), mime=XLSX, type="primary",
                           icon=":material/download:", key="rel1_btn")

    # 2 ---------------------------------------------------------------------
    ui.titulo_secao("2. Histórico Completo de Serviços e Valores")
    with st.container(border=True):
        st.markdown("Filtre antes de exportar. Inclui abas de resumo por veículo, por tipo de serviço e mensal.")
        df2, descricao = filtros_servicos("rel2")
        st.caption(f"{len(df2)} lançamento(s) • Total: **{formatar_brl(df2['valor'].sum() if not df2.empty else 0)}**")
        st.download_button("Gerar e baixar histórico de serviços", exports.relatorio_servicos(df2, descricao),
                           exports.nome_arquivo("historico_servicos"), mime=XLSX, type="primary",
                           icon=":material/download:", key="rel2_btn")

    # 3 ---------------------------------------------------------------------
    ui.titulo_secao("3. Extrato / Histórico do Veículo Selecionado")
    with st.container(border=True):
        st.markdown("Ficha do veículo, situação dos alertas, tarefas e histórico de serviços e valores.")
        vid = ui.seletor_veiculo("Veículo", key="rel3_veic")
        if vid is not None:
            v = db.obter_veiculo(vid)
            st.download_button(f"Gerar e baixar extrato de {v['placa']}", exports.extrato_veiculo(vid),
                               exports.nome_arquivo(f"extrato_{v['placa'].replace('-', '')}"), mime=XLSX,
                               type="primary", icon=":material/download:", key="rel3_btn")
