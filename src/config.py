"""Configurações centrais, caminhos e constantes do sistema de Gestão de Frota do Crea-MS."""

from __future__ import annotations

import os
from pathlib import Path

# --------------------------------------------------------------------------- #
# Caminhos
# --------------------------------------------------------------------------- #
ROOT_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = ROOT_DIR / "data"
ASSETS_DIR: Path = ROOT_DIR / "assets"

# Permite sobrescrever o caminho do banco (útil para testes ou implantação).
DB_PATH: Path = Path(os.environ.get("FROTA_DB_PATH", DATA_DIR / "frota_crea_ms.db"))

LOGO_FILENAME = "logo fundo branco.png"
LOGO_CANDIDATES: tuple[Path, ...] = (
    ROOT_DIR / LOGO_FILENAME,
    ASSETS_DIR / LOGO_FILENAME,
    ROOT_DIR / "logo_fundo_branco.png",
    ASSETS_DIR / "logo_fundo_branco.png",
    ASSETS_DIR / "logo.png",
)

# --------------------------------------------------------------------------- #
# Identidade institucional
# --------------------------------------------------------------------------- #
APP_TITLE = "Gestão de Frota — Crea-MS"
APP_SUBTITLE = "Conselho Regional de Engenharia e Agronomia de Mato Grosso do Sul"
APP_SHORT = "Frota Crea-MS"

COLORS = {
    "primary": "#0F4C81",
    "primary_light": "#155E9C",
    "accent": "#C59B27",
    "text": "#1E293B",
    "muted": "#64748B",
    "surface": "#FFFFFF",
    "background": "#F8FAFC",
    "border": "#E2E8F0",
    "success": "#15803D",
    "warning": "#B45309",
    "danger": "#B91C1C",
    "neutral": "#475569",
}

# Paleta sóbria para gráficos (azuis institucionais + dourado como destaque).
CHART_SEQUENCE = ["#0F4C81", "#C59B27", "#155E9C", "#64748B", "#5B8DB8", "#8C6D1F", "#94A3B8", "#1E293B"]

# --------------------------------------------------------------------------- #
# Domínio
# --------------------------------------------------------------------------- #
DEPARTAMENTOS = ["DFI", "DSI"]
LOTACOES = ["Campo Grande", "Dourados", "Três Lagoas", "Paranaíba"]
STATUS_VEICULO = ["Ativo", "Em manutenção", "Inativo"]

TIPOS_SERVICO = [
    "Revisão",
    "Troca de óleo",
    "Manutenção preventiva",
    "Manutenção corretiva",
    "Pneus / Alinhamento / Balanceamento",
    "Elétrica / Ar-condicionado",
    "Outros",
]
TIPO_REVISAO = "Revisão"
TIPO_TROCA_OLEO = "Troca de óleo"

STATUS_TAREFA = ["Pendente", "Em andamento", "Concluída", "Cancelada"]
STATUS_TAREFA_ABERTOS = ["Pendente", "Em andamento"]
PRIORIDADES = ["Baixa", "Média", "Alta", "Urgente"]

# --------------------------------------------------------------------------- #
# Regras de alerta
# --------------------------------------------------------------------------- #
MESES_REVISAO = 11
MESES_TROCA_OLEO = 6
DIAS_AVISO_PREVIO = 30

NAO_INFORMADO = "(não informado)"
