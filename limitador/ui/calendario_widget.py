"""Uma célula do calendário do mês: o dia, a hora em que a meta foi batida e o tempo de tela."""
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..contador import formatar_duracao
from ..resumo import DiaDoMes
from ..tema import PEDRA, Paleta
from .estilo import fonte, qcor


class CelulaDoDia(QWidget):
    def __init__(self, paleta: Paleta = PEDRA, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._paleta = paleta
        self.dia: DiaDoMes | None = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(74)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def sizeHint(self) -> QSize:
        return QSize(96, 74)

    def minimumSizeHint(self) -> QSize:
        return QSize(78, 74)

    @property
    def texto_meta(self) -> str:
        return f"meta {self.dia.meta_batida}" if self.dia is not None and self.dia.meta_batida else ""

    @property
    def texto_tela(self) -> str:
        if self.dia is None or self.dia.futuro or self.dia.tela_seg <= 0:
            return ""
        return formatar_duracao(self.dia.tela_seg)

    def definir(self, dia: DiaDoMes | None) -> None:
        self.dia = dia
        self.update()

    def aplicar_paleta(self, paleta: Paleta) -> None:
        self._paleta = paleta
        self.update()

    def paintEvent(self, _evento: QPaintEvent) -> None:
        if self.dia is None:
            return
        paleta = self._paleta
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        caixa = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(qcor(paleta.cartao if not self.dia.futuro else paleta.trilha))
        pintor.drawRoundedRect(caixa, 12, 12)
        if self.texto_meta:
            pintor.setBrush(qcor((*paleta.acento[:3], 70)))
            pintor.drawRoundedRect(caixa, 12, 12)
        if self.dia.hoje:
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.setPen(qcor(paleta.acento2))
            pintor.drawRoundedRect(caixa.adjusted(1, 1, -1, -1), 11, 11)
        interno = caixa.adjusted(10, 6, -8, -6)
        pintor.setFont(fonte(13, negrito=self.dia.hoje))
        pintor.setPen(qcor(paleta.texto if not self.dia.futuro else paleta.suave))
        pintor.drawText(interno, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop), str(self.dia.dia.day))
        pintor.setFont(fonte(12, negrito=True))
        if self.texto_meta:
            pintor.setPen(qcor(paleta.acento_texto))
            pintor.drawText(interno, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter), self.texto_meta)
        pintor.setFont(fonte(12))
        pintor.setPen(qcor(paleta.suave))
        pintor.drawText(interno, int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom), self.texto_tela)
