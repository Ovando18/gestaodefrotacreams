"""Gestão da frota: listar, incluir, editar, inativar/excluir e importar veículos."""

from __future__ import annotations

import io

import pandas as pd
import streamlit as st

from src import alerts, config
from src import database as db
from src import seed, ui
from src.utils import ValidationError, formatar_brl, formatar_data, formatar_km, normalizar_placa


def _opcoes(base: list[str], coluna: str, atual: str | None = None) -> list[str]:
    valores = list(dict.fromkeys(base + db.valores_distintos(coluna) + ([atual] if atual else [])))
    return [v for v in valores if v] + ["Outro…"]


def _campo_com_outro(rotulo: str, opcoes: list[str], atual: str | None, key: str) -> str:
    idx = opcoes.index(atual) if atual in opcoes else 0
    escolha = st.selectbox(rotulo, opcoes, index=idx, key=key)
    if escolha == "Outro…":
        return st.text_input(f"{rotulo} (informe)", key=f"{key}_outro").strip()
    return escolha


def _aba_frota() -> None:
    frota = alerts.tabela_frota_com_alertas()
    if frota.empty:
        st.info("Nenhum veículo cadastrado.")
        return
    c1, c2, c3, c4 = st.columns([1, 1, 1, 1.6])
    dep = c1.multiselect("Departamento", sorted(frota["departamento"].dropna().unique()), placeholder="Todos", key="vf_dep")
    lot = c2.multiselect("Lotação", sorted(frota["lotacao"].dropna().unique()), placeholder="Todos", key="vf_lot")
    sts = c3.multiselect("Status", config.STATUS_VEICULO, placeholder="Todos", key="vf_st")
    busca = c4.text_input("Buscar (placa, modelo ou responsável)", key="vf_busca").strip().lower()
    f = frota
    if dep:
        f = f[f["departamento"].isin(dep)]
    if lot:
        f = f[f["lotacao"].isin(lot)]
    if sts:
        f = f[f["status"].isin(sts)]
    if busca:
        alvo = (f["placa"] + " " + f["modelo"] + " " + f["responsavel"].fillna("")).str.lower()
        f = f[alvo.str.contains(busca, regex=False)]

    st.caption(f"{len(f)} de {len(frota)} veículos")
    tabela = pd.DataFrame(
        {
            "Placa": f["placa"],
            "Modelo": f["modelo"],
            "Ano/Modelo": f["ano_modelo"],
            "Depto": f["departamento"],
            "Lotação": f["lotacao"],
            "Responsável": f["responsavel"].replace("", config.NAO_INFORMADO).fillna(config.NAO_INFORMADO),
            "Status": f["status"],
            "KM atual": f["km_atual"].apply(formatar_km),
            "Revisão": f["status_revisao"],
            "Próx. revisão": f["proxima_revisao"].apply(formatar_data),
            "Troca de óleo": f["status_oleo"],
            "Próx. troca": f["proxima_troca_oleo"].apply(formatar_data),
            "Total gasto": f["total_gasto"].apply(formatar_brl),
        }
    )
    st.dataframe(
        tabela.style.map(ui.estilizar_situacao, subset=["Revisão", "Troca de óleo"]),
        hide_index=True,
        height=min(36 * (len(tabela) + 1) + 4, 640),
    )


def _formulario_veiculo(prefixo: str, v: dict | None = None) -> dict:
    v = v or {}
    c1, c2 = st.columns([2, 1])
    modelo = c1.text_input("Modelo *", value=v.get("modelo", ""), key=f"{prefixo}_modelo",
                           placeholder="Ex.: Hyundai HB20 Vision 1.0 Flex 12V Mec.")
    placa = c2.text_input("Placa *", value=v.get("placa", ""), key=f"{prefixo}_placa", placeholder="ABC-1D23",
                          help="Aceita padrão antigo (ABC-1234) e Mercosul (ABC-1D23). A placa é normalizada.")
    c3, c4, c5 = st.columns(3)
    ano = c3.text_input("Ano/Modelo", value=v.get("ano_modelo", ""), key=f"{prefixo}_ano", placeholder="2024/2024")
    with c4:
        lotacao = _campo_com_outro("Lotação", _opcoes(config.LOTACOES, "lotacao", v.get("lotacao")),
                                   v.get("lotacao"), f"{prefixo}_lot")
    with c5:
        depto = _campo_com_outro("Departamento", _opcoes(config.DEPARTAMENTOS, "departamento", v.get("departamento")),
                                 v.get("departamento"), f"{prefixo}_dep")
    c6, c7, c8 = st.columns(3)
    resp = c6.text_input("Responsável", value=v.get("responsavel", "") or "", key=f"{prefixo}_resp")
    km = c7.number_input("KM atual", min_value=0, step=100, value=int(v.get("km_atual", 0) or 0),
                         key=f"{prefixo}_km")
    status_atual = v.get("status", "Ativo")
    status = c8.selectbox("Status", config.STATUS_VEICULO, index=config.STATUS_VEICULO.index(status_atual),
                          key=f"{prefixo}_status")
    obs = st.text_area("Observações", value=v.get("observacoes", "") or "", key=f"{prefixo}_obs", height=80)
    return {"modelo": modelo, "placa": placa, "ano_modelo": ano, "lotacao": lotacao, "departamento": depto,
            "responsavel": resp, "km_atual": km, "status": status, "observacoes": obs}


def _aba_incluir() -> None:
    st.markdown("Cadastre um novo veículo na frota. Campos com * são obrigatórios.")
    dados = _formulario_veiculo("novo")
    if dados["placa"]:
        try:
            st.caption(f"Placa normalizada: **{normalizar_placa(dados['placa'])}**")
        except ValidationError as exc:
            st.caption(f":red[{exc}]")
    if st.button("Incluir veículo", type="primary", key="novo_salvar"):
        try:
            db.inserir_veiculo(dados)
            ui.flash(f"Veículo {normalizar_placa(dados['placa'])} incluído com sucesso.")
            for k in [k for k in st.session_state if str(k).startswith("novo_")]:
                del st.session_state[k]
            st.rerun()
        except ValidationError as exc:
            st.error(str(exc))


def _aba_editar() -> None:
    vid = ui.seletor_veiculo("Selecione o veículo", key="ed_sel")
    if vid is None:
        return
    v = db.obter_veiculo(vid)
    if not v:
        st.warning("Veículo não encontrado.")
        return

    with st.container(border=True):
        st.markdown(f"#### Editar {v['placa']}")
        dados = _formulario_veiculo(f"ed_{vid}", v)
        if dados["km_atual"] < int(v["km_atual"]):
            st.warning(f"O KM informado é inferior ao KM atual registrado ({v['km_atual']:,} km).".replace(",", "."))
        if st.button("Salvar alterações", type="primary", key=f"ed_salvar_{vid}"):
            try:
                db.atualizar_veiculo(vid, dados)
                ui.flash(f"Veículo {normalizar_placa(dados['placa'])} atualizado.")
                st.rerun()
            except ValidationError as exc:
                st.error(str(exc))

    hist = db.contar_historico_veiculo(vid)
    with st.expander("Inativar ou excluir veículo", icon=":material/warning:"):
        tem_hist = hist["servicos"] > 0 or hist["tarefas"] > 0
        if tem_hist:
            st.info(
                f"Este veículo possui **{hist['servicos']} serviço(s)** e **{hist['tarefas']} tarefa(s)** registrados. "
                "Recomenda-se **inativar** para preservar o histórico."
            )
        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Inativar / reativar**")
            if v["status"] == "Inativo":
                if st.button("Reativar veículo", key=f"reat_{vid}"):
                    db.alterar_status_veiculo(vid, "Ativo")
                    ui.flash(f"Veículo {v['placa']} reativado.")
                    st.rerun()
            else:
                if st.button("Inativar veículo (arquivar)", key=f"inat_{vid}"):
                    db.alterar_status_veiculo(vid, "Inativo")
                    ui.flash(f"Veículo {v['placa']} inativado. O histórico foi preservado.", "info")
                    st.rerun()
        with c2:
            st.markdown("**Excluir definitivamente**")
            etapa1 = st.checkbox("Quero excluir este veículo definitivamente", key=f"del1_{vid}")
            apagar_hist = True
            if etapa1 and tem_hist:
                apagar_hist = st.checkbox(
                    "Estou ciente de que todo o histórico de serviços e tarefas também será apagado",
                    key=f"delh_{vid}")
            digitada = ""
            if etapa1:
                digitada = st.text_input(f"Para confirmar, digite a placa **{v['placa']}**", key=f"del2_{vid}")
            pronto = etapa1 and apagar_hist and digitada.strip().upper().replace(" ", "") == v["placa"]
            if st.button("Excluir veículo", type="primary", disabled=not pronto, key=f"delbtn_{vid}"):
                try:
                    db.excluir_veiculo(vid, incluir_historico=tem_hist)
                    ui.flash(f"Veículo {v['placa']} excluído.", "warning")
                    st.session_state.pop("ed_sel", None)
                    st.rerun()
                except ValidationError as exc:
                    st.error(str(exc))


def _aba_importar() -> None:
    st.markdown(
        "Importe ou sincronize a frota a partir de uma planilha **.xlsx** ou **.csv**. "
        "Colunas reconhecidas: *Modelo, Placa, Ano/Modelo, Lotação, Departamento (Depto), Responsável, KM Atual, Status*. "
        "A placa é a chave de sincronização."
    )
    modelo = seed.modelo_planilha_importacao()
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        modelo.to_excel(w, index=False, sheet_name="Frota")
        ws = w.sheets["Frota"]
        for col in ws.columns:
            ws.column_dimensions[col[0].column_letter].width = max(12, min(48, max(len(str(c.value or "")) for c in col) + 2))
    st.download_button("Baixar planilha modelo (frota atual)", buf.getvalue(), "modelo_importacao_frota.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       icon=":material/download:")

    arquivo = st.file_uploader("Planilha da frota", type=["xlsx", "csv"], key="imp_arq")
    if not arquivo:
        return
    try:
        df = seed.ler_planilha(arquivo.name, arquivo.getvalue())
    except Exception as exc:  # noqa: BLE001 - feedback ao usuário
        st.error(f"Não foi possível ler a planilha: {exc}")
        return
    st.caption(f"{len(df)} linha(s) encontradas. Pré-visualização:")
    st.dataframe(df.rename(columns=seed.CAMPOS_EXPORTACAO), hide_index=True, height=260)
    modo = st.radio("Modo de importação",
                    ["Incluir novos e atualizar existentes (pela placa)", "Apenas incluir veículos novos"],
                    key="imp_modo", horizontal=True)
    if st.button("Importar planilha", type="primary", key="imp_btn"):
        res = seed.importar_veiculos(df, atualizar_existentes=modo.startswith("Incluir novos e"))
        msg = f"Importação concluída: {res.inseridos} incluído(s), {res.atualizados} atualizado(s), {res.ignorados} ignorado(s)."
        if res.erros:
            st.warning(msg)
            st.error("Linhas com erro:\n\n" + "\n".join(f"- {e}" for e in res.erros))
        else:
            ui.flash(msg)
            st.rerun()

    with st.expander("Restaurar carga inicial (23 veículos)"):
        st.caption("Inclui novamente os veículos da carga inicial que não estiverem cadastrados (pela placa). "
                   "Nenhum dado existente é alterado.")
        if st.button("Incluir veículos faltantes da carga inicial", key="imp_seed"):
            base = pd.DataFrame(seed.FROTA_INICIAL, columns=["modelo", "placa", "ano_modelo", "lotacao",
                                                              "departamento", "responsavel"])
            res = seed.importar_veiculos(base, atualizar_existentes=False)
            ui.flash(f"{res.inseridos} veículo(s) da carga inicial incluído(s).")
            st.rerun()


def render() -> None:
    ui.cabecalho("Veículos", "Cadastro e gestão da frota")
    ui.mostrar_flash()
    abas = st.tabs([":material/directions_car: Frota", ":material/add_circle: Incluir veículo",
                    ":material/edit: Editar / Excluir", ":material/upload_file: Importar planilha"])
    with abas[0]:
        _aba_frota()
    with abas[1]:
        _aba_incluir()
    with abas[2]:
        _aba_editar()
    with abas[3]:
        _aba_importar()
