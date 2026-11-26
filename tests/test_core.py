"""Testes das regras de negócio: placas, moeda, alertas, banco, carga inicial e exportações."""

from __future__ import annotations

import io
from datetime import date, timedelta

import pytest
from openpyxl import load_workbook

from src import config


@pytest.fixture()
def banco(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "teste.db")
    from src import database as db
    from src import seed

    seed.semear_se_vazio()
    return db


# ----------------------------------------------------------------- utilitários
def test_normalizar_placa():
    from src.utils import ValidationError, normalizar_placa

    assert normalizar_placa("rwb2b89") == "RWB-2B89"
    assert normalizar_placa(" QAB 6054 ") == "QAB-6054"
    assert normalizar_placa("hsu-8i01") == "HSU-8I01"
    for invalida in ["", "AB-1234", "ABCD123", "123-ABCD"]:
        with pytest.raises(ValidationError):
            normalizar_placa(invalida)


def test_moeda_brl():
    from src.utils import formatar_brl, parse_brl

    assert formatar_brl(1250) == "R$ 1.250,00"
    assert formatar_brl(0) == "R$ 0,00"
    assert formatar_brl(1234567.891) == "R$ 1.234.567,89"
    assert parse_brl("R$ 1.250,00") == 1250.0
    assert parse_brl("99,9") == 99.9


# ----------------------------------------------------------------- alertas
def test_alerta_revisao_11_meses():
    from src import alerts

    a = alerts.alerta_revisao(date(2025, 1, 31), hoje=date(2025, 6, 1))
    assert a.proxima == date(2025, 12, 31)  # cálculo de calendário
    assert a.situacao == alerts.EM_DIA

    a = alerts.alerta_revisao(date(2025, 1, 10), hoje=date(2025, 12, 1))
    assert a.proxima == date(2025, 12, 10)
    assert a.situacao == alerts.PROXIMO and a.dias_restantes == 9

    a = alerts.alerta_revisao(date(2024, 1, 10), hoje=date(2025, 1, 1))
    assert a.situacao == alerts.VENCIDO
    assert "Vencida" in a.rotulo

    a = alerts.alerta_revisao(None)
    assert a.situacao == alerts.SEM_REGISTRO and a.rotulo == "Sem Registro de Revisão"


def test_alerta_oleo_6_meses():
    from src import alerts

    a = alerts.alerta_oleo(date(2025, 8, 31), hoje=date(2025, 9, 1))
    assert a.proxima == date(2026, 2, 28)
    assert a.situacao == alerts.EM_DIA
    assert alerts.alerta_oleo(date(2025, 1, 1), hoje=date(2025, 7, 1)).situacao == alerts.PROXIMO  # vence hoje
    assert alerts.alerta_oleo(date(2025, 1, 1), hoje=date(2025, 7, 2)).situacao == alerts.VENCIDO
    assert alerts.alerta_oleo(None).rotulo == "Sem Registro de Troca de Óleo"


# ----------------------------------------------------------------- banco
def test_carga_inicial_23_veiculos(banco):
    from src import seed

    df = banco.listar_veiculos()
    assert len(df) == 23
    assert (df["departamento"] == "DFI").sum() == 17
    assert (df["departamento"] == "DSI").sum() == 6
    assert banco.obter_veiculo_por_placa("SMD-3B02")["lotacao"] == "Três Lagoas"
    assert banco.obter_veiculo_por_placa("RWB-1I19")["responsavel"] == "José Eduardo"
    assert seed.semear_se_vazio() == 0  # não duplica


def test_placa_duplicada(banco):
    from src.utils import ValidationError

    with pytest.raises(ValidationError):
        banco.inserir_veiculo({"modelo": "Teste", "placa": "rwb2b89"})


def test_servico_atualiza_km_e_conclui_tarefa(banco):
    v = banco.obter_veiculo_por_placa("RWB-2B89")
    tid = banco.inserir_tarefa({"veiculo_id": v["id"], "titulo": "Revisão anual", "categoria": "Revisão"})
    r = banco.inserir_servico(
        {"veiculo_id": v["id"], "tarefa_id": tid, "tipo_servico": "Revisão", "local": "Concessionária",
         "km": 45200, "data_servico": date.today() - timedelta(days=10), "valor": 1250.0,
         "descricao": "Revisão de 45 mil km"},
        concluir_tarefa=True,
    )
    assert r["km_atualizado"] and r["tarefa_concluida"]
    assert banco.obter_veiculo(v["id"])["km_atual"] == 45200
    assert banco.obter_tarefa(tid)["status"] == "Concluída"

    # KM inferior não reduz o KM atual
    banco.inserir_servico(
        {"veiculo_id": v["id"], "tipo_servico": "Troca de óleo", "local": "Oficina", "km": 40000,
         "data_servico": date.today(), "valor": 0, "descricao": "Garantia"}
    )
    assert banco.obter_veiculo(v["id"])["km_atual"] == 45200

    from src import alerts

    a_rev, a_oleo = alerts.alertas_do_veiculo(v["id"])
    assert a_rev.situacao == alerts.EM_DIA and a_oleo.situacao == alerts.EM_DIA
    servs = banco.listar_servicos(veiculo_id=v["id"])
    assert servs["valor"].sum() == pytest.approx(1250.0)


def test_excluir_veiculo_com_historico_exige_confirmacao(banco):
    from src.utils import ValidationError

    v = banco.obter_veiculo_por_placa("QAB-6054")
    banco.inserir_servico({"veiculo_id": v["id"], "tipo_servico": "Outros", "local": "X", "km": 1,
                           "data_servico": date.today(), "valor": 10, "descricao": "teste"})
    with pytest.raises(ValidationError):
        banco.excluir_veiculo(v["id"])
    banco.excluir_veiculo(v["id"], incluir_historico=True)
    assert banco.obter_veiculo(v["id"]) is None


def test_importacao_planilha(banco):
    import pandas as pd

    from src import seed

    csv = "Veículo;Placa;Ano;Lotação;Depto;Responsável;KM\nFiat Uno;abc1d23;2020/2020;Dourados;dfi;Ana;1000\n" \
          "Hyundai HB20;RWB2B89;;;;Novo Resp;\n"
    df = seed.ler_planilha("frota.csv", csv.encode("utf-8"))
    res = seed.importar_veiculos(df)
    assert res.inseridos == 1 and res.atualizados == 1 and not res.erros
    assert banco.obter_veiculo_por_placa("ABC-1D23")["departamento"] == "DFI"
    assert banco.obter_veiculo_por_placa("RWB-2B89")["responsavel"] == "Novo Resp"
    assert banco.obter_veiculo_por_placa("RWB-2B89")["modelo"] == "Hyundai HB20"
    assert isinstance(df, pd.DataFrame)


# ----------------------------------------------------------------- exportações
def test_exportacoes_xlsx(banco):
    from src import exports

    v = banco.obter_veiculo_por_placa("SLY-4C43")
    banco.inserir_servico({"veiculo_id": v["id"], "tipo_servico": "Revisão", "local": "Jeep", "km": 20000,
                           "data_servico": date.today(), "valor": 1999.9, "descricao": "Revisão 20 mil"})

    wb = load_workbook(io.BytesIO(exports.relatorio_geral_frota()))
    assert wb.sheetnames == ["Resumo", "Frota e Alertas", "Alertas Pendentes"]

    wb = load_workbook(io.BytesIO(exports.relatorio_servicos(banco.listar_servicos())))
    ws = wb["Serviços"]
    valores = [c for c in ws["M"] if isinstance(c.value, float)]
    assert valores and valores[0].number_format == exports.FMT_MOEDA

    wb = load_workbook(io.BytesIO(exports.extrato_veiculo(v["id"])))
    assert wb.sheetnames == ["Ficha do Veículo", "Histórico de Serviços", "Tarefas"]
