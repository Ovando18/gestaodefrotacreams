"""Carga inicial dos 23 veículos e importação/sincronização de planilhas (.xlsx/.csv)."""

from __future__ import annotations

import io
from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from src import database as db
from src.utils import ValidationError, limpar_texto, normalizar_placa, sem_acentos

# (modelo, placa, ano/modelo, lotação, departamento, responsável)
FROTA_INICIAL: list[tuple[str, str, str, str, str, str]] = [
    ("Hyundai HB20 Vision 1.0 Flex 12V Mec.", "RWB-2B89", "2021/2022", "Campo Grande", "DFI", "Adalberto"),
    ("Fiat Strada Freedom 1.3 Flex 8V CD", "SLZ-1H06", "2024/2024", "Campo Grande", "DFI", "Alison"),
    ("Toyota ETIOS X 1.3 Flex 16V 5p Mec.", "QAB-6054", "2018/2019", "Campo Grande", "DFI", "Tharley"),
    ("Hyundai HB20 Vision 1.0 Flex 12V Mec.", "RWB-2B65", "2021/2022", "Campo Grande", "DFI", "Antonio"),
    ("Hyundai HB20 Vision 1.0 Flex 12V Mec.", "RWB-2B53", "2021/2022", "Campo Grande", "DFI", "Celso"),
    ("Fiat Strada Freedom 1.3 Flex 8V CD", "SMA-5E27", "2024/2024", "Campo Grande", "DFI", "César"),
    ("Renault STEPWAY Zen Flex 1.0 12V Mec.", "SMD-3A98", "2024/2024", "Campo Grande", "DFI", "Derick"),
    ("Renault STEPWAY Zen Flex 1.0 12V Mec.", "SMD-3B02", "2024/2024", "Três Lagoas", "DFI", "Diogo"),
    ("Hyundai HB20 Vision 1.0 Flex 12V Mec.", "RWB-2B64", "2021/2022", "Campo Grande", "DFI", "Edilberto"),
    ("Hyundai HB20 Vision 1.0 Flex 12V Mec.", "RWB-2B61", "2021/2022", "Campo Grande", "DFI", "Guilherme"),
    ("Hyundai HB20 Vision 1.0 Flex 12V Mec.", "RWB-1I19", "2021/2022", "Dourados", "DFI", "José Eduardo"),
    ("Renault STEPWAY Zen Flex 1.0 12V Mec.", "SMD-3B05", "2024/2024", "Paranaíba", "DFI", "Juarez"),
    ("Fiat Strada Freedom 1.3 Flex 8V CD", "SLZ-1H04", "2024/2024", "Campo Grande", "DFI", "Luiz"),
    ("Renault STEPWAY Zen Flex 1.0 12V Mec.", "SMD-3A93", "2024/2024", "Campo Grande", "DFI", "Marcelino"),
    ("Fiat Strada Freedom 1.3 Flex 8V CD", "SMA-5E01", "2024/2024", "Campo Grande", "DFI", "Márcio"),
    ("Renault STEPWAY Zen Flex 1.0 12V Mec.", "SMD-3B00", "2024/2024", "Dourados", "DFI", "Rogério"),
    ("Toyota ETIOS X 1.3 Flex 16V 5p Mec.", "QAB-6053", "2018/2019", "Campo Grande", "DFI", "Dayane"),
    ("Fiat Ducato Minibus 2.3 ME Diesel", "OON-6915", "2015/2015", "Campo Grande", "DSI", ""),
    ("Jeep COMPASS S T270 1.3 TB 4x2 Flex Aut.", "SLY-4C43", "2024/2024", "Campo Grande", "DSI", ""),
    ("Toyota ETIOS XS Sedan1.5 Flex 16V 4p Mec.", "HSU-8H99", "2015/2015", "Campo Grande", "DSI", ""),
    ("Toyota ETIOS XS Sedan1.5 Flex 16V 4p Mec.", "HSU-8I01", "2015/2015", "Campo Grande", "DSI", ""),
    ("Fiat Strada Endurance 1.3 Flex 8V CS Plus", "SME-1E56", "2025/2025", "Campo Grande", "DSI", ""),
    ("Toyota Corolla XEi 2.0 Flex 16V Aut.", "HSU-8I19", "2015/2015", "Campo Grande", "DSI", ""),
]


def semear_se_vazio() -> int:
    """Insere a frota inicial quando o banco ainda não possui veículos. Retorna a quantidade inserida."""
    db.inicializar_banco()
    if db.contar_veiculos() > 0:
        return 0
    for modelo, placa, ano, lotacao, depto, resp in FROTA_INICIAL:
        db.inserir_veiculo(
            {
                "modelo": modelo,
                "placa": placa,
                "ano_modelo": ano,
                "lotacao": lotacao,
                "departamento": depto,
                "responsavel": resp,
                "km_atual": 0,
                "status": "Ativo",
            }
        )
    return len(FROTA_INICIAL)


# --------------------------------------------------------------------------- #
# Importação de planilhas
# --------------------------------------------------------------------------- #
# Sinônimos aceitos nos cabeçalhos (comparados sem acentos e em minúsculas).
SINONIMOS: dict[str, list[str]] = {
    "modelo": ["modelo", "veiculo", "veículo", "descricao", "marca/modelo", "marca modelo", "carro"],
    "placa": ["placa", "placas"],
    "ano_modelo": ["ano/modelo", "ano modelo", "ano", "ano_modelo", "ano fab/mod", "ano fabricacao/modelo"],
    "lotacao": ["lotacao", "lotação", "cidade", "local", "unidade", "inspetoria"],
    "departamento": ["departamento", "depto", "depto.", "setor", "dep"],
    "responsavel": ["responsavel", "responsável", "condutor", "motorista", "fiscal"],
    "km_atual": ["km", "km atual", "km_atual", "quilometragem", "hodometro", "odometro"],
    "status": ["status", "situacao", "situação"],
}

CAMPOS_EXPORTACAO = {
    "modelo": "Modelo",
    "placa": "Placa",
    "ano_modelo": "Ano/Modelo",
    "lotacao": "Lotação",
    "departamento": "Departamento",
    "responsavel": "Responsável",
    "km_atual": "KM Atual",
    "status": "Status",
}


@dataclass
class ResultadoImportacao:
    inseridos: int = 0
    atualizados: int = 0
    ignorados: int = 0
    erros: list[str] = field(default_factory=list)


def ler_planilha(nome_arquivo: str, conteudo: bytes) -> pd.DataFrame:
    nome = nome_arquivo.lower()
    if nome.endswith((".xlsx", ".xlsm", ".xls")):
        df = pd.read_excel(io.BytesIO(conteudo), dtype=str)
    elif nome.endswith(".csv"):
        texto = None
        for enc in ("utf-8-sig", "latin-1"):
            try:
                texto = conteudo.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        df = pd.read_csv(io.StringIO(texto or ""), sep=None, engine="python", dtype=str)
    else:
        raise ValidationError("Formato não suportado. Envie um arquivo .xlsx ou .csv.")
    df = df.dropna(how="all")
    return mapear_colunas(df)


def mapear_colunas(df: pd.DataFrame) -> pd.DataFrame:
    mapa: dict[str, str] = {}
    for col in df.columns:
        chave = sem_acentos(str(col))
        for campo, nomes in SINONIMOS.items():
            if campo in mapa.values():
                continue
            if chave in {sem_acentos(n) for n in nomes}:
                mapa[col] = campo
                break
    df = df.rename(columns=mapa)
    faltando = [c for c in ("modelo", "placa") if c not in df.columns]
    if faltando:
        raise ValidationError(
            "A planilha precisa conter ao menos as colunas 'Modelo' e 'Placa'. "
            f"Colunas encontradas: {', '.join(map(str, mapa.keys() or df.columns))}"
        )
    campos = [c for c in CAMPOS_EXPORTACAO if c in df.columns]
    return df[campos].reset_index(drop=True)


def importar_veiculos(df: pd.DataFrame, atualizar_existentes: bool = True) -> ResultadoImportacao:
    res = ResultadoImportacao()
    for idx, linha in df.iterrows():
        n = int(idx) + 2  # linha na planilha (cabeçalho = 1)
        dados: dict[str, Any] = {k: limpar_texto(linha.get(k)) for k in CAMPOS_EXPORTACAO if k in df.columns}
        if dados.get("responsavel", "").lower() in {"(não informado)", "não informado", "nao informado", "-"}:
            dados["responsavel"] = ""
        if not dados.get("placa") and not dados.get("modelo"):
            res.ignorados += 1
            continue
        try:
            placa = normalizar_placa(dados.get("placa"))
            existente = db.obter_veiculo_por_placa(placa)
            if existente:
                if not atualizar_existentes:
                    res.ignorados += 1
                    continue
                mesclado = {**existente, **{k: v for k, v in dados.items() if v != ""}}
                mesclado["placa"] = placa
                if "km_atual" in dados and dados["km_atual"]:
                    mesclado["km_atual"] = max(int(float(dados["km_atual"])), int(existente["km_atual"]))
                db.atualizar_veiculo(int(existente["id"]), mesclado)
                res.atualizados += 1
            else:
                dados.setdefault("status", "Ativo")
                dados["status"] = dados["status"] or "Ativo"
                dados["km_atual"] = dados.get("km_atual") or 0
                db.inserir_veiculo(dados)
                res.inseridos += 1
        except (ValidationError, ValueError) as exc:
            res.erros.append(f"Linha {n}: {exc}")
    return res


def modelo_planilha_importacao() -> pd.DataFrame:
    """Planilha modelo (frota atual) no formato aceito pela importação."""
    df = db.listar_veiculos()
    if df.empty:
        return pd.DataFrame(columns=list(CAMPOS_EXPORTACAO.values()))
    return df[list(CAMPOS_EXPORTACAO)].rename(columns=CAMPOS_EXPORTACAO)
