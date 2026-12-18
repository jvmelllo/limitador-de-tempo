"""Ajuda para testar janelas: uma QApplication única, fora da tela, e captura de imagens.

Importe este módulo ANTES dos módulos de limitador.ui: sem PySide6 o teste inteiro é pulado.
"""
import os
import tempfile
import unittest
from collections.abc import Callable
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PySide6.QtCore import QEventLoop, Qt, QTimer, qInstallMessageHandler
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QApplication, QWidget
except ImportError as erro:
    raise unittest.SkipTest("PySide6 não está instalado") from erro

from limitador.tema import Cor

_RUIDO_DA_PLATAFORMA_DE_TESTE = (
    "does not support raise()",
    "does not support propagateSizeHints()",
    "does not support setting window opacity",
)


def _filtrar(_tipo: object, _contexto: object, mensagem: str) -> None:
    """A plataforma 'offscreen' reclama de recursos de janela que não tem; isso não é erro do app."""
    if not any(trecho in mensagem for trecho in _RUIDO_DA_PLATAFORMA_DE_TESTE):
        print(mensagem)


qInstallMessageHandler(_filtrar)


def qapp() -> QApplication:
    aplicativo = QApplication.instance()
    if aplicativo is None:
        aplicativo = QApplication(["testes"])
    return aplicativo  # type: ignore[return-value]


def _imagem(widget: QWidget, fundo: QColor | None = None) -> QImage:
    for _ in range(3):  # um layout que muda de tamanho pede outro ao pai; o app de verdade repete até acomodar
        qapp().processEvents()
    imagem = QImage(widget.size(), QImage.Format.Format_ARGB32)
    imagem.fill(fundo if fundo is not None else Qt.GlobalColor.transparent)
    widget.render(imagem)
    return imagem


def pixel(widget: QWidget, x: int, y: int, fundo: Cor | None = None) -> Cor:
    """Cor (r, g, b, alfa) de um ponto do widget, sobre fundo transparente ou sobre `fundo` opaco.

    Cores de pouca opacidade perdem precisão sobre fundo transparente; para elas passe o fundo.
    """
    cor = _imagem(widget, QColor(*fundo) if fundo else None).pixelColor(x, y)
    return cor.red(), cor.green(), cor.blue(), cor.alpha()


def renderizar(widget: QWidget, nome: str, fundo: Cor = (138, 154, 150, 255)) -> Path:
    """Salva o widget em PNG (sobre um fundo neutro, para ver as transparências)."""
    pasta = Path(tempfile.gettempdir()) / "prints"
    pasta.mkdir(parents=True, exist_ok=True)
    destino = pasta / f"{nome}.png"
    _imagem(widget, QColor(*fundo)).save(str(destino))
    return destino


def esperar(condicao: Callable[[], object], limite_ms: int = 3000) -> bool:
    """Roda o laço de eventos até `condicao()` ficar verdadeira ou o limite acabar."""
    laco = QEventLoop()
    verificador = QTimer()
    verificador.setInterval(5)
    verificador.timeout.connect(lambda: laco.quit() if condicao() else None)
    verificador.start()
    QTimer.singleShot(limite_ms, laco.quit)
    if not condicao():
        laco.exec()
    verificador.stop()
    return bool(condicao())
