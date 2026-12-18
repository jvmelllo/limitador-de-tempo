"""O limitador sem janelas (`Motor`) e a partida do programa (`main`)."""
import importlib
import os
import sys
import time
import traceback
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from . import programas
from .armazenamento import (
    carregar_config,
    carregar_estado,
    carregar_linha,
    salvar_config,
    salvar_estado,
    salvar_linha,
)
from .comandos import COMANDOS
from .contador import Exibicao, Resultado, avancar, decidir_exibicao, dia_logico
from .modelo import Item
from cronometro.tempo import Sessao

from .sincronia import Aparelho, escrever_aparelho, ler_outros
from .periodos import FAIXA_CRONOMETRO, FAIXA_PC
from .sistema import (
    SistemaWindows,
    comando_inicio,
    instancia_unica,
    nome_do_computador,
    permitir_primeiro_plano,
)
from .tema import MODOS

SALVAR_A_CADA_SEG = 15
TAMANHO_MAXIMO_DO_REGISTRO = 200_000
TITULO = "Limitador de Tempo"
NOME_DO_MUTEX = "LimitadorDeTempo"  # o mesmo da versão antiga, para as duas não rodarem juntas
NOME_DO_SOQUETE = "LimitadorDeTempo-instancia"
TENTATIVAS_DE_INSTANCIA = 3
ESPERA_ENTRE_TENTATIVAS_SEG = 0.5


class Motor:
    """O limitador sem as janelas."""

    def __init__(
        self,
        pasta: Path,
        sistema: Any,
        relogio: Callable[[], datetime] = datetime.now,
        monotonico: Callable[[], float] = time.monotonic,
        comando: str = "",
    ) -> None:
        self.pasta = pasta
        self.sistema = sistema
        self.comando = comando
        self._relogio = relogio
        self._monotonico = monotonico
        self.config, avisos_config = carregar_config(pasta)
        self.estado, avisos_estado = carregar_estado(pasta)
        if not self.config.dispositivo:
            self.config.dispositivo = nome_do_computador()
        self.linha, avisos_linha = carregar_linha(pasta, self.config.dispositivo)
        self.linha.podar(dia_logico(relogio()))
        self.mensagens = avisos_config + avisos_estado + avisos_linha
        salvar_config(pasta, self.config)
        self.fornecer_sessoes: Callable[[], list[Sessao]] = list  # a janela diz quais sessões do cronômetro mandar
        self.outros: list[Aparelho] = []
        self.sync_erro = ""
        self._sincronizar()
        self._anterior = monotonico()
        self._salvo_em = self._anterior

    def passo(self, cronometro_ativo: bool = False) -> tuple[Resultado, Exibicao]:
        agora = self._monotonico()
        delta = agora - self._anterior
        self._anterior = agora
        abertos = self.sistema.processos()
        hora = self._relogio()
        bloqueada = self.sistema.tela_bloqueada()
        resultado = avancar(self.estado, self.config.itens, abertos, hora, delta, bloqueada, self._externo(hora))
        self.linha.marcar(FAIXA_PC, hora)  # PC ligado conta mesmo com a tela bloqueada
        if cronometro_ativo:
            self.linha.marcar(FAIXA_CRONOMETRO, hora)
        if not bloqueada:
            for situacao in resultado.situacoes:
                if situacao.aberto:
                    self.linha.marcar(situacao.item.id, hora)
        if resultado.pre_avisos or agora - self._salvo_em >= SALVAR_A_CADA_SEG:
            salvar_estado(self.pasta, self.estado)
            salvar_linha(self.pasta, self.linha)
            self._sincronizar()
            self._salvo_em = agora
        return resultado, decidir_exibicao(resultado.situacoes, abertos)

    def _externo(self, hora: datetime) -> dict[str, float]:
        """Uso de hoje nos outros aparelhos, por programa."""
        dia = dia_logico(hora)
        soma: dict[str, float] = {}
        for outro in self.outros:
            if outro.dia == dia:
                for item_id, segundos in outro.usado.items():
                    soma[item_id] = soma.get(item_id, 0.0) + segundos
        return soma

    def _sincronizar(self) -> None:
        """Grava o arquivo deste aparelho e lê os dos outros. Falha de pasta ou de Drive só vira aviso."""
        if not self.config.pasta_sync:
            self.outros = []
            self.sync_erro = ""
            return
        pasta = Path(self.config.pasta_sync)
        try:
            escrever_aparelho(
                pasta, self.config.dispositivo, self.estado, self.linha, self._relogio(), self.fornecer_sessoes()
            )
            self.outros = ler_outros(pasta, self.config.dispositivo)
            self.sync_erro = ""
        except OSError as erro:
            self.sync_erro = str(erro)

    def definir_sync(self, pasta: str) -> None:
        """Liga a sincronia nessa pasta, ou desliga com texto vazio."""
        self.config.pasta_sync = pasta
        salvar_config(self.pasta, self.config)
        self._sincronizar()

    def adicionar(self, exe: str, destino_id: str | None = None) -> Item:
        item = programas.adicionar(self.config, exe, destino_id)
        salvar_config(self.pasta, self.config)
        return item

    def remover(self, item_id: str) -> None:
        programas.remover(self.config, item_id)
        salvar_config(self.pasta, self.config)

    def mudar_limite(self, item_id: str, minutos: int) -> None:
        for item in self.config.itens:
            if item.id == item_id:
                item.limite_min = minutos
        salvar_config(self.pasta, self.config)

    def definir_inicio(self, ativo: bool) -> None:
        self.sistema.inicio_automatico(ativo, self.comando)
        self.config.iniciar_com_windows = ativo
        salvar_config(self.pasta, self.config)

    def aplicar_inicio(self) -> None:
        """Regrava a inicialização a cada abertura, caso a pasta tenha mudado de lugar."""
        self.sistema.inicio_automatico(self.config.iniciar_com_windows, self.comando)

    def definir_tema(self, modo: str) -> None:
        if modo not in MODOS:
            raise ValueError(f"Tema desconhecido: {modo!r}")
        self.config.tema = modo
        salvar_config(self.pasta, self.config)

    def definir_vidro(self, ativo: bool) -> None:
        self.config.vidro = ativo
        salvar_config(self.pasta, self.config)

    def lembrar_janelinha(self, recolhida: bool, pos: tuple[int, int] | None) -> None:
        self.config.janelinha_recolhida = recolhida
        self.config.janelinha_pos = [pos[0], pos[1]] if pos else None
        salvar_config(self.pasta, self.config)

    def salvar(self) -> None:
        salvar_config(self.pasta, self.config)
        salvar_estado(self.pasta, self.estado)
        salvar_linha(self.pasta, self.linha)


def pasta_dados() -> Path:
    return Path(os.environ.get("APPDATA") or Path.home()) / "LimitadorDeTempo"


def comando_desta_instalacao() -> str:
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    lancador = Path(__file__).resolve().parent.parent / "iniciar.pyw"
    return comando_inicio(str(pythonw), str(lancador))


_ultimo_erro = ""


def registrar_erro(pasta: Path, erro: BaseException) -> None:
    """Anota o erro em erro.log, sem repetir o mesmo a cada segundo."""
    global _ultimo_erro
    texto = "".join(traceback.format_exception(erro))
    if texto == _ultimo_erro:
        return
    _ultimo_erro = texto
    try:
        pasta.mkdir(parents=True, exist_ok=True)
        arquivo = pasta / "erro.log"
        if arquivo.exists() and arquivo.stat().st_size > TAMANHO_MAXIMO_DO_REGISTRO:
            arquivo.unlink()
        with arquivo.open("a", encoding="utf-8") as saida:
            saida.write(f"--- {datetime.now():%Y-%m-%d %H:%M:%S}\n{texto}")
    except OSError:
        pass  # sem onde registrar; o programa continua


def qt_disponivel() -> bool:
    try:
        importlib.import_module("PySide6.QtWidgets")
    except ImportError:
        return False
    return True


def enviar_pedido(nome: str, comando: str) -> bool:
    """Pede à cópia já aberta que mostre `comando`. O Qt só é importado aqui, depois de `qt_disponivel`."""
    from .ui.instancia import enviar_pedido as enviar

    return enviar(nome, comando)


def _mensagem(titulo: str, texto: str, erro: bool = False) -> None:
    """Uma caixa de aviso que não depende do Qt (serve até quando o Qt não está instalado)."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, texto, titulo, 0x10 if erro else 0x40)
    else:
        print(f"{titulo}: {texto}", file=sys.stderr)


def comando_pedido(argv: list[str]) -> str:
    """O valor de `--mostrar` (`painel`, `cronometro` ou `pc`); vazio se faltar ou for desconhecido."""
    for posicao, argumento in enumerate(argv):
        if argumento == "--mostrar":
            valor = argv[posicao + 1] if posicao + 1 < len(argv) else ""
        elif argumento.startswith("--mostrar="):
            valor = argumento.partition("=")[2]
        else:
            continue
        return valor if valor in COMANDOS else ""
    return ""


def _rodar_qt(
    qt: Any, pasta: Path, sistema: Any, minimizado: bool, comando: str, executar: Callable[[], int]
) -> int:
    """Monta o aplicativo, mostra o que foi pedido e roda até sair. `executar` é o laço do Qt."""
    from .ui.aplicativo import Aplicativo, esquema_escuro_do_qt, monitores_do_qt

    aplicativo = Aplicativo(
        qt,
        pasta,
        sistema,
        lambda: esquema_escuro_do_qt(qt),
        lambda: monitores_do_qt(qt),
        minimizado=minimizado,
    )
    aplicativo.iniciar_servidor(NOME_DO_SOQUETE)
    aplicativo.iniciar()
    if comando:
        aplicativo.mostrar(comando)
    try:
        return executar()
    finally:
        aplicativo.fechar()


def _iniciar_qt(pasta: Path, minimizado: bool, comando: str) -> int:
    from PySide6.QtWidgets import QApplication

    from .ui import rede

    qt = QApplication.instance() or QApplication(sys.argv[:1])
    registrar = lambda erro: registrar_erro(pasta, erro)  # noqa: E731
    sys.excepthook = lambda tipo, erro, rastro: registrar(erro)
    rede.defeito_em_callback = registrar
    return _rodar_qt(qt, pasta, SistemaWindows(), minimizado, comando, qt.exec)  # type: ignore[attr-defined]


def _executar(pasta: Path, argv: list[str]) -> int:
    minimizado = "--minimizado" in argv
    comando = comando_pedido(argv)
    if not qt_disponivel():
        _mensagem(
            TITULO,
            "Falta instalar o componente de janelas (PySide6).\n"
            "Dê dois cliques em Instalar.bat, na pasta do limitador, e abra de novo.",
            erro=True,
        )
        return 1
    pedido = comando or ("" if minimizado else "painel")
    for tentativa in range(TENTATIVAS_DE_INSTANCIA):
        if pedido:
            permitir_primeiro_plano()
            if enviar_pedido(NOME_DO_SOQUETE, pedido):
                return 0  # a primeira cópia atendeu; esta pode sair
        if instancia_unica(NOME_DO_MUTEX):
            return _iniciar_qt(pasta, minimizado, pedido)
        if not pedido:
            return 0  # abertura com o Windows e já há uma cópia rodando: nada a fazer
        if tentativa < TENTATIVAS_DE_INSTANCIA - 1:
            time.sleep(ESPERA_ENTRE_TENTATIVAS_SEG)  # a primeira cópia pode ainda estar subindo
    _mensagem(
        TITULO,
        "O limitador já está aberto, mas não respondeu.\n"
        "Se você está trocando da versão antiga, feche o limitador antigo (Sair do limitador) e tente de novo.",
    )
    return 0


def main(argv: list[str]) -> int:
    pasta = pasta_dados()
    try:
        return _executar(pasta, argv)
    except Exception as erro:
        registrar_erro(pasta, erro)
        _mensagem(TITULO, f"O limitador não conseguiu abrir:\n{erro}\n\nDetalhes em {pasta / 'erro.log'}", erro=True)
        return 1
