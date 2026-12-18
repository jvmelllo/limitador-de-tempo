"""Abre o Limitador de Tempo sem janela de terminal."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from limitador.app import main  # noqa: E402

sys.exit(main(sys.argv[1:]))
