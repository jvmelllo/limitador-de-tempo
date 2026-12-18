import unittest
from unittest import mock

from tests.ajuda_qt import pixel, qapp, renderizar  # primeiro: pula tudo se não houver PySide6

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from limitador.contador import Exibicao, Situacao
from limitador.modelo import Item
from limitador.tema import PEDRA, SALVIA, contraste
from limitador.textos import texto_centro, texto_faixa, texto_previo
from limitador.ui.avisos import DURACAO_PREVIO_MS, OPACIDADE, Avisos

LOL = Item("lol", "League of Legends", ["LeagueClient.exe"], limite_min=180)
DISCORD = Item("discord", "Discord", ["Discord.exe"], limite_min=60)


def estourado(item=LOL, excesso=252):
    return Situacao(item, True, item.limite_min * 60 + excesso, -excesso, True)


class SistemaFalso:
    def __init__(self):
        self.bipes = 0
        self.topos = []

    def bipe(self):
        self.bipes += 1

    def topo(self, hwnd):
        self.topos.append(hwnd)


class ComAvisos(unittest.TestCase):
    def abrir(self, paleta=PEDRA, animacoes=False):
        qapp()
        self.sistema = SistemaFalso()
        self.animacoes = animacoes
        self.avisos = Avisos(self.sistema, paleta, lambda: self.animacoes)
        self.addCleanup(self.avisos.fechar)
        return self.avisos

    def tela(self):
        return QGuiApplication.primaryScreen().geometry()


class Aparecer(ComAvisos):
    def test_faixa_mostra_o_texto_da_faixa(self):
        avisos = self.abrir()
        situacoes = [estourado()]
        avisos.atualizar(Exibicao(faixa=situacoes, centro=[]))
        self.assertTrue(avisos.faixa.visivel)
        self.assertEqual(avisos.faixa.texto(), texto_faixa(situacoes))
        self.assertAlmostEqual(avisos.faixa.windowOpacity(), OPACIDADE, places=2)
        self.assertFalse(avisos.centro.visivel)

    def test_centro_mostra_o_texto_do_centro(self):
        avisos = self.abrir()
        situacoes = [estourado()]
        avisos.atualizar(Exibicao(faixa=[], centro=situacoes))
        self.assertTrue(avisos.centro.visivel)
        self.assertEqual(avisos.centro.texto(), texto_centro(situacoes))
        self.assertFalse(avisos.faixa.visivel)

    def test_sem_nada_esconde_tudo(self):
        avisos = self.abrir()
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[estourado()]))
        avisos.atualizar(Exibicao(faixa=[], centro=[]))
        for janela in (avisos.faixa, avisos.centro):
            self.assertFalse(janela.visivel)
            self.assertEqual(janela.windowOpacity(), 0.0)

    def test_o_texto_acompanha_a_contagem(self):
        avisos = self.abrir()
        avisos.atualizar(Exibicao(faixa=[estourado(excesso=10)], centro=[]))
        avisos.atualizar(Exibicao(faixa=[estourado(excesso=11)], centro=[]))
        self.assertIn("+00:11", avisos.faixa.texto())

    def test_as_janelas_sao_criadas_uma_vez(self):
        avisos = self.abrir()
        antes = {id(w) for w in QApplication.topLevelWidgets()}
        for excesso in range(5):
            avisos.atualizar(Exibicao(faixa=[estourado(excesso=excesso)], centro=[estourado()]))
            avisos.pre_avisos([(DISCORD, 10)])
        avisos.atualizar(Exibicao(faixa=[], centro=[]))
        self.assertEqual({id(w) for w in QApplication.topLevelWidgets()}, antes)

    def test_posicoes_no_topo_centralizada_e_no_meio_da_tela_principal(self):
        avisos = self.abrir()
        tela = self.tela()
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[estourado()]))
        avisos.pre_avisos([(DISCORD, 10)])
        faixa, previo, centro = avisos.faixa, avisos.previo, avisos.centro
        self.assertEqual(faixa.x(), tela.x() + (tela.width() - faixa.width()) // 2)
        self.assertEqual(previo.x(), tela.x() + (tela.width() - previo.width()) // 2)
        self.assertEqual(previo.y(), tela.y() + 90)
        self.assertLess(faixa.y() - tela.y(), 24)
        self.assertEqual(centro.x(), tela.x() + (tela.width() - centro.width()) // 2)
        self.assertEqual(centro.y(), tela.y() + (tela.height() - centro.height()) // 2)

    def test_escondida_a_janela_fica_longe_da_tela(self):
        avisos = self.abrir()
        tela = self.tela()
        for janela in (avisos.faixa, avisos.previo, avisos.centro):
            self.assertLess(janela.x() + janela.width(), tela.x())  # não tapa nada nem recebe cliques


class Foco(ComAvisos):
    def test_faixa_e_previo_nao_pegam_foco_nem_cliques(self):
        avisos = self.abrir()
        for janela in (avisos.faixa, avisos.previo):
            flags = janela.windowFlags()
            self.assertTrue(flags & Qt.WindowType.WindowDoesNotAcceptFocus)
            self.assertTrue(flags & Qt.WindowType.WindowTransparentForInput)
            self.assertTrue(flags & Qt.WindowType.WindowStaysOnTopHint)
            self.assertTrue(janela.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating))

    def test_centro_visivel_nao_pega_foco_mas_aceita_cliques(self):
        avisos = self.abrir()
        avisos.atualizar(Exibicao(faixa=[], centro=[estourado()]))
        flags = avisos.centro.windowHandle().flags()  # a troca é feita na janela nativa, sem recriá-la
        self.assertTrue(flags & Qt.WindowType.WindowDoesNotAcceptFocus)
        self.assertFalse(flags & Qt.WindowType.WindowTransparentForInput)

    def test_centro_escondido_deixa_os_cliques_passarem(self):
        avisos = self.abrir()
        self.assertTrue(avisos.centro.windowHandle().flags() & Qt.WindowType.WindowTransparentForInput)
        avisos.atualizar(Exibicao(faixa=[], centro=[estourado()]))
        avisos.atualizar(Exibicao(faixa=[], centro=[]))
        self.assertTrue(avisos.centro.windowHandle().flags() & Qt.WindowType.WindowTransparentForInput)

    def test_centro_pode_ser_arrastado(self):
        avisos = self.abrir()
        avisos.atualizar(Exibicao(faixa=[], centro=[estourado()]))
        with mock.patch.object(avisos.centro, "_iniciar_movimento") as mover:
            QTest.mousePress(avisos.centro, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(20, 20))
        mover.assert_called_once()

    def test_depois_de_arrastado_o_centro_nao_volta_para_o_meio(self):
        avisos = self.abrir()
        avisos.atualizar(Exibicao(faixa=[], centro=[estourado(excesso=1)]))
        avisos.centro.move(40, 50)  # a pessoa puxou a janela
        avisos.atualizar(Exibicao(faixa=[], centro=[estourado(excesso=2)]))
        self.assertEqual((avisos.centro.x(), avisos.centro.y()), (40, 50))
        avisos.atualizar(Exibicao(faixa=[], centro=[]))  # sumiu: na próxima vez volta ao meio
        avisos.atualizar(Exibicao(faixa=[], centro=[estourado(excesso=3)]))
        tela = self.tela()
        self.assertEqual(avisos.centro.x(), tela.x() + (tela.width() - avisos.centro.width()) // 2)


class Sons(ComAvisos):
    def test_bipa_uma_vez_ao_aparecer_e_nao_repete_enquanto_visivel(self):
        avisos = self.abrir()
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[estourado()]))
        self.assertEqual(self.sistema.bipes, 1)  # faixa e centro juntos: um bipe só
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[estourado()]))
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[estourado()]))
        self.assertEqual(self.sistema.bipes, 1)

    def test_bipa_de_novo_se_sumir_e_voltar(self):
        avisos = self.abrir()
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[]))
        avisos.atualizar(Exibicao(faixa=[], centro=[]))
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[]))
        self.assertEqual(self.sistema.bipes, 2)

    def test_cada_atualizacao_visivel_mantem_no_topo(self):
        avisos = self.abrir()
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[]))
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[]))
        hwnd = int(avisos.faixa.winId())
        self.assertEqual(self.sistema.topos, [hwnd, hwnd])

    def test_sem_nada_visivel_nao_mexe_na_ordem_das_janelas(self):
        avisos = self.abrir()
        avisos.atualizar(Exibicao(faixa=[], centro=[]))
        self.assertEqual(self.sistema.topos, [])


class Previo(ComAvisos):
    def test_mostra_o_texto_e_bipa(self):
        avisos = self.abrir()
        lista = [(DISCORD, 10)]
        avisos.pre_avisos(lista)
        self.assertTrue(avisos.previo.visivel)
        self.assertEqual(avisos.previo.texto(), texto_previo(lista))
        self.assertEqual(self.sistema.bipes, 1)

    def test_lista_vazia_nao_faz_nada(self):
        avisos = self.abrir()
        avisos.pre_avisos([])
        self.assertFalse(avisos.previo.visivel)
        self.assertEqual(self.sistema.bipes, 0)

    def test_some_sozinho_depois_de_12_segundos(self):
        avisos = self.abrir()
        avisos.pre_avisos([(DISCORD, 10)])
        self.assertEqual(DURACAO_PREVIO_MS, 12000)
        self.assertTrue(avisos._fim_do_previo.isActive())
        self.assertEqual(avisos._fim_do_previo.interval(), 12000)
        avisos._fim_do_previo.timeout.emit()  # os 12 s passaram
        self.assertFalse(avisos.previo.visivel)

    def test_um_novo_previo_reinicia_a_contagem(self):
        avisos = self.abrir()
        avisos.pre_avisos([(DISCORD, 10)])
        avisos._fim_do_previo.stop()
        avisos.pre_avisos([(DISCORD, 5)])
        self.assertTrue(avisos._fim_do_previo.isActive())
        self.assertIn("5 minutos", avisos.previo.texto())

    def test_previo_visivel_tambem_fica_no_topo_a_cada_atualizacao(self):
        avisos = self.abrir()
        avisos.pre_avisos([(DISCORD, 10)])
        hwnd = int(avisos.previo.winId())
        self.assertEqual(self.sistema.topos, [hwnd])  # ao aparecer já vai para cima
        avisos.atualizar(Exibicao(faixa=[], centro=[]))
        self.assertEqual(self.sistema.topos, [hwnd, hwnd])


class Cores(ComAvisos):
    def fundo(self, janela):
        return pixel(janela, 6, janela.height() // 2)

    def test_faixa_e_centro_usam_o_alerta_com_o_texto_do_alerta(self):
        for paleta in (PEDRA, SALVIA):
            avisos = self.abrir(paleta)
            avisos.atualizar(Exibicao(faixa=[estourado()], centro=[estourado()]))
            for janela in (avisos.faixa, avisos.centro):
                self.assertEqual(janela.cor_do_texto, paleta.alerta_texto)
                achada = self.fundo(janela)
                self.assertTrue(all(abs(achada[i] - paleta.alerta[i]) <= 4 for i in range(3)), (paleta.nome, achada))

    def test_previo_usa_a_cor_de_jogo_com_texto_legivel(self):
        for paleta in (PEDRA, SALVIA):
            avisos = self.abrir(paleta)
            avisos.pre_avisos([(DISCORD, 10)])
            self.assertGreaterEqual(contraste(avisos.previo.cor_do_texto, paleta.jogo), 4.5, paleta.nome)
            achada = self.fundo(avisos.previo)
            self.assertTrue(all(abs(achada[i] - paleta.jogo[i]) <= 4 for i in range(3)), (paleta.nome, achada))

    def test_aplicar_paleta_troca_as_cores_sem_recriar_as_janelas(self):
        avisos = self.abrir(PEDRA)
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[]))
        janela = avisos.faixa
        avisos.aplicar_paleta(SALVIA)
        self.assertIs(avisos.faixa, janela)
        self.assertEqual(janela.cor_do_texto, SALVIA.alerta_texto)
        achada = self.fundo(janela)
        self.assertTrue(all(abs(achada[i] - SALVIA.alerta[i]) <= 4 for i in range(3)), achada)

    def test_imagens_dos_tres_avisos_nos_dois_temas(self):
        for paleta, nome in ((PEDRA, "pedra"), (SALVIA, "salvia")):
            avisos = self.abrir(paleta)
            avisos.atualizar(Exibicao(faixa=[estourado()], centro=[estourado(), estourado(DISCORD, 30)]))
            avisos.pre_avisos([(DISCORD, 10)])
            for rotulo, janela in (("faixa", avisos.faixa), ("previo", avisos.previo), ("centro", avisos.centro)):
                self.assertTrue(renderizar(janela, f"aviso-{nome}-{rotulo}").exists())


class Fade(ComAvisos):
    def test_sem_animacoes_aparece_e_some_na_hora(self):
        avisos = self.abrir(animacoes=False)
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[]))
        self.assertAlmostEqual(avisos.faixa.windowOpacity(), OPACIDADE, places=2)
        avisos.atualizar(Exibicao(faixa=[], centro=[]))
        self.assertEqual(avisos.faixa.windowOpacity(), 0.0)

    def test_com_animacoes_o_fade_leva_cerca_de_200_ms(self):
        avisos = self.abrir(animacoes=True)
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[]))
        self.assertLess(avisos.faixa.windowOpacity(), OPACIDADE)  # ainda subindo
        QTest.qWait(320)
        self.assertAlmostEqual(avisos.faixa.windowOpacity(), OPACIDADE, places=2)

    def test_com_animacoes_a_janela_so_vai_para_longe_depois_do_fade(self):
        avisos = self.abrir(animacoes=True)
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[]))
        QTest.qWait(320)
        no_lugar = (avisos.faixa.x(), avisos.faixa.y())
        avisos.atualizar(Exibicao(faixa=[], centro=[]))
        self.assertEqual((avisos.faixa.x(), avisos.faixa.y()), no_lugar)  # some aos poucos, no mesmo lugar
        QTest.qWait(320)
        self.assertEqual(avisos.faixa.windowOpacity(), 0.0)
        self.assertLess(avisos.faixa.x() + avisos.faixa.width(), self.tela().x())

    def test_reaparecer_no_meio_do_fade_de_saida_nao_deixa_a_janela_longe(self):
        avisos = self.abrir(animacoes=True)
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[]))
        QTest.qWait(320)
        avisos.atualizar(Exibicao(faixa=[], centro=[]))
        avisos.atualizar(Exibicao(faixa=[estourado()], centro=[]))
        QTest.qWait(320)
        self.assertTrue(avisos.faixa.visivel)
        self.assertGreater(avisos.faixa.x() + avisos.faixa.width(), self.tela().x())
        self.assertAlmostEqual(avisos.faixa.windowOpacity(), OPACIDADE, places=2)


if __name__ == "__main__":
    unittest.main()
