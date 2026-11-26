"""Auxiliares de interface sem dependência do Streamlit (reutilizados nas exportações)."""

from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

from src import config


def logo_path() -> Path | None:
    """Retorna o caminho do logo oficial, se existir (raiz do repositório ou ``assets/``)."""
    for candidato in config.LOGO_CANDIDATES:
        try:
            if candidato.is_file() and candidato.stat().st_size > 0:
                return candidato
        except OSError:
            continue
    return None


@lru_cache(maxsize=4)
def logo_base64(caminho: str) -> str:
    return base64.b64encode(Path(caminho).read_bytes()).decode("ascii")


def logo_fallback_svg(tamanho: int = 56) -> str:
    """Selo institucional discreto usado quando o arquivo do logo não é encontrado."""
    p, a = config.COLORS["primary"], config.COLORS["accent"]
    return f"""
<svg width="{tamanho}" height="{tamanho}" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg"
     role="img" aria-label="Crea-MS">
  <rect x="2" y="2" width="60" height="60" rx="14" fill="{p}"/>
  <rect x="2" y="2" width="60" height="60" rx="14" fill="none" stroke="{a}" stroke-width="3"/>
  <text x="32" y="30" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif"
        font-size="15" font-weight="700" fill="#FFFFFF">CREA</text>
  <text x="32" y="47" text-anchor="middle" font-family="Segoe UI, Arial, sans-serif"
        font-size="13" font-weight="700" fill="{a}">MS</text>
</svg>""".strip()
