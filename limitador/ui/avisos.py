"""Avisos que ficam por cima dos outros programas (faixa, prévio e centro).

As três janelas são criadas uma única vez, na abertura, e ficam invisíveis (opacidade 0, longe da tela)
quando não há aviso. Assim, aparecer durante uma partida não abre janela nova nem tira o foco do jogo.
"""
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication, QMouseEvent, QMoveEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ..contador import Exibicao
from ..modelo import Item
from ..tema import Cor, Paleta, contraste
from ..textos import texto_centro, texto_faixa, texto_previo
from .animacao import animar
from .estilo import fonte, qcor

OPACIDADE = 0.93  # abaixo de 1: dá para ver um pouco do que está atrás
DURACAO_PREVIO_MS = 12000
DURACAO_FADE_MS = 200
LONGE = -32000  # onde a janela espera, fora de qualquer tela
CONTRASTE_MINIMO = 4.5
RAIO = 14

Posicao = Callable[[int, int, int, int], tuple[int, int]]


def _no_topo(afastamento: int) -> Posicao:
    return lambda largura, altura, tela_l, tela_a: ((tela_l - largura) // 2, afastamento)


def _no_meio(largura: int, altura: int, tela_l: int, tela_a: int) -> tuple[int, int]:
    return (tela_l - largura) // 2, (tela_a - altura) // 2


def texto_legivel(fundo: Cor, paleta: Paleta) -> Cor:
    """Primeira cor de texto com contraste suficiente sobre `fundo`; se nenhuma serve, a de maior contraste."""
    candidatas = [(255, 255, 255, 255), paleta.fundo, paleta.texto]
    for cor in candidatas:
        if contraste(cor, fundo) >= CONTRASTE_MINIMO:
            return cor
    return max(candidatas, key=lambda cor: contraste(cor, fundo))


class JanelaAviso(QWidget):
    """Uma janela de aviso: cantos redondos, texto centralizado, nunca pega o foco."""

    def __init__(
        self,
        papel_do_fundo: str,
        px: int,
        negrito: bool,
        arrastavel: bool,
        posicao: Posicao,
        animacoes: Callable[[], bool],
        paleta: Paleta,
    ) -> None:
        flags = (
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
        )
        super().__init__(None, flags)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("Aviso do limitador")
        self._papel_do_fundo = papel_do_fundo
        self._arrastavel = arrastavel
        self._posicao = posicao
        self._animacoes = animacoes
        self.visivel = False
        self.arrastada = False
        self._movendo_sozinha = False
        self._saida = QTimer(self)  # depois do fade de saída, leva a janela para longe da tela
        self._saida.setSingleShot(True)
        self._saida.setInterval(DURACAO_FADE_MS + 40)
        self._saida.timeout.connect(self._levar_para_longe)
        self.cor_do_fundo: Cor = paleta.alerta
        self.cor_do_texto: Cor = paleta.alerta_texto
        self.rotulo = QLabel()
        self.rotulo.setFont(fonte(px, negrito))
        self.rotulo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.rotulo.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        caixa = QVBoxLayout(self)
        caixa.setContentsMargins(28, 14, 28, 14)
        caixa.addWidget(self.rotulo)
        if arrastavel:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.aplicar_paleta(paleta)
        self.setWindowOpacity(0.0)
        self._ir_para(LONGE, LONGE)
        self.show()  # mapeada já na abertura, invisível: depois só muda de opacidade e de lugar

    # ---------- aparência ----------

    def aplicar_paleta(self, paleta: Paleta) -> None:
        fundo: Cor = getattr(paleta, self._papel_do_fundo)
        self.cor_do_fundo = fundo
        self.cor_do_texto = paleta.alerta_texto if self._papel_do_fundo == "alerta" else texto_legivel(fundo, paleta)
        self.rotulo.setStyleSheet(
            f"color: rgba({self.cor_do_texto[0]}, {self.cor_do_texto[1]}, {self.cor_do_texto[2]}, 255);"
            "background: transparent;"
        )
        self.update()

    def paintEvent(self, _evento: QPaintEvent) -> None:
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(qcor(self.cor_do_fundo))
        pintor.drawRoundedRect(self.rect(), RAIO, RAIO)

    def texto(self) -> str:
        return self.rotulo.text()

    # ---------- posição ----------

    def _ir_para(self, x: int, y: int) -> None:
        self._movendo_sozinha = True
        try:
            self.move(x, y)
        finally:
            self._movendo_sozinha = False

    def moveEvent(self, evento: QMoveEvent) -> None:
        super().moveEvent(evento)
        if self._arrastavel and self.visivel and not self._movendo_sozinha:
            self.arrastada = True  # a pessoa puxou a janela: ela não volta para o meio sozinha

    def mousePressEvent(self, evento: QMouseEvent) -> None:
        if self._arrastavel and evento.button() == Qt.MouseButton.LeftButton:
            self._iniciar_movimento()
        else:
            super().mousePressEvent(evento)

    def _iniciar_movimento(self) -> None:
        janela = self.windowHandle()
        if janela is not None:
            janela.startSystemMove()

    def _atravessar_cliques(self, ativo: bool) -> None:
        """Só o centro troca: visível ele aceita o arrasto, escondido deixa os cliques passarem."""
        if not self._arrastavel:
            return
        janela = self.windowHandle()
        if janela is not None:
            janela.setFlag(Qt.WindowType.WindowTransparentForInput, ativo)

    # ---------- mostrar e esconder ----------

    def mostrar(self, texto: str) -> bool:
        """Atualiza o texto. Devolve True se a janela acabou de aparecer."""
        if self.rotulo.text() != texto:
            self.rotulo.setText(texto)
            self.adjustSize()
        apareceu = not self.visivel
        if apareceu:
            self.arrastada = False
        if not self.arrastada:
            tela = QGuiApplication.primaryScreen().geometry()
            x, y = self._posicao(self.width(), self.height(), tela.width(), tela.height())
            self._ir_para(tela.x() + x, tela.y() + y)
        if apareceu:
            self.visivel = True
            self._saida.stop()
            self._atravessar_cliques(False)
            animar(self, b"windowOpacity", self.windowOpacity(), OPACIDADE, DURACAO_FADE_MS, self._animacoes())
        return apareceu

    def esconder(self) -> None:
        if not self.visivel:
            return
        self.visivel = False
        self.arrastada = False
        self._atravessar_cliques(True)
        animar(self, b"windowOpacity", self.windowOpacity(), 0.0, DURACAO_FADE_MS, self._animacoes())
        if self._animacoes():
            self._saida.start()
        else:
            self._levar_para_longe()

    def _levar_para_longe(self) -> None:
        if not self.visivel:  # se reapareceu no meio do fade, fica onde está
            self._ir_para(LONGE, LONGE)


class Avisos:
    """Faixa vermelha no topo, aviso prévio laranja e aviso grande no meio, todos por cima do jogo."""

    def __init__(self, sistema: Any, paleta: Paleta, animacoes: Callable[[], bool]) -> None:
        self.sistema = sistema
        self.faixa = JanelaAviso("alerta", 16, True, False, _no_topo(10), animacoes, paleta)
        self.previo = JanelaAviso("jogo", 15, False, False, _no_topo(90), animacoes, paleta)
        self.centro = JanelaAviso("alerta", 20, True, True, _no_meio, animacoes, paleta)
        self._fim_do_previo = QTimer()
        self._fim_do_previo.setSingleShot(True)
        self._fim_do_previo.setInterval(DURACAO_PREVIO_MS)
        self._fim_do_previo.timeout.connect(self.previo.esconder)

    def atualizar(self, exibicao: Exibicao) -> None:
        """Mantém os avisos de limite enquanto o programa estourado estiver aberto."""
        apareceu = False
        for janela, situacoes, texto in (
            (self.faixa, exibicao.faixa, texto_faixa),
            (self.centro, exibicao.centro, texto_centro),
        ):
            if situacoes:
                apareceu = janela.mostrar(texto(situacoes)) or apareceu
            else:
                janela.esconder()
        if apareceu:
            self.sistema.bipe()
        for janela in (self.faixa, self.previo, self.centro):
            if janela.visivel:
                self.sistema.topo(int(janela.winId()))

    def pre_avisos(self, avisos: list[tuple[Item, int]]) -> None:
        """Aviso temporário de que o limite está perto."""
        if not avisos:
            return
        self.previo.mostrar(texto_previo(avisos))
        self.sistema.bipe()
        self.sistema.topo(int(self.previo.winId()))
        self._fim_do_previo.start()

    def aplicar_paleta(self, paleta: Paleta) -> None:
        for janela in (self.faixa, self.previo, self.centro):
            janela.aplicar_paleta(paleta)

    def fechar(self) -> None:
        """Encerra as janelas (ao sair do programa)."""
        self._fim_do_previo.stop()
        for janela in (self.faixa, self.previo, self.centro):
            janela.hide()
            janela.deleteLater()
