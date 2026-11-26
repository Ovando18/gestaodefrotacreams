"""Componentes visuais (Streamlit): estilo institucional, cabeçalho, cartões e badges."""

from __future__ import annotations

import html
from typing import Iterable

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src import alerts, config
from src.ui_helpers import logo_base64, logo_fallback_svg, logo_path
from src.utils import formatar_brl, formatar_data, formatar_km

C = config.COLORS

CSS = f"""
<style>
:root {{
  --crea-azul: {C['primary']};
  --crea-azul-2: {C['primary_light']};
  --crea-dourado: {C['accent']};
  --crea-texto: {C['text']};
  --crea-muted: {C['muted']};
  --crea-borda: {C['border']};
}}
html, body, [class*="css"] {{ font-family: "Segoe UI", "Inter", system-ui, -apple-system, sans-serif; }}
.block-container {{ padding-top: 1.4rem; padding-bottom: 3rem; max-width: 1400px; }}
h1, h2, h3, h4 {{ color: var(--crea-azul); letter-spacing: -0.01em; }}
[data-testid="stSidebar"] {{ background: #FFFFFF; border-right: 1px solid var(--crea-borda); }}
[data-testid="stSidebar"] .stRadio label p {{ font-size: 0.97rem; }}

.crea-header {{
  display: flex; align-items: center; gap: 1.1rem;
  background: #FFFFFF; border: 1px solid var(--crea-borda);
  border-left: 6px solid var(--crea-azul); border-radius: 14px;
  padding: 0.9rem 1.3rem; margin-bottom: 1.2rem;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}}
.crea-header img {{ height: 58px; width: auto; padding-right: 1.1rem; border-right: 1px solid var(--crea-borda); }}
.crea-header .t1 {{ color: var(--crea-azul); font-size: 1.55rem; font-weight: 700; line-height: 1.15; }}
.crea-header .t2 {{ color: var(--crea-muted); font-size: 0.92rem; margin-top: 0.15rem; }}
.crea-header .pg {{ margin-left: auto; text-align: right; }}
.crea-header .pg .nome {{ color: var(--crea-texto); font-weight: 600; font-size: 1.05rem; }}
.crea-header .pg .linha {{ height: 3px; width: 56px; background: var(--crea-dourado);
  border-radius: 3px; margin: 0.35rem 0 0 auto; }}

.crea-side-brand {{ text-align: center; padding: 0.3rem 0 0.8rem 0;
  border-bottom: 1px solid var(--crea-borda); margin-bottom: 0.8rem; }}
.crea-side-brand img {{ max-width: 230px; width: 100%; height: auto; }}
.crea-side-brand .t1 {{ color: var(--crea-azul); font-weight: 700; font-size: 1.05rem; margin-top: 0.4rem; }}
.crea-side-brand .t2 {{ color: var(--crea-muted); font-size: 0.75rem; line-height: 1.25; }}

.kpi {{ background: #FFFFFF; border: 1px solid var(--crea-borda); border-radius: 12px;
  padding: 0.95rem 1.1rem; height: 100%; box-shadow: 0 1px 2px rgba(15,23,42,0.04);
  border-top: 3px solid var(--crea-azul); }}
.kpi.gold {{ border-top-color: var(--crea-dourado); }}
.kpi.danger {{ border-top-color: {C['danger']}; }}
.kpi.warn {{ border-top-color: {C['warning']}; }}
.kpi.ok {{ border-top-color: {C['success']}; }}
.kpi .rot {{ color: var(--crea-muted); font-size: 0.78rem; text-transform: uppercase;
  letter-spacing: 0.04em; font-weight: 600; }}
.kpi .val {{ color: var(--crea-texto); font-size: clamp(1.15rem, 1.55vw, 1.6rem); white-space: nowrap; font-weight: 700; margin-top: 0.2rem;
  font-variant-numeric: tabular-nums; }}
.kpi .sub {{ color: var(--crea-muted); font-size: 0.8rem; margin-top: 0.1rem; }}

.badge {{ display: inline-block; padding: 0.18rem 0.6rem; border-radius: 999px; font-size: 0.78rem;
  font-weight: 600; border: 1px solid transparent; white-space: nowrap; }}
.badge.vencido {{ background: #FDE2E2; color: #991B1B; border-color: #F8B4B4; }}
.badge.proximo {{ background: #FEF3C7; color: #92400E; border-color: #F6D58A; }}
.badge.em_dia {{ background: #DCFCE7; color: #166534; border-color: #A7E3BC; }}
.badge.sem_registro {{ background: #EEF2F7; color: #475569; border-color: #D5DDE8; }}
.badge.info {{ background: #E8F0F8; color: var(--crea-azul); border-color: #C5D7EA; }}
.badge.gold {{ background: #FBF4E1; color: #7A5E12; border-color: #E9D59A; }}

.card {{ background: #FFFFFF; border: 1px solid var(--crea-borda); border-radius: 12px;
  padding: 1rem 1.2rem; margin-bottom: 0.8rem; }}
.card h4 {{ margin: 0 0 0.5rem 0; font-size: 1.02rem; }}
.ficha {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 0.6rem 1.2rem; }}
.ficha .k {{ color: var(--crea-muted); font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.04em; }}
.ficha .v {{ color: var(--crea-texto); font-weight: 600; font-size: 0.98rem; }}

.alerta-box {{ border-radius: 12px; padding: 0.85rem 1.05rem; border: 1px solid var(--crea-borda);
  background: #FFFFFF; height: 100%; }}
.alerta-box .tit {{ font-size: 0.78rem; color: var(--crea-muted); text-transform: uppercase;
  letter-spacing: 0.04em; font-weight: 600; margin-bottom: 0.35rem; }}
.alerta-box .det {{ color: var(--crea-texto); font-size: 0.88rem; margin-top: 0.45rem; }}

.section-title {{ display: flex; align-items: center; gap: 0.55rem; margin: 1.1rem 0 0.6rem 0; }}
.section-title .bar {{ width: 4px; height: 1.2rem; background: var(--crea-dourado); border-radius: 2px; }}
.section-title .txt {{ color: var(--crea-azul); font-weight: 700; font-size: 1.12rem; }}

.crea-footer {{ color: var(--crea-muted); font-size: 0.78rem; text-align: center; margin-top: 2.5rem;
  border-top: 1px solid var(--crea-borda); padding-top: 0.8rem; }}

div[data-testid="stMetric"] {{ background: #FFFFFF; border: 1px solid var(--crea-borda);
  border-radius: 12px; padding: 0.7rem 1rem; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 0.3rem; }}
.stTabs [data-baseweb="tab"] {{ font-weight: 600; }}
</style>
"""


def aplicar_estilo() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def _logo_html(classe: str = "") -> str:
    caminho = logo_path()
    if caminho is not None:
        try:
            b64 = logo_base64(str(caminho))
            return f'<img class="{classe}" src="data:image/png;base64,{b64}" alt="Logo Crea-MS"/>'
        except OSError:
            pass
    return logo_fallback_svg(58)


def sidebar_marca() -> None:
    st.sidebar.markdown(
        f"""<div class="crea-side-brand">{_logo_html()}
        <div class="t1">{html.escape(config.APP_TITLE)}</div>
        {"" if logo_path() else f'<div class="t2">{html.escape(config.APP_SUBTITLE)}</div>'}</div>""",
        unsafe_allow_html=True,
    )
    if logo_path() is None:
        st.sidebar.caption(
            "Logo oficial não encontrado. Adicione `logo fundo branco.png` na raiz do projeto ou em `assets/`."
        )


def cabecalho(pagina: str, descricao: str = "") -> None:
    st.markdown(
        f"""<div class="crea-header">{_logo_html()}
        <div><div class="t1">{html.escape(config.APP_TITLE)}</div>
        <div class="t2">{html.escape(config.APP_SUBTITLE)}</div></div>
        <div class="pg"><div class="nome">{html.escape(pagina)}</div>
        <div class="t2">{html.escape(descricao)}</div><div class="linha"></div></div></div>""",
        unsafe_allow_html=True,
    )


def titulo_secao(texto: str) -> None:
    st.markdown(
        f'<div class="section-title"><div class="bar"></div><div class="txt">{html.escape(texto)}</div></div>',
        unsafe_allow_html=True,
    )


def kpi(rotulo: str, valor: str, sub: str = "", tom: str = "") -> str:
    return (
        f'<div class="kpi {tom}"><div class="rot">{html.escape(rotulo)}</div>'
        f'<div class="val">{html.escape(valor)}</div><div class="sub">{html.escape(sub)}</div></div>'
    )


def linha_kpis(itens: Iterable[tuple[str, str, str, str]]) -> None:
    itens = list(itens)
    cols = st.columns(len(itens))
    for col, (rot, val, sub, tom) in zip(cols, itens):
        col.markdown(kpi(rot, val, sub, tom), unsafe_allow_html=True)


def badge(texto: str, classe: str) -> str:
    return f'<span class="badge {classe}">{html.escape(texto)}</span>'


def caixa_alerta(titulo: str, a: alerts.Alerta) -> str:
    return f"""<div class="alerta-box"><div class="tit">{html.escape(titulo)}</div>
      {badge(a.rotulo, a.situacao)}
      <div class="det">Última: <b>{formatar_data(a.ultima)}</b> &nbsp;•&nbsp;
      Próxima: <b>{formatar_data(a.proxima)}</b><br/>{html.escape(a.detalhe)}</div></div>"""


def ficha_veiculo(v: dict) -> None:
    campos = [
        ("Placa", v["placa"]),
        ("Modelo", v["modelo"]),
        ("Ano/Modelo", v.get("ano_modelo") or "—"),
        ("Departamento", v.get("departamento") or "—"),
        ("Lotação", v.get("lotacao") or "—"),
        ("Responsável", v.get("responsavel") or config.NAO_INFORMADO),
        ("KM atual", formatar_km(v.get("km_atual"))),
        ("Status", v.get("status") or "—"),
    ]
    itens = "".join(
        f'<div><div class="k">{html.escape(k)}</div><div class="v">{html.escape(str(val))}</div></div>'
        for k, val in campos
    )
    obs = (
        f'<div style="margin-top:.6rem;color:{C["muted"]};font-size:.85rem">Obs.: {html.escape(v["observacoes"])}</div>'
        if v.get("observacoes") else ""
    )
    st.markdown(f'<div class="card"><h4>Ficha do veículo</h4><div class="ficha">{itens}</div>{obs}</div>',
                unsafe_allow_html=True)


def rotulo_veiculo(v: dict | pd.Series) -> str:
    resp = v.get("responsavel") or "sem responsável"
    inativo = " • INATIVO" if v.get("status") == "Inativo" else ""
    return f"{v['placa']} — {v['modelo']} ({v.get('departamento') or '—'} / {resp}){inativo}"


def seletor_veiculo(
    rotulo: str = "Veículo",
    key: str = "sel_veiculo",
    incluir_inativos: bool = True,
    frota: pd.DataFrame | None = None,
    index_id: int | None = None,
) -> int | None:
    from src import database as db

    df = frota if frota is not None else db.listar_veiculos(incluir_inativos=incluir_inativos)
    if df.empty:
        st.info("Nenhum veículo cadastrado.")
        return None
    opcoes = {int(r["id"]): rotulo_veiculo(r) for _, r in df.iterrows()}
    ids = list(opcoes)
    idx = ids.index(index_id) if index_id in ids else 0
    return st.selectbox(rotulo, ids, index=idx, format_func=lambda i: opcoes[i], key=key)


def estilizar_situacao(valor: str) -> str:
    cores = {
        "Vencida": ("#FDE2E2", "#991B1B"),
        "Próxima": ("#FEF3C7", "#92400E"),
        "Em Dia": ("#DCFCE7", "#166534"),
        "Sem Registro": ("#EEF2F7", "#475569"),
    }
    for chave, (bg, fg) in cores.items():
        if isinstance(valor, str) and chave in valor:
            return f"background-color: {bg}; color: {fg}; font-weight: 600;"
    return ""


def layout_grafico(fig: go.Figure, titulo: str = "", altura: int = 360) -> go.Figure:
    fig.update_layout(
        title=dict(text=titulo, font=dict(size=15, color=C["primary"]), x=0, xanchor="left"),
        height=altura,
        margin=dict(l=10, r=10, t=50 if titulo else 20, b=10),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(color=C["text"], family="Segoe UI, Inter, sans-serif"),
        colorway=config.CHART_SEQUENCE,
        legend=dict(orientation="h", yanchor="bottom", y=-0.25, x=0),
        hoverlabel=dict(bgcolor="#FFFFFF", font_color=C["text"]),
        separators=",.",
    )
    fig.update_xaxes(showgrid=False, linecolor=C["border"])
    fig.update_yaxes(gridcolor="#EEF2F7", zeroline=False)
    return fig


def rodape() -> None:
    st.markdown(
        f'<div class="crea-footer">{html.escape(config.APP_SUBTITLE)} — Crea-MS • Sistema interno de Gestão de Frota • '
        f'Regras: revisão a cada {config.MESES_REVISAO} meses, troca de óleo a cada {config.MESES_TROCA_OLEO} meses.</div>',
        unsafe_allow_html=True,
    )


def coluna_moeda_fmt(df: pd.DataFrame, coluna: str, nova: str | None = None) -> pd.DataFrame:
    df = df.copy()
    df[nova or coluna] = df[coluna].apply(formatar_brl)
    return df


def flash(msg: str, tipo: str = "success") -> None:
    """Agenda uma mensagem para exibir após ``st.rerun()``."""
    st.session_state.setdefault("_flash", []).append((tipo, msg))


def mostrar_flash() -> None:
    for tipo, msg in st.session_state.pop("_flash", []):
        getattr(st, tipo, st.info)(msg)
