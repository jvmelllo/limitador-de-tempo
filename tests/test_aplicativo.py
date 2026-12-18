import itertools
import json
import os
import tempfile
import threading
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from tests.ajuda_qt import esperar, qapp, renderizar  # primeiro: pula tudo se não houver PySide6

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from cronometro import config as config_cronometro
from cronometro.opcoes import Opcao
from cronometro.posicao import posicao_visivel
from cronometro.servico import Servico
from cronometro.tempo import Sessao
from limitador import app as modulo_app
from limitador.armazenamento import carregar_config
from limitador.contador import dia_logico
from limitador.periodos import FAIXA_CRONOMETRO, FAIXA_PC
from limitador.tema import PEDRA, SALVIA
from limitador.ui import instancia
from limitador.ui.aplicativo import Aplicativo, monitores_do_qt
from limitador.ui.dialogos import DialogoAtividade, DialogoGravar, DialogoLimite, DialogoPrograma
from limitador.ui.estilo import qss
from limitador.ui.painel import Painel
from limitador.ui.widgets import BotaoTexto

HOJE = "2026-12-16"
MONITORES = [(0, 0, 1920, 1080, True), (1920, 0, 1920, 1080, False)]
_nomes = itertools.count()


class SistemaFalso:
    def __init__(self):
        self.abertos = set()
        self.bloqueado = False
        self.inicio = []
        self.falhar_processos = False
        self.falhar_inicio = False
        self.programas = [("Discord.exe", "Discord"), ("chrome.exe", "YouTube")]
        self.erro_nos_programas = None
        self.bipes = 0
        self.topos = []
        self.animacoes = True

    def processos(self):
        if self.falhar_processos:
            raise RuntimeError("falha em processos")
        return set(self.abertos)

    def tela_bloqueada(self):
        return self.bloqueado

    def inicio_automatico(self, ativo, comando):
        if self.falhar_inicio:
            raise OSError("registro recusado")
        self.inicio.append((ativo, comando))

    def animacoes_ligadas(self):
        return self.animacoes

    def programas_abertos(self):
        if self.erro_nos_programas:
            raise self.erro_nos_programas
        return list(self.programas)

    def bipe(self):
        self.bipes += 1

    def topo(self, hwnd):
        self.topos.append(hwnd)


OPCOES = [
    Opcao("Google Data Analytics", "19:00–20:00  Google Data Analytics", "calendario"),
    Opcao("Inglês", "20:00  Inglês  ·  Planejamento", "notion"),
]


class ServicoDeTeste(Servico):
    """O serviço de verdade, mas com as partes lentas (internet) sob controle do teste."""

    def __init__(self, pasta, relogio):
        super().__init__(pasta, relogio=relogio)
        self.opcoes_prontas = list(OPCOES)
        self.trava_das_opcoes = threading.Event()
        self.trava_do_gravar = threading.Event()
        self.trava_das_opcoes.set()
        self.trava_do_gravar.set()
        self.gravadas = []
        self.pedidos_de_opcoes = 0
        self.falha_ao_gravar: Exception | None = None

    def opcoes_hoje(self):
        self.pedidos_de_opcoes += 1
        self.trava_das_opcoes.wait(5)
        self._opcoes = list(self.opcoes_prontas)
        return self._opcoes

    def gravar(self, sessao):
        self.trava_do_gravar.wait(5)
        if self.falha_ao_gravar:
            raise self.falha_ao_gravar
        super().gravar(sessao)
        self.gravadas.append(sessao)


class ComApp(unittest.TestCase):
    def setUp(self):
        qapp()
        modulo_app._ultimo_erro = ""  # o log não repete erro igual; cada teste começa do zero
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)
        self.agora = datetime(2026, 12, 16, 15, 0, 0)
        self.mono = 1000.0
        self.sistema = SistemaFalso()
        self.escuro = False
        self.paineis_fabricados = 0
        self.perguntas = []
        self.responder_sim = True
        self.avisos_na_tela = []
        self.arquivos_abertos = []
        self.arquivo_escolhido = ""
        self.pasta_escolhida = ""
        self.drive = ""
        self.encerrou = 0
        self.apps = []
        self.addCleanup(self._fechar_tudo)

    def _fechar_tudo(self):
        for app in self.apps:
            app.fechar()
            app.servico.trava_das_opcoes.set()
            app.servico.trava_do_gravar.set()

    def relogio(self):
        return self.agora

    def monotonico(self):
        return self.mono

    def criar(self, minimizado=False, monitores=None):
        def fabricar_painel(paleta, acoes):
            self.paineis_fabricados += 1
            return Painel(paleta, acoes)

        def perguntar(titulo, texto):
            self.perguntas.append((titulo, texto))
            return self.responder_sim

        servico = ServicoDeTeste(self.pasta, self.relogio)
        app = Aplicativo(
            qapp(),
            self.pasta,
            self.sistema,
            lambda: self.escuro,
            lambda: MONITORES if monitores is None else monitores,
            self.relogio,
            monotonico=self.monotonico,
            minimizado=minimizado,
            servico=servico,
            fabricar_painel=fabricar_painel,
            perguntar=perguntar,
            avisar=self.avisos_na_tela.append,
            escolher_arquivo=lambda: self.arquivo_escolhido,
            escolher_pasta=lambda: self.pasta_escolhida,
            detectar_drive=lambda: self.drive,
            abrir_arquivo=self.arquivos_abertos.append,
            encerrar=lambda: setattr(self, "encerrou", self.encerrou + 1),
            comando="cmd-de-teste",
        )
        self.apps.append(app)
        return app

    def ciclo(self, app, vezes=1):
        for _ in range(vezes):
            self.agora += timedelta(seconds=1)
            self.mono += 1
            app.ciclo()

    def passar(self, segundos):
        """Anda no relógio sem passar pelo ciclo (o cronômetro conta pelo relógio)."""
        self.agora += timedelta(seconds=segundos)
        self.mono += segundos

    def botao(self, janela, texto):
        achados = [b for b in janela.findChildren(BotaoTexto) if b.text() == texto and b.isVisible()]
        self.assertEqual(len(achados), 1, f"botão {texto!r}: {len(achados)} visíveis")
        return achados[0]

    def clicar(self, botao):
        QTest.mouseClick(botao, Qt.MouseButton.LeftButton)

    def log(self):
        arquivo = self.pasta / "erro.log"
        return arquivo.read_text(encoding="utf-8") if arquivo.exists() else ""


class Ciclos(ComApp):
    def test_tres_ciclos_atualizam_a_janelinha_e_o_pc_ligado_cresce_um_segundo_por_ciclo(self):
        app = self.criar()
        app.controle.play()
        dia = dia_logico(self.agora)
        totais = []
        for _ in range(3):
            self.ciclo(app)
            totais.append(app.motor.linha.total_seg(dia, FAIXA_PC))
        self.assertEqual([totais[1] - totais[0], totais[2] - totais[1]], [1, 1])
        self.assertEqual(app.janelinha.l_tempo.text(), "00:00:03")
        self.assertEqual(app.janelinha.l_estado.text(), "Contando")
        self.assertEqual(app.motor.linha.total_seg(dia, FAIXA_CRONOMETRO), totais[2])

    def test_a_linha_do_tempo_vai_para_o_arquivo_ao_fechar(self):
        app = self.criar()
        self.ciclo(app, 3)
        app.fechar()
        texto = (self.pasta / "linha.json").read_text(encoding="utf-8")
        self.assertIn(FAIXA_PC, texto)
        self.assertIn(HOJE, texto)

    def test_erro_em_processos_vai_para_o_log_e_o_ciclo_seguinte_funciona(self):
        app = self.criar()
        self.ciclo(app)
        dia = dia_logico(self.agora)
        antes = app.motor.linha.total_seg(dia, FAIXA_PC)
        self.sistema.falhar_processos = True
        self.ciclo(app)
        self.assertIn("falha em processos", self.log())
        self.sistema.falhar_processos = False
        self.ciclo(app, 2)
        self.assertGreater(app.motor.linha.total_seg(dia, FAIXA_PC), antes)

    def test_a_janelinha_continua_atualizando_mesmo_com_o_motor_falhando(self):
        app = self.criar()
        app.controle.play()
        self.sistema.falhar_processos = True
        self.ciclo(app, 2)
        self.assertEqual(app.janelinha.l_tempo.text(), "00:00:02")

    def test_o_painel_so_e_atualizado_quando_visivel(self):
        app = self.criar()
        app.mostrar("painel")
        atualizacoes = []
        original = app.painel.atualizar
        app.painel.atualizar = lambda estado: (atualizacoes.append(1), original(estado))
        self.ciclo(app, 2)
        self.assertEqual(len(atualizacoes), 2)
        app.painel.hide()
        self.ciclo(app, 2)
        self.assertEqual(len(atualizacoes), 2)

    def test_dia_novo_recarrega_as_sessoes_do_banco_de_horas(self):
        app = self.criar()
        app.servico.historico.adicionar(Sessao("Antes", datetime(2026, 12, 16, 9, 0), 1800.0))
        app._sessoes_dia = None  # força a releitura do arquivo
        self.ciclo(app)
        self.assertEqual(app.janelinha.l_feito.text(), "0h30")
        self.agora = datetime(2026, 12, 17, 9, 0, 0)
        self.ciclo(app)
        self.assertEqual(app.janelinha.l_feito.text(), "0h00")


class Abertura(ComApp):
    def test_o_painel_so_e_criado_na_primeira_vez_e_reaparece_sem_criar_outro(self):
        app = self.criar()
        self.assertIsNone(app.painel)
        self.assertEqual(self.paineis_fabricados, 0)
        app.mostrar("painel")
        self.assertEqual(self.paineis_fabricados, 1)
        self.assertTrue(app.painel.isVisible())
        app.painel.close()  # fechar só esconde
        self.assertFalse(app.painel.isVisible())
        app.mostrar("painel")
        self.assertEqual(self.paineis_fabricados, 1)
        self.assertTrue(app.painel.isVisible())

    def test_o_botao_da_janelinha_abre_o_painel(self):
        app = self.criar()
        self.assertIsNone(app.painel)
        app.janelinha.b_painel.click()
        self.assertIsNotNone(app.painel)
        self.assertTrue(app.painel.isVisible())

    def test_o_painel_recebe_a_semana_e_o_mes_com_a_meta_do_dia(self):
        app = self.criar()
        estado = app._estado_painel()
        self.assertEqual(len(estado.semana), 7)
        self.assertEqual(estado.semana[-1].nome, "Qua 16")
        self.assertEqual(estado.hoje, self.agora.date())
        semanas = estado.mes(2026, 12)
        achatado = [d for semana in semanas for d in semana if d is not None]
        self.assertEqual(len(achatado), 31)
        self.assertTrue(next(d for d in achatado if d.dia.day == 16).hoje)

    def test_cronometro_e_pc_mostram_a_janelinha_expandida(self):
        app = self.criar()
        app.janelinha.recolher(True)
        app.janelinha.hide()
        app.mostrar("cronometro")
        self.assertTrue(app.janelinha.isVisible())
        self.assertFalse(app.janelinha.esta_recolhida())
        app.janelinha.recolher(True)
        app.janelinha.hide()
        app.mostrar("pc")
        self.assertTrue(app.janelinha.isVisible())
        self.assertFalse(app.janelinha.esta_recolhida())
        self.assertIsNone(app.painel)  # pedir a janelinha não cria o painel

    def test_comando_desconhecido_e_ignorado(self):
        app = self.criar()
        app.mostrar("apagar")
        self.assertIsNone(app.painel)

    def test_minimizado_nao_cria_o_painel_e_mostra_a_janelinha_no_estado_lembrado(self):
        app = self.criar()
        app.janelinha.recolher(True)
        app.fechar()
        app2 = self.criar(minimizado=True)
        self.assertIsNone(app2.painel)
        self.assertTrue(app2.janelinha.isVisible())
        self.assertTrue(app2.janelinha.esta_recolhida())

    def test_comeca_expandida_quando_nunca_foi_recolhida(self):
        app = self.criar()
        self.assertTrue(app.janelinha.isVisible())
        self.assertFalse(app.janelinha.esta_recolhida())

    def test_recolher_e_expandir_ficam_lembrados(self):
        app = self.criar()
        app.janelinha.b_recolher.click()
        recarregada, _ = carregar_config(self.pasta)
        self.assertTrue(recarregada.janelinha_recolhida)
        app.janelinha.b_expandir.click()
        recarregada, _ = carregar_config(self.pasta)
        self.assertFalse(recarregada.janelinha_recolhida)

    def test_mostrar_a_janelinha_ja_expandida_nao_regrava_a_configuracao(self):
        app = self.criar()
        chamadas = []
        original = app.motor.lembrar_janelinha
        app.motor.lembrar_janelinha = lambda *a: (chamadas.append(a), original(*a))
        app.mostrar("pc")
        self.assertEqual(chamadas, [])

    def test_o_aplicativo_nao_encerra_ao_fechar_a_ultima_janela(self):
        self.criar()
        self.assertFalse(qapp().quitOnLastWindowClosed())

    def test_mostra_as_mensagens_de_abertura_e_as_deixa_no_alerta_do_painel(self):
        (self.pasta / "config.json").write_text("{ não é json", encoding="utf-8")
        app = self.criar()
        app.avisos_de_abertura()
        self.assertEqual(len(self.avisos_na_tela), 1)
        self.assertIn("danificad", self.avisos_na_tela[0].lower())
        app.mostrar("painel")
        self.assertTrue(app.painel.faixa_alerta.isVisible())

    def test_falha_ao_configurar_a_abertura_com_o_windows_vira_alerta_e_nao_derruba(self):
        self.sistema.falhar_inicio = True
        app = self.criar()
        self.assertTrue(any("abertura junto com o Windows" in a for a in app.alertas))

    def test_a_configuracao_do_windows_e_regravada_a_cada_abertura(self):
        self.criar()
        self.assertEqual(self.sistema.inicio, [(True, "cmd-de-teste")])

    def test_primeira_execucao_sem_chave_oferece_abrir_a_configuracao(self):
        app = self.criar()
        app.avisos_de_abertura()
        self.assertEqual(len(self.perguntas), 1)
        self.assertIn(str(self.pasta / config_cronometro.ARQUIVO), self.perguntas[0][1])
        self.assertEqual(self.arquivos_abertos, [self.pasta / config_cronometro.ARQUIVO])

    def test_dizer_nao_nao_abre_o_arquivo(self):
        self.responder_sim = False
        app = self.criar()
        app.avisos_de_abertura()
        self.assertEqual(self.arquivos_abertos, [])

    def test_iniciando_com_o_windows_nao_pergunta_nada(self):
        app = self.criar(minimizado=True)
        app.avisos_de_abertura()
        self.assertEqual(self.perguntas, [])

    def test_com_a_chave_preenchida_nao_pergunta(self):
        cfg = config_cronometro.Config(notion_chave="secret_x")
        config_cronometro.salvar(self.pasta, cfg)
        app = self.criar()
        app.avisos_de_abertura()
        self.assertEqual(self.perguntas, [])

    def test_animacoes_desligadas_no_windows_desligam_as_dos_aneis(self):
        self.sistema.animacoes = False
        app = self.criar()
        self.assertFalse(app.janelinha.anel_cronometro.animacoes)
        app.mostrar("painel")
        app.painel.mostrar_vista("hoje")
        self.assertFalse(app.painel._animacoes)


class Posicao(ComApp):
    def test_sem_posicao_salva_vai_para_o_canto_do_monitor_secundario(self):
        app = self.criar()
        self.assertEqual((app.janelinha.x(), app.janelinha.y()), (1920 + 12, 12))

    def test_com_um_monitor_so_usa_ele(self):
        app = self.criar(monitores=[(0, 0, 1920, 1080, True)])
        self.assertEqual((app.janelinha.x(), app.janelinha.y()), (12, 12))

    def test_posicao_salva_fora_de_qualquer_monitor_traz_a_janela_de_volta(self):
        app = self.criar()
        app.motor.lembrar_janelinha(False, (9000, 9000))
        app.fechar()
        app2 = self.criar()
        tamanho = (app2.janelinha.sizeHint().width(), app2.janelinha.sizeHint().height())
        esperado = posicao_visivel((9000, 9000), tamanho, MONITORES)
        self.assertEqual((app2.janelinha.x(), app2.janelinha.y()), esperado)

    def test_posicao_salva_dentro_da_tela_e_respeitada(self):
        app = self.criar()
        app.motor.lembrar_janelinha(False, (2300, 200))
        app.fechar()
        app2 = self.criar()
        self.assertEqual((app2.janelinha.x(), app2.janelinha.y()), (2300, 200))

    def test_arrastar_a_janelinha_grava_a_nova_posicao(self):
        app = self.criar()
        app.janelinha._acoes.moveu(2500, 300)
        recarregada, _ = carregar_config(self.pasta)
        self.assertEqual(recarregada.janelinha_pos, [2500, 300])

    def test_monitores_do_qt_listam_as_telas_em_pixels_logicos(self):
        monitores = monitores_do_qt(qapp())
        self.assertGreaterEqual(len(monitores), 1)
        self.assertEqual(sum(1 for m in monitores if m[4]), 1)  # um só principal
        self.assertTrue(all(m[2] > 0 and m[3] > 0 for m in monitores))


class Tema(ComApp):
    def avisos_do_app(self, app):
        return (app.avisos.faixa, app.avisos.previo, app.avisos.centro)

    def test_esquema_escuro_com_tema_automatico_usa_salvia_em_todas_as_janelas(self):
        self.escuro = True
        app = self.criar()
        app.mostrar("painel")
        self.assertIs(app.janelinha.paleta, SALVIA)
        self.assertIs(app.painel.paleta, SALVIA)
        self.assertEqual(app.avisos.faixa.cor_do_fundo, SALVIA.alerta)
        self.assertEqual(qapp().styleSheet(), qss(SALVIA))

    def test_mudar_o_esquema_e_aplicar_o_tema_troca_para_pedra(self):
        self.escuro = True
        app = self.criar()
        app.mostrar("painel")
        self.escuro = False
        app.aplicar_tema()
        self.assertIs(app.janelinha.paleta, PEDRA)
        self.assertIs(app.painel.paleta, PEDRA)
        self.assertEqual(app.avisos.faixa.cor_do_fundo, PEDRA.alerta)
        self.assertEqual(qapp().styleSheet(), qss(PEDRA))

    def test_mudar_o_tema_nos_ajustes_persiste_e_vale_mesmo_com_o_windows_claro(self):
        app = self.criar()
        app.mostrar("painel")
        app.painel.mostrar_vista("ajustes")
        self.clicar(self.botao(app.painel, "Escuro"))
        self.assertIs(app.janelinha.paleta, SALVIA)
        self.assertIs(app.painel.paleta, SALVIA)
        recarregada, _ = carregar_config(self.pasta)
        self.assertEqual(recarregada.tema, "escuro")
        self.assertEqual([b.text() for b in app.painel.opcoes_tema if b.isChecked()], ["Escuro"])

    def test_dialogo_aberto_recebe_a_nova_paleta(self):
        app = self.criar()
        app.mostrar("painel")
        app.painel._acoes.alterar_limite("lol")
        self.assertIsInstance(app.dialogo, DialogoLimite)
        self.assertEqual(app.dialogo.styleSheet(), qss(PEDRA))
        self.escuro = True
        app.aplicar_tema()
        self.assertEqual(app.dialogo.styleSheet(), qss(SALVIA))

    def test_vidro_e_reaplicado_ao_trocar_de_tema_e_ao_ligar_e_desligar(self):
        app = self.criar()
        chamadas = []
        original = app.janelinha.definir_vidro
        app.janelinha.definir_vidro = lambda ativo: (chamadas.append(ativo), original(ativo))[1]
        self.escuro = True
        app.aplicar_tema()
        self.assertEqual(chamadas, [True])
        app.mostrar("painel")
        app.painel.mostrar_vista("ajustes")
        self.clicar(app.painel.chave_vidro)
        self.assertEqual(chamadas, [True, False])
        recarregada, _ = carregar_config(self.pasta)
        self.assertFalse(recarregada.vidro)

    def test_aplicar_o_tema_sem_mudanca_nao_refaz_nada(self):
        app = self.criar()
        chamadas = []
        original = app.janelinha.aplicar_paleta
        app.janelinha.aplicar_paleta = lambda p: (chamadas.append(p), original(p))
        app.aplicar_tema()
        self.assertEqual(chamadas, [])

    def test_o_estilo_do_aplicativo_nao_muda_a_aparencia_das_janelas(self):
        from tests.ajuda_qt import _imagem

        app = self.criar()
        app.mostrar("painel")
        app.painel.definir_animacoes(False)
        app.janelinha.definir_animacoes(False)
        for janela in (app.janelinha, app.painel):
            qapp().setStyleSheet("")
            sem = _imagem(janela)
            qapp().setStyleSheet(qss(app.paleta))
            com = _imagem(janela)
            self.assertEqual(sem, com, type(janela).__name__)


class Play(ComApp):
    def test_play_abre_o_dialogo_e_iniciar_sem_escolher_ja_inicia_com_a_internet_dormindo(self):
        app = self.criar()
        app.servico.trava_das_opcoes.clear()  # a internet vai "dormir" até o teste liberar
        self.clicar(app.janelinha.b_play)
        self.assertIsInstance(app.dialogo, DialogoAtividade)
        self.assertTrue(app.dialogo.l_mensagem.isVisible())
        self.clicar(self.botao(app.dialogo, "Iniciar"))
        self.assertIsNone(app.dialogo)
        self.assertTrue(app.controle.em_andamento())
        self.assertEqual(app.janelinha.l_estado.text(), "Contando")
        self.assertEqual(app.janelinha.l_atividade.text(), "Sem atividade escolhida")
        app.servico.trava_das_opcoes.set()  # as opções chegam depois, com o diálogo já fechado
        self.assertTrue(esperar(lambda: app.servico.pedidos_de_opcoes == 1))
        esperar(lambda: False, 150)
        self.assertEqual(self.log(), "")  # ninguém reclamou de o diálogo já ter fechado

    def test_as_opcoes_chegam_depois_e_so_preenchem_a_lista(self):
        app = self.criar()
        app.servico.trava_das_opcoes.clear()
        self.clicar(app.janelinha.b_play)
        dialogo = app.dialogo
        self.assertEqual(dialogo.lista.count(), 1)
        app.servico.trava_das_opcoes.set()
        self.assertTrue(esperar(lambda: dialogo.lista.count() == 3))
        self.assertFalse(app.controle.iniciado())  # receber opções não inicia nada
        dialogo.lista.setCurrentRow(1)
        self.clicar(self.botao(dialogo, "Iniciar"))
        self.assertTrue(app.controle.em_andamento())
        self.assertEqual(app.janelinha.l_atividade.text(), "Google Data Analytics")

    def test_cancelar_o_dialogo_nao_inicia(self):
        app = self.criar()
        self.clicar(app.janelinha.b_play)
        self.clicar(self.botao(app.dialogo, "Cancelar"))
        self.assertFalse(app.controle.iniciado())
        self.assertIsNone(app.dialogo)

    def test_falha_ao_buscar_mostra_o_aviso_no_dialogo_e_iniciar_continua_valendo(self):
        app = self.criar()

        def estoura():
            raise RuntimeError("sem internet")

        app.servico.opcoes_hoje = estoura
        self.clicar(app.janelinha.b_play)
        dialogo = app.dialogo
        self.assertTrue(esperar(lambda: dialogo.l_aviso.isVisible()))
        self.assertIn("sem internet", self.log())
        self.assertNotIn("sem internet", dialogo.l_aviso.text())  # a tela não repete o texto bruto do erro
        self.clicar(self.botao(dialogo, "Iniciar"))
        self.assertTrue(app.controle.em_andamento())

    def test_play_de_novo_pausa_e_outro_play_retoma_sem_perguntar(self):
        app = self.criar()
        self.clicar(app.janelinha.b_play)
        self.clicar(self.botao(app.dialogo, "Iniciar"))
        self.assertTrue(esperar(lambda: app.servico.pedidos_de_opcoes == 1))
        self.passar(10)
        self.clicar(app.janelinha.b_play)  # agora é "pausar"
        self.assertFalse(app.controle.em_andamento())
        self.assertTrue(app.controle.iniciado())
        self.assertEqual(app.janelinha.l_estado.text(), "Pausado")
        self.clicar(app.janelinha.b_play)
        self.assertIsNone(app.dialogo)
        self.assertTrue(app.controle.em_andamento())
        self.assertEqual(app.servico.pedidos_de_opcoes, 1)  # nenhuma busca nova

    def test_o_evento_da_agenda_vai_para_a_sessao_e_a_sugestao_para_o_gravar(self):
        app = self.criar()
        self.clicar(app.janelinha.b_play)
        dialogo = app.dialogo
        self.assertTrue(esperar(lambda: dialogo.lista.count() == 3))
        dialogo.lista.setCurrentRow(1)
        self.clicar(self.botao(dialogo, "Iniciar"))
        self.passar(120)
        self.clicar(app.janelinha.b_parar)
        self.assertIsInstance(app.dialogo, DialogoGravar)
        self.assertEqual(app.dialogo.campo.text(), "Google Data Analytics")
        self.clicar(self.botao(app.dialogo, "Gravar"))
        self.assertTrue(esperar(lambda: app.servico.gravadas))
        sessao = app.servico.gravadas[0]
        self.assertEqual((sessao.atividade, sessao.evento), ("Google Data Analytics", "Google Data Analytics"))

    def test_item_do_notion_nao_vira_evento_da_agenda(self):
        app = self.criar()
        self.clicar(app.janelinha.b_play)
        dialogo = app.dialogo
        self.assertTrue(esperar(lambda: dialogo.lista.count() == 3))
        dialogo.lista.setCurrentRow(2)
        self.clicar(self.botao(dialogo, "Iniciar"))
        self.passar(60)
        self.clicar(app.janelinha.b_parar)
        self.clicar(self.botao(app.dialogo, "Gravar"))
        self.assertTrue(esperar(lambda: app.servico.gravadas))
        self.assertEqual(app.servico.gravadas[0].evento, "")
        self.assertEqual(app.servico.gravadas[0].atividade, "Inglês")


class Meta(ComApp):
    def minutos(self, app):
        return app.servico.cfg.metas_min.get(HOJE)

    def test_mais_e_menos_mudam_de_15_em_15_e_atualizam_o_banco_na_hora(self):
        app = self.criar()
        self.clicar(app.janelinha.b_mais)
        self.assertEqual(self.minutos(app), 195)
        self.assertEqual(app.janelinha.l_meta_dia.text(), "3h15")
        self.clicar(app.janelinha.b_menos)
        self.clicar(app.janelinha.b_menos)
        self.assertEqual(self.minutos(app), 165)
        self.assertEqual(app.janelinha.l_meta_dia.text(), "2h45")
        recarregada, _ = config_cronometro.carregar(self.pasta)
        self.assertEqual(recarregada.metas_min[HOJE], 165)

    def test_limites_de_1_e_1440(self):
        app = self.criar()
        app.servico.mudar_meta(self.agora.date(), 10)
        self.clicar(app.janelinha.b_menos)
        self.assertEqual(self.minutos(app), 1)
        self.clicar(app.janelinha.b_menos)
        self.assertEqual(self.minutos(app), 1)
        app.servico.mudar_meta(self.agora.date(), 1435)
        self.clicar(app.janelinha.b_mais)
        self.assertEqual(self.minutos(app), 1440)
        self.clicar(app.janelinha.b_mais)
        self.assertEqual(self.minutos(app), 1440)

    def test_a_meta_e_so_de_hoje(self):
        app = self.criar()
        self.clicar(app.janelinha.b_mais)
        self.agora = datetime(2026, 12, 17, 9, 0, 0)
        self.ciclo(app)
        self.assertEqual(app.janelinha.l_meta_dia.text(), "3h00")


class Gravar(ComApp):
    def com_tempo(self, app, segundos=90):
        app.controle.play()
        self.passar(segundos)

    def test_fechar_com_tempo_pergunta_e_gravar_nao_espera_a_internet(self):
        app = self.criar()
        self.com_tempo(app)
        app.servico.trava_do_gravar.clear()  # o envio ao Notion vai "demorar"
        self.clicar(app.janelinha.b_fechar)
        self.assertIsInstance(app.dialogo, DialogoGravar)
        app.dialogo.campo.setText("Curso online")
        self.clicar(self.botao(app.dialogo, "Gravar"))
        self.assertIsNone(app.dialogo)  # fechou na hora
        self.assertFalse(app.janelinha.isVisible())  # e a janelinha saiu, sem esperar a rede
        self.assertFalse(app.controle.iniciado())
        self.assertEqual(app.servico.gravadas, [])
        # o banco já conta a sessão, antes mesmo do disco confirmar
        self.assertEqual(len(app._sessoes_de_hoje()), 1)
        app.servico.trava_do_gravar.set()
        self.assertTrue(esperar(lambda: app.servico.gravadas))
        self.assertEqual(app.servico.gravadas[0].atividade, "Curso online")
        self.assertEqual(app.servico.gravadas[0].duracao_seg(), 90.0)

    def test_fechar_sem_tempo_so_esconde(self):
        app = self.criar()
        self.clicar(app.janelinha.b_fechar)
        self.assertIsNone(app.dialogo)
        self.assertFalse(app.janelinha.isVisible())

    def test_fechar_com_menos_de_um_segundo_descarta_e_esconde(self):
        app = self.criar()
        app.controle.play()
        self.clicar(app.janelinha.b_fechar)
        self.assertIsNone(app.dialogo)
        self.assertFalse(app.janelinha.isVisible())
        self.assertFalse(app.controle.iniciado())

    def test_descartar_nao_grava_e_esconde(self):
        app = self.criar()
        self.com_tempo(app)
        self.clicar(app.janelinha.b_fechar)
        self.clicar(self.botao(app.dialogo, "Descartar"))
        self.assertFalse(app.janelinha.isVisible())
        self.assertFalse(app.controle.iniciado())
        esperar(lambda: False, 100)
        self.assertEqual(app.servico.gravadas, [])

    def test_continuar_mantem_a_janelinha_e_a_contagem(self):
        app = self.criar()
        self.com_tempo(app)
        self.clicar(app.janelinha.b_fechar)
        self.clicar(self.botao(app.dialogo, "Continuar"))
        self.assertTrue(app.janelinha.isVisible())
        self.assertTrue(app.controle.em_andamento())

    def test_continuar_depois_de_pausado_continua_pausado(self):
        app = self.criar()
        self.com_tempo(app)
        app.controle.pausar()
        self.clicar(app.janelinha.b_parar)
        self.clicar(self.botao(app.dialogo, "Continuar"))
        self.assertFalse(app.controle.em_andamento())
        self.assertTrue(app.controle.iniciado())

    def test_parar_com_tempo_grava_e_deixa_a_janelinha_aberta_e_zerada(self):
        app = self.criar()
        self.com_tempo(app, 600)
        self.clicar(app.janelinha.b_parar)
        app.dialogo.campo.setText("Inglês")
        self.clicar(self.botao(app.dialogo, "Gravar"))
        self.assertTrue(app.janelinha.isVisible())
        self.assertFalse(app.controle.iniciado())
        self.assertEqual(app.janelinha.l_estado.text(), "Parado")
        self.assertEqual(app.janelinha.l_feito.text(), "0h10")  # a sessão gravada conta no banco
        self.assertTrue(esperar(lambda: app.servico.gravadas))

    def test_parar_com_menos_de_um_segundo_nao_abre_dialogo(self):
        app = self.criar()
        app.controle.play()
        self.clicar(app.janelinha.b_parar)
        self.assertIsNone(app.dialogo)
        self.assertFalse(app.controle.iniciado())

    def test_parar_sem_ter_iniciado_nao_faz_nada(self):
        app = self.criar()
        self.clicar(app.janelinha.b_parar)
        self.assertIsNone(app.dialogo)

    def test_atividades_do_gravar_trazem_as_de_hoje_e_as_lembradas(self):
        app = self.criar()
        app.servico.cfg.atividades = ["Curso online"]
        app.servico._opcoes = list(OPCOES)
        self.com_tempo(app)
        self.clicar(app.janelinha.b_parar)
        lista = app.dialogo.lista
        self.assertEqual([lista.item(i).text() for i in range(lista.count())], ["Google Data Analytics", "Inglês", "Curso online"])

    def test_falha_ao_guardar_avisa_e_vai_para_o_log(self):
        app = self.criar()
        app.servico.falha_ao_gravar = OSError("disco cheio")
        self.com_tempo(app)
        self.clicar(app.janelinha.b_parar)
        app.dialogo.campo.setText("Curso online")
        self.clicar(self.botao(app.dialogo, "Gravar"))
        self.assertTrue(esperar(lambda: self.avisos_na_tela))
        self.assertIn("Curso online", self.avisos_na_tela[0])
        self.assertIn("disco cheio", self.log())

    def test_so_um_dialogo_por_vez(self):
        app = self.criar()
        self.com_tempo(app)
        self.clicar(app.janelinha.b_parar)
        primeiro = app.dialogo
        app._parar()  # outro pedido enquanto o primeiro está aberto
        self.assertIs(app.dialogo, primeiro)


class AcoesDoPainel(ComApp):
    def painel(self, app, vista="hoje"):
        app.mostrar("painel")
        app.painel.mostrar_vista(vista)
        return app.painel

    def test_adicionar_programa_aberto_escolhe_e_cria_o_contador(self):
        app = self.criar()
        painel = self.painel(app)
        painel._acoes.adicionar_aberto()
        dialogo = app.dialogo
        self.assertIsInstance(dialogo, DialogoPrograma)
        self.assertEqual(dialogo.lista.item(0).text(), "Discord.exe   |   Discord")
        dialogo.lista.setCurrentRow(0)
        self.clicar(self.botao(dialogo, "Adicionar"))
        self.assertIsNone(app.dialogo)
        self.assertIn("Discord.exe", [p for item in app.motor.config.itens for p in item.processos])
        self.assertEqual(len(painel.cartoes_programa), len(app.motor.config.itens))  # a lista já mostra

    def test_dividir_o_tempo_com_outro_contador(self):
        app = self.criar()
        painel = self.painel(app)
        painel._acoes.adicionar_aberto()
        dialogo = app.dialogo
        self.assertEqual(dialogo.destinos.count(), 1 + len(app.motor.config.itens))
        dialogo.lista.setCurrentRow(1)
        dialogo.destinos.setCurrentRow(1)
        quantidade = len(app.motor.config.itens)
        self.clicar(self.botao(dialogo, "Adicionar"))
        self.assertEqual(len(app.motor.config.itens), quantidade)
        self.assertIn("chrome.exe", app.motor.config.itens[0].processos)

    def test_programa_repetido_mostra_o_erro_no_dialogo_e_nao_fecha(self):
        app = self.criar()
        painel = self.painel(app)
        painel._acoes.adicionar_aberto()
        app.dialogo.lista.setCurrentRow(0)
        self.clicar(self.botao(app.dialogo, "Adicionar"))
        painel._acoes.adicionar_aberto()
        app.dialogo.lista.setCurrentRow(0)
        self.clicar(self.botao(app.dialogo, "Adicionar"))
        self.assertIsNotNone(app.dialogo)
        self.assertTrue(app.dialogo.l_aviso.isVisible())
        self.assertNotEqual(app.dialogo.l_aviso.text(), "")

    def test_sem_programas_abertos_avisa(self):
        self.sistema.programas = []
        app = self.criar()
        self.painel(app)._acoes.adicionar_aberto()
        self.assertEqual(self.avisos_na_tela, ["Nenhum programa com janela aberta."])
        self.assertIsNone(app.dialogo)

    def test_erro_ao_listar_programas_avisa(self):
        self.sistema.erro_nos_programas = OSError("acesso negado")
        app = self.criar()
        self.painel(app)._acoes.adicionar_aberto()
        self.assertEqual(len(self.avisos_na_tela), 1)
        self.assertIn("acesso negado", self.avisos_na_tela[0])

    def test_adicionar_arquivo_exe(self):
        app = self.criar()
        self.arquivo_escolhido = "C:/Jogos/Outro.exe"
        painel = self.painel(app)
        painel._acoes.adicionar_arquivo()
        self.assertEqual(app.dialogo.lista.count(), 1)
        self.clicar(self.botao(app.dialogo, "Adicionar"))
        self.assertTrue(any("C:/Jogos/Outro.exe" in item.processos[0] or "Outro.exe" in item.processos[0] for item in app.motor.config.itens))

    def test_cancelar_a_escolha_do_arquivo_nao_abre_dialogo(self):
        app = self.criar()
        self.arquivo_escolhido = ""
        self.painel(app)._acoes.adicionar_arquivo()
        self.assertIsNone(app.dialogo)

    def test_alterar_limite(self):
        app = self.criar()
        painel = self.painel(app, "programas")
        item = app.motor.config.itens[0]
        painel._acoes.alterar_limite(item.id)
        dialogo = app.dialogo
        self.assertIsInstance(dialogo, DialogoLimite)
        self.assertEqual((dialogo.horas.value(), dialogo.minutos_campo.value()), (item.limite_min // 60, item.limite_min % 60))
        dialogo.horas.setValue(1)
        dialogo.minutos_campo.setValue(30)
        self.clicar(self.botao(dialogo, "Salvar"))
        self.assertEqual(app.motor.config.itens[0].limite_min, 90)
        self.assertEqual(painel.linhas_programa[0].l_limite.text(), "1h30")
        recarregada, _ = carregar_config(self.pasta)
        self.assertEqual(recarregada.itens[0].limite_min, 90)

    def test_cancelar_o_limite_nao_muda_nada(self):
        app = self.criar()
        painel = self.painel(app, "programas")
        item = app.motor.config.itens[0]
        antes = item.limite_min
        painel._acoes.alterar_limite(item.id)
        self.clicar(self.botao(app.dialogo, "Cancelar"))
        self.assertEqual(app.motor.config.itens[0].limite_min, antes)

    def test_alterar_limite_de_item_que_nao_existe_mais_nao_quebra(self):
        app = self.criar()
        self.painel(app)._acoes.alterar_limite("nao-existe")
        self.assertIsNone(app.dialogo)

    def test_remover_pergunta_e_so_remove_se_a_resposta_for_sim(self):
        app = self.criar()
        painel = self.painel(app, "programas")
        item = app.motor.config.itens[0]
        self.responder_sim = False
        painel._acoes.remover(item.id)
        self.assertEqual(len(app.motor.config.itens), 1)
        self.assertIn(item.nome, self.perguntas[-1][1])
        self.responder_sim = True
        painel._acoes.remover(item.id)
        self.assertEqual(app.motor.config.itens, [])
        self.assertEqual(painel.linhas_programa, [])

    def test_iniciar_com_o_windows_liga_e_desliga(self):
        app = self.criar()
        painel = self.painel(app, "ajustes")
        self.clicar(painel.chave_inicio)
        self.assertEqual(self.sistema.inicio[-1], (False, "cmd-de-teste"))
        recarregada, _ = carregar_config(self.pasta)
        self.assertFalse(recarregada.iniciar_com_windows)

    def test_falha_ao_mudar_o_inicio_avisa_e_desfaz_a_chave(self):
        app = self.criar()
        painel = self.painel(app, "ajustes")
        self.sistema.falhar_inicio = True
        self.clicar(painel.chave_inicio)
        self.assertEqual(len(self.avisos_na_tela), 1)
        self.assertIn("registro recusado", self.avisos_na_tela[0])
        self.assertTrue(painel.chave_inicio.isChecked())  # continua como estava
        self.assertTrue(app.motor.config.iniciar_com_windows)


class Sair(ComApp):
    def test_sair_pergunta_e_encerra_so_com_sim(self):
        app = self.criar()
        app.mostrar("painel")
        self.responder_sim = False
        app.painel._acoes.sair()
        self.assertEqual(self.encerrou, 0)
        self.assertIn("o tempo não é contado", self.perguntas[-1][1])
        self.responder_sim = True
        app.painel._acoes.sair()
        self.assertEqual(self.encerrou, 1)

    def test_sair_com_tempo_no_cronometro_pergunta_a_atividade_antes(self):
        app = self.criar()
        app.mostrar("painel")
        app.controle.play()
        self.passar(120)
        app.painel._acoes.sair()
        self.assertIsInstance(app.dialogo, DialogoGravar)
        self.assertEqual(self.encerrou, 0)
        app.dialogo.campo.setText("Curso online")
        self.clicar(self.botao(app.dialogo, "Gravar"))
        self.assertEqual(self.perguntas[-1][0], "Limitador de Tempo")
        self.assertEqual(self.encerrou, 1)
        self.assertTrue(esperar(lambda: app.servico.gravadas))

    def test_continuar_cancela_a_saida(self):
        app = self.criar()
        app.mostrar("painel")
        app.controle.play()
        self.passar(120)
        app.painel._acoes.sair()
        self.clicar(self.botao(app.dialogo, "Continuar"))
        self.assertEqual(self.encerrou, 0)
        self.assertEqual(self.perguntas, [])
        self.assertTrue(app.controle.em_andamento())


class Servidor(ComApp):
    def nome(self):
        return f"limitador-app-teste-{os.getpid()}-{next(_nomes)}"

    def test_pedido_painel_mostra_o_painel(self):
        app = self.criar()
        nome = self.nome()
        self.addCleanup(instancia.QLocalServer.removeServer, nome)
        self.assertTrue(app.iniciar_servidor(nome))
        self.assertTrue(instancia.enviar_pedido(nome, "painel"))
        self.assertTrue(esperar(lambda: app.painel is not None and app.painel.isVisible()))

    def test_pedido_pc_mostra_a_janelinha_expandida(self):
        app = self.criar()
        nome = self.nome()
        self.addCleanup(instancia.QLocalServer.removeServer, nome)
        app.iniciar_servidor(nome)
        app.janelinha.recolher(True)
        app.janelinha.hide()
        self.assertTrue(instancia.enviar_pedido(nome, "pc"))
        self.assertTrue(esperar(lambda: app.janelinha.isVisible()))
        self.assertFalse(app.janelinha.esta_recolhida())
        self.assertIsNone(app.painel)

    def test_fechar_libera_o_nome(self):
        app = self.criar()
        nome = self.nome()
        app.iniciar_servidor(nome)
        app.fechar()
        self.assertFalse(instancia.enviar_pedido(nome, "painel", espera_ms=200))


class Principal(ComApp):
    """`_rodar_qt`: o que o `main` faz depois de ganhar a instância única."""

    def rodar(self, comando, executar, minimizado=True):
        nome = f"limitador-main-teste-{os.getpid()}-{next(_nomes)}"
        self.addCleanup(instancia.QLocalServer.removeServer, nome)
        criados = []

        class Gravador(Aplicativo):
            def __init__(self, *a, **k):
                super().__init__(*a, **k)
                criados.append(self)

        with mock.patch.object(modulo_app, "NOME_DO_SOQUETE", nome), mock.patch(
            "limitador.ui.aplicativo.Aplicativo", Gravador
        ):
            try:
                codigo = modulo_app._rodar_qt(
                    qapp(), self.pasta, self.sistema, minimizado, comando, lambda: executar(nome, criados[0])
                )
            except RuntimeError:
                codigo = None
        return nome, criados[0], codigo

    def test_pedido_inicial_atende_outros_pedidos_e_limpa_no_fim(self):
        vistos = {}

        def executar(nome, app):
            vistos["janelinha"] = (app.janelinha.isVisible(), app.janelinha.esta_recolhida())
            vistos["pedido"] = instancia.enviar_pedido(nome, "painel")
            vistos["painel"] = esperar(lambda: app.painel is not None and app.painel.isVisible())
            return 7

        nome, app, codigo = self.rodar("pc", executar)
        self.assertEqual(codigo, 7)
        self.assertEqual(vistos["janelinha"], (True, False))
        self.assertTrue(vistos["pedido"])
        self.assertTrue(vistos["painel"])
        self.assertFalse(instancia.enviar_pedido(nome, "painel", espera_ms=200))  # saiu e liberou o nome
        self.assertTrue((self.pasta / "linha.json").exists())

    def test_sem_pedido_nao_cria_o_painel(self):
        vistos = {}

        def executar(nome, app):
            vistos["painel"] = app.painel
            return 0

        self.rodar("", executar)
        self.assertIsNone(vistos["painel"])

    def test_se_o_laco_falha_o_aplicativo_ainda_e_fechado(self):
        def executar(nome, app):
            raise RuntimeError("laço quebrou")

        nome, app, codigo = self.rodar("", executar)
        self.assertIsNone(codigo)
        self.assertTrue(app._fechado)
        self.assertFalse(instancia.enviar_pedido(nome, "painel", espera_ms=200))

    def test_fechar_cancela_as_mensagens_de_abertura_pendentes(self):
        app = self.criar()
        app.iniciar()
        self.assertTrue(app._abertura.isActive())
        app.fechar()
        self.assertFalse(app._abertura.isActive())
        app.avisos_de_abertura()  # mesmo chamada depois de fechar, não abre caixa nenhuma
        self.assertEqual(self.perguntas, [])
        self.assertEqual(self.avisos_na_tela, [])


class Imagens(ComApp):
    def test_imagens_do_painel_e_da_janelinha_pelo_aplicativo_nos_dois_temas(self):
        for escuro, nome in ((False, "pedra"), (True, "salvia")):
            self.escuro = escuro
            self.agora = datetime(2026, 12, 16, 15, 30, 0)
            self.pasta = Path(tempfile.mkdtemp())
            self.addCleanup(lambda p=self.pasta: __import__("shutil").rmtree(p, ignore_errors=True))
            app = self.criar()
            hora = 3600
            app.motor.linha.dias[HOJE] = {  # segundos desde as 05:00: PC desde 08:00, cronômetro e LoL à tarde
                FAIXA_PC: [[3 * hora, 6 * hora], [7 * hora, 10 * hora + 1800]],
                FAIXA_CRONOMETRO: [[4 * hora, 5 * hora], [8 * hora, 9 * hora + 900]],
                "lol": [[6 * hora + 1800, 7 * hora + 1800]],
            }
            app.motor.estado.dia = HOJE
            app.motor.estado.usado["lol"] = 9660.0
            self.sistema.abertos = {"leagueclient.exe"}
            app.controle.play()
            self.passar(2832)
            app.servico.mudar_meta(self.agora.date(), 240)
            self.ciclo(app, 2)
            app.mostrar("painel")
            app.painel.definir_animacoes(False)
            app.janelinha.definir_animacoes(False)
            self.ciclo(app)
            self.assertTrue(renderizar(app.janelinha, f"app-janelinha-{nome}").exists())
            for vista in ("hoje", "programas", "ajustes"):
                app.painel.mostrar_vista(vista)
                self.assertTrue(renderizar(app.painel, f"app-painel-{vista}-{nome}").exists())
            app.fechar()


if __name__ == "__main__":
    unittest.main()


class Sincronia(ComApp):
    def test_ligar_usa_a_pasta_escolhida_e_cria_a_subpasta(self):
        app = self.criar()
        app.mostrar("painel")
        destino = self.pasta / "MeuDrive"
        destino.mkdir()
        self.pasta_escolhida = str(destino)
        app._mudar_sync(True)
        self.assertEqual(app.motor.config.pasta_sync, str(destino / "LimitadorDeTempo"))
        self.assertTrue((destino / "LimitadorDeTempo").is_dir())
        estado = app._estado_painel()
        self.assertEqual(estado.sync_pasta, str(destino / "LimitadorDeTempo"))

    def test_cancelar_a_escolha_nao_liga(self):
        app = self.criar()
        self.pasta_escolhida = ""
        app._mudar_sync(True)
        self.assertEqual(app.motor.config.pasta_sync, "")

    def test_desligar_limpa(self):
        app = self.criar()
        app.motor.definir_sync(str(self.pasta / "x"))
        app._mudar_sync(False)
        self.assertEqual(app.motor.config.pasta_sync, "")

    def test_estado_do_painel_junta_a_linha_dos_outros_aparelhos(self):
        from limitador.modelo import Estado
        from limitador.periodos import FAIXA_PC, LinhaDoTempo
        from limitador.sincronia import escrever_aparelho

        app = self.criar()
        sync = self.pasta / "sync"
        outra = LinhaDoTempo("Notebook", {"2026-12-16": {FAIXA_PC: [[0, 7200]]}})
        escrever_aparelho(sync, "Notebook", Estado("2026-12-16", {}), outra, self.agora)
        app.motor.definir_sync(str(sync))
        estado = app._estado_painel()
        self.assertIn("Notebook ligado", [f.nome for f in estado.faixas])
        self.assertEqual(estado.sync_aparelhos, ["Notebook"])
        hoje = [f for f in estado.semana][-1]
        self.assertGreaterEqual(hoje.total_seg, 7200)


    def test_o_banco_de_horas_soma_as_sessoes_do_outro_aparelho_e_grava_as_deste(self):
        from datetime import datetime as dt

        from cronometro.tempo import Sessao
        from limitador.modelo import Estado
        from limitador.periodos import LinhaDoTempo
        from limitador.sincronia import escrever_aparelho

        app = self.criar()
        sync = self.pasta / "sync"
        outra = [Sessao("Inglês", dt(2026, 12, 16, 9, 0), 3600.0), Sessao("Ontem", dt(2026, 12, 15, 9, 0), 999.0)]
        escrever_aparelho(sync, "Notebook", Estado("2026-12-16", {}), LinhaDoTempo("Notebook"), self.agora, outra)
        app.motor.definir_sync(str(sync))
        self.assertEqual(app._estado_janelinha().dia.feito, "1h00")
        app._sessoes_de_hoje().append(Sessao("Estudo", dt(2026, 12, 16, 10, 0), 600.0))
        app.motor._sincronizar()
        arquivos = [p.name for p in sync.glob("*.json")]
        self.assertEqual(len(arquivos), 2)
        propria = [p for p in sync.glob("*.json") if p.name != "Notebook.json"][0]
        self.assertIn("Estudo", propria.read_text(encoding="utf-8"))
