"""A linha do tempo do dia: uma faixa por atividade (PC ligado, cronômetro, programas) e um marcador de agora."""
from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QPainter, QPaintEvent
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..contador import HORA_DE_VIRADA, formatar_duracao
from ..resumo import Faixa
from ..tema import PEDRA, Paleta
from .estilo import fonte, qcor

DIVISOES_DA_REGUA = 8  # uma marca a cada 3 horas, de 05h a 05h do dia seguinte
LARGURA_MINIMA = 360


class LinhaDoTempoWidget(QWidget):
    """Compacta (barras de 22 px, para a vista Hoje) ou ampliada (barras de 44 px, com o total de cada faixa)."""

    def __init__(self, paleta: Paleta = PEDRA, ampliada: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._paleta = paleta
        self._ampliada = ampliada
        self._faixas: list[Faixa] = []
        self._agora = 0.0
        self.agora_na_faixa: int | None = None  # None: o marcador atravessa todas as faixas
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(self.sizeHint().height())

    # ---------- medidas ----------

    @property
    def altura_da_faixa(self) -> int:
        return 44 if self._ampliada else 22

    @property
    def _espaco_entre_faixas(self) -> int:
        return 10 if self._ampliada else 8

    @property
    def _altura_da_regua(self) -> int:
        return 26 if self._ampliada else 22

    @property
    def _largura_dos_nomes(self) -> int:
        return 176 if self._ampliada else 124

    @property
    def _largura_dos_totais(self) -> int:
        return 64 if self._ampliada else 0

    def _linhas(self) -> int:
        return max(len(self._faixas), 1)

    def sizeHint(self) -> QSize:
        altura = self._altura_da_regua + self._linhas() * (self.altura_da_faixa + self._espaco_entre_faixas)
        return QSize(LARGURA_MINIMA + 200, altura)

    def minimumSizeHint(self) -> QSize:
        return QSize(LARGURA_MINIMA, self.sizeHint().height())

    def coluna_do_dia(self) -> tuple[float, float]:
        """Onde as 24 horas começam e terminam, em px, dentro do widget."""
        inicio = self._largura_dos_nomes + 8
        fim = self.width() - (self._largura_dos_totais + 8 if self._ampliada else 0)
        return float(inicio), float(max(fim, inicio + 1))

    def centro_da_faixa(self, indice: int) -> int:
        topo = self._altura_da_regua + indice * (self.altura_da_faixa + self._espaco_entre_faixas)
        return topo + self.altura_da_faixa // 2

    def x_do_agora(self) -> float:
        inicio, fim = self.coluna_do_dia()
        return inicio + self._agora * (fim - inicio)

    @staticmethod
    def horas_da_regua() -> list[str]:
        return [f"{(HORA_DE_VIRADA + 3 * marca) % 24:02d}h" for marca in range(DIVISOES_DA_REGUA + 1)]

    # ---------- dados ----------

    def definir(self, faixas: list[Faixa], agora_frac: float) -> None:
        self._faixas = list(faixas)
        self._agora = min(max(agora_frac, 0.0), 1.0)
        altura = self.sizeHint().height()
        if self.height() != altura or self.minimumHeight() != altura:
            self.setFixedHeight(altura)  # a altura acompanha o número de faixas, sem depender do cache do layout
        self.update()

    def aplicar_paleta(self, paleta: Paleta) -> None:
        self._paleta = paleta
        self.update()

    # ---------- desenho ----------

    def paintEvent(self, _evento: QPaintEvent) -> None:
        paleta = self._paleta
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        inicio, fim = self.coluna_do_dia()
        largura_do_dia = fim - inicio
        altura = self.altura_da_faixa
        raio = min(altura / 2, 8.0)

        self._desenhar_regua(pintor, inicio, fim)

        for indice, faixa in enumerate(self._faixas):
            topo = self.centro_da_faixa(indice) - altura // 2
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(qcor(paleta.trilha))
            pintor.drawRoundedRect(QRectF(inicio, topo, largura_do_dia, altura), raio, raio)
            pintor.setBrush(qcor(faixa.cor))
            for bloco_ini, bloco_fim in faixa.blocos:
                x = inicio + bloco_ini * largura_do_dia
                largura = max((bloco_fim - bloco_ini) * largura_do_dia, 3.0)  # um instante curto ainda aparece
                pintor.drawRoundedRect(QRectF(x, topo, largura, altura), raio, raio)
            self._desenhar_nome(pintor, faixa, topo, altura)

        if self._faixas:
            x = self.x_do_agora()
            primeira = self.agora_na_faixa if self.agora_na_faixa is not None else 0
            ultima = self.agora_na_faixa if self.agora_na_faixa is not None else len(self._faixas) - 1
            topo_y = self.centro_da_faixa(primeira) - altura // 2 - 6
            fim_y = self.centro_da_faixa(ultima) + altura // 2 + 2
            pintor.setBrush(qcor((*paleta.texto[:3], 200)))
            pintor.drawRoundedRect(QRectF(x - 1, topo_y, 2, fim_y - topo_y), 1, 1)
            pintor.drawEllipse(QRectF(x - 3.5, topo_y - 3, 7, 7))

    def _desenhar_regua(self, pintor: QPainter, inicio: float, fim: float) -> None:
        pintor.setFont(fonte(11))
        pintor.setPen(qcor(self._paleta.suave))
        horas = self.horas_da_regua()
        for marca, texto in enumerate(horas):
            centro = inicio + (fim - inicio) * marca / DIVISOES_DA_REGUA
            largura = pintor.fontMetrics().horizontalAdvance(texto)
            if marca == 0:
                esquerda = inicio
            elif marca == len(horas) - 1:
                esquerda = fim - largura
            else:
                esquerda = centro - largura / 2
            pintor.drawText(QRectF(esquerda, 0, largura + 2, self._altura_da_regua - 8), int(Qt.AlignmentFlag.AlignVCenter), texto)

    def _desenhar_nome(self, pintor: QPainter, faixa: Faixa, topo: int, altura: int) -> None:
        pintor.setPen(qcor(self._paleta.texto))
        pintor.setFont(fonte(14 if self._ampliada else 12, negrito=self._ampliada))
        nome = pintor.fontMetrics().elidedText(faixa.nome, Qt.TextElideMode.ElideRight, self._largura_dos_nomes - 8)
        pintor.drawText(QRectF(0, topo, self._largura_dos_nomes - 8, altura), int(Qt.AlignmentFlag.AlignVCenter), nome)
        if self._ampliada:
            pintor.setFont(fonte(15, negrito=True))
            pintor.drawText(
                QRectF(self.width() - self._largura_dos_totais, topo, self._largura_dos_totais, altura),
                int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
                formatar_duracao(faixa.total_seg),
            )

