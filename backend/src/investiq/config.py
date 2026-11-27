"""Configuração local compartilhada pelos pontos de entrada do backend."""

from pathlib import Path

from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[2]


def load_config() -> None:
    # Variáveis do processo têm precedência sobre o arquivo local.
    load_dotenv(BACKEND_DIR / ".env", override=False)
