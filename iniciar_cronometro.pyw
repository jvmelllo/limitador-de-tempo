"""Abre a janelinha do cronômetro (e o limitador, se ainda não estiver aberto) sem janela de terminal."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from limitador.app import main  # noqa: E402

sys.exit(main(["--mostrar", "cronometro"] + sys.argv[1:]))
