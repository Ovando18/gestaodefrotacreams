"""Histórico individual do veículo: ficha, alertas, custos, tarefas e serviços."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from src import alerts, config, exports
from src import database as db
from src import ui
from src.utils import formatar_brl, formatar_data
from src.views.servicos import editar_excluir_servico, tabela_servicos


def render() -> None:
    ui.cabecalho("Histórico do Veículo", "Ficha, alertas e extrato de serviços")
    ui.mostrar_flash()
    vid = ui.seletor_veiculo("Selecione o veículo", key="hist_veic")
    if vid is None:
        return
    v = db.obter_veiculo(vid)
    a_rev, a_oleo = alerts.alertas_do_veiculo(vid)
    servicos = db.listar_servicos(veiculo_id=vid)
    tarefas = db.listar_tarefas(veiculo_id=vid)

    ui.ficha_veiculo(v)

    total = float(servicos["valor"].sum()) if not servicos.empty else 0.0
    media = float(servicos["valor"].mean()) if not servicos.empty else 0.0
    abertas = int(tarefas["status"].isin(config.STATUS_TAREFA_ABERTOS).sum()) if not tarefas.empty else 0
    c1, c2, c3, c4 = st.columns([1.25, 1.25, 1, 1])
    c1.markdown(ui.caixa_alerta(f"Revisão (a cada {config.MESES_REVISAO} meses)", a_rev), unsafe_allow_html=True)
    c2.markdown(ui.caixa_alerta(f"Troca de óleo (a cada {config.MESES_TROCA_OLEO} meses)", a_oleo),
                unsafe_allow_html=True)
    c3.markdown(ui.kpi("Total gasto acumulado", formatar_brl(total), f"{len(servicos)} serviço(s)", "gold"),
                unsafe_allow_html=True)
    c4.markdown(ui.kpi("Média por serviço", formatar_brl(media), f"{abertas} tarefa(s) em aberto"),
                unsafe_allow_html=True)

    st.write("")
    st.download_button(
        f"Baixar extrato do veículo {v['placa']} (.xlsx)",
        exports.extrato_veiculo(vid),
        exports.nome_arquivo(f"extrato_{v['placa'].replace('-', '')}"),
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        icon=":material/download:", type="primary", key="hist_exp",
    )

    ui.titulo_secao("Histórico cronológico de serviços e valores")
    if servicos.empty:
        st.info("Nenhum serviço lançado para este veículo. Use a página **Serviços** para registrar.")
    else:
        cron = servicos.sort_values(["data_servico", "id"]).copy()
        cron["acumulado"] = cron["valor"].cumsum()
        if cron["data_servico"].nunique() > 1:
            fig = px.line(cron, x="data_servico", y="acumulado", markers=True,
                          labels={"data_servico": "Data", "acumulado": "Gasto acumulado (R$)"},
                          hover_data={"tipo_servico": True})
            fig.update_traces(line_color=config.COLORS["primary"], marker_color=config.COLORS["accent"],
                              hovertemplate="%{x|%d/%m/%Y}<br>Acumulado: R$ %{y:,.2f}<extra></extra>")
            fig.update_xaxes(tickformat="%m/%Y")
            st.plotly_chart(ui.layout_grafico(fig, "Evolução do gasto acumulado", 300),
                            config={"displayModeBar": False})
        tabela_servicos(servicos, mostrar_veiculo=False)
        with st.expander("Editar ou excluir um lançamento deste veículo", icon=":material/edit:"):
            editar_excluir_servico(servicos, f"hs_{vid}")

    ui.titulo_secao("Tarefas / solicitações vinculadas")
    if tarefas.empty:
        st.info("Nenhuma solicitação registrada para este veículo.")
    else:
        st.dataframe(
            pd.DataFrame({
                "Nº": tarefas["id"],
                "Data": tarefas["data_solicitacao"].apply(formatar_data),
                "Solicitação": tarefas["titulo"],
                "Categoria": tarefas["categoria"],
                "Prioridade": tarefas["prioridade"],
                "Status": tarefas["status"],
                "Serviços": tarefas["qtd_servicos"],
                "Valor vinculado": tarefas["valor"].apply(formatar_brl),
                "Conclusão": tarefas["data_conclusao"].apply(formatar_data),
            }),
            hide_index=True,
        )
