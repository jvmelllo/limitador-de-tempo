"""Gera os ícones dos atalhos (icones/*.ico): ampulheta, cronômetro e botão de ligar.

Rode uma vez depois de mudar o desenho: `python ferramentas/gerar_icones.py`. Os .ico ficam na pasta
`icones/` e vão junto com o programa; o Windows não precisa do Qt para mostrá-los.
"""
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from limitador.tema import SALVIA, Cor  # noqa: E402

LADOS = (16, 32, 48, 256)
PASTA_DOS_ICONES = Path(__file__).resolve().parent.parent / "icones"
ESPESSURA = 8.0  # no desenho de 100 x 100; fica legível mesmo em 16 px


def montar_ico(imagens: list[tuple[int, bytes]]) -> bytes:
    """Um arquivo .ico com PNGs dentro. `imagens` é uma lista de (lado em pixels, bytes do PNG)."""
    if not imagens:
        raise ValueError("Um ícone precisa de pelo menos uma imagem.")
    cabecalho = struct.pack("<HHH", 0, 1, len(imagens))
    entradas = b""
    corpo = b""
    deslocamento = 6 + 16 * len(imagens)
    for lado, png in imagens:
        if not 1 <= lado <= 256:
            raise ValueError(f"Lado inválido: {lado}")
        entradas += struct.pack("<BBBBHHII", lado % 256, lado % 256, 0, 0, 1, 32, len(png), deslocamento)
        corpo += png
        deslocamento += len(png)
    return cabecalho + entradas + corpo


def _cor(cor: Cor):  # type: ignore[no-untyped-def]
    from PySide6.QtGui import QColor

    return QColor(*cor)


def _caneta(cor: Cor, espessura: float = ESPESSURA):  # type: ignore[no-untyped-def]
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPen

    caneta = QPen(_cor(cor), espessura)
    caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
    caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return caneta


def _ampulheta(p) -> None:  # type: ignore[no-untyped-def]
    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QPolygonF

    p.setPen(_caneta(SALVIA.jogo, 6.5))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawLine(QPointF(29, 20), QPointF(71, 20))
    p.drawLine(QPointF(29, 80), QPointF(71, 80))
    vidro = [(34, 20), (66, 20), (55, 50), (66, 80), (34, 80), (45, 50)]  # com a cintura estreita no meio
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in vidro]))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_cor(SALVIA.jogo))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in ((50, 62), (60, 75), (40, 75))]))  # areia que já caiu
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in ((40, 27), (60, 27), (53, 40), (47, 40))]))  # e a que falta


def _cronometro(p) -> None:  # type: ignore[no-untyped-def]
    from PySide6.QtCore import QPointF, Qt

    p.setPen(_caneta(SALVIA.acento))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(QPointF(50, 57), 29, 29)
    p.drawLine(QPointF(50, 14), QPointF(50, 25))  # haste
    p.drawLine(QPointF(40, 14), QPointF(60, 14))  # botão
    p.drawLine(QPointF(50, 57), QPointF(62, 43))  # ponteiro
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_cor(SALVIA.acento))
    p.drawEllipse(QPointF(50, 57), 4.5, 4.5)


def _ligar(p) -> None:  # type: ignore[no-untyped-def]
    from PySide6.QtCore import QPointF, QRectF, Qt

    p.setPen(_caneta(SALVIA.acento2))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawArc(QRectF(24, 26, 52, 52), 120 * 16, 300 * 16)  # círculo aberto no alto
    p.drawLine(QPointF(50, 20), QPointF(50, 52))


DESENHOS = {"limitador": _ampulheta, "cronometro": _cronometro, "pc": _ligar}


def desenhar(nome: str, lado: int):  # type: ignore[no-untyped-def]
    """O ícone `nome` em `lado` x `lado` pixels (QImage com transparência)."""
    from PySide6.QtCore import QRectF, Qt
    from PySide6.QtGui import QImage, QPainter

    imagem = QImage(lado, lado, QImage.Format.Format_ARGB32)
    imagem.fill(Qt.GlobalColor.transparent)
    p = QPainter(imagem)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(lado / 100, lado / 100)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_cor(SALVIA.fundo))
    p.drawRoundedRect(QRectF(3, 3, 94, 94), 22, 22)
    DESENHOS[nome](p)
    p.end()
    return imagem


def _png(imagem) -> bytes:  # type: ignore[no-untyped-def]
    from PySide6.QtCore import QBuffer, QIODevice

    memoria = QBuffer()
    memoria.open(QIODevice.OpenModeFlag.WriteOnly)
    imagem.save(memoria, "PNG")
    return bytes(memoria.data().data())


def main() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QGuiApplication

    _aplicativo = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    PASTA_DOS_ICONES.mkdir(exist_ok=True)
    for nome in DESENHOS:
        ico = montar_ico([(lado, _png(desenhar(nome, lado))) for lado in LADOS])
        (PASTA_DOS_ICONES / f"{nome}.ico").write_bytes(ico)
        print(f"icones/{nome}.ico ({len(ico)} bytes)")


if __name__ == "__main__":
    main()
