"""Gestão de Frota — Crea-MS.

Execute com:
    streamlit run app.py
"""

from __future__ import annotations

import streamlit as st

from src import config, seed, ui
from src.ui_helpers import logo_path
from src.views import dashboard, historico, relatorios, servicos, tarefas, veiculos

PAGINAS = {
    "Dashboard": (":material/dashboard:", dashboard.render),
    "Veículos": (":material/directions_car:", veiculos.render),
    "Tarefas": (":material/assignment:", tarefas.render),
    "Serviços": (":material/build:", servicos.render),
    "Histórico do Veículo": (":material/history:", historico.render),
    "Relatórios": (":material/download:", relatorios.render),
}


def main() -> None:
    favicon = config.ASSETS_DIR / "favicon.png"
    logo = logo_path()
    icone = str(favicon) if favicon.is_file() else (str(logo) if logo else "🚘")
    st.set_page_config(
        page_title=config.APP_TITLE,
        page_icon=icone,
        layout="wide",
        initial_sidebar_state="expanded",
    )
    ui.aplicar_estilo()

    if "_seed_ok" not in st.session_state:
        inseridos = seed.semear_se_vazio()
        st.session_state["_seed_ok"] = True
        if inseridos:
            ui.flash(f"Banco de dados criado com a carga inicial de {inseridos} veículos.", "info")

    ui.sidebar_marca()
    pagina = st.sidebar.radio(
        "Navegação",
        list(PAGINAS),
        format_func=lambda p: f"{PAGINAS[p][0]} {p}",
        key="pagina",
        label_visibility="collapsed",
    )
    st.sidebar.divider()
    st.sidebar.caption(
        f"**Regras de alerta**  \n"
        f"• Revisão: {config.MESES_REVISAO} meses após a última  \n"
        f"• Troca de óleo: {config.MESES_TROCA_OLEO} meses após a última  \n"
        f"• Aviso prévio: {config.DIAS_AVISO_PREVIO} dias"
    )

    PAGINAS[pagina][1]()
    ui.rodape()


if __name__ == "__main__":
    main()
