"""Dashboard gerencial: KPIs, alertas e gráficos."""

from __future__ import annotations

from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st
from dateutil.relativedelta import relativedelta

from src import alerts, config
from src import database as db
from src import ui
from src.utils import formatar_brl, formatar_data


def render() -> None:
    ui.cabecalho("Dashboard", "Visão gerencial da frota")
    ui.mostrar_flash()
    frota = alerts.tabela_frota_com_alertas()
    if frota.empty:
        st.info("Nenhum veículo cadastrado. Acesse **Veículos** para incluir ou importar a frota.")
        return

    # ------------------------------------------------------------------ filtros
    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([1, 1.3, 1, 1.4])
        deptos = c1.multiselect("Departamento", sorted(frota["departamento"].dropna().unique()), placeholder="Todos", key="dash_dep")
        lots = c2.multiselect("Lotação", sorted(frota["lotacao"].dropna().unique()), placeholder="Todos", key="dash_lot")
        status = c3.multiselect("Status do veículo", config.STATUS_VEICULO, default=["Ativo", "Em manutenção"],
                                placeholder="Todos", key="dash_st")
        periodo = c4.selectbox(
            "Período dos gastos",
            ["Últimos 12 meses", "Ano corrente", "Últimos 6 meses", "Todo o histórico"],
            key="dash_per",
        )

    f = frota.copy()
    if deptos:
        f = f[f["departamento"].isin(deptos)]
    if lots:
        f = f[f["lotacao"].isin(lots)]
    if status:
        f = f[f["status"].isin(status)]

    hoje = date.today()
    inicio = {
        "Últimos 12 meses": hoje - relativedelta(months=12),
        "Ano corrente": date(hoje.year, 1, 1),
        "Últimos 6 meses": hoje - relativedelta(months=6),
        "Todo o histórico": None,
    }[periodo]
    serv = db.listar_servicos(data_inicio=inicio)
    serv = serv[serv["veiculo_id"].isin(f["id"])] if not serv.empty else serv
    tarefas_abertas = db.listar_tarefas(status=config.STATUS_TAREFA_ABERTOS)
    tarefas_abertas = tarefas_abertas[tarefas_abertas["veiculo_id"].isin(f["id"])] if not tarefas_abertas.empty \
        else tarefas_abertas

    res = alerts.resumo_alertas(f)
    total_gasto = float(serv["valor"].sum()) if not serv.empty else 0.0
    por_depto = f["departamento"].value_counts()
    txt_depto = " • ".join(f"{k}: {v}" for k, v in por_depto.items()) or "—"
    urgentes = int((tarefas_abertas["prioridade"].isin(["Alta", "Urgente"])).sum()) if not tarefas_abertas.empty else 0

    # ------------------------------------------------------------------ KPIs
    ui.linha_kpis(
        [
            ("Veículos", str(len(f)), txt_depto, ""),
            ("Tarefas abertas", str(len(tarefas_abertas)), f"{urgentes} de prioridade alta/urgente",
             "warn" if len(tarefas_abertas) else "ok"),
            ("Revisões vencidas", str(res["rev_vencida"]),
             f"{res['rev_proxima']} próximas • {res['rev_sem']} sem registro",
             "danger" if res["rev_vencida"] else ("warn" if res["rev_proxima"] else "ok")),
            ("Trocas de óleo vencidas", str(res["oleo_vencida"]),
             f"{res['oleo_proxima']} próximas • {res['oleo_sem']} sem registro",
             "danger" if res["oleo_vencida"] else ("warn" if res["oleo_proxima"] else "ok")),
            ("Valor gasto", formatar_brl(total_gasto), f"{len(serv)} serviços • {periodo.lower()}", "gold"),
        ]
    )

    # ------------------------------------------------------------------ alertas
    ui.titulo_secao("Alertas de manutenção")
    criticos = f[
        f["sit_revisao"].isin([alerts.VENCIDO, alerts.PROXIMO]) | f["sit_oleo"].isin([alerts.VENCIDO, alerts.PROXIMO])
    ].copy()
    mostrar_sem = st.toggle("Incluir veículos sem registro de revisão/troca de óleo", value=False, key="dash_sem")
    if mostrar_sem:
        criticos = f[
            f["sit_revisao"].isin([alerts.VENCIDO, alerts.PROXIMO, alerts.SEM_REGISTRO])
            | f["sit_oleo"].isin([alerts.VENCIDO, alerts.PROXIMO, alerts.SEM_REGISTRO])
        ].copy()
    if criticos.empty:
        st.success("Nenhum alerta de revisão ou troca de óleo vencido ou próximo do vencimento para o filtro atual.")
    else:
        criticos["_o"] = criticos["sit_revisao"].map(alerts.ORDEM_SITUACAO) * 10 + criticos["sit_oleo"].map(
            alerts.ORDEM_SITUACAO)
        criticos = criticos.sort_values(["_o", "placa"])
        tabela = pd.DataFrame(
            {
                "Placa": criticos["placa"],
                "Modelo": criticos["modelo"],
                "Depto": criticos["departamento"],
                "Lotação": criticos["lotacao"],
                "Responsável": criticos["responsavel"].replace("", config.NAO_INFORMADO),
                "Revisão": criticos["status_revisao"],
                "Próx. revisão": criticos["proxima_revisao"].apply(formatar_data),
                "Troca de óleo": criticos["status_oleo"],
                "Próx. troca": criticos["proxima_troca_oleo"].apply(formatar_data),
            }
        )
        st.dataframe(
            tabela.style.map(ui.estilizar_situacao, subset=["Revisão", "Troca de óleo"]),
            hide_index=True,
            height=min(38 * (len(tabela) + 1) + 4, 420),
        )

    # ------------------------------------------------------------------ gráficos
    ui.titulo_secao("Indicadores de custos e distribuição")
    g1, g2 = st.columns(2)
    if serv.empty:
        g1.info("Ainda não há serviços lançados no período selecionado para gerar os gráficos de custo.")
    else:
        por_dep = serv.groupby("departamento", as_index=False)["valor"].sum().sort_values("valor", ascending=False)
        fig = px.bar(por_dep, x="departamento", y="valor", text=por_dep["valor"].apply(formatar_brl),
                     labels={"departamento": "Departamento", "valor": "Valor (R$)"})
        fig.update_traces(marker_color=config.COLORS["primary"], textposition="outside", cliponaxis=False,
                          hovertemplate="%{x}<br>R$ %{y:,.2f}<extra></extra>")
        g1.plotly_chart(ui.layout_grafico(fig, "Gastos por departamento"), config={"displayModeBar": False})

    dist = f.groupby(["lotacao", "departamento"], as_index=False).size()
    fig2 = px.bar(dist, x="size", y="lotacao", color="departamento", orientation="h",
                  labels={"size": "Veículos", "lotacao": "Lotação", "departamento": "Depto"},
                  color_discrete_sequence=[config.COLORS["primary"], config.COLORS["accent"], "#64748B"])
    fig2.update_layout(yaxis={"categoryorder": "total ascending"})
    g2.plotly_chart(ui.layout_grafico(fig2, "Distribuição da frota por lotação"), config={"displayModeBar": False})

    if not serv.empty:
        g3, g4 = st.columns(2)
        top = (serv.groupby(["placa", "modelo"], as_index=False)["valor"].sum()
               .sort_values("valor", ascending=False).head(10))
        top["rotulo"] = top["placa"] + " · " + top["modelo"].str.split().str[:2].str.join(" ")
        fig3 = px.bar(top.sort_values("valor"), x="valor", y="rotulo", orientation="h",
                      text=top.sort_values("valor")["valor"].apply(formatar_brl),
                      labels={"valor": "Valor (R$)", "rotulo": ""})
        fig3.update_traces(marker_color=config.COLORS["primary_light"], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}<br>R$ %{x:,.2f}<extra></extra>")
        g3.plotly_chart(ui.layout_grafico(fig3, "Top 10 veículos por gasto", 400), config={"displayModeBar": False})

        mensal = serv.copy()
        mensal["mes"] = pd.to_datetime(mensal["data_servico"]).dt.to_period("M").dt.to_timestamp()
        mensal = mensal.groupby("mes", as_index=False)["valor"].sum()
        fig4 = px.area(mensal, x="mes", y="valor", markers=True, labels={"mes": "Mês", "valor": "Valor (R$)"})
        fig4.update_traces(line_color=config.COLORS["primary"], fillcolor="rgba(15,76,129,0.10)",
                           marker_color=config.COLORS["accent"],
                           hovertemplate="%{x|%m/%Y}<br>R$ %{y:,.2f}<extra></extra>")
        fig4.update_xaxes(tickformat="%m/%Y")
        g4.plotly_chart(ui.layout_grafico(fig4, "Evolução mensal dos gastos", 400), config={"displayModeBar": False})

        g5, g6 = st.columns(2)
        por_tipo = serv.groupby("tipo_servico", as_index=False)["valor"].sum().sort_values("valor", ascending=False)
        fig5 = px.pie(por_tipo, names="tipo_servico", values="valor", hole=0.55,
                      color_discrete_sequence=config.CHART_SEQUENCE)
        fig5.update_traces(hovertemplate="%{label}<br>R$ %{value:,.2f} (%{percent})<extra></extra>",
                           textinfo="percent")
        g5.plotly_chart(ui.layout_grafico(fig5, "Gastos por tipo de serviço", 380), config={"displayModeBar": False})

        por_lot = serv.groupby("lotacao", as_index=False)["valor"].sum().sort_values("valor", ascending=False)
        fig6 = px.bar(por_lot, x="lotacao", y="valor", text=por_lot["valor"].apply(formatar_brl),
                      labels={"lotacao": "Lotação", "valor": "Valor (R$)"})
        fig6.update_traces(marker_color=config.COLORS["accent"], textposition="outside", cliponaxis=False,
                           hovertemplate="%{x}<br>R$ %{y:,.2f}<extra></extra>")
        g6.plotly_chart(ui.layout_grafico(fig6, "Gastos por lotação", 380), config={"displayModeBar": False})

    # ------------------------------------------------------------------ tarefas
    ui.titulo_secao("Solicitações de manutenção em aberto")
    if tarefas_abertas.empty:
        st.success("Não há solicitações pendentes ou em andamento.")
    else:
        ordem_p = {p: i for i, p in enumerate(reversed(config.PRIORIDADES))}
        t = tarefas_abertas.assign(_p=tarefas_abertas["prioridade"].map(ordem_p)).sort_values(
            ["_p", "data_solicitacao"])
        st.dataframe(
            pd.DataFrame({
                "Nº": t["id"],
                "Data": t["data_solicitacao"].apply(formatar_data),
                "Placa": t["placa"],
                "Solicitação": t["titulo"],
                "Categoria": t["categoria"],
                "Prioridade": t["prioridade"],
                "Status": t["status"],
            }),
            hide_index=True,
        )
