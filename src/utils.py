"""Funções utilitárias: placas, moeda brasileira, datas e textos."""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime
from typing import Any

import pandas as pd

# Placa antiga: AAA9999 | Placa Mercosul: AAA9A99
_PLACA_RE = re.compile(r"^[A-Z]{3}[0-9][A-Z0-9][0-9]{2}$")


class ValidationError(ValueError):
    """Erro de validação de dados informados pelo usuário."""


# --------------------------------------------------------------------------- #
# Placas
# --------------------------------------------------------------------------- #
def normalizar_placa(placa: str | None) -> str:
    """Normaliza a placa para o padrão ``AAA-9999`` / ``AAA-9A99``.

    Remove espaços, hífens e pontos, converte para maiúsculas e valida
    os formatos brasileiros (antigo e Mercosul).
    """
    if placa is None:
        raise ValidationError("Informe a placa do veículo.")
    bruto = re.sub(r"[^A-Za-z0-9]", "", str(placa)).upper()
    if not bruto:
        raise ValidationError("Informe a placa do veículo.")
    if not _PLACA_RE.match(bruto):
        raise ValidationError(
            f"Placa inválida: '{placa}'. Use o padrão antigo (ABC-1234) ou Mercosul (ABC-1D23)."
        )
    return f"{bruto[:3]}-{bruto[3:]}"


def placa_valida(placa: str | None) -> bool:
    try:
        normalizar_placa(placa)
        return True
    except ValidationError:
        return False


# --------------------------------------------------------------------------- #
# Moeda
# --------------------------------------------------------------------------- #
def formatar_brl(valor: Any) -> str:
    """Formata um número como moeda brasileira: ``R$ 1.250,00``."""
    try:
        if valor is None or (isinstance(valor, float) and pd.isna(valor)):
            valor = 0.0
        numero = float(valor)
    except (TypeError, ValueError):
        return "R$ 0,00"
    sinal = "-" if numero < 0 else ""
    texto = f"{abs(numero):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{sinal}R$ {texto}"


def parse_brl(texto: Any) -> float:
    """Converte textos como ``R$ 1.250,00``, ``1250,5`` ou ``1250.50`` para float."""
    if texto is None:
        return 0.0
    if isinstance(texto, (int, float)):
        return 0.0 if pd.isna(texto) else round(float(texto), 2)
    s = str(texto).strip().replace("R$", "").replace(" ", "")
    if not s:
        return 0.0
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    try:
        return round(float(s), 2)
    except ValueError as exc:
        raise ValidationError(f"Valor monetário inválido: '{texto}'.") from exc


def para_centavos(valor: float) -> int:
    return int(round(float(valor) * 100))


def de_centavos(centavos: int | None) -> float:
    return round((centavos or 0) / 100, 2)


# --------------------------------------------------------------------------- #
# Datas
# --------------------------------------------------------------------------- #
def para_iso(d: date | datetime | str | None) -> str | None:
    if d is None or d == "":
        return None
    if isinstance(d, datetime):
        return d.date().isoformat()
    if isinstance(d, date):
        return d.isoformat()
    convertido = pd.to_datetime(str(d), dayfirst=True, errors="coerce")
    if pd.isna(convertido):
        raise ValidationError(f"Data inválida: '{d}'.")
    return convertido.date().isoformat()


def de_iso(texto: str | None) -> date | None:
    if not texto:
        return None
    if isinstance(texto, date):
        return texto
    try:
        return date.fromisoformat(str(texto)[:10])
    except ValueError:
        return None


def formatar_data(d: date | str | None, vazio: str = "—") -> str:
    if isinstance(d, str):
        d = de_iso(d)
    if d is None or (not isinstance(d, date)) or pd.isna(d):
        return vazio
    return d.strftime("%d/%m/%Y")


# --------------------------------------------------------------------------- #
# Números e textos
# --------------------------------------------------------------------------- #
def formatar_km(km: Any) -> str:
    try:
        return f"{int(km):,} km".replace(",", ".")
    except (TypeError, ValueError):
        return "—"


def limpar_texto(valor: Any) -> str:
    if valor is None:
        return ""
    if isinstance(valor, float) and pd.isna(valor):
        return ""
    return " ".join(str(valor).split())


def sem_acentos(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower().strip()
