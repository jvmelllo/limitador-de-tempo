"""O aplicativo único: liga a contagem (Motor), o cronômetro (Servico) e as janelas.

Um só processo, um só relógio de 1 segundo. A internet nunca roda aqui: tudo que pode demorar vai para
`rede.em_segundo_plano`, e o resultado volta na thread da interface. O painel só é criado na primeira vez
que alguém o pede, para o programa ocupar pouca memória enquanto fica ligado o dia inteiro.
"""
import subprocess
import time
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QWidget

from cronometro import config as config_cronometro
from cronometro.config import meta_do_dia
from cronometro.banco import estado_do_dia
from cronometro.controle import MINIMO_SEG, Cronometro
from cronometro.opcoes import ORIGEM_CALENDARIO, Opcao
from cronometro.posicao import MARGEM, Monitor, canto_superior_esquerdo, escolher_monitor, posicao_visivel
from cronometro.servico import META_MAXIMA_MIN, META_MINIMA_MIN, Servico
from cronometro.tempo import Sessao, formatar_duracao

from ..app import Motor, comando_desta_instalacao, registrar_erro
from ..contador import Resultado, dia_logico
from ..periodos import FAIXA_CRONOMETRO, FAIXA_PC
from ..resumo import (
    faixas_da_semana,
    faixas_dos_outros,
    faixas_do_dia,
    fracao_do_dia,
    frase_resumo,
    mes_calendario,
    pc_ligado,
    texto_do_dia,
)
from ..sincronia import SUBPASTA, detectar_drive
from ..tema import Paleta, escolher_paleta
from . import rede
from .avisos import Avisos
from .dialogos import DialogoAtividade, DialogoGravar, DialogoLimite, DialogoPrograma, _Dialogo
from .estilo import qss
from .instancia import Servidor
from .janelinha import AcoesJanelinha, EstadoJanelinha, Janelinha
from .painel import AcoesPainel, EstadoPainel, Painel

TITULO = "Limitador de Tempo"
INTERVALO_MS = 1000
ABERTURA_MS = 500  # as mensagens de abertura esperam as janelas aparecerem
PASSO_DA_META_MIN = 15

TEXTO_DE_CONFIGURACAO = (
    "Falta preencher o arquivo de configuração:\n{caminho}\n\n"
    "Campos: notion_chave (chave do Notion) e ical_url (link secreto da agenda).\n"
    "Enquanto isso, os registros ficam guardados neste PC.\n\n"
    "Abrir o arquivo agora no Bloco de Notas?\n"
    "(Depois de salvar, feche e abra o limitador de novo.)"
)
TEXTO_DE_SAIDA = "Com o limitador fechado, o tempo não é contado. Sair mesmo?"


# ---------- ajudas do Qt, trocáveis nos testes ----------


def esquema_escuro_do_qt(qt: QApplication) -> bool | None:
    """True se o Windows está no tema escuro, False no claro, None se o Qt não souber."""
    esquema = qt.styleHints().colorScheme()
    if esquema == Qt.ColorScheme.Dark:
        return True
    if esquema == Qt.ColorScheme.Light:
        return False
    return None


def monitores_do_qt(qt: QApplication) -> list[Monitor]:
    """As telas em pixels lógicos, que são os mesmos de `QWidget.move` (certo com a escala do Windows)."""
    principal = qt.primaryScreen()
    monitores: list[Monitor] = []
    for tela in qt.screens():
        g = tela.geometry()
        monitores.append((g.x(), g.y(), g.width(), g.height(), tela == principal))
    return monitores


def _caixa(icone: QMessageBox.Icon, texto: str, botoes: QMessageBox.StandardButton) -> QMessageBox:
    caixa = QMessageBox(icone, TITULO, texto, botoes)
    caixa.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)  # pode haver um jogo em tela cheia
    return caixa


def _perguntar_padrao(titulo: str, texto: str) -> bool:
    caixa = _caixa(
        QMessageBox.Icon.Question, texto, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
    )
    caixa.setWindowTitle(titulo)
    caixa.button(QMessageBox.StandardButton.Yes).setText("Sim")
    caixa.button(QMessageBox.StandardButton.No).setText("Não")
    return caixa.exec() == QMessageBox.StandardButton.Yes


def _avisar_padrao(texto: str) -> None:
    _caixa(QMessageBox.Icon.Warning, texto, QMessageBox.StandardButton.Ok).exec()


def _escolher_arquivo_padrao() -> str:
    caminho, _filtro = QFileDialog.getOpenFileName(None, "Escolha o programa", "", "Programas (*.exe)")
    return caminho


def _escolher_pasta_padrao() -> str:
    return QFileDialog.getExistingDirectory(None, "Escolha a pasta do Google Drive (Meu Drive)")


def _detectar_drive_padrao() -> str:
    return detectar_drive(lambda caminho: Path(caminho).is_dir(), str(Path.home()))


def _abrir_no_bloco_de_notas(caminho: Path) -> None:
    subprocess.Popen(["notepad.exe", str(caminho)])


class Aplicativo:
    def __init__(
        self,
        qt: QApplication,
        pasta: Path,
        sistema: Any,
        esquema_escuro: Callable[[], bool | None],
        monitores: Callable[[], list[Monitor]],
        relogio: Callable[[], datetime] = datetime.now,
        *,
        monotonico: Callable[[], float] = time.monotonic,
        minimizado: bool = False,
        servico: Servico | None = None,
        fabricar_painel: Callable[[Paleta, AcoesPainel], Painel] = Painel,
        perguntar: Callable[[str, str], bool] = _perguntar_padrao,
        avisar: Callable[[str], None] = _avisar_padrao,
        escolher_arquivo: Callable[[], str] = _escolher_arquivo_padrao,
        escolher_pasta: Callable[[], str] = _escolher_pasta_padrao,
        detectar_drive: Callable[[], str] = _detectar_drive_padrao,
        abrir_arquivo: Callable[[Path], None] = _abrir_no_bloco_de_notas,
        encerrar: Callable[[], None] | None = None,
        comando: str | None = None,
    ) -> None:
        self.qt = qt
        self.pasta = pasta
        self.sistema = sistema
        self.minimizado = minimizado
        self._esquema_escuro = esquema_escuro
        self._monitores = monitores
        self._relogio = relogio
        self._fabricar_painel = fabricar_painel
        self.perguntar = perguntar
        self.avisar = avisar
        self._escolher_arquivo = escolher_arquivo
        self._escolher_pasta = escolher_pasta
        self._detectar_drive = detectar_drive
        self._abrir_arquivo = abrir_arquivo
        self._encerrar = encerrar if encerrar is not None else qt.quit
        self._fechado = False

        qt.setQuitOnLastWindowClosed(False)  # o limitador continua rodando sem janela aberta
        self.motor = Motor(
            pasta,
            sistema,
            relogio=relogio,
            monotonico=monotonico,
            comando=comando if comando is not None else comando_desta_instalacao(),
        )
        self.servico = servico if servico is not None else Servico(pasta, relogio=relogio)
        self.motor.fornecer_sessoes = lambda: list(self._sessoes_de_hoje())
        self.controle = Cronometro(relogio)
        self.alertas: list[str] = list(self.motor.mensagens) + list(self.servico.avisos)
        try:
            self.motor.aplicar_inicio()
        except OSError as erro:
            registrar_erro(pasta, erro)
            self.alertas.append("Não consegui configurar a abertura junto com o Windows.")

        self._atividade = ""  # o que a pessoa escolheu ao dar play
        self._evento = ""  # título do evento da agenda, quando foi essa a escolha
        self._resultado: Resultado | None = None
        self._sessoes: list[Sessao] = []
        self._sessoes_dia: date | None = None
        self.dialogo: _Dialogo | None = None
        self.painel: Painel | None = None
        self._servidor: Servidor | None = None
        self._animacoes = self._animacoes_do_windows()

        self.paleta = escolher_paleta(self.motor.config.tema, esquema_escuro())
        qt.setStyleSheet(qss(self.paleta))
        self.avisos = Avisos(sistema, self.paleta, lambda: self._animacoes)
        self.janelinha = Janelinha(
            self.paleta,
            AcoesJanelinha(
                play_pausa=self._play_pausa,
                parar=self._parar,
                fechar=self._fechar_janelinha,
                meta_mais=lambda: self._mudar_meta(PASSO_DA_META_MIN),
                meta_menos=lambda: self._mudar_meta(-PASSO_DA_META_MIN),
                abrir_painel=lambda: self.mostrar("painel"),
                recolheu=self._recolheu,
                moveu=self._moveu,
            ),
            recolhida=self.motor.config.janelinha_recolhida,
        )
        self.janelinha.definir_animacoes(self._animacoes)
        self.janelinha.definir_vidro(self.motor.config.vidro)
        self._posicionar_janelinha()
        self.janelinha.atualizar(self._estado_janelinha())
        self.janelinha.show()

        self._relogio_de_ciclos = QTimer()
        self._relogio_de_ciclos.setInterval(INTERVALO_MS)
        self._relogio_de_ciclos.timeout.connect(self.ciclo)
        self._abertura = QTimer()  # as mensagens de abertura; parar o programa antes disso as cancela
        self._abertura.setSingleShot(True)
        self._abertura.timeout.connect(self.avisos_de_abertura)
        try:
            qt.styleHints().colorSchemeChanged.connect(lambda _esquema: self.aplicar_tema())
        except AttributeError:  # Qt sem o sinal: o tema muda só ao reabrir
            pass

    # ---------- partida e fim ----------

    def iniciar(self) -> None:
        """Primeiro ciclo, relógio de 1 s, mensagens de abertura e reenvio do que ficou pendente."""
        self.ciclo()
        self._relogio_de_ciclos.start()
        self._abertura.start(ABERTURA_MS)
        if self.servico.cfg.notion_chave:
            rede.em_segundo_plano(self.servico.enviar_pendentes, lambda _enviados: None, self._erro_de_rede)

    def avisos_de_abertura(self) -> None:
        if self._fechado:
            return
        for mensagem in self.alertas:
            self.avisar(mensagem)
        if self.servico.falta_configurar() and not self.minimizado:  # ao ligar o PC não incomoda
            caminho = self.servico.caminho_da_configuracao
            if self.perguntar("Cronômetro", TEXTO_DE_CONFIGURACAO.format(caminho=caminho)):
                try:
                    self._abrir_arquivo(caminho)
                except OSError as erro:
                    registrar_erro(self.pasta, erro)

    def iniciar_servidor(self, nome: str) -> bool:
        """Passa a atender pedidos de outras execuções (atalhos). False se o nome já tem dono."""
        servidor = Servidor(nome)
        servidor.pedido.connect(self.mostrar)
        if not servidor.iniciar():
            return False
        self._servidor = servidor
        return True

    def fechar(self) -> None:
        if self._fechado:
            return
        self._fechado = True
        self._relogio_de_ciclos.stop()
        self._abertura.stop()
        if self.dialogo is not None:
            self.dialogo.blockSignals(True)  # fechar o programa não é uma resposta do diálogo
            self.dialogo.close()
            self.dialogo.deleteLater()
            self.dialogo = None
        if self._servidor is not None:
            self._servidor.fechar()
        self.motor.salvar()
        self.avisos.fechar()
        for janela in (self.painel, self.janelinha):
            if janela is not None:
                janela.hide()
                janela.deleteLater()
        self.qt.setStyleSheet("")

    # ---------- ciclo de 1 segundo ----------

    def ciclo(self) -> None:
        """Um segundo de vida: conta, avisa e atualiza o que está na tela. Um erro nunca para a contagem."""
        try:
            resultado, exibicao = self.motor.passo(cronometro_ativo=self.controle.em_andamento())
            self._resultado = resultado
            self.avisos.atualizar(exibicao)
            self.avisos.pre_avisos(resultado.pre_avisos)
        except Exception as erro:
            registrar_erro(self.pasta, erro)
        try:
            self._atualizar_janelas()
        except Exception as erro:
            registrar_erro(self.pasta, erro)

    def _atualizar_janelas(self) -> None:
        if self.janelinha.isVisible():
            self.janelinha.atualizar(self._estado_janelinha())
        if self.painel is not None and self.painel.isVisible():
            self.painel.atualizar(self._estado_painel())

    def _erro_de_rede(self, erro: BaseException) -> None:
        registrar_erro(self.pasta, erro)

    # ---------- o que aparece nas janelas ----------

    def _sessoes_de_hoje(self) -> list[Sessao]:
        hoje = self._relogio().date()
        if self._sessoes_dia != hoje:
            self._sessoes = self.servico.sessoes_do_dia(hoje)
            self._sessoes_dia = hoje
        return self._sessoes

    def _sessoes_do_dia_em_todos_os_aparelhos(self) -> list[Sessao]:
        hoje = self._relogio().date()
        dos_outros = [s for o in self.motor.outros for s in o.sessoes if s.inicio.date() == hoje]
        return self._sessoes_de_hoje() + dos_outros

    def _estado_janelinha(self) -> EstadoJanelinha:
        agora = self._relogio()
        andamento = self.controle.decorrido_seg()
        if self.controle.em_andamento():
            estado = "Contando"
        elif self.controle.iniciado():
            estado = "Pausado"
        else:
            estado = "Parado"
        dia = estado_do_dia(self._sessoes_do_dia_em_todos_os_aparelhos(), self.servico.cfg, agora.date(), andamento)
        pc_total, pc_desde = pc_ligado(self.motor.linha, dia_logico(agora))
        return EstadoJanelinha(andamento, self._atividade, estado, dia, pc_total, pc_desde)

    def _estado_painel(self) -> EstadoPainel:
        agora = self._relogio()
        dia = dia_logico(agora)
        agora_logico = date.fromisoformat(dia)
        itens = self.motor.config.itens
        linha = self.motor.linha
        todas = linha.unir([o.linha for o in self.motor.outros])
        programas_seg = sum(linha.total_seg(dia, item.id) for item in itens)
        return EstadoPainel(
            situacoes=self._resultado.situacoes if self._resultado else [],
            faixas=faixas_do_dia(linha, dia, itens, self.paleta)
            + faixas_dos_outros([(o.nome, o.linha) for o in self.motor.outros], dia, self.paleta),
            agora_frac=fracao_do_dia(agora),
            dia_texto=texto_do_dia(agora),
            resumo=frase_resumo(
                linha.total_seg(dia, FAIXA_PC), linha.total_seg(dia, FAIXA_CRONOMETRO), programas_seg
            ),
            alertas=list(self.alertas),
            tema=self.motor.config.tema,
            vidro=self.motor.config.vidro,
            inicia_com_windows=self.motor.config.iniciar_com_windows,
            semana=faixas_da_semana(todas, agora_logico, self.paleta),
            mes=lambda ano, mes: mes_calendario(
                todas, ano, mes, lambda d: meta_do_dia(self.servico.cfg, d), agora_logico
            ),
            hoje=agora_logico,
            sync_pasta=self.motor.config.pasta_sync,
            sync_aparelhos=[o.nome for o in self.motor.outros],
            sync_erro=self.motor.sync_erro,
        )

    def _atualizar_janelinha(self) -> None:
        if self.janelinha.isVisible():
            self.janelinha.atualizar(self._estado_janelinha())

    def _atualizar_painel(self) -> None:
        if self.painel is not None:
            self.painel.atualizar(self._estado_painel())

    # ---------- mostrar janelas ----------

    def mostrar(self, comando: str) -> None:
        """`painel`, `cronometro` ou `pc` (os atalhos e a segunda abertura pedem isso)."""
        if comando == "painel":
            painel = self._painel()
            painel.atualizar(self._estado_painel())
            self._trazer(painel)
        elif comando in ("cronometro", "pc"):
            if self.janelinha.esta_recolhida():
                self.janelinha.recolher(False)
            self.janelinha.atualizar(self._estado_janelinha())
            self._trazer(self.janelinha)

    @staticmethod
    def _trazer(janela: QWidget) -> None:
        janela.show()
        janela.raise_()
        janela.activateWindow()

    def _painel(self) -> Painel:
        if self.painel is None:
            painel = self._fabricar_painel(self.paleta, self._acoes_do_painel())
            painel.definir_animacoes(self._animacoes)
            painel.definir_vidro(self.motor.config.vidro)
            self.painel = painel
        return self.painel

    def _esconder_janelinha(self) -> None:
        self.janelinha.hide()

    # ---------- tema ----------

    def _animacoes_do_windows(self) -> bool:
        consulta = getattr(self.sistema, "animacoes_ligadas", None)
        return bool(consulta()) if consulta is not None else True

    def aplicar_tema(self) -> None:
        """Escolhe de novo a paleta (tema + esquema do Windows) e aplica em todas as janelas."""
        nova = escolher_paleta(self.motor.config.tema, self._esquema_escuro())
        if nova is self.paleta:
            return
        self.paleta = nova
        self.qt.setStyleSheet(qss(nova))
        self._animacoes = self._animacoes_do_windows()
        for janela in (self.janelinha, self.painel):
            if janela is not None:
                janela.aplicar_paleta(nova)
                janela.definir_vidro(self.motor.config.vidro)  # o vidro escurece ou clareia junto
                janela.definir_animacoes(self._animacoes)
        self.avisos.aplicar_paleta(nova)
        if self.dialogo is not None:
            self.dialogo.aplicar_paleta(nova)
        self._atualizar_painel()

    # ---------- janelinha: posição e lembranças ----------

    def _posicionar_janelinha(self) -> None:
        tamanho = (self.janelinha.sizeHint().width(), self.janelinha.sizeHint().height())
        monitores = self._monitores()
        salva = self.motor.config.janelinha_pos
        if salva:
            x, y = posicao_visivel((salva[0], salva[1]), tamanho, monitores)
        elif monitores:
            x, y = canto_superior_esquerdo(escolher_monitor(monitores))
        else:
            x, y = MARGEM, MARGEM
        self.janelinha.posicionar(x, y)

    def _posicao_salva(self) -> tuple[int, int] | None:
        pos = self.motor.config.janelinha_pos
        return (pos[0], pos[1]) if pos else None

    def _recolheu(self, recolhida: bool) -> None:
        self.motor.lembrar_janelinha(recolhida, self._posicao_salva())

    def _moveu(self, x: int, y: int) -> None:
        self.motor.lembrar_janelinha(self.janelinha.esta_recolhida(), (x, y))

    # ---------- diálogos ----------

    def _abrir_dialogo(self, dialogo: _Dialogo, ao_fechar: Callable[[], None]) -> bool:
        """Mostra um diálogo por vez. `ao_fechar` roda quando a pessoa responde (ou cancela)."""
        if self.dialogo is not None:
            self.dialogo.raise_()
            dialogo.deleteLater()
            return False
        self.dialogo = dialogo

        def terminou(_codigo: int) -> None:
            if self.dialogo is dialogo:
                self.dialogo = None
            try:
                ao_fechar()
            finally:
                dialogo.deleteLater()

        dialogo.finished.connect(terminou)
        self._trazer(dialogo)
        return True

    # ---------- cronômetro ----------

    def _play_pausa(self) -> None:
        if self.controle.em_andamento():
            self.controle.pausar()
        elif self.controle.iniciado():
            self.controle.play()
        else:
            self._perguntar_atividade()
            return
        self._atualizar_janelinha()

    def _perguntar_atividade(self) -> None:
        dialogo = DialogoAtividade(self.paleta)

        def iniciar() -> None:
            if dialogo.result() != DialogoAtividade.DialogCode.Accepted:
                return
            escolha = dialogo.escolha()
            self._evento = escolha.titulo if escolha and escolha.origem == ORIGEM_CALENDARIO else ""
            self._atividade = escolha.titulo if escolha else ""
            self.controle.play()  # a contagem começa já, sem esperar internet nenhuma
            self._atualizar_janelinha()

        if not self._abrir_dialogo(dialogo, iniciar):
            return
        rede.em_segundo_plano(
            self.servico.opcoes_hoje,
            lambda opcoes: self._opcoes_chegaram(dialogo, opcoes),
            lambda erro: self._opcoes_falharam(dialogo, erro),
        )

    def _opcoes_chegaram(self, dialogo: DialogoAtividade, opcoes: list[Opcao]) -> None:
        if self.dialogo is dialogo:  # se já fechou, não há mais para quem mostrar
            dialogo.receber(opcoes)

    def _opcoes_falharam(self, dialogo: DialogoAtividade, erro: BaseException) -> None:
        registrar_erro(self.pasta, erro)
        if self.dialogo is dialogo:
            dialogo.mostrar_falha("sem conexão ou serviço fora do ar")

    def _zerar(self) -> None:
        self.controle.parar("")
        self._atividade = ""
        self._evento = ""

    def _parar(self, depois: Callable[[], None] | None = None) -> None:
        """Encerra a sessão: pergunta a atividade e grava. `depois` roda se ela terminou (gravada ou descartada)."""
        if self.dialogo is not None:
            return
        estava_contando = self.controle.em_andamento()
        self.controle.pausar()
        total = self.controle.decorrido_seg()
        if total < MINIMO_SEG:
            self._zerar()
            self._atualizar_janelinha()
            if depois:
                depois()
            return
        dialogo = DialogoGravar(self.paleta, total, self.servico.atividades_sugeridas(), self._atividade)

        def respondeu() -> None:
            acao, nome = dialogo.resultado()
            if acao == "gravar":
                sessao = self.controle.parar(nome, self._evento)
                self._atividade = ""
                self._evento = ""
                if sessao is not None:
                    self._guardar(sessao)
            elif acao == "descartar":
                self._zerar()
            else:  # continuar: tudo como estava
                if estava_contando:
                    self.controle.play()
                self._atualizar_janelinha()
                return
            self._atualizar_janelinha()
            if depois:
                depois()

        self._abrir_dialogo(dialogo, respondeu)

    def _guardar(self, sessao: Sessao) -> None:
        """Conta a sessão no banco de horas agora e a guarda (disco e Notion) em segundo plano."""
        hoje = self._sessoes_de_hoje()  # carrega antes de gravar, para não contar a mesma sessão duas vezes
        if sessao.inicio.date() == self._sessoes_dia:
            hoje.append(sessao)
        rede.em_segundo_plano(
            lambda: self.servico.gravar(sessao),
            lambda _nada: None,
            lambda erro: self._falhou_ao_guardar(sessao, erro),
        )

    def _falhou_ao_guardar(self, sessao: Sessao, erro: BaseException) -> None:
        registrar_erro(self.pasta, erro)
        tempo = formatar_duracao(sessao.duracao_seg())
        self.avisar(f"Não consegui guardar o registro de {sessao.atividade} ({tempo}). Detalhes em erro.log.")

    def _fechar_janelinha(self) -> None:
        """Com tempo na sessão, pergunta antes (gravar, descartar ou continuar); sem tempo, só esconde."""
        self._parar(depois=self._esconder_janelinha)

    def _mudar_meta(self, passo_min: int) -> None:
        hoje = self._relogio().date()
        atual = config_cronometro.meta_do_dia(self.servico.cfg, hoje)
        nova = max(META_MINIMA_MIN, min(META_MAXIMA_MIN, atual + passo_min))
        if nova != atual:
            try:
                self.servico.mudar_meta(hoje, nova)
            except OSError as erro:
                registrar_erro(self.pasta, erro)
        self._atualizar_janelinha()

    # ---------- painel: ações ----------

    def _acoes_do_painel(self) -> AcoesPainel:
        return AcoesPainel(
            adicionar_aberto=self._adicionar_aberto,
            adicionar_arquivo=self._adicionar_arquivo,
            alterar_limite=self._alterar_limite,
            remover=self._remover,
            mudar_tema=self._mudar_tema,
            mudar_vidro=self._mudar_vidro,
            mudar_inicio=self._mudar_inicio,
            mudar_sync=self._mudar_sync,
            sair=self._sair,
        )

    def _adicionar_aberto(self) -> None:
        try:
            abertos = self.sistema.programas_abertos()
        except OSError as erro:
            self.avisar(f"Não consegui listar os programas: {erro}")
            return
        if not abertos:
            self.avisar("Nenhum programa com janela aberta.")
            return
        self._escolher_programa([(exe, f"{exe}   |   {titulo[:60]}") for exe, titulo in abertos])

    def _adicionar_arquivo(self) -> None:
        caminho = self._escolher_arquivo()
        if caminho:
            self._escolher_programa([(caminho, caminho)])

    def _escolher_programa(self, programas: list[tuple[str, str]]) -> None:
        destinos: list[tuple[str, str | None]] = [("Novo contador (tempo próprio)", None)]
        destinos += [(f"Dividir o tempo com {item.nome}", item.id) for item in self.motor.config.itens]

        def adicionar(exe: str, destino: str | None) -> str | None:
            """Valida de verdade: tenta adicionar e, se a regra recusar, devolve o motivo ao diálogo."""
            try:
                self.motor.adicionar(exe, destino)
            except ValueError as erro:
                return str(erro)
            return None

        self._abrir_dialogo(DialogoPrograma(self.paleta, programas, destinos, adicionar), self.ciclo)

    def _item(self, item_id: str) -> Any:
        return next((item for item in self.motor.config.itens if item.id == item_id), None)

    def _alterar_limite(self, item_id: str) -> None:
        item = self._item(item_id)
        if item is None:
            return
        dialogo = DialogoLimite(self.paleta, item.nome, item.limite_min)

        def salvou() -> None:
            minutos = dialogo.minutos()
            if minutos is not None:
                self.motor.mudar_limite(item_id, minutos)
                self.ciclo()

        self._abrir_dialogo(dialogo, salvou)

    def _remover(self, item_id: str) -> None:
        item = self._item(item_id)
        if item is not None and self.perguntar(TITULO, f"Remover o contador de {item.nome}?"):
            self.motor.remover(item_id)
            self.ciclo()

    def _mudar_tema(self, modo: str) -> None:
        try:
            self.motor.definir_tema(modo)
        except ValueError:
            return
        self.aplicar_tema()
        self._atualizar_painel()  # a opção marcada acompanha, mesmo quando a paleta não mudou

    def _mudar_vidro(self, ativo: bool) -> None:
        self.motor.definir_vidro(ativo)
        for janela in (self.janelinha, self.painel):
            if janela is not None:
                janela.definir_vidro(ativo)
        self._atualizar_painel()

    def _mudar_inicio(self, ativo: bool) -> None:
        try:
            self.motor.definir_inicio(ativo)
        except OSError as erro:
            self.avisar(f"Não consegui alterar a inicialização: {erro}")
        self._atualizar_painel()  # a chave volta ao valor verdadeiro

    def _mudar_sync(self, ativo: bool) -> None:
        if not ativo:
            self.motor.definir_sync("")
        else:
            base = self._detectar_drive() or self._escolher_pasta()
            if base:
                destino = Path(base)
                if destino.name != SUBPASTA:
                    destino = destino / SUBPASTA
                try:
                    destino.mkdir(parents=True, exist_ok=True)
                except OSError as erro:
                    self.avisar(f"Não consegui criar a pasta de sincronia: {erro}")
                else:
                    self.motor.definir_sync(str(destino))
        self._atualizar_painel()  # a chave volta ao valor verdadeiro

    def _sair(self) -> None:
        # com tempo no cronômetro, primeiro pergunta a atividade; "continuar" cancela a saída
        self._parar(depois=self._confirmar_saida)

    def _confirmar_saida(self) -> None:
        if self.perguntar(TITULO, TEXTO_DE_SAIDA):
            self._encerrar()
