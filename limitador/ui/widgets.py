"""Peças de desenho próprias: anel de progresso e cartão translúcido."""
from PySide6.QtCore import Property, QEvent, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFocusEvent, QPainter, QPainterPath, QPaintEvent, QPen, QResizeEvent
from PySide6.QtWidgets import QAbstractButton, QFrame, QLabel, QSizePolicy, QWidget

from ..tema import PEDRA, Cor, Paleta
from .animacao import animar as animar_propriedade
from .estilo import fonte, qcor

DURACAO_ANEL_MS = 450


class Anel(QWidget):
    """Anel de progresso que começa às 12 h e anda no sentido horário. Aceita filhos (texto no centro)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.animacoes = True
        self._fracao = 0.0
        self._trilha: Cor = (0, 0, 0, 24)
        self._cor: Cor = (124, 156, 133, 255)
        self._espessura = 7
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def sizeHint(self) -> QSize:
        return QSize(88, 88)

    def _ler_fracao(self) -> float:
        return self._fracao

    def _gravar_fracao(self, valor: float) -> None:
        self._fracao = min(max(float(valor), 0.0), 1.0)
        self.update()

    fracao = Property(float, _ler_fracao, _gravar_fracao)  # type: ignore[assignment]

    def definir(self, fracao: float, animar: bool = True) -> None:
        alvo = min(max(fracao, 0.0), 1.0)
        if alvo == self._fracao:
            return
        animar_propriedade(self, b"fracao", self._fracao, alvo, DURACAO_ANEL_MS, ligado=animar and self.animacoes)

    def aplicar_paleta(self, trilha: Cor, cor: Cor, espessura: int) -> None:
        self._trilha, self._cor, self._espessura = trilha, cor, espessura
        self.update()

    def paintEvent(self, _evento: QPaintEvent) -> None:
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        metade = self._espessura / 2
        caixa = QRectF(self.rect()).adjusted(metade, metade, -metade, -metade)
        caneta = QPen(qcor(self._trilha), self._espessura)
        caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
        pintor.setPen(caneta)
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        pintor.drawEllipse(caixa)
        if self._fracao > 0:
            caneta.setColor(qcor(self._cor))
            pintor.setPen(caneta)
            pintor.drawArc(caixa, 90 * 16, -round(self._fracao * 360 * 16))


class Cartao(QFrame):
    """Cartão translúcido de cantos redondos; o que está atrás aparece através dele."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._paleta: Paleta | None = None
        self._raio = 16
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setFrameShape(QFrame.Shape.NoFrame)

    def aplicar_paleta(self, paleta: Paleta, raio: int = 16) -> None:
        self._paleta, self._raio = paleta, raio
        self.update()

    def paintEvent(self, _evento: QPaintEvent) -> None:
        if self._paleta is None:
            return
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        caixa = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        pintor.setBrush(qcor(self._paleta.cartao))
        pintor.setPen(QPen(qcor(self._paleta.borda), 1))
        pintor.drawRoundedRect(caixa, self._raio, self._raio)


class RotuloCurto(QLabel):
    """Texto que se corta com reticências em vez de alargar a janela; a dica mostra o texto inteiro."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._completo = ""
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.setMinimumWidth(10)

    def definir(self, texto: str) -> None:
        if texto == self._completo:
            return
        self._completo = texto
        self.setToolTip(texto)
        self._cortar()

    def resizeEvent(self, evento: QResizeEvent) -> None:
        super().resizeEvent(evento)
        self._cortar()

    def _cortar(self) -> None:
        curto = self.fontMetrics().elidedText(self._completo, Qt.TextElideMode.ElideRight, max(self.width(), 10))
        self.setText(curto)


ICONES = ("play", "pausa", "parar", "fechar", "mais", "menos", "recolher", "expandir", "ligar", "minimizar", "aviso")


def desenhar_icone(pintor: QPainter, nome: str, centro: QPointF, lado: float, cor: QColor) -> None:
    """Desenha um ícone simples (sem fonte de ícones) centrado em `centro`, em um quadrado de `lado` px."""
    u = lado * 0.19
    caneta = QPen(cor, max(2.0, lado * 0.055))
    caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
    caneta.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    pintor.setPen(caneta)
    pintor.setBrush(Qt.BrushStyle.NoBrush)

    def ponto(dx: float, dy: float) -> QPointF:
        return QPointF(centro.x() + dx * u, centro.y() + dy * u)

    caminho = QPainterPath()
    if nome == "play":
        caminho.moveTo(ponto(-0.65, -1.0))
        caminho.lineTo(ponto(-0.65, 1.0))
        caminho.lineTo(ponto(1.0, 0.0))
        caminho.closeSubpath()
        pintor.setBrush(cor)
    elif nome == "pausa":
        for dx in (-0.55, 0.55):
            caminho.moveTo(ponto(dx, -0.9))
            caminho.lineTo(ponto(dx, 0.9))
        caneta.setWidthF(u * 0.75)
        pintor.setPen(caneta)
    elif nome == "parar":
        caminho.addRoundedRect(QRectF(ponto(-0.85, -0.85), ponto(0.85, 0.85)), u * 0.25, u * 0.25)
        pintor.setBrush(cor)
    elif nome == "fechar":
        caminho.moveTo(ponto(-0.8, -0.8))
        caminho.lineTo(ponto(0.8, 0.8))
        caminho.moveTo(ponto(0.8, -0.8))
        caminho.lineTo(ponto(-0.8, 0.8))
    elif nome in ("mais", "menos"):
        caminho.moveTo(ponto(-0.9, 0.0))
        caminho.lineTo(ponto(0.9, 0.0))
        if nome == "mais":
            caminho.moveTo(ponto(0.0, -0.9))
            caminho.lineTo(ponto(0.0, 0.9))
    elif nome in ("recolher", "expandir"):
        sinal = -1.0 if nome == "recolher" else 1.0  # recolher: seta para cima
        caminho.moveTo(ponto(-0.9, 0.4 * -sinal))
        caminho.lineTo(ponto(0.0, 0.4 * sinal))
        caminho.lineTo(ponto(0.9, 0.4 * -sinal))
    elif nome == "painel":  # janela com barra no alto e uma coluna ao lado
        caminho.addRoundedRect(QRectF(ponto(-1.3, -1.1), ponto(1.3, 1.1)), u * 0.35, u * 0.35)
        caminho.moveTo(ponto(-1.3, -0.35))
        caminho.lineTo(ponto(1.3, -0.35))
        caminho.moveTo(ponto(-0.35, -0.35))
        caminho.lineTo(ponto(-0.35, 1.1))
    elif nome == "minimizar":
        caminho.moveTo(ponto(-0.9, 0.7))
        caminho.lineTo(ponto(0.9, 0.7))
    elif nome == "aviso":  # círculo com exclamação
        caminho.addEllipse(centro, u * 1.5, u * 1.5)
        caminho.moveTo(ponto(0.0, -0.75))
        caminho.lineTo(ponto(0.0, 0.15))
        caminho.moveTo(ponto(0.0, 0.75))
        caminho.lineTo(ponto(0.0, 0.76))
    elif nome == "ligar":  # símbolo de ligar: traço no alto e arco aberto em cima
        raio = 1.35
        caixa = QRectF(ponto(-raio, 0.25 - raio), ponto(raio, 0.25 + raio))
        caminho.arcMoveTo(caixa, 120)
        caminho.arcTo(caixa, 120, 300)
        caminho.moveTo(ponto(0.0, -1.5))
        caminho.lineTo(ponto(0.0, -0.1))
    pintor.drawPath(caminho)


class Icone(QWidget):
    """Ícone decorativo, sem clique."""

    def __init__(self, nome: str, lado: int = 24, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._nome = nome
        self._cor: Cor = (0, 0, 0, 255)
        self.setFixedSize(lado, lado)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def definir_cor(self, cor: Cor) -> None:
        self._cor = cor
        self.update()

    def paintEvent(self, _evento: QPaintEvent) -> None:
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        desenhar_icone(pintor, self._nome, QPointF(self.width() / 2, self.height() / 2), self.width(), qcor(self._cor))


class _BotaoDePaleta(QAbstractButton):
    """Base dos botões desenhados à mão: paleta, passar o mouse e aro de foco só para quem usa o teclado."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._paleta: Paleta = PEDRA
        self._sobre = False
        self._foco_de_teclado = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def definir_dica(self, dica: str) -> None:
        self.setToolTip(dica)
        self.setAccessibleName(dica)

    def aplicar_paleta(self, paleta: Paleta) -> None:
        self._paleta = paleta
        self.update()

    def enterEvent(self, evento: QEvent) -> None:
        self._sobre = True
        self.update()
        super().enterEvent(evento)  # type: ignore[arg-type]

    def leaveEvent(self, evento: QEvent) -> None:
        self._sobre = False
        self.update()
        super().leaveEvent(evento)

    def focusInEvent(self, evento: QFocusEvent) -> None:
        # só quem navega pelo teclado vê o aro; ao ativar a janela com o mouse ele não deve aparecer
        teclado = (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason, Qt.FocusReason.ShortcutFocusReason)
        self._foco_de_teclado = evento.reason() in teclado
        self.update()
        super().focusInEvent(evento)

    def focusOutEvent(self, evento: QFocusEvent) -> None:
        self._foco_de_teclado = False
        self.update()
        super().focusOutEvent(evento)


class BotaoIcone(_BotaoDePaleta):
    """Botão com ícone desenhado. Formas: "circulo" (cheio ou suave), "caixa" (quadrado de cantos
    arredondados com borda) e "solto" (só o ícone). Alvo mínimo de 36 px."""

    ICONES = ICONES

    def __init__(
        self,
        icone: str,
        dica: str,
        tamanho: int = 36,
        cheio: bool = False,
        forma: str = "circulo",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.icone = icone
        self._cheio = cheio
        self._forma = forma
        self.setFixedSize(tamanho, tamanho)
        self.definir_dica(dica)

    def definir_icone(self, icone: str) -> None:
        if icone != self.icone:
            self.icone = icone
            self.update()

    def _desenhar_forma(self, pintor: QPainter, caixa: QRectF) -> None:
        if self._forma == "circulo":
            pintor.drawEllipse(caixa)
        else:
            pintor.drawRoundedRect(caixa, 10, 10)

    def paintEvent(self, _evento: QPaintEvent) -> None:
        paleta = self._paleta
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        caixa = QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5)
        if self._forma == "solto":
            cor_icone = paleta.suave
        elif self._forma == "caixa":
            cor_icone = paleta.texto
            pintor.setPen(QPen(qcor(paleta.borda), 1))
            pintor.setBrush(qcor(paleta.cartao))
            self._desenhar_forma(pintor, caixa)
        else:
            fundo, cor_icone = (paleta.botao, paleta.botao_texto) if self._cheio else (paleta.trilha, paleta.texto)
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(qcor(fundo))
            self._desenhar_forma(pintor, caixa)
        if self._sobre or self.isDown():  # passar o mouse escurece ou clareia um pouco, conforme o tema
            pintor.setPen(Qt.PenStyle.NoPen)
            pintor.setBrush(qcor((*cor_icone[:3], 38)))
            self._desenhar_forma(pintor, caixa)
        if self._foco_de_teclado:
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.setPen(QPen(qcor(paleta.acento_texto), 2))
            self._desenhar_forma(pintor, QRectF(self.rect()).adjusted(1, 1, -1, -1))
        desenhar_icone(pintor, self.icone, QPointF(self.width() / 2, self.height() / 2), self.width(), qcor(cor_icone))


class Chave(_BotaoDePaleta):
    """Interruptor liga/desliga. `clicked(bool)` só dispara quando a pessoa clica; `setChecked` é silencioso."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setFixedSize(44, 26)

    def paintEvent(self, _evento: QPaintEvent) -> None:
        paleta = self._paleta
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        ligada = self.isChecked()
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(qcor(paleta.botao if ligada else paleta.trilha))
        pintor.drawRoundedRect(QRectF(self.rect()), 13, 13)
        if self._sobre:
            pintor.setBrush(qcor((*(paleta.botao_texto if ligada else paleta.texto)[:3], 22)))
            pintor.drawRoundedRect(QRectF(self.rect()), 13, 13)
        bolinha = paleta.botao_texto if ligada else ((255, 255, 255, 255) if not paleta.escuro else paleta.suave)
        pintor.setBrush(qcor(bolinha))
        centro_x = self.width() - 13 if ligada else 13
        pintor.drawEllipse(QPointF(centro_x, self.height() / 2), 10, 10)
        if self._foco_de_teclado:
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.setPen(QPen(qcor(paleta.acento_texto), 2))
            pintor.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 12, 12)


class BotaoTexto(_BotaoDePaleta):
    """Botão de texto, 40 px de altura. Variantes: "cheio", "contorno", "segmento" (marcável, para escolher
    uma opção) e "menu" (item de navegação, com marca de 3 px na cor de acento quando ativo)."""

    VARIANTES = ("cheio", "contorno", "segmento", "menu")

    def __init__(self, texto: str, variante: str = "contorno", parent: QWidget | None = None) -> None:
        if variante not in self.VARIANTES:
            raise ValueError(f"Variante de botão desconhecida: {variante!r}")
        super().__init__(parent)
        self._variante = variante
        self.setText(texto)
        self.setFont(fonte(14 if variante == "menu" else 13, negrito=variante != "contorno"))
        if variante in ("segmento", "menu"):
            self.setCheckable(True)
        horizontal = QSizePolicy.Policy.Expanding if variante == "menu" else QSizePolicy.Policy.Minimum
        self.setSizePolicy(horizontal, QSizePolicy.Policy.Fixed)

    def sizeHint(self) -> QSize:
        folga = 32 if self._variante == "menu" else 36
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + folga, 40)

    def minimumSizeHint(self) -> QSize:
        return self.sizeHint()

    def paintEvent(self, _evento: QPaintEvent) -> None:
        paleta, variante = self._paleta, self._variante
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        caixa = QRectF(self.rect())
        borda = QRectF(caixa).adjusted(0.5, 0.5, -0.5, -0.5)
        marcado = self.isChecked()
        alinhamento = Qt.AlignmentFlag.AlignVCenter | (
            Qt.AlignmentFlag.AlignLeft if variante == "menu" else Qt.AlignmentFlag.AlignHCenter
        )
        area_do_texto = caixa.adjusted(16, 0, -8, 0) if variante == "menu" else caixa

        pintor.setPen(Qt.PenStyle.NoPen)
        if variante == "cheio" or (variante == "segmento" and marcado):
            fundo, cor_texto = paleta.botao, paleta.botao_texto
            pintor.setBrush(qcor(fundo))
            pintor.drawRoundedRect(caixa, 10, 10)
        elif variante == "menu":
            fundo, cor_texto = paleta.cartao, (paleta.texto if marcado else paleta.suave)
            if marcado:
                pintor.setBrush(qcor(fundo))
                pintor.drawRoundedRect(caixa, 10, 10)
                pintor.setBrush(qcor(paleta.acento))
                pintor.drawRoundedRect(QRectF(0, (caixa.height() - 20) / 2, 3, 20), 1.5, 1.5)
        else:  # contorno e segmento solto: só a linha da borda
            cor_texto = paleta.texto
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.setPen(QPen(qcor((*paleta.suave[:3], 90)), 1))
            pintor.drawRoundedRect(borda, 10, 10)
            pintor.setPen(Qt.PenStyle.NoPen)
        if self._sobre or self.isDown():
            pintor.setBrush(qcor((*cor_texto[:3], 30)))
            pintor.drawRoundedRect(caixa, 10, 10)
        pintor.setPen(qcor(cor_texto))
        pintor.drawText(area_do_texto, int(alinhamento), self.text())
        if self._foco_de_teclado:
            pintor.setBrush(Qt.BrushStyle.NoBrush)
            pintor.setPen(QPen(qcor(paleta.acento_texto), 2))
            pintor.drawRoundedRect(caixa.adjusted(1, 1, -1, -1), 10, 10)
