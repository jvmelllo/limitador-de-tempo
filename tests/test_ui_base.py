import unittest
from unittest import mock

from tests.ajuda_qt import pixel, qapp, renderizar  # primeiro: pula tudo se não houver PySide6

from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QFocusEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from limitador.tema import PEDRA, SALVIA, Cor
from limitador.ui.animacao import animar
from limitador.ui.estilo import fonte, qcor
from limitador.ui.moldura import Moldura, borda_em
from limitador.ui.widgets import Anel, BotaoIcone, BotaoTexto, Cartao, Chave, Icone


def quase(teste: unittest.TestCase, atual: Cor, esperado: Cor, tolerancia: int = 3) -> None:
    for a, e in zip(atual, esperado):
        teste.assertLessEqual(abs(a - e), tolerancia, f"{atual} != {esperado}")


def composta(frente: Cor, fundo: Cor) -> Cor:
    alfa = frente[3] / 255
    return (
        *(round(f * alfa + b * (1 - alfa)) for f, b in zip(frente[:3], fundo[:3])),
        255,
    )


class Estilo(unittest.TestCase):
    def test_qcor_e_fonte(self):
        qapp()
        cor = qcor((10, 20, 30, 40))
        self.assertEqual((cor.red(), cor.green(), cor.blue(), cor.alpha()), (10, 20, 30, 40))
        self.assertEqual(fonte(14).pixelSize(), 14)
        self.assertGreater(fonte(14, negrito=True).weight(), fonte(14).weight())


class AnelDesenho(unittest.TestCase):
    def anel(self):
        qapp()
        anel = Anel()
        anel.resize(88, 88)
        anel.aplicar_paleta(PEDRA.trilha, PEDRA.acento, 7)
        anel.definir(0.64, animar=False)
        return anel

    def test_arco_comeca_as_12h_e_a_parte_vazia_mostra_a_trilha(self):
        anel = self.anel()
        quase(self, pixel(anel, 44, 3), PEDRA.acento)
        # a 12h voltando (sentido anti-horário) o arco já acabou: só a trilha
        sobre = PEDRA.fundo
        quase(self, pixel(anel, 30, 6, sobre), composta(PEDRA.trilha, sobre))

    def test_fracao_zero_nao_desenha_arco(self):
        anel = self.anel()
        anel.definir(0.0, animar=False)
        sobre = PEDRA.fundo
        quase(self, pixel(anel, 44, 3, sobre), composta(PEDRA.trilha, sobre))

    def test_fracao_fora_de_0_a_1_e_limitada(self):
        anel = self.anel()
        anel.definir(3.0, animar=False)
        self.assertEqual(anel.fracao, 1.0)
        anel.definir(-1.0, animar=False)
        self.assertEqual(anel.fracao, 0.0)

    def test_imagem_para_conferir_a_olho(self):
        self.assertTrue(renderizar(self.anel(), "anel").exists())


class AnelAnimacao(unittest.TestCase):
    def test_com_animacoes_ligadas_chega_a_1_em_ate_600_ms(self):
        qapp()
        anel = Anel()
        anel.definir(0.2, animar=False)
        anel.definir(1.0, animar=True)
        QTest.qWait(40)
        self.assertLess(anel.fracao, 1.0)  # ainda a caminho
        QTest.qWait(600)
        self.assertAlmostEqual(anel.fracao, 1.0, places=3)

    def test_sem_animacoes_e_imediato(self):
        qapp()
        anel = Anel()
        anel.animacoes = False
        anel.definir(0.8, animar=True)
        self.assertEqual(anel.fracao, 0.8)

    def test_animar_com_ligado_falso_aplica_o_valor_final_na_hora(self):
        qapp()
        anel = Anel()
        animar(anel, b"fracao", 0.0, 0.5, 400, ligado=False)
        self.assertEqual(anel.fracao, 0.5)

    def test_nova_animacao_substitui_a_anterior(self):
        qapp()
        anel = Anel()
        anel.definir(0.0, animar=False)
        anel.definir(1.0, animar=True)
        QTest.qWait(30)
        anel.definir(0.25, animar=True)
        QTest.qWait(700)
        self.assertAlmostEqual(anel.fracao, 0.25, places=3)


class Bordas(unittest.TestCase):
    def test_bordas_da_janela(self):
        self.assertEqual(borda_em(0, 0, 100, 100), frozenset({"esq", "topo"}))
        self.assertEqual(borda_em(50, 99, 100, 100), frozenset({"base"}))
        self.assertEqual(borda_em(99, 99, 100, 100), frozenset({"dir", "base"}))
        self.assertEqual(borda_em(50, 50, 100, 100), frozenset())
        self.assertEqual(borda_em(6, 50, 100, 100), frozenset())
        self.assertEqual(borda_em(5, 50, 100, 100), frozenset({"esq"}))
        self.assertEqual(borda_em(5, 50, 100, 100, margem=3), frozenset())


class MolduraDesenho(unittest.TestCase):
    def moldura(self):
        qapp()
        moldura = Moldura()
        moldura.resize(200, 120)
        moldura.aplicar_paleta(SALVIA)
        return moldura

    def test_sem_vidro_pinta_o_fundo_solido(self):
        moldura = self.moldura()
        self.assertFalse(moldura.definir_vidro(False))
        quase(self, pixel(moldura, 30, 30), SALVIA.fundo)
        self.assertEqual(pixel(moldura, 30, 30)[3], 255)

    def test_com_vidro_pinta_so_o_veu(self):
        moldura = self.moldura()
        with mock.patch("limitador.ui.moldura.aplicar_vidro", return_value=True) as aplicar:
            self.assertTrue(moldura.definir_vidro(True))
        self.assertEqual(aplicar.call_args.args[1], True)  # tema escuro
        quase(self, pixel(moldura, 30, 30), SALVIA.vidro_forte)

    def test_desligar_o_vidro_depois_de_ligado_tira_o_efeito_do_windows(self):
        moldura = self.moldura()
        with mock.patch("limitador.ui.moldura.aplicar_vidro", return_value=True):
            moldura.definir_vidro(True)
        with mock.patch("limitador.ui.moldura.remover_vidro", return_value=True) as remover:
            self.assertFalse(moldura.definir_vidro(False))
        remover.assert_called_once_with(int(moldura.winId()))
        quase(self, pixel(moldura, 30, 30), SALVIA.fundo)  # volta ao fundo sólido na hora

    def test_desligar_quem_nunca_ligou_nao_mexe_no_windows(self):
        moldura = self.moldura()
        with mock.patch("limitador.ui.moldura.remover_vidro") as remover:
            moldura.definir_vidro(False)
            moldura.definir_vidro(False)
        remover.assert_not_called()

    def test_vidro_recusado_pelo_windows_cai_para_o_fundo_solido(self):
        moldura = self.moldura()
        with mock.patch("limitador.ui.moldura.aplicar_vidro", return_value=False):
            self.assertFalse(moldura.definir_vidro(True))
        quase(self, pixel(moldura, 30, 30), SALVIA.fundo)

    def test_canto_da_janela_sem_vidro_e_arredondado(self):
        moldura = self.moldura()
        moldura.definir_vidro(False)
        self.assertEqual(pixel(moldura, 0, 0)[3], 0)

    def test_imagens_para_conferir_a_olho(self):
        moldura = self.moldura()
        moldura.definir_vidro(False)
        self.assertTrue(renderizar(moldura, "moldura-salvia").exists())
        moldura.aplicar_paleta(PEDRA)
        self.assertTrue(renderizar(moldura, "moldura-pedra").exists())


class MolduraMouse(unittest.TestCase):
    def moldura(self, redimensionavel):
        qapp()
        moldura = Moldura(redimensionavel=redimensionavel)
        moldura.resize(200, 120)
        moldura.show()
        self.addCleanup(moldura.close)
        return moldura

    def clicar(self, moldura, x, y):
        QTest.mousePress(moldura, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(x, y))

    def test_clicar_no_meio_arrasta_a_janela(self):
        moldura = self.moldura(False)
        with mock.patch.object(moldura, "_iniciar_movimento") as mover:
            self.clicar(moldura, 100, 60)
        mover.assert_called_once()

    def test_clicar_na_borda_redimensiona_quando_permitido(self):
        moldura = self.moldura(True)
        with mock.patch.object(moldura, "_iniciar_redimensionamento") as redimensionar, mock.patch.object(
            moldura, "_iniciar_movimento"
        ) as mover:
            self.clicar(moldura, 199, 60)
        redimensionar.assert_called_once_with(frozenset({"dir"}))
        mover.assert_not_called()

    def test_clicar_na_borda_sem_redimensionar_so_arrasta(self):
        moldura = self.moldura(False)
        with mock.patch.object(moldura, "_iniciar_redimensionamento") as redimensionar, mock.patch.object(
            moldura, "_iniciar_movimento"
        ) as mover:
            self.clicar(moldura, 199, 60)
        redimensionar.assert_not_called()
        mover.assert_called_once()

    def test_zona_de_arrasto_limita_onde_a_janela_pode_ser_puxada(self):
        moldura = self.moldura(False)
        moldura.zona_de_arrasto = 40
        with mock.patch.object(moldura, "_iniciar_movimento") as mover:
            self.clicar(moldura, 100, 100)
        mover.assert_not_called()
        with mock.patch.object(moldura, "_iniciar_movimento") as mover:
            self.clicar(moldura, 100, 20)
        mover.assert_called_once()

    def test_botao_filho_nao_arrasta(self):
        from PySide6.QtWidgets import QPushButton

        moldura = self.moldura(False)
        botao = QPushButton("ok", moldura)
        botao.setGeometry(40, 40, 60, 30)
        botao.show()
        with mock.patch.object(moldura, "_iniciar_movimento") as mover:
            QTest.mouseClick(botao, Qt.MouseButton.LeftButton)
        mover.assert_not_called()


class CartaoDesenho(unittest.TestCase):
    def cartao(self):
        qapp()
        cartao = Cartao()
        cartao.resize(120, 80)
        cartao.aplicar_paleta(PEDRA)
        return cartao

    def test_miolo_tem_a_cor_do_cartao_e_o_canto_e_transparente(self):
        cartao = self.cartao()
        quase(self, pixel(cartao, 60, 40), PEDRA.cartao)
        self.assertEqual(pixel(cartao, 0, 0)[3], 0)

    def test_sobre_o_fundo_o_cartao_compoe_com_a_transparencia(self):
        qapp()
        pai = QWidget()
        pai.resize(120, 80)
        pai.setStyleSheet("background: rgb(225, 227, 223);")
        cartao = Cartao(pai)
        cartao.resize(120, 80)
        cartao.aplicar_paleta(PEDRA)
        esperado = composta(PEDRA.cartao, PEDRA.fundo)
        quase(self, pixel(pai, 60, 40), esperado, tolerancia=4)

    def test_imagem_para_conferir_a_olho(self):
        self.assertTrue(renderizar(self.cartao(), "cartao").exists())


class BotaoDesenho(unittest.TestCase):
    def botao(self, icone, cheio=False, tamanho=40):
        qapp()
        botao = BotaoIcone(icone, "dica", tamanho, cheio)
        botao.aplicar_paleta(PEDRA)
        return botao

    def test_tamanho_dica_e_nome_acessivel(self):
        botao = self.botao("play", tamanho=52)
        self.assertEqual((botao.width(), botao.height()), (52, 52))
        self.assertEqual((botao.toolTip(), botao.accessibleName()), ("dica", "dica"))

    def test_clique_emite_clicked(self):
        botao = self.botao("mais")
        cliques = []
        botao.clicked.connect(lambda: cliques.append(1))
        QTest.mouseClick(botao, Qt.MouseButton.LeftButton)
        self.assertEqual(cliques, [1])

    def test_botao_cheio_pinta_o_fundo_com_a_cor_do_botao_e_o_icone_com_a_cor_do_texto(self):
        botao = self.botao("parar", cheio=True)
        quase(self, pixel(botao, 5, 20), PEDRA.botao)
        quase(self, pixel(botao, 20, 20), PEDRA.botao_texto)

    def test_botao_suave_so_marca_o_icone(self):
        botao = self.botao("mais")
        quase(self, pixel(botao, 20, 20), PEDRA.texto)
        self.assertEqual(pixel(botao, 0, 0)[3], 0)

    def test_aro_de_foco_so_aparece_para_quem_usa_o_teclado(self):
        botao = self.botao("mais")
        QApplication_enviar = lambda razao: botao.focusInEvent(QFocusEvent(QEvent.Type.FocusIn, razao))
        self.assertLess(pixel(botao, 1, 20)[3], 60)
        QApplication_enviar(Qt.FocusReason.ActiveWindowFocusReason)  # janela ativada com o mouse
        self.assertLess(pixel(botao, 1, 20)[3], 60)
        QApplication_enviar(Qt.FocusReason.TabFocusReason)
        quase(self, pixel(botao, 1, 20), PEDRA.acento_texto, tolerancia=40)
        self.assertGreater(pixel(botao, 1, 20)[3], 150)
        botao.focusOutEvent(QFocusEvent(QEvent.Type.FocusOut, Qt.FocusReason.TabFocusReason))
        self.assertLess(pixel(botao, 1, 20)[3], 60)

    def test_forma_caixa_tem_fundo_de_cartao_cantos_arredondados_e_icone_de_texto(self):
        qapp()
        botao = BotaoIcone("mais", "dica", 40, forma="caixa")
        botao.aplicar_paleta(PEDRA)
        self.assertEqual(pixel(botao, 0, 0)[3], 0)  # canto arredondado
        sobre = PEDRA.fundo
        quase(self, pixel(botao, 6, 20, sobre), composta(PEDRA.cartao, sobre), tolerancia=4)
        quase(self, pixel(botao, 20, 20), PEDRA.texto)

    def test_forma_solta_nao_pinta_fundo_e_usa_a_cor_suave(self):
        qapp()
        botao = BotaoIcone("fechar", "dica", 40, forma="solto")
        botao.aplicar_paleta(PEDRA)
        self.assertEqual(pixel(botao, 6, 20)[3], 0)
        achados = [pixel(botao, x, 20) for x in range(12, 29)]
        self.assertTrue(any(abs(c[0] - PEDRA.suave[0]) < 6 and c[3] > 200 for c in achados))

    def test_trocar_o_icone(self):
        botao = self.botao("play")
        botao.definir_icone("pausa")
        self.assertEqual(botao.icone, "pausa")

    def test_todos_os_icones_desenham_sem_erro(self):
        for icone in ("play", "pausa", "parar", "fechar", "mais", "menos", "recolher", "expandir", "ligar", "minimizar", "aviso"):
            with self.subTest(icone=icone):
                self.assertTrue(renderizar(self.botao(icone, cheio=icone == "play"), f"botao-{icone}").exists())


class IconeDesenho(unittest.TestCase):
    def test_icone_solto_desenha_na_cor_pedida(self):
        qapp()
        icone = Icone("ligar", 24)
        icone.definir_cor(PEDRA.acento2)
        self.assertEqual((icone.width(), icone.height()), (24, 24))
        achados = [pixel(icone, 12, y) for y in range(2, 14)]  # o traço vertical do símbolo de ligar
        self.assertTrue(any(c[3] > 200 and abs(c[2] - PEDRA.acento2[2]) < 8 for c in achados))
        self.assertTrue(renderizar(icone, "icone-ligar").exists())


class ChaveDesenho(unittest.TestCase):
    def chave(self, marcada, paleta=PEDRA):
        qapp()
        chave = Chave()
        chave.aplicar_paleta(paleta)
        chave.setChecked(marcada)
        return chave

    def test_tamanho_e_alvo_de_toque(self):
        chave = self.chave(False)
        self.assertEqual((chave.width(), chave.height()), (44, 26))
        self.assertTrue(chave.isCheckable())

    def test_ligada_tem_fundo_de_botao_e_bolinha_a_direita(self):
        chave = self.chave(True)
        quase(self, pixel(chave, 8, 13), PEDRA.botao)
        quase(self, pixel(chave, 33, 13), (255, 255, 255, 255), 6)  # bolinha branca à direita

    def test_desligada_tem_trilha_e_bolinha_a_esquerda(self):
        chave = self.chave(False)
        sobre = PEDRA.fundo
        quase(self, pixel(chave, 33, 13, sobre), composta(PEDRA.trilha, sobre), 4)
        quase(self, pixel(chave, 11, 13), (255, 255, 255, 255), 6)

    def test_clicar_alterna_e_avisa_o_novo_estado(self):
        chave = self.chave(False)
        chave.show()
        self.addCleanup(chave.close)
        recebidos = []
        chave.clicked.connect(lambda marcada: recebidos.append(marcada))
        QTest.mouseClick(chave, Qt.MouseButton.LeftButton)
        QTest.mouseClick(chave, Qt.MouseButton.LeftButton)
        self.assertEqual(recebidos, [True, False])

    def test_acessibilidade_e_dica(self):
        chave = self.chave(False)
        chave.definir_dica("Iniciar com o Windows")
        self.assertEqual(chave.accessibleName(), "Iniciar com o Windows")

    def test_renderiza_nos_dois_temas(self):
        for paleta, nome in ((PEDRA, "pedra"), (SALVIA, "salvia")):
            for marcada in (False, True):
                self.assertTrue(renderizar(self.chave(marcada, paleta), f"chave-{nome}-{marcada}").exists())


class BotaoTextoDesenho(unittest.TestCase):
    def botao(self, variante, texto="Salvar", paleta=PEDRA, marcado=False):
        qapp()
        botao = BotaoTexto(texto, variante)
        botao.aplicar_paleta(paleta)
        botao.setChecked(marcado)
        botao.resize(botao.sizeHint())
        return botao

    def test_altura_de_alvo_e_largura_acompanha_o_texto(self):
        curto = self.botao("cheio", "Ok")
        longo = self.botao("cheio", "Adicionar programa aberto")
        self.assertGreaterEqual(curto.height(), 40)
        self.assertGreater(longo.width(), curto.width() + 60)

    def test_cheio_usa_cor_do_botao(self):
        botao = self.botao("cheio")
        quase(self, pixel(botao, 4, botao.height() // 2), PEDRA.botao, 3)

    def test_contorno_tem_borda_e_sem_preenchimento(self):
        botao = self.botao("contorno")
        meio = botao.height() // 2
        self.assertEqual(pixel(botao, 8, meio)[3], 0)
        self.assertGreater(pixel(botao, 0, meio)[3], 0)

    def test_segmento_marcado_ganha_fundo_e_desmarcado_nao(self):
        marcado = self.botao("segmento", "Claro", marcado=True)
        livre = self.botao("segmento", "Claro", marcado=False)
        self.assertGreater(pixel(marcado, 6, marcado.height() // 2)[3], 0)
        self.assertEqual(pixel(livre, 6, livre.height() // 2)[3], 0)

    def test_menu_marcado_mostra_a_marca_de_3_px_na_cor_de_acento(self):
        botao = self.botao("menu", "Hoje", marcado=True)
        meio = botao.height() // 2
        quase(self, pixel(botao, 1, meio), PEDRA.acento, 4)
        self.assertEqual(pixel(self.botao("menu", "Hoje"), 1, meio)[3], 0)

    def test_texto_aparece_e_nao_e_cortado(self):
        botao = self.botao("contorno", "Só a linha do tempo")
        self.assertGreaterEqual(botao.width(), botao.fontMetrics().horizontalAdvance("Só a linha do tempo") + 24)
        self.assertTrue(renderizar(botao, "botao-texto-contorno").exists())

    def test_variante_desconhecida_e_recusada(self):
        qapp()
        with self.assertRaises(ValueError):
            BotaoTexto("x", "gigante")

    def test_foco_de_teclado_so_aparece_com_tab(self):
        botao = self.botao("cheio")
        botao.show()
        self.addCleanup(botao.close)
        botao.focusInEvent(QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.ActiveWindowFocusReason))
        self.assertFalse(botao._foco_de_teclado)
        botao.focusInEvent(QFocusEvent(QEvent.Type.FocusIn, Qt.FocusReason.TabFocusReason))
        self.assertTrue(botao._foco_de_teclado)

    def test_renderiza_todas_as_variantes_nos_dois_temas(self):
        for paleta, nome in ((PEDRA, "pedra"), (SALVIA, "salvia")):
            for variante in ("cheio", "contorno", "segmento", "menu"):
                botao = self.botao(variante, "Adicionar", paleta, marcado=variante in ("segmento", "menu"))
                self.assertTrue(renderizar(botao, f"botao-texto-{nome}-{variante}").exists())


if __name__ == "__main__":
    unittest.main()
