"""Janela sem moldura do Windows: fundo de vidro (ou cor sólida), arrastar e redimensionar."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QWidget

from ..tema import PEDRA, Paleta
from .estilo import qcor
from .vidro import aplicar_vidro, remover_vidro

RAIO_JANELA = 14
_BORDAS_QT = {
    "esq": Qt.Edge.LeftEdge,
    "dir": Qt.Edge.RightEdge,
    "topo": Qt.Edge.TopEdge,
    "base": Qt.Edge.BottomEdge,
}


def borda_em(x: int, y: int, largura: int, altura: int, margem: int = 6) -> frozenset[str]:
    """Quais bordas da janela o ponto (x, y) toca; vazio quando está no meio."""
    bordas = set()
    if x < margem:
        bordas.add("esq")
    if x >= largura - margem:
        bordas.add("dir")
    if y < margem:
        bordas.add("topo")
    if y >= altura - margem:
        bordas.add("base")
    return frozenset(bordas)


def _cursor_da(bordas: frozenset[str]) -> Qt.CursorShape:
    if bordas in ({"esq", "topo"}, {"dir", "base"}):
        return Qt.CursorShape.SizeFDiagCursor
    if bordas in ({"dir", "topo"}, {"esq", "base"}):
        return Qt.CursorShape.SizeBDiagCursor
    if bordas <= {"esq", "dir"}:
        return Qt.CursorShape.SizeHorCursor
    return Qt.CursorShape.SizeVerCursor


class Moldura(QWidget):
    def __init__(self, redimensionavel: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._redimensionavel = redimensionavel
        self._paleta: Paleta = PEDRA
        self._vidro = False
        self.zona_de_arrasto: int | None = None  # altura (px) da faixa de cima que arrasta; None = a janela toda
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)

    @property
    def paleta(self) -> Paleta:
        return self._paleta

    def aplicar_paleta(self, paleta: Paleta) -> None:
        self._paleta = paleta
        self.update()

    def definir_vidro(self, ativo: bool) -> bool:
        """Liga o vidro do Windows; devolve False (e fica em cor sólida) se não der."""
        tinha = self._vidro
        self._vidro = bool(ativo) and aplicar_vidro(int(self.winId()), self._paleta.escuro)
        if tinha and not self._vidro:
            remover_vidro(int(self.winId()))  # senão o Windows continuaria desfocando o fundo
        self.update()
        return self._vidro

    def _iniciar_movimento(self) -> None:
        janela = self.windowHandle()
        if janela is not None:
            janela.startSystemMove()

    def _iniciar_redimensionamento(self, bordas: frozenset[str]) -> None:
        janela = self.windowHandle()
        if janela is not None and bordas:
            marcas = Qt.Edge(0)
            for borda in bordas:
                marcas |= _BORDAS_QT[borda]
            janela.startSystemResize(marcas)

    def _bordas_sob(self, ponto: QPointF) -> frozenset[str]:
        if not self._redimensionavel:
            return frozenset()
        return borda_em(int(ponto.x()), int(ponto.y()), self.width(), self.height())

    def mousePressEvent(self, evento: QMouseEvent) -> None:
        if evento.button() != Qt.MouseButton.LeftButton:
            return super().mousePressEvent(evento)
        bordas = self._bordas_sob(evento.position())
        if bordas:
            self._iniciar_redimensionamento(bordas)
        elif self.zona_de_arrasto is None or evento.position().y() < self.zona_de_arrasto:
            self._iniciar_movimento()

    def mouseMoveEvent(self, evento: QMouseEvent) -> None:
        bordas = self._bordas_sob(evento.position())
        if bordas:
            self.setCursor(_cursor_da(bordas))
        else:
            self.unsetCursor()

    def paintEvent(self, _evento: QPaintEvent) -> None:
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(Qt.PenStyle.NoPen)
        caixa = QRectF(self.rect())
        if self._vidro:
            # o Windows desenha o desfoque e arredonda a janela; aqui só vai o véu por cima
            pintor.setBrush(qcor(self._paleta.vidro_forte))
            pintor.drawRect(caixa)
            return
        pintor.setBrush(qcor(self._paleta.fundo))
        pintor.setPen(QPen(qcor(self._paleta.borda), 1))
        pintor.drawRoundedRect(caixa.adjusted(0.5, 0.5, -0.5, -0.5), RAIO_JANELA, RAIO_JANELA)
