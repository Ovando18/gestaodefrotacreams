"""Regras de alerta: revisão a cada 11 meses e troca de óleo a cada 6 meses."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

import pandas as pd
from dateutil.relativedelta import relativedelta

from src import config
from src import database as db

# Situações (códigos estáveis usados para cores/badges e contagens)
VENCIDO = "vencido"
PROXIMO = "proximo"
EM_DIA = "em_dia"
SEM_REGISTRO = "sem_registro"

ORDEM_SITUACAO = {VENCIDO: 0, PROXIMO: 1, SEM_REGISTRO: 2, EM_DIA: 3}

ROTULOS = {
    "revisao": {
        VENCIDO: "Revisão Vencida (Necessidade de Revisão)",
        PROXIMO: "Próxima do Vencimento",
        EM_DIA: "Em Dia",
        SEM_REGISTRO: "Sem Registro de Revisão",
    },
    "oleo": {
        VENCIDO: "Troca de Óleo Vencida",
        PROXIMO: "Próxima do Vencimento",
        EM_DIA: "Em Dia",
        SEM_REGISTRO: "Sem Registro de Troca de Óleo",
    },
}


@dataclass(frozen=True)
class Alerta:
    tipo: str  # "revisao" | "oleo"
    ultima: date | None
    proxima: date | None
    dias_restantes: int | None
    situacao: str

    @property
    def rotulo(self) -> str:
        return ROTULOS[self.tipo][self.situacao]

    @property
    def detalhe(self) -> str:
        if self.dias_restantes is None:
            return "Nenhum registro lançado"
        if self.dias_restantes < 0:
            d = abs(self.dias_restantes)
            return f"Vencida há {d} dia{'s' if d != 1 else ''}"
        if self.dias_restantes == 0:
            return "Vence hoje"
        return f"Vence em {self.dias_restantes} dia{'s' if self.dias_restantes != 1 else ''}"


def calcular_alerta(
    tipo: str,
    ultima: date | None,
    meses: int,
    hoje: date | None = None,
    dias_aviso: int = config.DIAS_AVISO_PREVIO,
) -> Alerta:
    """Calcula a próxima data (``ultima + meses`` em calendário) e classifica a situação."""
    hoje = hoje or date.today()
    if ultima is None:
        return Alerta(tipo, None, None, None, SEM_REGISTRO)
    proxima = ultima + relativedelta(months=meses)
    dias = (proxima - hoje).days
    if dias < 0:
        situacao = VENCIDO
    elif dias <= dias_aviso:
        situacao = PROXIMO
    else:
        situacao = EM_DIA
    return Alerta(tipo, ultima, proxima, dias, situacao)


def alerta_revisao(ultima: date | None, hoje: date | None = None) -> Alerta:
    return calcular_alerta("revisao", ultima, config.MESES_REVISAO, hoje)


def alerta_oleo(ultima: date | None, hoje: date | None = None) -> Alerta:
    return calcular_alerta("oleo", ultima, config.MESES_TROCA_OLEO, hoje)


def alertas_do_veiculo(veiculo_id: int, hoje: date | None = None) -> tuple[Alerta, Alerta]:
    rev = db.ultimas_datas_por_tipo(config.TIPO_REVISAO).get(veiculo_id)
    oleo = db.ultimas_datas_por_tipo(config.TIPO_TROCA_OLEO).get(veiculo_id)
    return alerta_revisao(rev, hoje), alerta_oleo(oleo, hoje)


def tabela_frota_com_alertas(hoje: date | None = None, incluir_inativos: bool = True) -> pd.DataFrame:
    """DataFrame da frota acrescido das colunas de alerta e de gastos acumulados."""
    hoje = hoje or date.today()
    frota = db.listar_veiculos(incluir_inativos=incluir_inativos)
    colunas_extra = [
        "ultima_revisao", "proxima_revisao", "dias_revisao", "sit_revisao", "status_revisao",
        "ultima_troca_oleo", "proxima_troca_oleo", "dias_oleo", "sit_oleo", "status_oleo",
        "total_gasto", "qtd_servicos", "tarefas_abertas",
    ]
    if frota.empty:
        return frota.reindex(columns=list(frota.columns) + colunas_extra)

    revs = db.ultimas_datas_por_tipo(config.TIPO_REVISAO)
    oleos = db.ultimas_datas_por_tipo(config.TIPO_TROCA_OLEO)
    servicos = db.listar_servicos()
    tarefas = db.listar_tarefas(status=config.STATUS_TAREFA_ABERTOS)

    gastos = servicos.groupby("veiculo_id")["valor"].agg(["sum", "count"]) if not servicos.empty else None
    abertas = tarefas.groupby("veiculo_id").size() if not tarefas.empty else None

    linhas = []
    for _, v in frota.iterrows():
        vid = int(v["id"])
        a_rev = alerta_revisao(revs.get(vid), hoje)
        a_oleo = alerta_oleo(oleos.get(vid), hoje)
        linhas.append(
            {
                "ultima_revisao": a_rev.ultima,
                "proxima_revisao": a_rev.proxima,
                "dias_revisao": a_rev.dias_restantes,
                "sit_revisao": a_rev.situacao,
                "status_revisao": a_rev.rotulo,
                "ultima_troca_oleo": a_oleo.ultima,
                "proxima_troca_oleo": a_oleo.proxima,
                "dias_oleo": a_oleo.dias_restantes,
                "sit_oleo": a_oleo.situacao,
                "status_oleo": a_oleo.rotulo,
                "total_gasto": float(gastos.loc[vid, "sum"]) if gastos is not None and vid in gastos.index else 0.0,
                "qtd_servicos": int(gastos.loc[vid, "count"]) if gastos is not None and vid in gastos.index else 0,
                "tarefas_abertas": int(abertas.get(vid, 0)) if abertas is not None else 0,
            }
        )
    return pd.concat([frota.reset_index(drop=True), pd.DataFrame(linhas)], axis=1)


def resumo_alertas(df: pd.DataFrame) -> dict[str, int]:
    """Contagens de alertas considerando apenas veículos não inativos."""
    if df.empty:
        return {k: 0 for k in ("rev_vencida", "rev_proxima", "rev_sem", "oleo_vencida", "oleo_proxima", "oleo_sem")}
    ativos = df[df["status"] != "Inativo"]
    return {
        "rev_vencida": int((ativos["sit_revisao"] == VENCIDO).sum()),
        "rev_proxima": int((ativos["sit_revisao"] == PROXIMO).sum()),
        "rev_sem": int((ativos["sit_revisao"] == SEM_REGISTRO).sum()),
        "oleo_vencida": int((ativos["sit_oleo"] == VENCIDO).sum()),
        "oleo_proxima": int((ativos["sit_oleo"] == PROXIMO).sum()),
        "oleo_sem": int((ativos["sit_oleo"] == SEM_REGISTRO).sum()),
    }
