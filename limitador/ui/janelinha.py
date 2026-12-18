"""A janelinha do desenho aprovado: cronômetro (anel do dia), banco de horas e PC ligado, sempre no
topo; recolhida, vira uma pílula."""
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QMoveEvent
from PySide6.QtWidgets import QHBoxLayout, QLabel, QLayout, QVBoxLayout, QWidget

from cronometro.banco import EstadoDia
from cronometro.tempo import formatar_duracao, formatar_hms

from ..resumo import arco_pc
from ..tema import Paleta
from .estilo import fonte, pintar_texto
from .moldura import Moldura
from .widgets import Anel, BotaoIcone, Cartao, Icone, RotuloCurto

LARGURA = 330
LARGURA_PILULA = 260
MARGEM_EXTERNA = 10
ESPERA_ARRASTO_MS = 400  # depois deste tempo parado, a nova posição é guardada

_PAPEL_DO_ESTADO = {"Contando": "acento_texto", "Pausado": "jogo_texto", "Parado": "suave"}


def _nada(*_args: Any) -> None:
    return None


@dataclass
class EstadoJanelinha:
    tempo_seg: float
    atividade: str
    estado: str  # "Contando", "Pausado" ou "Parado"
    dia: EstadoDia
    pc_total_seg: int
    pc_desde: str | None


@dataclass
class AcoesJanelinha:
    play_pausa: Callable[[], None] = _nada
    parar: Callable[[], None] = _nada
    fechar: Callable[[], None] = _nada
    meta_mais: Callable[[], None] = _nada
    meta_menos: Callable[[], None] = _nada
    abrir_painel: Callable[[], None] = _nada
    recolheu: Callable[[bool], None] = field(default=_nada)
    moveu: Callable[[int, int], None] = field(default=_nada)


class Janelinha(Moldura):
    def __init__(self, paleta: Paleta, acoes: AcoesJanelinha, recolhida: bool = False) -> None:
        super().__init__(redimensionavel=False)
        self.setWindowFlags(
            Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setWindowTitle("Cronômetro")
        self._acoes = acoes
        self._recolhida = False
        self._papel_estado = "suave"
        self._ultima_pos: tuple[int, int] | None = None
        self._cartoes: list[Cartao] = []
        self._botoes: list[BotaoIcone] = []
        self._icones: list[tuple[Icone, str]] = []
        self._rotulos: list[tuple[QLabel, str]] = []
        self._espera_arrasto = QTimer(self)
        self._espera_arrasto.setSingleShot(True)
        self._espera_arrasto.setInterval(ESPERA_ARRASTO_MS)
        self._espera_arrasto.timeout.connect(self._avisar_movimento)
        self._construir()
        self.aplicar_paleta(paleta)
        self.recolher(recolhida, notificar=False)

    # ---------- montagem ----------

    def _rotulo(self, texto: str, px: int, papel: str, negrito: bool = False, curto: bool = False) -> Any:
        rotulo: QLabel = RotuloCurto() if curto else QLabel()
        rotulo.setText(texto)
        rotulo.setFont(fonte(px, negrito))
        self._rotulos.append((rotulo, papel))
        return rotulo

    def _botao(self, icone: str, dica: str, tamanho: int = 36, cheio: bool = False, forma: str = "caixa") -> BotaoIcone:
        botao = BotaoIcone(icone, dica, tamanho, cheio, forma)
        self._botoes.append(botao)
        return botao

    @staticmethod
    def _no_centro(anel: Anel, filho: QWidget) -> None:
        dentro = QVBoxLayout(anel)
        dentro.setContentsMargins(0, 0, 0, 0)
        dentro.addWidget(filho, 0, Qt.AlignmentFlag.AlignCenter)

    def _cartao(self) -> Cartao:
        cartao = Cartao()
        self._cartoes.append(cartao)
        return cartao

    def _construir(self) -> None:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(MARGEM_EXTERNA, MARGEM_EXTERNA, MARGEM_EXTERNA, MARGEM_EXTERNA)
        raiz.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)  # a janela acompanha o conteúdo

        self._aberta = QWidget()
        self._aberta.setFixedWidth(LARGURA - 2 * MARGEM_EXTERNA)
        coluna = QVBoxLayout(self._aberta)
        coluna.setContentsMargins(0, 0, 0, 0)
        coluna.setSpacing(10)
        coluna.addWidget(self._construir_cronometro())
        coluna.addWidget(self._construir_banco())
        coluna.addWidget(self._construir_pc())
        raiz.addWidget(self._aberta)

        raiz.addWidget(self._construir_pilula())

    def _construir_cronometro(self) -> Cartao:
        cartao = self._cartao()
        caixa = QHBoxLayout(cartao)
        caixa.setContentsMargins(14, 14, 14, 14)
        caixa.setSpacing(14)

        self.anel_cronometro = Anel()  # progresso do dia contra a meta, com o play no meio
        self.anel_cronometro.setFixedSize(88, 88)
        self.b_play = self._botao("play", "Iniciar", 56, cheio=True, forma="circulo")
        self._no_centro(self.anel_cronometro, self.b_play)
        caixa.addWidget(self.anel_cronometro)

        coluna = QVBoxLayout()
        coluna.setSpacing(2)
        self.l_tempo = self._rotulo("00:00:00", 30, "texto", negrito=True)
        self.l_atividade = self._rotulo("Sem atividade escolhida", 13, "suave", curto=True)
        coluna.addWidget(self.l_tempo)
        coluna.addWidget(self.l_atividade)
        linha = QHBoxLayout()
        linha.setSpacing(6)
        self.l_estado = self._rotulo("Parado", 12, "suave")
        self.b_parar = self._botao("parar", "Parar e gravar o tempo", 40)
        self.b_fechar = self._botao("fechar", "Fechar (para o cronômetro e pergunta a atividade)", 40, forma="solto")
        linha.addWidget(self.l_estado, 1)
        linha.addWidget(self.b_parar)
        linha.addWidget(self.b_fechar)
        coluna.addSpacing(4)
        coluna.addLayout(linha)
        caixa.addLayout(coluna, 1)

        self.b_play.clicked.connect(lambda: self._acoes.play_pausa())
        self.b_parar.clicked.connect(lambda: self._acoes.parar())
        self.b_fechar.clicked.connect(lambda: self._acoes.fechar())
        return cartao

    def _construir_banco(self) -> Cartao:
        cartao = self._cartao()
        caixa = QVBoxLayout(cartao)
        caixa.setContentsMargins(16, 14, 16, 14)
        caixa.setSpacing(12)

        topo = QHBoxLayout()
        topo.addWidget(self._rotulo("Banco de horas", 14, "texto", negrito=True))
        topo.addStretch(1)
        self.l_percentual = self._rotulo("0% da meta", 14, "acento_texto", negrito=True)
        topo.addWidget(self.l_percentual)
        caixa.addLayout(topo)

        colunas = QHBoxLayout()
        colunas.setSpacing(8)
        self.l_feito = self._rotulo("0h00", 20, "texto", negrito=True)
        self.l_meta = self._rotulo("3h00", 20, "texto", negrito=True)
        self.l_saldo = self._rotulo("3h00", 20, "texto", negrito=True)
        self.l_saldo_rotulo = self._rotulo("faltam", 12, "suave")
        for valor, legenda in (
            (self.l_feito, self._rotulo("feito", 12, "suave")),
            (self.l_meta, self._rotulo("meta", 12, "suave")),
            (self.l_saldo, self.l_saldo_rotulo),
        ):
            coluna = QVBoxLayout()
            coluna.setSpacing(0)
            coluna.addWidget(valor)
            coluna.addWidget(legenda)
            colunas.addLayout(coluna, 1)
        caixa.addLayout(colunas)

        meta = QHBoxLayout()
        meta.setSpacing(8)
        meta.addWidget(self._rotulo("Meta de hoje", 13, "suave"), 1)
        self.b_menos = self._botao("menos", "Diminuir a meta de hoje")
        self.l_meta_dia = self._rotulo("3h00", 14, "texto", negrito=True)
        self.l_meta_dia.setFixedWidth(44)
        self.l_meta_dia.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.b_mais = self._botao("mais", "Aumentar a meta de hoje")
        meta.addWidget(self.b_menos)
        meta.addWidget(self.l_meta_dia)
        meta.addWidget(self.b_mais)
        caixa.addLayout(meta)

        self.b_mais.clicked.connect(lambda: self._acoes.meta_mais())
        self.b_menos.clicked.connect(lambda: self._acoes.meta_menos())
        return cartao

    def _construir_pc(self) -> Cartao:
        cartao = self._cartao()
        caixa = QHBoxLayout(cartao)
        caixa.setContentsMargins(16, 12, 12, 12)
        caixa.setSpacing(14)
        self.anel_pc = Anel()
        self.anel_pc.setFixedSize(60, 60)
        icone = Icone("ligar", 24)
        self._icones.append((icone, "acento2"))
        self._no_centro(self.anel_pc, icone)
        caixa.addWidget(self.anel_pc)
        textos = QVBoxLayout()
        textos.setSpacing(2)
        self.l_pc_total = self._rotulo("0h00", 24, "texto", negrito=True)
        self.l_pc_desde = self._rotulo("desde agora", 13, "suave")
        textos.addWidget(self._rotulo("PC ligado hoje", 12, "suave"))
        textos.addWidget(self.l_pc_total)
        textos.addWidget(self.l_pc_desde)
        caixa.addLayout(textos, 1)
        self.b_painel = self._botao("painel", "Abrir o painel completo")
        caixa.addWidget(self.b_painel, 0, Qt.AlignmentFlag.AlignVCenter)
        self.b_painel.clicked.connect(lambda: self._acoes.abrir_painel())
        self.b_recolher = self._botao("recolher", "Recolher para uma pílula")
        caixa.addWidget(self.b_recolher, 0, Qt.AlignmentFlag.AlignVCenter)
        self.b_recolher.clicked.connect(lambda: self.recolher(True))
        return cartao

    def _construir_pilula(self) -> Cartao:
        cartao = self._cartao()
        cartao.setFixedWidth(LARGURA_PILULA - 2 * MARGEM_EXTERNA)
        caixa = QHBoxLayout(cartao)
        caixa.setContentsMargins(16, 6, 6, 6)
        caixa.setSpacing(10)
        self.l_ponto = self._rotulo("●", 12, "suave")
        self.l_tempo_pilula = self._rotulo("00:00:00", 18, "texto", negrito=True)
        self.l_pc_pilula = self._rotulo("PC 0h00", 13, "suave")
        caixa.addWidget(self.l_ponto)
        caixa.addWidget(self.l_tempo_pilula)
        caixa.addWidget(self.l_pc_pilula)
        caixa.addStretch(1)
        self.b_expandir = self._botao("expandir", "Abrir a janelinha")
        caixa.addWidget(self.b_expandir)
        self.b_expandir.clicked.connect(lambda: self.recolher(False))
        self._pilula = cartao
        return cartao

    # ---------- uso ----------

    def aplicar_paleta(self, paleta: Paleta) -> None:
        super().aplicar_paleta(paleta)
        for cartao in self._cartoes:
            cartao.aplicar_paleta(paleta)
        for botao in self._botoes:
            botao.aplicar_paleta(paleta)
        self.anel_cronometro.aplicar_paleta(paleta.trilha, paleta.acento, 7)
        self.anel_pc.aplicar_paleta(paleta.trilha, paleta.acento2, 6)
        for icone, papel in self._icones:
            icone.definir_cor(getattr(paleta, papel))
        for rotulo, papel in self._rotulos:
            pintar_texto(rotulo, getattr(paleta, papel))
        self._colorir_estado()

    def _colorir_estado(self) -> None:
        pintar_texto(self.l_estado, getattr(self.paleta, self._papel_estado))
        pintar_texto(self.l_ponto, getattr(self.paleta, self._papel_estado))

    def definir_animacoes(self, ligado: bool) -> None:
        self.anel_cronometro.animacoes = ligado
        self.anel_pc.animacoes = ligado

    def atualizar(self, e: EstadoJanelinha) -> None:
        relogio = formatar_hms(e.tempo_seg)
        self.l_tempo.setText(relogio)
        self.l_tempo_pilula.setText(relogio)
        self.l_atividade.definir(e.atividade or "Sem atividade escolhida")
        self.l_estado.setText(e.estado)
        papel = _PAPEL_DO_ESTADO.get(e.estado, "suave")
        if papel != self._papel_estado:
            self._papel_estado = papel
            self._colorir_estado()
        contando = e.estado == "Contando"
        self.b_play.definir_icone("pausa" if contando else "play")
        self.b_play.definir_dica("Pausar" if contando else "Iniciar")

        dia = e.dia
        self.l_percentual.setText(f"{dia.percentual} da meta")
        self.l_feito.setText(dia.feito)
        self.l_meta.setText(dia.meta)
        self.l_meta_dia.setText(dia.meta)
        self.l_saldo.setText(dia.saldo)
        self.l_saldo_rotulo.setText(dia.saldo_rotulo)
        self.anel_cronometro.definir(dia.fracao)

        pc = formatar_duracao(e.pc_total_seg)
        self.l_pc_total.setText(pc)
        self.l_pc_desde.setText(f"desde {e.pc_desde}" if e.pc_desde else "desde agora")
        self.l_pc_pilula.setText(f"PC {pc}")
        self.anel_pc.definir(arco_pc(e.pc_total_seg))

    def recolher(self, recolhida: bool, notificar: bool = True) -> None:
        self._recolhida = recolhida
        self._aberta.setVisible(not recolhida)
        self._pilula.setVisible(recolhida)
        layout = self.layout()
        if layout is not None:
            layout.activate()  # a janela encolhe ou cresce já, não no próximo ciclo de eventos
        if notificar:
            self._acoes.recolheu(recolhida)

    def esta_recolhida(self) -> bool:
        return self._recolhida

    # ---------- posição ----------

    def posicionar(self, x: int, y: int) -> None:
        """Coloca a janelinha sem contar como arrasto do usuário."""
        self._ultima_pos = (x, y)
        self.move(x, y)

    def moveEvent(self, evento: QMoveEvent) -> None:
        super().moveEvent(evento)
        if (self.x(), self.y()) != self._ultima_pos:
            self._espera_arrasto.start()  # recomeça a cada movimento: avisa só quando o arrasto para

    def _avisar_movimento(self) -> None:
        pos = (self.x(), self.y())
        if pos != self._ultima_pos:
            self._ultima_pos = pos
            self._acoes.moveu(*pos)
