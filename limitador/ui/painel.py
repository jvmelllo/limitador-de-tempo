"""O painel grande: Hoje, Linha do tempo, Programas e Ajustes."""
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date
from typing import Any

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QCloseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..contador import Situacao, formatar_duracao
from ..resumo import DiaDoMes, Faixa, nome_do_mes
from ..tema import PEDRA, Paleta
from ..textos import linha_do_item
from .estilo import css, fonte, pintar_texto, qcor, qss_rolagem
from .calendario_widget import CelulaDoDia
from .linha_widget import LinhaDoTempoWidget
from .moldura import Moldura
from .widgets import Anel, BotaoIcone, BotaoTexto, Cartao, Chave, Icone, RotuloCurto

VISTAS = ("hoje", "linha", "semana", "mes", "programas", "ajustes")
ROTULOS_DO_MENU = {
    "hoje": "Hoje",
    "linha": "Linha do tempo",
    "semana": "Semana",
    "mes": "Mês",
    "programas": "Programas",
    "ajustes": "Ajustes",
}
DIAS_CURTOS_DO_CALENDARIO = ("Dom", "Seg", "Ter", "Qua", "Qui", "Sex", "Sáb")
MESES_PARA_TRAS = 12
MODOS_DE_TEMA = (("Automático", "automatico"), ("Claro", "claro"), ("Escuro", "escuro"))
ALTURA_DA_BARRA = 40
LARGURA_DO_MENU = 176


def _nada(*_args: Any) -> None:
    return None


@dataclass
class EstadoPainel:
    situacoes: list[Situacao]
    faixas: list[Faixa]
    agora_frac: float
    dia_texto: str
    resumo: str
    alertas: list[str]
    tema: str
    vidro: bool
    inicia_com_windows: bool
    semana: list[Faixa] = field(default_factory=list)  # uma faixa por dia, do mais antigo ao de hoje
    mes: Callable[[int, int], list[list[DiaDoMes | None]]] | None = None  # (ano, mês) -> semanas
    hoje: date | None = None
    sync_pasta: str = ""  # vazio: sem sincronia
    sync_aparelhos: list[str] = field(default_factory=list)
    sync_erro: str = ""


@dataclass
class AcoesPainel:
    adicionar_aberto: Callable[[], None] = _nada
    adicionar_arquivo: Callable[[], None] = _nada
    alterar_limite: Callable[[str], None] = _nada
    remover: Callable[[str], None] = _nada
    mudar_tema: Callable[[str], None] = _nada
    mudar_vidro: Callable[[bool], None] = _nada
    mudar_inicio: Callable[[bool], None] = _nada
    mudar_sync: Callable[[bool], None] = _nada
    fechou: Callable[[], None] = _nada
    sair: Callable[[], None] = _nada


def _texto(rotulo: QLabel, texto: str) -> None:
    """Só mexe no rótulo quando o texto mudou (o painel é atualizado a cada segundo)."""
    if isinstance(rotulo, RotuloCurto):
        rotulo.definir(texto)
    elif rotulo.text() != texto:
        rotulo.setText(texto)


def _descricao_da_sincronia(estado: "EstadoPainel") -> str:
    if not estado.sync_pasta:
        return (
            "Soma o uso dos aparelhos no mesmo limite e junta as linhas do tempo. "
            "Use uma pasta do Google Drive (Meu Drive) igual nos dois computadores."
        )
    partes = [f"Pasta: {estado.sync_pasta}."]
    partes.append(
        f"Vendo: {', '.join(estado.sync_aparelhos)}." if estado.sync_aparelhos else "Nenhum outro aparelho apareceu ainda."
    )
    if estado.sync_erro:
        partes.append(f"Problema: {estado.sync_erro}")
    return " ".join(partes)


def _rotulo(texto: str, px: int, negrito: bool = False, curto: bool = False, quebra: bool = False) -> Any:
    rotulo: QLabel = RotuloCurto() if curto else QLabel()
    rotulo.setText(texto)
    rotulo.setFont(fonte(px, negrito))
    if quebra:
        rotulo.setWordWrap(True)
    if curto:
        rotulo.definir(texto)  # type: ignore[attr-defined]
    return rotulo


class _Conteudo(QFrame):
    """A área clara à direita do menu."""

    def __init__(self) -> None:
        super().__init__()
        self._paleta: Paleta = PEDRA
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def aplicar_paleta(self, paleta: Paleta) -> None:
        self._paleta = paleta
        self.update()

    def paintEvent(self, _evento: QPaintEvent) -> None:
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setBrush(qcor(self._paleta.conteudo))
        pintor.setPen(QPen(qcor(self._paleta.borda), 1))
        pintor.drawRoundedRect(QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5), 12, 12)


class _FaixaDeAlerta(QFrame):
    def __init__(self) -> None:
        super().__init__()
        self._paleta: Paleta = PEDRA
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def aplicar_paleta(self, paleta: Paleta) -> None:
        self._paleta = paleta
        self.update()

    def paintEvent(self, _evento: QPaintEvent) -> None:
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(qcor(self._paleta.alerta))
        pintor.drawRoundedRect(QRectF(self.rect()), 14, 14)


class CartaoPrograma(Cartao):
    """Um programa contado na vista Hoje: anel de uso do limite, nome, executáveis e estado."""

    def __init__(self, paleta: Paleta, animacoes: bool) -> None:
        super().__init__()
        self._cores = paleta
        self._situacao: Situacao | None = None
        self._papel_do_item = "jogo"  # nome da cor na paleta, para acompanhar a troca de tema
        caixa = QHBoxLayout(self)
        caixa.setContentsMargins(16, 14, 16, 14)
        caixa.setSpacing(14)
        self.anel = Anel()
        self.anel.setFixedSize(44, 44)
        self.anel.animacoes = animacoes
        caixa.addWidget(self.anel, 0, Qt.AlignmentFlag.AlignVCenter)
        coluna = QVBoxLayout()
        coluna.setSpacing(2)
        self.l_nome = _rotulo("", 14, negrito=True, curto=True)
        self.l_exes = _rotulo("", 12, curto=True)
        linha = QHBoxLayout()
        linha.setSpacing(10)
        self.l_uso = _rotulo("", 13)
        self.l_estado = _rotulo("", 13, negrito=True)
        linha.addWidget(self.l_uso)
        linha.addWidget(self.l_estado)
        linha.addStretch(1)
        coluna.addWidget(self.l_nome)
        coluna.addWidget(self.l_exes)
        coluna.addLayout(linha)
        caixa.addLayout(coluna, 1)

    def atualizar(self, situacao: Situacao, papel_do_item: str) -> None:
        self._situacao, self._papel_do_item = situacao, papel_do_item
        nome, exes, usado, limite, estado = linha_do_item(situacao)
        _texto(self.l_nome, nome)
        _texto(self.l_exes, exes)
        _texto(self.l_uso, f"{usado} de {limite}")
        _texto(self.l_estado, estado)
        limite_seg = situacao.item.limite_min * 60
        self.anel.definir(situacao.usado_seg / limite_seg if limite_seg else 1.0)
        self._pintar()

    def aplicar_paleta(self, paleta: Paleta, raio: int = 16) -> None:
        super().aplicar_paleta(paleta, raio)
        self._cores = paleta
        self._pintar()

    def _pintar(self) -> None:
        paleta = self._cores
        pintar_texto(self.l_nome, paleta.texto)
        pintar_texto(self.l_exes, paleta.suave)
        pintar_texto(self.l_uso, paleta.texto)
        situacao = self._situacao
        esgotado = bool(situacao and situacao.esgotado)
        self.anel.aplicar_paleta(paleta.trilha, paleta.alerta if esgotado else getattr(paleta, self._papel_do_item), 5)
        if esgotado:
            self.l_estado.setStyleSheet(
                f"color: {css(paleta.alerta_texto)}; background: {css(paleta.alerta)};"
                "border-radius: 9px; padding: 2px 10px;"
            )
        elif situacao is not None and situacao.aberto:
            pintar_texto(self.l_estado, paleta.acento_texto)
        else:
            pintar_texto(self.l_estado, paleta.suave)


class LinhaPrograma(Cartao):
    """Um programa na vista Programas: nome, executáveis, limite e os botões de alterar e remover."""

    def __init__(self, paleta: Paleta, acoes: AcoesPainel) -> None:
        super().__init__()
        self._acoes = acoes
        self.item_id = ""
        caixa = QHBoxLayout(self)
        caixa.setContentsMargins(16, 12, 12, 12)
        caixa.setSpacing(12)
        coluna = QVBoxLayout()
        coluna.setSpacing(2)
        self.l_nome = _rotulo("", 14, negrito=True, curto=True)
        self.l_exes = _rotulo("", 12, curto=True)
        coluna.addWidget(self.l_nome)
        coluna.addWidget(self.l_exes)
        caixa.addLayout(coluna, 1)
        limite = QVBoxLayout()
        limite.setSpacing(0)
        self.l_limite = _rotulo("", 15, negrito=True)
        self.l_limite_legenda = _rotulo("limite por dia", 12)
        self.l_limite.setAlignment(Qt.AlignmentFlag.AlignRight)
        self.l_limite_legenda.setAlignment(Qt.AlignmentFlag.AlignRight)
        limite.addWidget(self.l_limite)
        limite.addWidget(self.l_limite_legenda)
        caixa.addLayout(limite)
        self.b_limite = BotaoTexto("Alterar limite", "contorno")
        self.b_remover = BotaoTexto("Remover", "contorno")
        caixa.addWidget(self.b_limite)
        caixa.addWidget(self.b_remover)
        self.b_limite.clicked.connect(lambda: self._acoes.alterar_limite(self.item_id))
        self.b_remover.clicked.connect(lambda: self._acoes.remover(self.item_id))

    def atualizar(self, situacao: Situacao) -> None:
        self.item_id = situacao.item.id
        nome, exes, _usado, limite, _estado = linha_do_item(situacao)
        _texto(self.l_nome, nome)
        _texto(self.l_exes, exes)
        _texto(self.l_limite, limite)

    def aplicar_paleta(self, paleta: Paleta, raio: int = 16) -> None:
        super().aplicar_paleta(paleta, raio)
        pintar_texto(self.l_nome, paleta.texto)
        pintar_texto(self.l_exes, paleta.suave)
        pintar_texto(self.l_limite, paleta.texto)
        pintar_texto(self.l_limite_legenda, paleta.suave)
        self.b_limite.aplicar_paleta(paleta)
        self.b_remover.aplicar_paleta(paleta)


class Painel(Moldura):
    def __init__(self, paleta: Paleta, acoes: AcoesPainel) -> None:
        super().__init__(redimensionavel=True)
        self._acoes = acoes
        self._estado: EstadoPainel | None = None
        self._vista = "hoje"
        self._animacoes = True
        self._rotulos: list[tuple[QLabel, str]] = []
        self._botoes: list[Any] = []
        self._cartoes: list[Cartao] = []
        self._rolagens: list[QScrollArea] = []
        self.cartoes_programa: list[CartaoPrograma] = []
        self.linhas_programa: list[LinhaPrograma] = []
        self.menu: list[BotaoTexto] = []
        self.celulas_do_mes: list[CelulaDoDia] = []
        self._celulas: list[CelulaDoDia] = []
        self._mes_visivel: tuple[int, int] | None = None
        self.opcoes_tema: list[BotaoTexto] = []
        self.zona_de_arrasto = ALTURA_DA_BARRA
        self.setWindowTitle("Limitador de tempo")
        self.setMinimumSize(920, 620)
        self.resize(980, 680)
        self._construir()
        self.aplicar_paleta(paleta)
        self.mostrar_vista("hoje")

    # ---------- peças ----------

    def _rot(self, texto: str, px: int, papel: str, negrito: bool = False, curto: bool = False, quebra: bool = False) -> Any:
        rotulo = _rotulo(texto, px, negrito, curto, quebra)
        self._rotulos.append((rotulo, papel))
        return rotulo

    def _botao(self, texto: str, variante: str) -> BotaoTexto:
        botao = BotaoTexto(texto, variante)
        self._botoes.append(botao)
        return botao

    def _cartao(self) -> Cartao:
        cartao = Cartao()
        self._cartoes.append(cartao)
        return cartao

    def _pagina(self) -> tuple[QScrollArea, QVBoxLayout]:
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.Shape.NoFrame)
        rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        rolagem.viewport().setAutoFillBackground(False)
        interior = QWidget()
        interior.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        coluna = QVBoxLayout(interior)
        coluna.setContentsMargins(0, 0, 8, 0)
        coluna.setSpacing(16)
        rolagem.setWidget(interior)
        self._rolagens.append(rolagem)
        return rolagem, coluna

    def _cabecalho(self, titulo: str, subtitulo: str, botao: BotaoTexto | None) -> tuple[QHBoxLayout, QLabel]:
        linha = QHBoxLayout()
        coluna = QVBoxLayout()
        coluna.setSpacing(2)
        coluna.addWidget(self._rot(titulo, 26, "texto", negrito=True))
        legenda = self._rot(subtitulo, 13, "suave")
        coluna.addWidget(legenda)
        linha.addLayout(coluna, 1)
        if botao is not None:
            linha.addWidget(botao, 0, Qt.AlignmentFlag.AlignTop)
        return linha, legenda

    def _botoes_de_adicionar(self) -> list[BotaoTexto]:
        aberto = self._botao("Adicionar programa aberto", "cheio")
        arquivo = self._botao("Arquivo .exe", "contorno")
        aberto.clicked.connect(lambda: self._acoes.adicionar_aberto())
        arquivo.clicked.connect(lambda: self._acoes.adicionar_arquivo())
        return [aberto, arquivo]

    def _linha_de_ajuste(self, titulo: str, descricao: str, controle: QWidget) -> Cartao:
        cartao = self._cartao()
        caixa = QHBoxLayout(cartao)
        caixa.setContentsMargins(18, 14, 18, 14)
        caixa.setSpacing(16)
        textos = QVBoxLayout()
        textos.setSpacing(2)
        textos.addWidget(self._rot(titulo, 15, "texto", negrito=True))
        textos.addWidget(self._rot(descricao, 13, "suave", quebra=True))
        caixa.addLayout(textos, 1)
        caixa.addWidget(controle, 0, Qt.AlignmentFlag.AlignVCenter)
        return cartao

    # ---------- montagem ----------

    def _construir(self) -> None:
        raiz = QVBoxLayout(self)
        raiz.setContentsMargins(0, 0, 0, 0)
        raiz.setSpacing(0)
        raiz.addWidget(self._construir_barra())
        corpo = QHBoxLayout()
        corpo.setContentsMargins(8, 0, 8, 8)
        corpo.setSpacing(8)
        corpo.addWidget(self._construir_menu())
        self._conteudo = _Conteudo()
        caixa = QVBoxLayout(self._conteudo)
        caixa.setContentsMargins(24, 22, 16, 18)
        caixa.setSpacing(14)
        caixa.addWidget(self._construir_faixa_de_alerta())
        self._pilha = QStackedWidget()
        self._paginas: dict[str, QScrollArea] = {
            "hoje": self._construir_hoje(),
            "linha": self._construir_linha(),
            "semana": self._construir_semana(),
            "mes": self._construir_mes(),
            "programas": self._construir_programas(),
            "ajustes": self._construir_ajustes(),
        }
        for vista in VISTAS:
            self._pilha.addWidget(self._paginas[vista])
        caixa.addWidget(self._pilha, 1)
        corpo.addWidget(self._conteudo, 1)
        raiz.addLayout(corpo, 1)

    def _construir_barra(self) -> QWidget:
        barra = QWidget()
        barra.setFixedHeight(ALTURA_DA_BARRA)
        linha = QHBoxLayout(barra)
        linha.setContentsMargins(18, 0, 4, 0)
        linha.setSpacing(0)
        linha.addWidget(self._rot("Limitador de tempo", 13, "suave", negrito=True))
        linha.addStretch(1)
        self.b_minimizar = BotaoIcone("minimizar", "Minimizar", ALTURA_DA_BARRA, forma="solto")
        self.b_fechar = BotaoIcone("fechar", "Fechar o painel (o limitador continua rodando)", ALTURA_DA_BARRA, forma="solto")
        self._botoes += [self.b_minimizar, self.b_fechar]
        linha.addWidget(self.b_minimizar)
        linha.addWidget(self.b_fechar)
        self.b_minimizar.clicked.connect(lambda: self.showMinimized())
        self.b_fechar.clicked.connect(lambda: self.close())
        return barra

    def _construir_menu(self) -> QWidget:
        menu = QWidget()
        menu.setFixedWidth(LARGURA_DO_MENU)
        coluna = QVBoxLayout(menu)
        coluna.setContentsMargins(0, 4, 0, 0)
        coluna.setSpacing(4)
        self._grupo_do_menu = QButtonGroup(self)
        self._grupo_do_menu.setExclusive(True)
        for vista in VISTAS:
            botao = self._botao(ROTULOS_DO_MENU[vista], "menu")
            self._grupo_do_menu.addButton(botao)
            self._ligar_vista(botao, vista)
            coluna.addWidget(botao)
            self.menu.append(botao)
        coluna.addStretch(1)
        return menu

    def _ligar_vista(self, botao: BotaoTexto, vista: str) -> None:
        botao.clicked.connect(lambda: self.mostrar_vista(vista))

    def _construir_faixa_de_alerta(self) -> QWidget:
        self.faixa_alerta = _FaixaDeAlerta()
        linha = QHBoxLayout(self.faixa_alerta)
        linha.setContentsMargins(16, 12, 16, 12)
        linha.setSpacing(12)
        self._icone_alerta = Icone("aviso", 22)
        linha.addWidget(self._icone_alerta, 0, Qt.AlignmentFlag.AlignTop)
        self.l_alerta = self._rot("", 14, "alerta_texto", negrito=True, quebra=True)
        linha.addWidget(self.l_alerta, 1)
        self.faixa_alerta.hide()
        return self.faixa_alerta

    def _construir_hoje(self) -> QScrollArea:
        rolagem, coluna = self._pagina()
        self.b_so_linha = self._botao("Só a linha do tempo", "contorno")
        self.b_so_linha.clicked.connect(lambda: self.mostrar_vista("linha"))
        cabecalho, self.l_dia_hoje = self._cabecalho("Hoje", "", self.b_so_linha)
        coluna.addLayout(cabecalho)

        cartao = self._cartao()
        dentro = QVBoxLayout(cartao)
        dentro.setContentsMargins(18, 12, 18, 8)
        self.linha_compacta = LinhaDoTempoWidget(PEDRA, ampliada=False)
        dentro.addWidget(self.linha_compacta)
        coluna.addWidget(cartao)

        coluna.addWidget(self._rot("Programas contados", 16, "texto", negrito=True))
        self._grade = QGridLayout()
        self._grade.setSpacing(14)
        self._grade.setColumnStretch(0, 1)
        self._grade.setColumnStretch(1, 1)
        coluna.addLayout(self._grade)
        self.l_sem_programas = self._rot(
            "Nenhum programa contado ainda. Adicione um abaixo e ele passa a ter um limite por dia.", 13, "suave", quebra=True
        )
        coluna.addWidget(self.l_sem_programas)
        coluna.addStretch(1)

        rodape = QHBoxLayout()
        rodape.setSpacing(10)
        for botao in self._botoes_de_adicionar():
            rodape.addWidget(botao)
        rodape.addStretch(1)
        self.chave_inicio_hoje = Chave()
        self.chave_inicio_hoje.definir_dica("Iniciar com o Windows")
        self._botoes.append(self.chave_inicio_hoje)
        self.chave_inicio_hoje.clicked.connect(lambda marcada: self._acoes.mudar_inicio(marcada))
        rodape.addWidget(self.chave_inicio_hoje)
        rodape.addWidget(self._rot("Iniciar com o Windows", 13, "texto"))
        coluna.addLayout(rodape)
        return rolagem

    def _construir_linha(self) -> QScrollArea:
        rolagem, coluna = self._pagina()
        voltar = self._botao("Voltar para Hoje", "contorno")
        voltar.clicked.connect(lambda: self.mostrar_vista("hoje"))
        cabecalho, self.l_dia_linha = self._cabecalho("Linha do tempo", "", voltar)
        coluna.addLayout(cabecalho)
        cartao = self._cartao()
        dentro = QVBoxLayout(cartao)
        dentro.setContentsMargins(20, 16, 20, 12)
        self.linha_ampliada = LinhaDoTempoWidget(PEDRA, ampliada=True)
        dentro.addWidget(self.linha_ampliada)
        coluna.addWidget(cartao)
        self.l_resumo = self._rot("", 15, "texto", quebra=True)
        coluna.addWidget(self.l_resumo)
        coluna.addStretch(1)
        return rolagem

    def _construir_programas(self) -> QScrollArea:
        rolagem, coluna = self._pagina()
        cabecalho, _legenda = self._cabecalho("Programas", "Cada programa tem um contador e um limite por dia.", None)
        coluna.addLayout(cabecalho)
        self._lista = QVBoxLayout()
        self._lista.setSpacing(10)
        coluna.addLayout(self._lista)
        self.l_sem_programas_lista = self._rot("Nenhum programa contado ainda.", 13, "suave")
        coluna.addWidget(self.l_sem_programas_lista)
        coluna.addStretch(1)
        rodape = QHBoxLayout()
        rodape.setSpacing(10)
        for botao in self._botoes_de_adicionar():
            rodape.addWidget(botao)
        rodape.addStretch(1)
        coluna.addLayout(rodape)
        return rolagem

    def _construir_ajustes(self) -> QScrollArea:
        rolagem, coluna = self._pagina()
        cabecalho, _legenda = self._cabecalho("Ajustes", "Aparência e inicialização.", None)
        coluna.addLayout(cabecalho)

        segmentos = QWidget()
        linha = QHBoxLayout(segmentos)
        linha.setContentsMargins(0, 0, 0, 0)
        linha.setSpacing(6)
        self._grupo_do_tema = QButtonGroup(self)
        self._grupo_do_tema.setExclusive(True)
        for rotulo, modo in MODOS_DE_TEMA:
            botao = self._botao(rotulo, "segmento")
            self._grupo_do_tema.addButton(botao)
            botao.clicked.connect(self._escolher_tema(modo))
            linha.addWidget(botao)
            self.opcoes_tema.append(botao)
        coluna.addWidget(self._linha_de_ajuste("Tema", "Automático segue o tema claro ou escuro do Windows.", segmentos))

        self.chave_vidro = Chave()
        self.chave_vidro.definir_dica("Vidro translúcido")
        self.chave_vidro.clicked.connect(lambda marcada: self._acoes.mudar_vidro(marcada))
        coluna.addWidget(
            self._linha_de_ajuste(
                "Vidro translúcido",
                "Desfoca o que está atrás da janela. Se o Windows não oferecer o efeito, o painel fica em cor sólida.",
                self.chave_vidro,
            )
        )
        self.chave_inicio = Chave()
        self.chave_inicio.definir_dica("Iniciar com o Windows")
        self.chave_inicio.clicked.connect(lambda marcada: self._acoes.mudar_inicio(marcada))
        coluna.addWidget(
            self._linha_de_ajuste(
                "Iniciar com o Windows", "O limitador abre sozinho quando você liga o computador.", self.chave_inicio
            )
        )
        self.chave_sync = Chave()
        self.chave_sync.definir_dica("Sincronizar com outro aparelho")
        self.chave_sync.clicked.connect(lambda marcada: self._acoes.mudar_sync(marcada))
        cartao_sync = self._linha_de_ajuste(
            "Sincronizar com o notebook",
            "",
            self.chave_sync,
        )
        self.l_sync_descricao = cartao_sync.findChildren(QLabel)[-1]
        coluna.addWidget(cartao_sync)
        self.b_sair = self._botao("Sair", "contorno")
        self.b_sair.clicked.connect(lambda: self._acoes.sair())
        coluna.addWidget(
            self._linha_de_ajuste(
                "Sair do limitador",
                "Com o limitador fechado, o tempo não é contado. Para voltar, abra o atalho de novo.",
                self.b_sair,
            )
        )
        self._botoes += [self.chave_vidro, self.chave_inicio, self.chave_sync]
        coluna.addStretch(1)
        return rolagem

    def _escolher_tema(self, modo: str) -> Callable[[], None]:
        return lambda: self._acoes.mudar_tema(modo)

    # ---------- uso ----------

    def _construir_semana(self) -> QScrollArea:
        rolagem, coluna = self._pagina()
        cabecalho, self.l_dia_semana = self._cabecalho("Semana", "Os últimos 7 dias: quando o PC esteve ligado.", None)
        coluna.addLayout(cabecalho)
        cartao = self._cartao()
        dentro = QVBoxLayout(cartao)
        dentro.setContentsMargins(20, 16, 20, 12)
        self.linha_semana = LinhaDoTempoWidget(PEDRA, ampliada=True)
        self.linha_semana.agora_na_faixa = 6  # hoje é a última linha
        dentro.addWidget(self.linha_semana)
        coluna.addWidget(cartao)
        self.l_resumo_semana = self._rot("", 15, "texto", quebra=True)
        coluna.addWidget(self.l_resumo_semana)
        coluna.addStretch(1)
        return rolagem

    def _construir_mes(self) -> QScrollArea:
        rolagem, coluna = self._pagina()
        cabecalho, self.l_mes_legenda = self._cabecalho(
            "Mês", "Em cada dia: a hora em que a meta foi batida e o tempo de tela (PC ligado).", None
        )
        coluna.addLayout(cabecalho)
        navegacao = QHBoxLayout()
        navegacao.setSpacing(10)
        self.b_mes_anterior = self._botao("Mês anterior", "contorno")
        self.b_mes_seguinte = self._botao("Mês seguinte", "contorno")
        self.l_mes = self._rot("", 18, "texto", negrito=True)
        self.b_mes_anterior.clicked.connect(lambda: self._mudar_mes(-1))
        self.b_mes_seguinte.clicked.connect(lambda: self._mudar_mes(1))
        navegacao.addWidget(self.b_mes_anterior)
        navegacao.addWidget(self.l_mes, 1, Qt.AlignmentFlag.AlignCenter)
        navegacao.addWidget(self.b_mes_seguinte)
        coluna.addLayout(navegacao)
        grade = QGridLayout()
        grade.setSpacing(4)
        for coluna_do_dia, nome in enumerate(DIAS_CURTOS_DO_CALENDARIO):
            grade.addWidget(self._rot(nome, 12, "suave", negrito=True), 0, coluna_do_dia, Qt.AlignmentFlag.AlignHCenter)
            grade.setColumnStretch(coluna_do_dia, 1)
        for posicao in range(42):
            celula = CelulaDoDia()
            celula.hide()
            grade.addWidget(celula, 1 + posicao // 7, posicao % 7)
            self._celulas.append(celula)
        coluna.addLayout(grade)
        self.l_resumo_mes = self._rot("", 15, "texto", quebra=True)
        coluna.addWidget(self.l_resumo_mes)
        coluna.addStretch(1)
        return rolagem

    def _mudar_mes(self, passo: int) -> None:
        estado = self._estado
        if self._mes_visivel is None or estado is None or estado.hoje is None:
            return
        ano, mes = self._mes_visivel
        indice = ano * 12 + (mes - 1) + passo
        limite = estado.hoje.year * 12 + (estado.hoje.month - 1)
        if not limite - MESES_PARA_TRAS <= indice <= limite:
            return
        self._mes_visivel = (indice // 12, indice % 12 + 1)
        self._preencher("mes")

    def vista_atual(self) -> str:
        return self._vista

    def mostrar_vista(self, nome: str) -> None:
        if nome not in VISTAS:
            raise ValueError(f"Vista desconhecida: {nome!r}")
        self._vista = nome
        self._pilha.setCurrentWidget(self._paginas[nome])
        for botao, vista in zip(self.menu, VISTAS):
            botao.setChecked(vista == nome)
        self._preencher(nome)

    def atualizar(self, estado: EstadoPainel) -> None:
        self._estado = estado
        self._atualizar_alertas(estado.alertas)
        self._preencher(self._vista)

    def definir_animacoes(self, ligado: bool) -> None:
        self._animacoes = ligado
        for cartao in self.cartoes_programa:
            cartao.anel.animacoes = ligado

    def aplicar_paleta(self, paleta: Paleta) -> None:
        super().aplicar_paleta(paleta)
        for rotulo, papel in self._rotulos:
            pintar_texto(rotulo, getattr(paleta, papel))
        for botao in self._botoes:
            botao.aplicar_paleta(paleta)
        for cartao in self._cartoes:
            cartao.aplicar_paleta(paleta)
        for cartao in self.cartoes_programa:
            cartao.aplicar_paleta(paleta)
        for linha in self.linhas_programa:
            linha.aplicar_paleta(paleta)
        for celula in self._celulas:
            celula.aplicar_paleta(paleta)
        for linha_do_tempo in (self.linha_compacta, self.linha_ampliada, self.linha_semana):
            linha_do_tempo.aplicar_paleta(paleta)
        self._conteudo.aplicar_paleta(paleta)
        self.faixa_alerta.aplicar_paleta(paleta)
        self._icone_alerta.definir_cor(paleta.alerta_texto)
        for rolagem in self._rolagens:
            rolagem.setStyleSheet(qss_rolagem(paleta))

    def closeEvent(self, evento: QCloseEvent) -> None:
        # fechar só esconde: o limitador continua rodando e o painel reabre instantaneamente
        evento.ignore()
        if self.isVisible():
            self.hide()
            self._acoes.fechou()

    # ---------- preenchimento (só da vista visível) ----------

    def _atualizar_alertas(self, alertas: list[str]) -> None:
        _texto(self.l_alerta, "\n".join(alertas))
        self.faixa_alerta.setVisible(bool(alertas))

    def _preencher(self, vista: str) -> None:
        estado = self._estado
        if estado is None:
            return
        self._atualizar_alertas(estado.alertas)
        if vista == "hoje":
            _texto(self.l_dia_hoje, estado.dia_texto)
            self.linha_compacta.definir(estado.faixas, estado.agora_frac)
            self._sincronizar_cartoes(estado.situacoes)
            self.l_sem_programas.setVisible(not estado.situacoes)
            self.chave_inicio_hoje.setChecked(estado.inicia_com_windows)
        elif vista == "linha":
            _texto(self.l_dia_linha, estado.dia_texto)
            self.linha_ampliada.definir(estado.faixas, estado.agora_frac)
            _texto(self.l_resumo, estado.resumo)
        elif vista == "semana":
            self.linha_semana.definir(estado.semana, estado.agora_frac)
            dias_com_pc = [f for f in estado.semana if f.total_seg > 0]
            _texto(
                self.l_resumo_semana,
                f"PC ligado em {len(dias_com_pc)} de {len(estado.semana)} dias, "
                f"{formatar_duracao(sum(f.total_seg for f in estado.semana))} no total."
                if estado.semana
                else "Ainda não há dados dos últimos 7 dias.",
            )
        elif vista == "mes":
            self._preencher_mes(estado)
        elif vista == "programas":
            self._sincronizar_linhas(estado.situacoes)
            self.l_sem_programas_lista.setVisible(not estado.situacoes)
        else:
            for botao, (_rotulo_do_modo, modo) in zip(self.opcoes_tema, MODOS_DE_TEMA):
                botao.setChecked(modo == estado.tema)
            self.chave_vidro.setChecked(estado.vidro)
            self.chave_inicio.setChecked(estado.inicia_com_windows)
            self.chave_sync.setChecked(bool(estado.sync_pasta))
            _texto(self.l_sync_descricao, _descricao_da_sincronia(estado))

    def _preencher_mes(self, estado: EstadoPainel) -> None:
        if estado.mes is None or estado.hoje is None:
            self.celulas_do_mes = []
            for celula in self._celulas:
                celula.hide()
            _texto(self.l_mes, "")
            _texto(self.l_resumo_mes, "Ainda não há dados do mês.")
            return
        if self._mes_visivel is None:
            self._mes_visivel = (estado.hoje.year, estado.hoje.month)
        ano, mes = self._mes_visivel
        semanas = estado.mes(ano, mes)
        dias = [dia for semana in semanas for dia in semana]
        self.celulas_do_mes = self._celulas[: len(dias)]
        for posicao, celula in enumerate(self._celulas):
            if posicao < len(dias):
                celula.definir(dias[posicao])
                celula.show()
            else:
                celula.hide()
        _texto(self.l_mes, nome_do_mes(ano, mes))
        no_ultimo_mes = (ano, mes) == (estado.hoje.year, estado.hoje.month)
        self.b_mes_seguinte.setEnabled(not no_ultimo_mes)
        limite = estado.hoje.year * 12 + (estado.hoje.month - 1) - MESES_PARA_TRAS
        self.b_mes_anterior.setEnabled(ano * 12 + (mes - 1) > limite)
        com_dados = [d for d in dias if d is not None and not d.futuro and d.tela_seg > 0]
        batidas = sum(1 for d in dias if d is not None and d.meta_batida)
        if com_dados:
            media = sum(d.tela_seg for d in com_dados) // len(com_dados)
            texto = f"Meta batida em {batidas} {'dia' if batidas == 1 else 'dias'}. Tempo de tela médio: {formatar_duracao(media)} por dia."
        else:
            texto = "Sem dados neste mês."
        _texto(self.l_resumo_mes, texto)

    def _sincronizar_cartoes(self, situacoes: list[Situacao]) -> None:
        while len(self.cartoes_programa) > len(situacoes):
            self._descartar(self.cartoes_programa.pop())
        while len(self.cartoes_programa) < len(situacoes):
            cartao = CartaoPrograma(self._paleta, self._animacoes)
            cartao.aplicar_paleta(self._paleta)
            posicao = len(self.cartoes_programa)
            self._grade.addWidget(cartao, posicao // 2, posicao % 2)
            self.cartoes_programa.append(cartao)
        for posicao, (cartao, situacao) in enumerate(zip(self.cartoes_programa, situacoes)):
            cartao.atualizar(situacao, "jogo" if posicao == 0 else "outro")

    def _sincronizar_linhas(self, situacoes: list[Situacao]) -> None:
        while len(self.linhas_programa) > len(situacoes):
            self._descartar(self.linhas_programa.pop())
        while len(self.linhas_programa) < len(situacoes):
            linha = LinhaPrograma(self._paleta, self._acoes)
            linha.aplicar_paleta(self._paleta)
            self._lista.addWidget(linha)
            self.linhas_programa.append(linha)
        for linha, situacao in zip(self.linhas_programa, situacoes):
            linha.atualizar(situacao)

    @staticmethod
    def _descartar(widget: QWidget) -> None:
        widget.hide()
        widget.setParent(None)
        widget.deleteLater()
