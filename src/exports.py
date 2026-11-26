"""Geração de planilhas Excel (.xlsx) formatadas com a identidade do Crea-MS."""

from __future__ import annotations

import io
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any, Iterable

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from src import alerts, config
from src import database as db
from src.ui_helpers import logo_path

FMT_MOEDA = '"R$" #,##0.00'
FMT_DATA = "DD/MM/YYYY"
FMT_INT = "#,##0"

AZUL = config.COLORS["primary"].lstrip("#")
DOURADO = config.COLORS["accent"].lstrip("#")
GRAFITE = config.COLORS["text"].lstrip("#")

_FILL_HEADER = PatternFill("solid", fgColor=AZUL)
_FILL_ZEBRA = PatternFill("solid", fgColor="F1F5F9")
_FONT_HEADER = Font(bold=True, color="FFFFFF", size=11)
_FONT_TITLE = Font(bold=True, color=AZUL, size=15)
_FONT_SUB = Font(italic=True, color="64748B", size=10)
_BORDA = Border(bottom=Side(style="thin", color="E2E8F0"))
_BORDA_HEADER = Border(bottom=Side(style="medium", color=DOURADO))

FILL_SITUACAO = {
    alerts.VENCIDO: PatternFill("solid", fgColor="FDE2E2"),
    alerts.PROXIMO: PatternFill("solid", fgColor="FEF3C7"),
    alerts.EM_DIA: PatternFill("solid", fgColor="DCFCE7"),
    alerts.SEM_REGISTRO: PatternFill("solid", fgColor="E2E8F0"),
}


@dataclass
class Coluna:
    campo: str
    titulo: str
    formato: str | None = None  # "moeda" | "data" | "int" | None
    largura_max: int = 60


def _valor_celula(valor: Any, formato: str | None) -> Any:
    if valor is None or (isinstance(valor, float) and pd.isna(valor)):
        return None
    if valor is pd.NaT:
        return None
    if formato == "data":
        if isinstance(valor, str):
            valor = pd.to_datetime(valor, errors="coerce")
            if pd.isna(valor):
                return None
        if isinstance(valor, pd.Timestamp):
            return valor.date()
        return valor
    if formato == "moeda":
        return float(valor)
    if formato == "int":
        try:
            return int(valor)
        except (TypeError, ValueError):
            return None
    return valor


def _cabecalho_documento(ws: Worksheet, titulo: str, subtitulo: str, n_colunas: int) -> int:
    """Escreve faixa de título e retorna a linha onde a tabela começa."""
    logo = logo_path()
    off = 0  # linhas reservadas ao logo (acima do título, sem sobrepor o texto)
    if logo is not None:
        try:
            from openpyxl.drawing.image import Image as XLImage

            img = XLImage(str(logo))
            proporcao = img.width / img.height if img.height else 1
            img.height = 50
            img.width = int(50 * proporcao)
            ws.add_image(img, "A1")
            for r in (1, 2, 3):
                ws.row_dimensions[r].height = 18
            off = 3
        except Exception:  # Pillow ausente ou imagem inválida: segue sem logo
            off = 0
    ws.cell(row=1 + off, column=1, value=titulo).font = _FONT_TITLE
    ws.cell(row=2 + off, column=1, value=subtitulo).font = _FONT_SUB
    ws.cell(
        row=3 + off,
        column=1,
        value=f"{config.APP_SUBTITLE} • Gerado em {datetime.now().strftime('%d/%m/%Y %H:%M')}",
    ).font = Font(color="64748B", size=9)
    for c in range(1, max(n_colunas, 1) + 1):
        ws.cell(row=4 + off, column=c).border = Border(bottom=Side(style="thick", color=DOURADO))
    return 6 + off


def escrever_tabela(
    ws: Worksheet,
    df: pd.DataFrame,
    colunas: list[Coluna],
    linha_inicial: int = 1,
    situacao_cols: dict[str, str] | None = None,
    total_moeda: bool = True,
) -> int:
    """Escreve ``df`` como tabela estilizada. Retorna a última linha usada."""
    situacao_cols = situacao_cols or {}
    for j, col in enumerate(colunas, start=1):
        cel = ws.cell(row=linha_inicial, column=j, value=col.titulo)
        cel.fill = _FILL_HEADER
        cel.font = _FONT_HEADER
        cel.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cel.border = _BORDA_HEADER
    ws.row_dimensions[linha_inicial].height = 30

    larguras = [len(c.titulo) + 2 for c in colunas]
    linha = linha_inicial
    for i, (_, reg) in enumerate(df.iterrows()):
        linha = linha_inicial + 1 + i
        for j, col in enumerate(colunas, start=1):
            valor = _valor_celula(reg.get(col.campo), col.formato)
            cel = ws.cell(row=linha, column=j, value=valor)
            cel.border = _BORDA
            cel.alignment = Alignment(vertical="top", wrap_text=col.largura_max >= 60)
            if col.formato == "moeda":
                cel.number_format = FMT_MOEDA
            elif col.formato == "data":
                cel.number_format = FMT_DATA
                cel.alignment = Alignment(horizontal="center", vertical="top")
            elif col.formato == "int":
                cel.number_format = FMT_INT
            if col.campo in situacao_cols:
                sit = reg.get(situacao_cols[col.campo])
                if sit in FILL_SITUACAO:
                    cel.fill = FILL_SITUACAO[sit]
                    cel.font = Font(bold=sit == alerts.VENCIDO, color=GRAFITE)
            elif i % 2 == 1:
                cel.fill = _FILL_ZEBRA
            texto = (
                "00/00/0000" if col.formato == "data" else
                f"R$ {valor:,.2f}" if col.formato == "moeda" and valor is not None else
                str(valor) if valor is not None else ""
            )
            larguras[j - 1] = max(larguras[j - 1], min(len(texto) + 2, col.largura_max))

    ultima = max(linha, linha_inicial)
    if not df.empty:
        ws.auto_filter.ref = f"A{linha_inicial}:{get_column_letter(len(colunas))}{ultima}"
        if total_moeda and any(c.formato == "moeda" for c in colunas):
            ultima += 1
            ws.cell(row=ultima, column=1, value="TOTAL").font = Font(bold=True, color=AZUL)
            for j, col in enumerate(colunas, start=1):
                if col.formato == "moeda":
                    letra = get_column_letter(j)
                    cel = ws.cell(
                        row=ultima, column=j, value=f"=SUBTOTAL(9,{letra}{linha_inicial + 1}:{letra}{ultima - 1})"
                    )
                    cel.number_format = FMT_MOEDA
                    cel.font = Font(bold=True, color=AZUL)
                ws.cell(row=ultima, column=j).border = Border(top=Side(style="medium", color=DOURADO))
    else:
        ws.cell(row=linha_inicial + 1, column=1, value="Nenhum registro encontrado.").font = _FONT_SUB

    for j, largura in enumerate(larguras, start=1):
        ws.column_dimensions[get_column_letter(j)].width = max(10, min(largura, 70))
    ws.freeze_panes = ws.cell(row=linha_inicial + 1, column=1)
    return ultima


def _escrever_chave_valor(ws: Worksheet, itens: Iterable[tuple[str, Any, str | None]], linha: int) -> int:
    for rotulo, valor, formato in itens:
        a = ws.cell(row=linha, column=1, value=rotulo)
        a.font = Font(bold=True, color=AZUL)
        a.fill = PatternFill("solid", fgColor="EEF4FA")
        a.border = _BORDA
        b = ws.cell(row=linha, column=2, value=_valor_celula(valor, formato))
        b.border = _BORDA
        b.alignment = Alignment(horizontal="left", wrap_text=True)
        if formato == "moeda":
            b.number_format = FMT_MOEDA
        elif formato == "data":
            b.number_format = FMT_DATA
        elif formato == "int":
            b.number_format = FMT_INT
        linha += 1
    ws.column_dimensions["A"].width = max(ws.column_dimensions["A"].width or 0, 34)
    ws.column_dimensions["B"].width = max(ws.column_dimensions["B"].width or 0, 48)
    return linha


def _configurar_impressao(ws: Worksheet) -> None:
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_options.horizontalCentered = True
    ws.oddFooter.center.text = "Crea-MS • Gestão de Frota • Página &P de &N"
    ws.sheet_view.showGridLines = False


def _salvar(wb: Workbook) -> bytes:
    for ws in wb.worksheets:
        _configurar_impressao(ws)
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


# --------------------------------------------------------------------------- #
# Definições de colunas
# --------------------------------------------------------------------------- #
COLS_FROTA = [
    Coluna("placa", "Placa"),
    Coluna("modelo", "Modelo", largura_max=45),
    Coluna("ano_modelo", "Ano/Modelo"),
    Coluna("departamento", "Depto"),
    Coluna("lotacao", "Lotação"),
    Coluna("responsavel_fmt", "Responsável"),
    Coluna("status", "Status"),
    Coluna("km_atual", "KM Atual", "int"),
    Coluna("ultima_revisao", "Última Revisão", "data"),
    Coluna("proxima_revisao", "Próxima Revisão (11 meses)", "data"),
    Coluna("dias_revisao", "Dias p/ Revisão", "int"),
    Coluna("status_revisao", "Situação Revisão", largura_max=42),
    Coluna("ultima_troca_oleo", "Última Troca de Óleo", "data"),
    Coluna("proxima_troca_oleo", "Próxima Troca de Óleo (6 meses)", "data"),
    Coluna("dias_oleo", "Dias p/ Troca de Óleo", "int"),
    Coluna("status_oleo", "Situação Troca de Óleo", largura_max=42),
    Coluna("tarefas_abertas", "Tarefas Abertas", "int"),
    Coluna("qtd_servicos", "Qtd. Serviços", "int"),
    Coluna("total_gasto", "Total Gasto (R$)", "moeda"),
]
SIT_FROTA = {"status_revisao": "sit_revisao", "dias_revisao": "sit_revisao",
             "status_oleo": "sit_oleo", "dias_oleo": "sit_oleo"}

COLS_SERVICOS = [
    Coluna("id", "Nº Lanç.", "int"),
    Coluna("data_servico", "Data", "data"),
    Coluna("placa", "Placa"),
    Coluna("modelo", "Modelo", largura_max=40),
    Coluna("departamento", "Depto"),
    Coluna("lotacao", "Lotação"),
    Coluna("tipo_servico", "Tipo de Serviço", largura_max=36),
    Coluna("tarefa_fmt", "Tarefa Vinculada", largura_max=40),
    Coluna("local", "Local do Serviço", largura_max=40),
    Coluna("km", "KM no Serviço", "int"),
    Coluna("documento", "OS / NF"),
    Coluna("descricao", "Descrição do Serviço", largura_max=80),
    Coluna("valor", "Valor (R$)", "moeda"),
]

COLS_TAREFAS = [
    Coluna("id", "Nº", "int"),
    Coluna("data_solicitacao", "Data Solicitação", "data"),
    Coluna("titulo", "Solicitação", largura_max=50),
    Coluna("categoria", "Categoria", largura_max=36),
    Coluna("prioridade", "Prioridade"),
    Coluna("status", "Status"),
    Coluna("solicitante", "Solicitante"),
    Coluna("data_conclusao", "Data Conclusão", "data"),
    Coluna("qtd_servicos", "Serviços Vinculados", "int"),
    Coluna("valor", "Valor Vinculado (R$)", "moeda"),
    Coluna("observacoes", "Observações", largura_max=80),
]


def _preparar_frota(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["responsavel_fmt"] = df["responsavel"].fillna("").replace("", config.NAO_INFORMADO)
    df["_ordem"] = df["sit_revisao"].map(alerts.ORDEM_SITUACAO).fillna(9) * 10 + df["sit_oleo"].map(
        alerts.ORDEM_SITUACAO
    ).fillna(9)
    return df


def _preparar_servicos(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    if df.empty:
        df["tarefa_fmt"] = []
        return df
    df["tarefa_fmt"] = df.apply(
        lambda r: f"#{int(r['tarefa_id'])} — {r['tarefa_titulo']}" if pd.notna(r.get("tarefa_id")) else "Avulso",
        axis=1,
    )
    return df.sort_values(["data_servico", "id"])


# --------------------------------------------------------------------------- #
# 1. Relatório geral da frota e alertas
# --------------------------------------------------------------------------- #
def relatorio_geral_frota(df_frota: pd.DataFrame | None = None, hoje: date | None = None) -> bytes:
    df = _preparar_frota(df_frota if df_frota is not None else alerts.tabela_frota_com_alertas(hoje))
    wb = Workbook()

    # Aba Resumo
    ws = wb.active
    ws.title = "Resumo"
    linha = _cabecalho_documento(ws, "Relatório Geral da Frota e Alertas", "Visão consolidada", 4)
    res = alerts.resumo_alertas(df) if not df.empty else alerts.resumo_alertas(pd.DataFrame())
    nao_inativos = df[df["status"] != "Inativo"] if not df.empty else df
    linha = _escrever_chave_valor(
        ws,
        [
            ("Total de veículos cadastrados", len(df), "int"),
            ("Veículos ativos / em manutenção", len(nao_inativos), "int"),
            ("Revisões vencidas", res["rev_vencida"], "int"),
            ("Revisões próximas do vencimento (30 dias)", res["rev_proxima"], "int"),
            ("Veículos sem registro de revisão", res["rev_sem"], "int"),
            ("Trocas de óleo vencidas", res["oleo_vencida"], "int"),
            ("Trocas de óleo próximas do vencimento (30 dias)", res["oleo_proxima"], "int"),
            ("Veículos sem registro de troca de óleo", res["oleo_sem"], "int"),
            ("Tarefas abertas", int(df["tarefas_abertas"].sum()) if not df.empty else 0, "int"),
            ("Valor total gasto", float(df["total_gasto"].sum()) if not df.empty else 0.0, "moeda"),
            ("Regra de revisão", f"{config.MESES_REVISAO} meses após a última revisão", None),
            ("Regra de troca de óleo", f"{config.MESES_TROCA_OLEO} meses após a última troca", None),
        ],
        linha,
    )
    if not df.empty:
        linha += 2
        por_depto = (
            df.groupby("departamento")
            .agg(veiculos=("id", "count"), gasto=("total_gasto", "sum"))
            .reset_index()
            .sort_values("departamento")
        )
        escrever_tabela(
            ws,
            por_depto,
            [Coluna("departamento", "Departamento"), Coluna("veiculos", "Veículos", "int"),
             Coluna("gasto", "Total Gasto (R$)", "moeda")],
            linha_inicial=linha,
        )
        ws.freeze_panes = None

    # Aba Frota
    ws2 = wb.create_sheet("Frota e Alertas")
    inicio = _cabecalho_documento(ws2, "Frota e Alertas de Manutenção", "Revisão: 11 meses • Troca de óleo: 6 meses",
                                  len(COLS_FROTA))
    escrever_tabela(ws2, df.sort_values(["departamento", "placa"]) if not df.empty else df, COLS_FROTA, inicio,
                    situacao_cols=SIT_FROTA)

    # Aba Alertas pendentes
    ws3 = wb.create_sheet("Alertas Pendentes")
    inicio = _cabecalho_documento(ws3, "Alertas Pendentes", "Vencidos, próximos do vencimento e sem registro",
                                  len(COLS_FROTA))
    if not df.empty:
        criticos = df[(df["status"] != "Inativo") & (
            df["sit_revisao"].isin([alerts.VENCIDO, alerts.PROXIMO, alerts.SEM_REGISTRO])
            | df["sit_oleo"].isin([alerts.VENCIDO, alerts.PROXIMO, alerts.SEM_REGISTRO])
        )].sort_values(["_ordem", "placa"])
    else:
        criticos = df
    escrever_tabela(ws3, criticos, COLS_FROTA, inicio, situacao_cols=SIT_FROTA)

    wb.active = 1
    return _salvar(wb)


# --------------------------------------------------------------------------- #
# 2. Histórico completo de serviços e valores
# --------------------------------------------------------------------------- #
def relatorio_servicos(df_servicos: pd.DataFrame, descricao_filtros: str = "Todos os registros") -> bytes:
    df = _preparar_servicos(df_servicos)
    wb = Workbook()
    ws = wb.active
    ws.title = "Serviços"
    inicio = _cabecalho_documento(ws, "Histórico de Serviços e Valores", descricao_filtros, len(COLS_SERVICOS))
    escrever_tabela(ws, df, COLS_SERVICOS, inicio)

    ws2 = wb.create_sheet("Resumo por Veículo")
    inicio = _cabecalho_documento(ws2, "Resumo por Veículo", descricao_filtros, 7)
    if not df.empty:
        por_v = (
            df.groupby(["placa", "modelo", "departamento", "lotacao"])
            .agg(qtd=("id", "count"), total=("valor", "sum"), media=("valor", "mean"), ultimo=("data_servico", "max"))
            .reset_index()
            .sort_values("total", ascending=False)
        )
    else:
        por_v = pd.DataFrame()
    escrever_tabela(
        ws2, por_v,
        [Coluna("placa", "Placa"), Coluna("modelo", "Modelo", largura_max=40), Coluna("departamento", "Depto"),
         Coluna("lotacao", "Lotação"), Coluna("qtd", "Qtd. Serviços", "int"), Coluna("ultimo", "Último Serviço", "data"),
         Coluna("media", "Média por Serviço (R$)", "moeda"), Coluna("total", "Total (R$)", "moeda")],
        inicio,
    )

    ws3 = wb.create_sheet("Resumo por Tipo")
    inicio = _cabecalho_documento(ws3, "Resumo por Tipo de Serviço", descricao_filtros, 4)
    por_t = (
        df.groupby("tipo_servico").agg(qtd=("id", "count"), total=("valor", "sum"), media=("valor", "mean"))
        .reset_index().sort_values("total", ascending=False)
        if not df.empty else pd.DataFrame()
    )
    escrever_tabela(
        ws3, por_t,
        [Coluna("tipo_servico", "Tipo de Serviço", largura_max=40), Coluna("qtd", "Quantidade", "int"),
         Coluna("media", "Média (R$)", "moeda"), Coluna("total", "Total (R$)", "moeda")],
        inicio,
    )

    ws4 = wb.create_sheet("Resumo Mensal")
    inicio = _cabecalho_documento(ws4, "Gastos Mensais", descricao_filtros, 3)
    if not df.empty:
        tmp = df.copy()
        tmp["mes"] = pd.to_datetime(tmp["data_servico"]).dt.strftime("%Y-%m")
        mensal = tmp.groupby("mes").agg(qtd=("id", "count"), total=("valor", "sum")).reset_index()
        mensal["mes_fmt"] = pd.to_datetime(mensal["mes"] + "-01").dt.strftime("%m/%Y")
    else:
        mensal = pd.DataFrame()
    escrever_tabela(
        ws4, mensal,
        [Coluna("mes_fmt", "Mês/Ano"), Coluna("qtd", "Qtd. Serviços", "int"), Coluna("total", "Total (R$)", "moeda")],
        inicio,
    )
    return _salvar(wb)


# --------------------------------------------------------------------------- #
# 3. Extrato do veículo
# --------------------------------------------------------------------------- #
def extrato_veiculo(veiculo_id: int, hoje: date | None = None) -> bytes:
    v = db.obter_veiculo(veiculo_id)
    if not v:
        raise ValueError("Veículo não encontrado.")
    a_rev, a_oleo = alerts.alertas_do_veiculo(veiculo_id, hoje)
    servicos = _preparar_servicos(db.listar_servicos(veiculo_id=veiculo_id))
    tarefas = db.listar_tarefas(veiculo_id=veiculo_id)
    total = float(servicos["valor"].sum()) if not servicos.empty else 0.0
    media = float(servicos["valor"].mean()) if not servicos.empty else 0.0

    wb = Workbook()
    ws = wb.active
    ws.title = "Ficha do Veículo"
    linha = _cabecalho_documento(ws, f"Extrato do Veículo {v['placa']}", v["modelo"], 4)
    _escrever_chave_valor(
        ws,
        [
            ("Placa", v["placa"], None),
            ("Modelo", v["modelo"], None),
            ("Ano/Modelo", v["ano_modelo"], None),
            ("Departamento", v["departamento"], None),
            ("Lotação", v["lotacao"], None),
            ("Responsável", v["responsavel"] or config.NAO_INFORMADO, None),
            ("Status", v["status"], None),
            ("KM atual", v["km_atual"], "int"),
            ("Última revisão", a_rev.ultima, "data"),
            ("Próxima revisão (11 meses)", a_rev.proxima, "data"),
            ("Situação da revisão", f"{a_rev.rotulo} — {a_rev.detalhe}", None),
            ("Última troca de óleo", a_oleo.ultima, "data"),
            ("Próxima troca de óleo (6 meses)", a_oleo.proxima, "data"),
            ("Situação da troca de óleo", f"{a_oleo.rotulo} — {a_oleo.detalhe}", None),
            ("Quantidade de serviços", len(servicos), "int"),
            ("Total gasto acumulado", total, "moeda"),
            ("Média por serviço", media, "moeda"),
            ("Tarefas registradas", len(tarefas), "int"),
            ("Observações", v.get("observacoes") or "", None),
        ],
        linha,
    )
    for i, a in ((11, a_rev), (14, a_oleo)):
        cel = ws.cell(row=linha + i - 1, column=2)
        cel.fill = FILL_SITUACAO[a.situacao]
        cel.font = Font(bold=True, color=GRAFITE)

    ws2 = wb.create_sheet("Histórico de Serviços")
    inicio = _cabecalho_documento(ws2, f"Histórico de Serviços — {v['placa']}", v["modelo"], len(COLS_SERVICOS))
    cols_v = [c for c in COLS_SERVICOS if c.campo not in {"placa", "modelo", "departamento", "lotacao"}]
    escrever_tabela(ws2, servicos, cols_v, inicio)

    ws3 = wb.create_sheet("Tarefas")
    inicio = _cabecalho_documento(ws3, f"Tarefas / Solicitações — {v['placa']}", v["modelo"], len(COLS_TAREFAS))
    escrever_tabela(ws3, tarefas.sort_values(["data_solicitacao", "id"]) if not tarefas.empty else tarefas,
                    COLS_TAREFAS, inicio)
    return _salvar(wb)


def nome_arquivo(prefixo: str) -> str:
    return f"{prefixo}_{datetime.now().strftime('%Y%m%d_%H%M')}.xlsx"
