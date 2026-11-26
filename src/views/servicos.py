"""Registro de serviços realizados (vinculados a tarefas ou avulsos), com valores em R$."""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st
from dateutil.relativedelta import relativedelta

from src import config, exports
from src import database as db
from src import ui
from src.utils import ValidationError, de_iso, formatar_brl, formatar_data, formatar_km


def _seletor_local(prefixo: str, atual: str = "") -> str:
    usados = db.locais_utilizados()
    opcoes = ["Digitar novo local…"] + usados
    idx = opcoes.index(atual) if atual in opcoes else 0
    escolha = st.selectbox("Local onde foi realizado o serviço *", opcoes, index=idx, key=f"{prefixo}_locsel",
                           help="Oficina, concessionária, fornecedor etc. Locais já utilizados aparecem na lista.")
    if escolha == "Digitar novo local…":
        return st.text_input("Nome do local *", value=atual if atual not in usados else "",
                             key=f"{prefixo}_locnovo", placeholder="Ex.: Concessionária Hyundai — Campo Grande")
    return escolha


def campos_servico(prefixo: str, veiculo_id: int, s: dict | None = None, permitir_tarefa: bool = True) -> dict:
    """Campos comuns aos formulários de inclusão e edição de serviço."""
    s = s or {}
    tarefa_id = s.get("tarefa_id")
    concluir = False
    if permitir_tarefa:
        abertas = db.listar_tarefas(veiculo_id=veiculo_id)
        abertas = abertas[(abertas["status"].isin(config.STATUS_TAREFA_ABERTOS)) | (abertas["id"] == tarefa_id)]
        opcoes = {0: "Serviço avulso (sem tarefa vinculada)"}
        opcoes.update({int(r["id"]): f"#{r['id']} — {r['titulo']} ({r['status']}, {r['prioridade']})"
                       for _, r in abertas.iterrows()})
        ids = list(opcoes)
        tarefa_id = st.selectbox("Tarefa / solicitação vinculada", ids,
                                 index=ids.index(int(tarefa_id)) if tarefa_id in ids else 0,
                                 format_func=lambda i: opcoes[i], key=f"{prefixo}_tarefa")
        if tarefa_id and not s:
            concluir = st.checkbox("Marcar a tarefa como **Concluída** ao salvar", value=True, key=f"{prefixo}_conc")

    tipo_padrao = s.get("tipo_servico")
    if not tipo_padrao and tarefa_id:
        t = db.obter_tarefa(int(tarefa_id))
        tipo_padrao = t["categoria"] if t else None
    c1, c2 = st.columns([1.3, 1])
    tipo = c1.selectbox("Tipo de serviço *", config.TIPOS_SERVICO,
                        index=config.TIPOS_SERVICO.index(tipo_padrao) if tipo_padrao in config.TIPOS_SERVICO else 0,
                        key=f"{prefixo}_tipo_{tarefa_id or 0}")
    with c2:
        local = _seletor_local(prefixo, s.get("local", ""))

    ultimo_km = db.ultimo_km_registrado(veiculo_id, ignorar_servico_id=s.get("id"))
    c3, c4, c5 = st.columns(3)
    km = c3.number_input("KM do veículo no serviço *", min_value=0, step=1,
                         value=int(s.get("km", ultimo_km) or 0), key=f"{prefixo}_km",
                         help=f"Último KM registrado: {formatar_km(ultimo_km)}")
    data_s = c4.date_input("Data do serviço *", value=de_iso(s.get("data_servico")) or date.today(),
                           format="DD/MM/YYYY", max_value=date.today(), key=f"{prefixo}_data")
    valor = c5.number_input("Valor do serviço (R$) *", min_value=0.0, step=10.0, format="%.2f",
                            value=float(s.get("valor", 0.0) or 0.0), key=f"{prefixo}_valor",
                            help="Use 0,00 para serviços em cortesia ou garantia.")
    c5.caption(f"Valor: **{formatar_brl(valor)}**" + (" — cortesia/garantia" if valor == 0 else ""))

    km_baixo = km < ultimo_km
    confirma_km = True
    if km_baixo:
        st.warning(f"Atenção: o KM informado ({formatar_km(km)}) é **inferior** ao último KM registrado para este "
                   f"veículo ({formatar_km(ultimo_km)}).")
        confirma_km = st.checkbox("Confirmo que o KM informado está correto", key=f"{prefixo}_kmok")

    documento = st.text_input("Nº da OS / Nota fiscal", value=s.get("documento", "") or "", key=f"{prefixo}_doc")
    descricao = st.text_area("Descrição detalhada do que foi feito *", value=s.get("descricao", "") or "",
                             key=f"{prefixo}_desc", height=120,
                             placeholder="Serviços executados, peças substituídas, observações técnicas…")
    return {
        "veiculo_id": veiculo_id, "tarefa_id": tarefa_id or None, "tipo_servico": tipo, "local": local, "km": km,
        "data_servico": data_s, "valor": valor, "documento": documento, "descricao": descricao,
        "_concluir": concluir, "_km_ok": confirma_km,
    }


def _aba_registrar() -> None:
    st.markdown("Lance um serviço realizado, vinculado a uma solicitação aberta ou avulso.")
    vid = ui.seletor_veiculo("Veículo *", key="sr_veic")
    if vid is None:
        return
    v = db.obter_veiculo(vid)
    st.caption(f"KM atual cadastrado: **{formatar_km(v['km_atual'])}** • Lotação: {v['lotacao']} • "
               f"Responsável: {v['responsavel'] or config.NAO_INFORMADO}")
    with st.container(border=True):
        dados = campos_servico(f"sr_{vid}", vid)
        registrar_oleo = False
        if dados["tipo_servico"] == config.TIPO_REVISAO:
            registrar_oleo = st.checkbox(
                "Esta revisão incluiu **troca de óleo** (registrar também a troca de óleo nesta data, com valor R$ 0,00)",
                key=f"sr_{vid}_oleo")
        if st.button("Registrar serviço", type="primary", key=f"sr_btn_{vid}"):
            if not dados["_km_ok"]:
                st.error("Confirme o KM inferior ao último registrado ou corrija o valor.")
                return
            try:
                r = db.inserir_servico(dados, concluir_tarefa=dados["_concluir"])
                if registrar_oleo:
                    db.inserir_servico({**dados, "tarefa_id": None, "tipo_servico": config.TIPO_TROCA_OLEO,
                                        "valor": 0.0,
                                        "descricao": f"Troca de óleo realizada durante a revisão (lançamento nº {r['id']})."})
                msg = f"Serviço nº {r['id']} registrado ({formatar_brl(dados['valor'])})."
                if r["km_atualizado"]:
                    msg += f" KM do veículo atualizado para {formatar_km(dados['km'])}."
                if r["tarefa_concluida"]:
                    msg += f" Tarefa nº {dados['tarefa_id']} marcada como concluída."
                ui.flash(msg)
                for k in [k for k in st.session_state if str(k).startswith(f"sr_{vid}_")]:
                    del st.session_state[k]
                st.rerun()
            except ValidationError as exc:
                st.error(str(exc))


def editar_excluir_servico(df: pd.DataFrame, prefixo: str) -> None:
    """Bloco reutilizável (também usado no histórico do veículo)."""
    if df.empty:
        return
    opcoes = {int(r["id"]): f"#{r['id']} — {formatar_data(r['data_servico'])} — {r['placa']} — {r['tipo_servico']} — "
                            f"{formatar_brl(r['valor'])}" for _, r in df.iterrows()}
    sid = st.selectbox("Lançamento", list(opcoes), format_func=lambda i: opcoes[i], key=f"{prefixo}_sel")
    s = db.obter_servico(sid)
    if not s:
        return
    with st.container(border=True):
        dados = campos_servico(f"{prefixo}_ed_{sid}", int(s["veiculo_id"]), s)
        c1, c2 = st.columns(2)
        if c1.button("Salvar alterações", type="primary", key=f"{prefixo}_salvar_{sid}"):
            if not dados["_km_ok"]:
                st.error("Confirme o KM inferior ao último registrado ou corrija o valor.")
            else:
                try:
                    db.atualizar_servico(sid, dados)
                    ui.flash(f"Lançamento nº {sid} atualizado.")
                    st.rerun()
                except ValidationError as exc:
                    st.error(str(exc))
        with c2:
            conf = st.checkbox("Confirmo a exclusão deste lançamento", key=f"{prefixo}_conf_{sid}")
            if st.button("Excluir lançamento", disabled=not conf, key=f"{prefixo}_del_{sid}"):
                db.excluir_servico(sid)
                ui.flash(f"Lançamento nº {sid} excluído.", "warning")
                st.rerun()


def tabela_servicos(df: pd.DataFrame, mostrar_veiculo: bool = True) -> None:
    dados = {
        "Nº": df["id"],
        "Data": df["data_servico"].apply(formatar_data),
    }
    if mostrar_veiculo:
        dados.update({"Placa": df["placa"], "Depto": df["departamento"]})
    dados.update({
        "Tipo de serviço": df["tipo_servico"],
        "Tarefa": df["tarefa_id"].apply(lambda x: f"#{int(x)}" if pd.notna(x) else "Avulso"),
        "Local": df["local"],
        "KM": df["km"].apply(formatar_km),
        "Valor": df["valor"].apply(formatar_brl),
        "OS/NF": df["documento"],
        "Descrição": df["descricao"],
    })
    st.dataframe(pd.DataFrame(dados), hide_index=True, height=min(36 * (len(df) + 1) + 4, 520),
                 column_config={
                                "Descrição": st.column_config.TextColumn(width="large")})


def filtros_servicos(prefixo: str) -> tuple[pd.DataFrame, str]:
    frota = db.listar_veiculos()
    c1, c2, c3, c4 = st.columns([1.2, 1, 1, 1.4])
    hoje = date.today()
    intervalo = c1.date_input("Período", value=(hoje - relativedelta(months=12), hoje), format="DD/MM/YYYY",
                              key=f"{prefixo}_per")
    deps = c2.multiselect("Departamento", sorted(frota["departamento"].dropna().unique()), placeholder="Todos", key=f"{prefixo}_dep")
    lots = c3.multiselect("Lotação", sorted(frota["lotacao"].dropna().unique()), placeholder="Todos", key=f"{prefixo}_lot")
    tipos = c4.multiselect("Tipo de serviço", config.TIPOS_SERVICO, placeholder="Todos", key=f"{prefixo}_tipo")
    placas = st.multiselect("Veículos (placas)", sorted(frota["placa"]), placeholder="Todos", key=f"{prefixo}_placas")
    ini, fim = (intervalo if isinstance(intervalo, (tuple, list)) and len(intervalo) == 2
                else (intervalo[0] if isinstance(intervalo, (tuple, list)) and intervalo else None, None))
    df = db.listar_servicos(tipos=tipos or None, data_inicio=ini, data_fim=fim, departamentos=deps or None,
                            lotacoes=lots or None)
    if placas and not df.empty:
        df = df[df["placa"].isin(placas)]
    partes = [f"Período: {formatar_data(ini)} a {formatar_data(fim) if fim else 'hoje'}"]
    if deps:
        partes.append("Depto: " + ", ".join(deps))
    if lots:
        partes.append("Lotação: " + ", ".join(lots))
    if tipos:
        partes.append("Tipos: " + ", ".join(tipos))
    if placas:
        partes.append("Placas: " + ", ".join(placas))
    return df, " • ".join(partes)


def _aba_lancamentos() -> None:
    df, descricao = filtros_servicos("sl")
    if df.empty:
        st.info("Nenhum serviço encontrado para os filtros selecionados.")
        return
    ui.linha_kpis([
        ("Lançamentos", str(len(df)), descricao[:60] + ("…" if len(descricao) > 60 else ""), ""),
        ("Total no período", formatar_brl(df["valor"].sum()), "", "gold"),
        ("Média por serviço", formatar_brl(df["valor"].mean()), "", ""),
        ("Veículos atendidos", str(df["veiculo_id"].nunique()), "", ""),
    ])
    st.write("")
    tabela_servicos(df)
    st.download_button("Exportar lançamentos filtrados (.xlsx)", exports.relatorio_servicos(df, descricao),
                       exports.nome_arquivo("historico_servicos_filtrado"),
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                       icon=":material/download:", key="sl_exp")
    ui.titulo_secao("Editar ou excluir lançamento")
    editar_excluir_servico(df, "sl")


def render() -> None:
    ui.cabecalho("Serviços", "Registro de serviços realizados e valores")
    ui.mostrar_flash()
    abas = st.tabs([":material/build: Registrar serviço", ":material/receipt_long: Lançamentos"])
    with abas[0]:
        _aba_registrar()
    with abas[1]:
        _aba_lancamentos()
