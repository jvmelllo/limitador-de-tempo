import unittest
from datetime import date, datetime
from unittest import mock

from tests.ajuda_qt import pixel, qapp, renderizar  # primeiro: pula tudo se não houver PySide6

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton

from cronometro.banco import estado_do_dia
from cronometro.config import Config
from cronometro.tempo import Sessao
from limitador.tema import PEDRA, SALVIA
from limitador.ui.janelinha import AcoesJanelinha, EstadoJanelinha, Janelinha

DIA = date(2026, 12, 16)


def estado(estado_cronometro="Contando", tempo=2832.0, atividade="Curso online", feito=3900, andamento=600, pc=23040, desde="07:46"):
    sessoes = [Sessao("x", datetime(2026, 12, 16, 9, 0), feito)]
    return EstadoJanelinha(
        tempo_seg=tempo,
        atividade=atividade,
        estado=estado_cronometro,
        dia=estado_do_dia(sessoes, Config(), DIA, andamento),
        pc_total_seg=pc,
        pc_desde=desde,
    )


class Gancho:
    """Guarda as chamadas das ações da janelinha."""

    def __init__(self):
        self.chamadas = []
        self.acoes = AcoesJanelinha(
            play_pausa=lambda: self.chamadas.append("play_pausa"),
            parar=lambda: self.chamadas.append("parar"),
            fechar=lambda: self.chamadas.append("fechar"),
            meta_mais=lambda: self.chamadas.append("meta_mais"),
            meta_menos=lambda: self.chamadas.append("meta_menos"),
            abrir_painel=lambda: self.chamadas.append("abrir_painel"),
            recolheu=lambda r: self.chamadas.append(("recolheu", r)),
            moveu=lambda x, y: self.chamadas.append(("moveu", x, y)),
        )


class ComJanelinha(unittest.TestCase):
    def abrir(self, paleta=PEDRA, recolhida=False):
        qapp()
        self.gancho = Gancho()
        janela = Janelinha(paleta, self.gancho.acoes, recolhida)
        janela.definir_animacoes(False)
        janela.show()
        self.addCleanup(janela.close)
        return janela

    def clicar(self, botao):
        QTest.mouseClick(botao, Qt.MouseButton.LeftButton)


class Textos(ComJanelinha):
    def test_cronometro_contando(self):
        janela = self.abrir()
        janela.atualizar(estado("Contando", 2832))
        self.assertEqual(janela.l_tempo.text(), "00:47:12")
        self.assertEqual(janela.l_estado.text(), "Contando")
        self.assertEqual(janela.l_atividade.text(), "Curso online")
        self.assertEqual(janela.b_play.icone, "pausa")

    def test_cronometro_pausado_e_parado(self):
        janela = self.abrir()
        janela.atualizar(estado("Pausado", 60))
        self.assertEqual((janela.l_estado.text(), janela.b_play.icone), ("Pausado", "play"))
        janela.atualizar(estado("Parado", 0, atividade=""))
        self.assertEqual((janela.l_tempo.text(), janela.l_estado.text(), janela.b_play.icone), ("00:00:00", "Parado", "play"))
        self.assertEqual(janela.l_atividade.text(), "Sem atividade escolhida")

    def test_atividade_comprida_e_cortada_com_reticencias_e_a_dica_tem_o_texto_inteiro(self):
        janela = self.abrir()
        longa = "Estudar para a prova de Gestão e Qualidade de Software da faculdade"
        janela.atualizar(estado(atividade=longa))
        self.assertTrue(janela.l_atividade.text().endswith("…"))
        self.assertEqual(janela.l_atividade.toolTip(), longa)
        self.assertLessEqual(janela.l_atividade.sizeHint().width(), janela.width())

    def test_banco_de_horas(self):
        janela = self.abrir()
        janela.atualizar(estado())
        textos = [janela.l_percentual, janela.l_feito, janela.l_meta, janela.l_saldo, janela.l_saldo_rotulo, janela.l_meta_dia]
        self.assertEqual(
            [t.text() for t in textos], ["42% da meta", "1h15", "3h00", "1h45", "faltam", "3h00"]
        )

    def test_o_anel_do_cronometro_mostra_o_dia_contra_a_meta_com_a_sessao_em_andamento(self):
        janela = self.abrir()
        janela.atualizar(estado())  # 3900 s feitos + 600 s rodando, meta 10800 s
        self.assertAlmostEqual(janela.anel_cronometro.fracao, 0.4167, places=3)

    def test_banco_acima_da_meta_mostra_extra_e_o_anel_fica_cheio(self):
        janela = self.abrir()
        janela.atualizar(estado(feito=11400, andamento=0))
        self.assertEqual((janela.l_saldo.text(), janela.l_saldo_rotulo.text()), ("0h10", "extra"))
        self.assertEqual((janela.l_percentual.text(), janela.anel_cronometro.fracao), ("106% da meta", 1.0))

    def test_pc_ligado(self):
        janela = self.abrir()
        janela.atualizar(estado())
        self.assertEqual((janela.l_pc_total.text(), janela.l_pc_desde.text()), ("6h24", "desde 07:46"))
        self.assertAlmostEqual(janela.anel_pc.fracao, 23040 / 86400, places=3)

    def test_pc_sem_hora_de_inicio(self):
        janela = self.abrir()
        janela.atualizar(estado(pc=0, desde=None))
        self.assertEqual((janela.l_pc_total.text(), janela.l_pc_desde.text()), ("0h00", "desde agora"))

    def test_o_botao_de_play_fica_no_meio_do_anel(self):
        janela = self.abrir()
        QTest.qWait(20)
        anel = janela.anel_cronometro.mapTo(janela, janela.anel_cronometro.rect().center())
        play = janela.b_play.mapTo(janela, janela.b_play.rect().center())
        self.assertLessEqual(abs(anel.x() - play.x()) + abs(anel.y() - play.y()), 2)


class Botoes(ComJanelinha):
    def test_cada_botao_chama_a_sua_acao(self):
        janela = self.abrir()
        for botao, esperado in [
            (janela.b_play, "play_pausa"),
            (janela.b_parar, "parar"),
            (janela.b_fechar, "fechar"),
            (janela.b_mais, "meta_mais"),
            (janela.b_menos, "meta_menos"),
            (janela.b_painel, "abrir_painel"),
        ]:
            with self.subTest(esperado=esperado):
                self.gancho.chamadas.clear()
                self.clicar(botao)
                self.assertEqual(self.gancho.chamadas, [esperado])

    def test_todos_os_botoes_tem_pelo_menos_36_px(self):
        janela = self.abrir()
        botoes = janela.findChildren(QAbstractButton)
        self.assertGreaterEqual(len(botoes), 7)
        for botao in botoes:
            with self.subTest(dica=botao.toolTip()):
                self.assertGreaterEqual(min(botao.width(), botao.height()), 36)
                self.assertTrue(botao.toolTip())

    def test_largura_da_janela_aberta(self):
        self.assertEqual(self.abrir().width(), 330)


class Recolher(ComJanelinha):
    def test_recolher_deixa_so_a_pilula_com_cronometro_e_pc(self):
        janela = self.abrir()
        janela.atualizar(estado())
        altura = janela.height()
        self.gancho.chamadas.clear()
        self.clicar(janela.b_recolher)
        self.assertTrue(janela.esta_recolhida())
        self.assertEqual(self.gancho.chamadas, [("recolheu", True)])
        self.assertLess(janela.height(), altura / 3)
        self.assertFalse(janela.anel_cronometro.isVisible() or janela.anel_pc.isVisible())
        self.assertTrue(janela.l_tempo_pilula.isVisible() and janela.l_pc_pilula.isVisible())
        self.assertEqual((janela.l_tempo_pilula.text(), janela.l_pc_pilula.text()), ("00:47:12", "PC 6h24"))

    def test_pilula_acompanha_as_atualizacoes(self):
        janela = self.abrir(recolhida=True)
        janela.atualizar(estado(tempo=61))
        self.assertEqual(janela.l_tempo_pilula.text(), "00:01:01")

    def test_expandir_volta_a_janela_aberta(self):
        janela = self.abrir()
        altura = janela.height()
        self.clicar(janela.b_recolher)
        self.gancho.chamadas.clear()
        self.clicar(janela.b_expandir)
        self.assertFalse(janela.esta_recolhida())
        self.assertEqual(self.gancho.chamadas, [("recolheu", False)])
        self.assertEqual((janela.height(), janela.width()), (altura, 330))
        self.assertTrue(janela.anel_cronometro.isVisible())

    def test_abrir_ja_recolhida_nao_avisa_ninguem(self):
        janela = self.abrir(recolhida=True)
        self.assertTrue(janela.esta_recolhida())
        self.assertEqual(self.gancho.chamadas, [])

    def test_recolher_por_codigo_e_voltar(self):
        janela = self.abrir()
        janela.recolher(True)
        janela.recolher(False)
        self.assertFalse(janela.esta_recolhida())
        self.assertEqual(self.gancho.chamadas, [("recolheu", True), ("recolheu", False)])


class Movimento(ComJanelinha):
    def test_soltar_depois_de_arrastar_avisa_a_nova_posicao_uma_vez(self):
        janela = self.abrir()
        janela.posicionar(10, 10)
        QTest.qWait(500)
        self.assertEqual(self.gancho.chamadas, [])  # a posição inicial não conta como arrasto
        janela.move(120, 80)
        janela.move(130, 90)
        QTest.qWait(700)
        self.assertEqual(self.gancho.chamadas, [("moveu", 130, 90)])


class Aparencia(ComJanelinha):
    def test_trocar_de_tema(self):
        janela = self.abrir(PEDRA)
        janela.atualizar(estado())
        janela.aplicar_paleta(SALVIA)
        self.assertIs(janela.paleta, SALVIA)
        self.assertIn("rgba(232, 239, 235", janela.l_tempo.styleSheet())

    def test_imagens_nos_dois_temas_para_conferir_a_olho(self):
        for paleta, nome in ((PEDRA, "pedra"), (SALVIA, "salvia")):
            for recolhida in (False, True):
                with self.subTest(tema=nome, recolhida=recolhida):
                    janela = self.abrir(paleta, recolhida)
                    janela.definir_vidro(False)
                    janela.atualizar(estado())
                    sufixo = "pilula" if recolhida else "aberta"
                    self.assertTrue(renderizar(janela, f"janelinha-{nome}-{sufixo}").exists())

    def test_sem_vidro_o_fundo_e_o_da_paleta(self):
        janela = self.abrir(SALVIA)
        janela.definir_vidro(False)
        r, g, b, a = pixel(janela, 4, janela.height() // 2)
        self.assertEqual(a, 255)


if __name__ == "__main__":
    unittest.main()
