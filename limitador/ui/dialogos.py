"""Diálogos: atividade do play, gravar o tempo, adicionar programa e alterar limite.

Todos usam o mesmo estilo (gerado da paleta), têm botões de pelo menos 36 px e mostram os erros na própria
janela, sem abrir caixas de mensagem. Funcionam com `exec()` ou com `show()` e `finished`.
"""
from collections.abc import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QAbstractSpinBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QSpinBox,
    QVBoxLayout,
)

from cronometro.opcoes import Opcao
from cronometro.tempo import formatar_duracao

from ..contador import validar_limite
from ..tema import Paleta
from .estilo import fonte, qss
from .widgets import BotaoTexto

ALTURA_DA_LINHA = 40
TEXTO_NENHUMA = "(nenhuma, escolho ao parar)"
TEXTO_BUSCANDO = "Buscando atividades de hoje..."


class _Dialogo(QDialog):
    def __init__(self, paleta: Paleta, titulo: str, no_topo: bool = False, largura: int = 460) -> None:
        flags = Qt.WindowType.Dialog | Qt.WindowType.WindowTitleHint | Qt.WindowType.WindowCloseButtonHint
        if no_topo:
            flags |= Qt.WindowType.WindowStaysOnTopHint  # a pessoa pode estar em outro programa ao ser chamada
        super().__init__(None, flags)
        self.setWindowTitle(titulo)
        self.setModal(True)
        self.setFont(fonte(14))
        self.setMinimumWidth(largura)
        self._botoes: list[BotaoTexto] = []
        self._caixa = QVBoxLayout(self)
        self._caixa.setContentsMargins(24, 22, 24, 20)
        self._caixa.setSpacing(12)
        self.l_aviso = self._rotulo("", "aviso", quebra=True)
        self.l_aviso.hide()
        self.aplicar_paleta(paleta)

    # ---------- peças ----------

    def aplicar_paleta(self, paleta: Paleta) -> None:
        self.setStyleSheet(qss(paleta))
        for botao in self._botoes:
            botao.aplicar_paleta(paleta)
        self._paleta = paleta

    def _rotulo(self, texto: str, nome: str = "", quebra: bool = False) -> QLabel:
        rotulo = QLabel(texto)
        if nome:
            rotulo.setObjectName(nome)
        rotulo.setWordWrap(quebra)
        return rotulo

    def _botao(self, texto: str, variante: str, acao: Callable[[], None]) -> BotaoTexto:
        botao = BotaoTexto(texto, variante)
        botao.aplicar_paleta(self._paleta)
        botao.clicked.connect(lambda: acao())
        self._botoes.append(botao)
        return botao

    def _linha_de_botoes(self, esquerda: list[BotaoTexto], direita: list[BotaoTexto]) -> QHBoxLayout:
        linha = QHBoxLayout()
        linha.setSpacing(8)
        for botao in esquerda:
            linha.addWidget(botao)
        linha.addStretch(1)
        for botao in direita:
            linha.addWidget(botao)
        return linha

    def _lista(self, altura_minima: int) -> QListWidget:
        lista = QListWidget()
        lista.setMinimumHeight(altura_minima)
        lista.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        lista.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        lista.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        lista.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        return lista

    @staticmethod
    def _linha(texto: str) -> QListWidgetItem:
        item = QListWidgetItem(texto)
        item.setSizeHint(QSize(0, ALTURA_DA_LINHA))
        return item

    def _avisar(self, texto: str) -> None:
        self.l_aviso.setText(texto)
        self.l_aviso.show()

    def _calar_aviso(self) -> None:
        self.l_aviso.hide()

    def _confirmar(self) -> None:  # Enter; cada diálogo define o seu
        return None

    def keyPressEvent(self, evento: QKeyEvent) -> None:
        if evento.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._confirmar()
            return
        super().keyPressEvent(evento)


class DialogoAtividade(_Dialogo):
    """Pergunta, ao dar play, o que a pessoa vai fazer. As opções chegam da internet depois de aberto."""

    def __init__(self, paleta: Paleta) -> None:
        super().__init__(paleta, "Atividades de hoje", no_topo=True, largura=520)
        self._opcoes: list[Opcao] = []
        self._escolha: Opcao | None = None
        self._caixa.insertWidget(0, self._rotulo("O que você vai fazer agora?", "titulo"))
        self.lista = self._lista(230)
        self.lista.addItem(self._linha(TEXTO_NENHUMA))
        self.lista.setCurrentRow(0)
        self.lista.itemDoubleClicked.connect(lambda _item: self._confirmar())
        self.lista.itemActivated.connect(lambda _item: self._confirmar())
        self._caixa.insertWidget(1, self.lista)
        self.l_mensagem = self._rotulo(TEXTO_BUSCANDO, "suave", quebra=True)
        self._caixa.insertWidget(2, self.l_mensagem)
        self._caixa.addLayout(
            self._linha_de_botoes(
                [self._botao("Cancelar", "contorno", self.reject)],
                [self._botao("Iniciar", "cheio", self._confirmar)],
            )
        )

    def receber(self, opcoes: list[Opcao]) -> None:
        """Acrescenta as opções de hoje (pode ser chamado de novo; a escolha da pessoa é mantida)."""
        linha_atual = self.lista.currentRow()
        while self.lista.count() > 1:
            self.lista.takeItem(1)
        self._opcoes = list(opcoes)
        for opcao in opcoes:
            self.lista.addItem(self._linha(opcao.rotulo))
        self.lista.setCurrentRow(min(max(linha_atual, 0), self.lista.count() - 1))
        self._calar_aviso()
        if opcoes:
            self.l_mensagem.hide()
        else:
            self.l_mensagem.setText("Nenhuma atividade encontrada para hoje.")
            self.l_mensagem.show()

    def mostrar_falha(self, texto: str) -> None:
        self.l_mensagem.hide()
        self._avisar(f"Não consegui buscar as atividades de hoje ({texto}). Você pode iniciar sem escolher.")

    def _confirmar(self) -> None:
        linha = self.lista.currentRow()
        self._escolha = self._opcoes[linha - 1] if 0 < linha <= len(self._opcoes) else None
        self.accept()

    def escolha(self) -> Opcao | None:
        """A atividade escolhida, ou None (nenhuma, ou o diálogo foi cancelado)."""
        return self._escolha if self.result() == QDialog.DialogCode.Accepted else None


class DialogoGravar(_Dialogo):
    """Ao parar: em qual atividade o tempo foi gasto? Gravar, descartar ou continuar contando."""

    def __init__(self, paleta: Paleta, total_seg: float, atividades: list[str], sugestao: str) -> None:
        super().__init__(paleta, "Registrar tempo", no_topo=True, largura=480)
        self._resultado: tuple[str, str] = ("continuar", "")  # fechar pelo X ou Esc não perde o tempo
        self.l_tempo = self._rotulo(f"Tempo: {formatar_duracao(total_seg)}", "titulo")
        self._caixa.insertWidget(0, self.l_tempo)
        self._caixa.insertWidget(1, self._rotulo("Em qual atividade ele foi gasto?", "suave"))
        self.campo = QLineEdit(sugestao)
        self.campo.setPlaceholderText("Atividade")
        self.campo.returnPressed.connect(self._confirmar)
        self.campo.textEdited.connect(lambda _texto: self._calar_aviso())
        self._caixa.insertWidget(2, self.campo)
        self.lista = self._lista(150)
        for atividade in atividades:
            self.lista.addItem(self._linha(atividade))
        self.lista.itemClicked.connect(lambda item: self._preencher(item.text()))
        self.lista.itemDoubleClicked.connect(self._escolher_e_gravar)
        self.lista.setVisible(bool(atividades))
        self._caixa.insertWidget(3, self.lista)
        self._caixa.addLayout(
            self._linha_de_botoes(
                [self._botao("Descartar", "contorno", self._descartar)],
                [
                    self._botao("Continuar", "contorno", self.reject),
                    self._botao("Gravar", "cheio", self._confirmar),
                ],
            )
        )
        self.campo.setFocus()
        self.campo.selectAll()

    def _preencher(self, atividade: str) -> None:
        self.campo.setText(atividade)
        self._calar_aviso()

    def _escolher_e_gravar(self, item: QListWidgetItem) -> None:
        self._preencher(item.text())
        self._confirmar()

    def _confirmar(self) -> None:
        nome = self.campo.text().strip()
        if not nome:
            self._avisar("Escolha ou digite uma atividade.")
            self.campo.setFocus()
            return
        self._resultado = ("gravar", nome)
        self.accept()

    def _descartar(self) -> None:
        self._resultado = ("descartar", "")
        self.accept()

    def reject(self) -> None:
        self._resultado = ("continuar", "")
        super().reject()

    def resultado(self) -> tuple[str, str]:
        return self._resultado


class DialogoPrograma(_Dialogo):
    """Escolhe um programa e se ele terá um contador próprio ou dividirá o tempo com outro."""

    def __init__(
        self,
        paleta: Paleta,
        programas: list[tuple[str, str]],
        destinos: list[tuple[str, str | None]],
        validar: Callable[[str, str | None], str | None] | None = None,
    ) -> None:
        super().__init__(paleta, "Adicionar programa", largura=560)
        self._programas = list(programas)
        self._destinos = list(destinos)
        self._validar = validar
        self._escolha: tuple[str, str | None] | None = None
        self._caixa.insertWidget(0, self._rotulo("Programa", "titulo"))
        self.lista = self._lista(220)
        for _exe, rotulo in programas:
            self.lista.addItem(self._linha(rotulo))
        if len(programas) == 1:
            self.lista.setCurrentRow(0)
        self.lista.itemDoubleClicked.connect(lambda _item: self._confirmar())
        self.lista.itemSelectionChanged.connect(self._calar_aviso)
        self._caixa.insertWidget(1, self.lista)
        self._caixa.insertWidget(2, self._rotulo("Contador", "suave"))
        self.destinos = self._lista(40 * min(len(destinos), 3) + 12)
        self.destinos.setMaximumHeight(40 * 3 + 12)
        for rotulo, _id in destinos:
            self.destinos.addItem(self._linha(rotulo))
        self.destinos.setCurrentRow(0)
        self._caixa.insertWidget(3, self.destinos)
        self._caixa.addLayout(
            self._linha_de_botoes(
                [], [self._botao("Cancelar", "contorno", self.reject), self._botao("Adicionar", "cheio", self._confirmar)]
            )
        )

    def _confirmar(self) -> None:
        escolhidos = self.lista.selectedIndexes()  # "atual" não basta: a lista marca a 1ª linha ao ganhar o foco
        if not escolhidos:
            self._avisar("Escolha um programa na lista.")
            return
        exe = self._programas[escolhidos[0].row()][0]
        destino = self._destinos[max(self.destinos.currentRow(), 0)][1] if self._destinos else None
        if self._validar is not None:
            erro = self._validar(exe, destino)
            if erro:
                self._avisar(erro)
                return
        self._escolha = (exe, destino)
        self.accept()

    def escolha(self) -> tuple[str, str | None] | None:
        return self._escolha if self.result() == QDialog.DialogCode.Accepted else None


class DialogoLimite(_Dialogo):
    """Limite diário de um programa, em horas e minutos."""

    def __init__(self, paleta: Paleta, nome: str, limite_min: int) -> None:
        super().__init__(paleta, "Alterar limite", largura=400)
        self._resultado: int | None = None
        self.l_titulo = self._rotulo(f"Limite diário de {nome}", "titulo", quebra=True)
        self._caixa.insertWidget(0, self.l_titulo)
        self.horas = self._numero(limite_min // 60)
        self.minutos_campo = self._numero(limite_min % 60)
        linha = QHBoxLayout()
        linha.setSpacing(8)
        linha.addWidget(self.horas)
        linha.addWidget(self._rotulo("horas", "suave"))
        linha.addSpacing(12)
        linha.addWidget(self.minutos_campo)
        linha.addWidget(self._rotulo("minutos", "suave"))
        linha.addStretch(1)
        self._caixa.insertLayout(1, linha)
        self._caixa.addLayout(
            self._linha_de_botoes(
                [], [self._botao("Cancelar", "contorno", self.reject), self._botao("Salvar", "cheio", self._confirmar)]
            )
        )
        self.horas.setFocus()
        self.horas.selectAll()

    def _numero(self, valor: int) -> QSpinBox:
        campo = QSpinBox()
        campo.setRange(0, 99)  # a regra (1 min a 24 h) é do validar_limite, que explica o erro
        campo.setValue(valor)
        campo.setFixedWidth(84)
        campo.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        campo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        campo.valueChanged.connect(lambda _valor: self._calar_aviso())
        return campo

    def _confirmar(self) -> None:
        try:
            total = validar_limite(self.horas.value(), self.minutos_campo.value())
        except ValueError as erro:
            self._avisar(str(erro))
            return
        self._resultado = total
        self.accept()

    def minutos(self) -> int | None:
        return self._resultado if self.result() == QDialog.DialogCode.Accepted else None

