import unittest

from tests.ajuda_qt import qapp, renderizar  # primeiro: pula tudo se não houver PySide6

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QDialog, QListWidget

from cronometro.opcoes import Opcao
from limitador.tema import PEDRA, SALVIA
from limitador.ui.dialogos import DialogoAtividade, DialogoGravar, DialogoLimite, DialogoPrograma
from limitador.ui.estilo import css, qss
from limitador.ui.widgets import BotaoTexto

OPCOES = [
    Opcao("Google Data Analytics", "19:00–20:00  Google Data Analytics", "calendario"),
    Opcao("Inglês", "20:00  Inglês  ·  Planejamento", "notion"),
]


class ComDialogo(unittest.TestCase):
    def abrir(self, dialogo):
        qapp()
        dialogo.show()
        self.addCleanup(dialogo.close)
        qapp().processEvents()
        return dialogo

    def botao(self, dialogo, texto):
        achados = [b for b in dialogo.findChildren(BotaoTexto) if b.text() == texto and b.isVisible()]
        self.assertEqual(len(achados), 1, f"botão {texto!r}: {len(achados)} visíveis")
        return achados[0]

    def clicar(self, dialogo, texto):
        QTest.mouseClick(self.botao(dialogo, texto), Qt.MouseButton.LeftButton)

    def duplo_clique(self, lista, item):
        """O QTest só gera o evento de duplo clique depois de um clique no mesmo ponto."""
        ponto = lista.visualItemRect(item).center()
        QTest.mouseClick(lista.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, ponto)
        QTest.mouseDClick(lista.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, ponto)

    def aceito(self, dialogo):
        return dialogo.result() == QDialog.DialogCode.Accepted


class Atividade(ComDialogo):
    def dialogo(self, paleta=PEDRA):
        qapp()
        return self.abrir(DialogoAtividade(paleta))

    def linhas(self, dialogo):
        return [dialogo.lista.item(i).text() for i in range(dialogo.lista.count())]

    def test_abre_so_com_a_linha_nenhuma_e_a_mensagem_de_busca(self):
        dialogo = self.dialogo()
        self.assertEqual(self.linhas(dialogo), ["(nenhuma, escolho ao parar)"])
        self.assertEqual(dialogo.lista.currentRow(), 0)
        self.assertTrue(dialogo.l_mensagem.isVisible())
        self.assertEqual(dialogo.l_mensagem.text(), "Buscando atividades de hoje...")

    def test_iniciar_esta_sempre_habilitado(self):
        dialogo = self.dialogo()
        self.assertTrue(self.botao(dialogo, "Iniciar").isEnabled())

    def test_receber_acrescenta_as_opcoes_e_some_com_a_mensagem(self):
        dialogo = self.dialogo()
        dialogo.receber(OPCOES)
        self.assertEqual(self.linhas(dialogo), ["(nenhuma, escolho ao parar)", *[o.rotulo for o in OPCOES]])
        self.assertFalse(dialogo.l_mensagem.isVisible())

    def test_receber_com_lista_vazia_avisa_que_nao_ha_atividades(self):
        dialogo = self.dialogo()
        dialogo.receber([])
        self.assertTrue(dialogo.l_mensagem.isVisible())
        self.assertIn("Nenhuma atividade", dialogo.l_mensagem.text())
        self.assertEqual(len(self.linhas(dialogo)), 1)

    def test_receber_de_novo_troca_as_opcoes_em_vez_de_repetir(self):
        dialogo = self.dialogo()
        dialogo.receber(OPCOES)
        dialogo.receber(OPCOES[:1])
        self.assertEqual(len(self.linhas(dialogo)), 2)

    def test_receber_depois_de_aberto_nao_muda_o_que_a_pessoa_ja_escolheu(self):
        dialogo = self.dialogo()
        dialogo.receber(OPCOES)
        dialogo.lista.setCurrentRow(2)
        dialogo.receber(OPCOES)
        self.assertEqual(dialogo.lista.currentRow(), 2)

    def test_iniciar_sem_escolher_devolve_nada(self):
        dialogo = self.dialogo()
        dialogo.receber(OPCOES)
        self.clicar(dialogo, "Iniciar")
        self.assertTrue(self.aceito(dialogo))
        self.assertIsNone(dialogo.escolha())

    def test_escolher_a_segunda_linha_devolve_a_primeira_opcao(self):
        dialogo = self.dialogo()
        dialogo.receber(OPCOES)
        dialogo.lista.setCurrentRow(1)
        self.clicar(dialogo, "Iniciar")
        self.assertTrue(self.aceito(dialogo))
        self.assertEqual(dialogo.escolha(), OPCOES[0])

    def test_falha_de_rede_mantem_iniciar_e_mostra_o_motivo(self):
        dialogo = self.dialogo()
        dialogo.mostrar_falha("sem internet")
        self.assertTrue(self.botao(dialogo, "Iniciar").isEnabled())
        self.assertIn("sem internet", dialogo.l_aviso.text())
        self.assertTrue(dialogo.l_aviso.isVisible())
        self.assertFalse(dialogo.l_mensagem.isVisible())
        self.clicar(dialogo, "Iniciar")
        self.assertTrue(self.aceito(dialogo))
        self.assertIsNone(dialogo.escolha())

    def test_cancelar_nao_inicia_e_nao_devolve_escolha(self):
        dialogo = self.dialogo()
        dialogo.receber(OPCOES)
        dialogo.lista.setCurrentRow(1)
        self.clicar(dialogo, "Cancelar")
        self.assertFalse(self.aceito(dialogo))
        self.assertIsNone(dialogo.escolha())

    def test_duplo_clique_numa_linha_inicia(self):
        dialogo = self.dialogo()
        dialogo.receber(OPCOES)
        self.duplo_clique(dialogo.lista, dialogo.lista.item(2))
        self.assertTrue(self.aceito(dialogo))
        self.assertEqual(dialogo.escolha(), OPCOES[1])

    def test_fica_por_cima_para_aparecer_com_um_jogo_aberto(self):
        dialogo = self.dialogo()
        self.assertTrue(dialogo.windowFlags() & Qt.WindowType.WindowStaysOnTopHint)


class Gravar(ComDialogo):
    def dialogo(self, atividades=("Curso online", "Inglês"), sugestao="Google Data Analytics", paleta=PEDRA):
        qapp()
        return self.abrir(DialogoGravar(paleta, 2832.0, list(atividades), sugestao))

    def test_mostra_o_tempo_e_vem_com_a_sugestao(self):
        dialogo = self.dialogo()
        self.assertIn("Tempo: 0h47", dialogo.l_tempo.text())
        self.assertEqual(dialogo.campo.text(), "Google Data Analytics")

    def test_gravar_devolve_o_nome(self):
        dialogo = self.dialogo()
        self.clicar(dialogo, "Gravar")
        self.assertTrue(self.aceito(dialogo))
        self.assertEqual(dialogo.resultado(), ("gravar", "Google Data Analytics"))

    def test_gravar_tira_os_espacos_das_pontas(self):
        dialogo = self.dialogo()
        dialogo.campo.setText("   Curso online  ")
        self.clicar(dialogo, "Gravar")
        self.assertEqual(dialogo.resultado(), ("gravar", "Curso online"))

    def test_campo_vazio_nao_fecha_e_avisa_na_propria_janela(self):
        dialogo = self.dialogo(sugestao="")
        self.clicar(dialogo, "Gravar")
        self.assertTrue(dialogo.isVisible())
        self.assertFalse(self.aceito(dialogo))
        self.assertTrue(dialogo.l_aviso.isVisible())
        self.assertEqual(dialogo.l_aviso.text(), "Escolha ou digite uma atividade.")
        dialogo.campo.setText("Curso online")
        self.clicar(dialogo, "Gravar")
        self.assertEqual(dialogo.resultado(), ("gravar", "Curso online"))

    def test_so_espacos_tambem_conta_como_vazio(self):
        dialogo = self.dialogo(sugestao="")
        dialogo.campo.setText("    ")
        self.clicar(dialogo, "Gravar")
        self.assertTrue(dialogo.isVisible())

    def test_descartar_e_continuar(self):
        dialogo = self.dialogo()
        self.clicar(dialogo, "Descartar")
        self.assertEqual(dialogo.resultado(), ("descartar", ""))
        outro = self.dialogo()
        self.clicar(outro, "Continuar")
        self.assertEqual(outro.resultado(), ("continuar", ""))

    def test_fechar_pelo_x_ou_esc_nao_perde_o_tempo(self):
        dialogo = self.dialogo()
        QTest.keyClick(dialogo, Qt.Key.Key_Escape)
        self.assertEqual(dialogo.resultado(), ("continuar", ""))
        outro = self.dialogo()
        outro.close()
        self.assertEqual(outro.resultado(), ("continuar", ""))

    def test_clicar_numa_atividade_da_lista_preenche_o_campo(self):
        dialogo = self.dialogo(sugestao="")
        item = dialogo.lista.item(1)
        QTest.mouseClick(dialogo.lista.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, dialogo.lista.visualItemRect(item).center())
        self.assertEqual(dialogo.campo.text(), "Inglês")

    def test_duplo_clique_numa_atividade_da_lista_grava_com_ela(self):
        dialogo = self.dialogo(sugestao="")
        self.duplo_clique(dialogo.lista, dialogo.lista.item(1))
        self.assertTrue(self.aceito(dialogo))
        self.assertEqual(dialogo.resultado(), ("gravar", "Inglês"))

    def test_sem_atividades_a_lista_some(self):
        dialogo = self.dialogo(atividades=())
        self.assertFalse(dialogo.lista.isVisible())

    def test_enter_no_campo_grava(self):
        dialogo = self.dialogo()
        QTest.keyClick(dialogo.campo, Qt.Key.Key_Return)
        self.assertEqual(dialogo.resultado(), ("gravar", "Google Data Analytics"))

    def test_o_campo_ja_vem_com_o_foco_e_a_sugestao_selecionada(self):
        dialogo = self.dialogo()
        self.assertTrue(dialogo.campo.hasFocus() or dialogo.focusWidget() is dialogo.campo)
        self.assertEqual(dialogo.campo.selectedText(), "Google Data Analytics")


class Limite(ComDialogo):
    def dialogo(self, minutos=180, paleta=PEDRA):
        qapp()
        return self.abrir(DialogoLimite(paleta, "League of Legends", minutos))

    def test_comeca_com_o_limite_atual(self):
        dialogo = self.dialogo(90)
        self.assertEqual((dialogo.horas.value(), dialogo.minutos_campo.value()), (1, 30))
        self.assertIn("League of Legends", dialogo.l_titulo.text())

    def test_tres_horas_e_zero_minutos_dao_180(self):
        dialogo = self.dialogo(90)
        dialogo.horas.setValue(3)
        dialogo.minutos_campo.setValue(0)
        self.clicar(dialogo, "Salvar")
        self.assertTrue(self.aceito(dialogo))
        self.assertEqual(dialogo.minutos(), 180)

    def test_25_horas_mostra_o_erro_e_nao_fecha(self):
        dialogo = self.dialogo()
        dialogo.horas.setValue(25)
        dialogo.minutos_campo.setValue(0)
        self.clicar(dialogo, "Salvar")
        self.assertFalse(self.aceito(dialogo))
        self.assertTrue(dialogo.isVisible())
        self.assertTrue(dialogo.l_aviso.isVisible())
        self.assertIn("entre 1 minuto e 24 horas", dialogo.l_aviso.text())
        self.assertIsNone(dialogo.minutos())

    def test_zero_horas_e_zero_minutos_tambem_e_recusado(self):
        dialogo = self.dialogo()
        dialogo.horas.setValue(0)
        dialogo.minutos_campo.setValue(0)
        self.clicar(dialogo, "Salvar")
        self.assertTrue(dialogo.isVisible())

    def test_minutos_acima_de_59_sao_recusados(self):
        dialogo = self.dialogo()
        dialogo.horas.setValue(1)
        dialogo.minutos_campo.setValue(75)
        self.clicar(dialogo, "Salvar")
        self.assertTrue(dialogo.isVisible())

    def test_corrigir_depois_do_erro_esconde_o_aviso_e_salva(self):
        dialogo = self.dialogo()
        dialogo.horas.setValue(25)
        self.clicar(dialogo, "Salvar")
        dialogo.horas.setValue(2)
        dialogo.minutos_campo.setValue(15)
        self.clicar(dialogo, "Salvar")
        self.assertEqual(dialogo.minutos(), 135)
        self.assertTrue(self.aceito(dialogo))

    def test_24_horas_exatas_e_1_minuto_sao_validos(self):
        dialogo = self.dialogo()
        dialogo.horas.setValue(24)
        dialogo.minutos_campo.setValue(0)
        self.clicar(dialogo, "Salvar")
        self.assertEqual(dialogo.minutos(), 1440)
        outro = self.dialogo()
        outro.horas.setValue(0)
        outro.minutos_campo.setValue(1)
        self.clicar(outro, "Salvar")
        self.assertEqual(outro.minutos(), 1)

    def test_cancelar_nao_devolve_nada(self):
        dialogo = self.dialogo()
        dialogo.horas.setValue(5)
        self.clicar(dialogo, "Cancelar")
        self.assertFalse(self.aceito(dialogo))
        self.assertIsNone(dialogo.minutos())


class Programa(ComDialogo):
    PROGRAMAS = [("Discord.exe", "Discord.exe   |   Discord"), ("chrome.exe", "chrome.exe   |   YouTube")]
    DESTINOS = [("Novo contador (tempo próprio)", None), ("Dividir o tempo com League of Legends", "lol")]

    def dialogo(self, programas=None, validar=None, paleta=PEDRA):
        qapp()
        return self.abrir(DialogoPrograma(paleta, programas or self.PROGRAMAS, self.DESTINOS, validar))

    def test_lista_os_programas_e_os_destinos_com_o_primeiro_marcado(self):
        dialogo = self.dialogo()
        self.assertEqual([dialogo.lista.item(i).text() for i in range(2)], [p[1] for p in self.PROGRAMAS])
        self.assertEqual(dialogo.destinos.count(), 2)
        self.assertEqual(dialogo.destinos.currentRow(), 0)
        self.assertEqual(dialogo.lista.selectedItems(), [])  # a pessoa escolhe

    def test_adicionar_devolve_o_exe_e_o_destino(self):
        dialogo = self.dialogo()
        dialogo.lista.setCurrentRow(1)
        dialogo.destinos.setCurrentRow(1)
        self.clicar(dialogo, "Adicionar")
        self.assertTrue(self.aceito(dialogo))
        self.assertEqual(dialogo.escolha(), ("chrome.exe", "lol"))

    def test_novo_contador_devolve_destino_nenhum(self):
        dialogo = self.dialogo()
        dialogo.lista.setCurrentRow(0)
        self.clicar(dialogo, "Adicionar")
        self.assertEqual(dialogo.escolha(), ("Discord.exe", None))

    def test_duplo_clique_no_programa_adiciona(self):
        dialogo = self.dialogo()
        self.duplo_clique(dialogo.lista, dialogo.lista.item(0))
        self.assertTrue(self.aceito(dialogo))
        self.assertEqual(dialogo.escolha(), ("Discord.exe", None))

    def test_sem_selecao_nao_fecha_e_avisa(self):
        dialogo = self.dialogo()
        self.clicar(dialogo, "Adicionar")
        self.assertTrue(dialogo.isVisible())
        self.assertFalse(self.aceito(dialogo))
        self.assertEqual(dialogo.l_aviso.text(), "Escolha um programa na lista.")
        self.assertIsNone(dialogo.escolha())

    def test_um_programa_so_ja_vem_selecionado(self):
        dialogo = self.dialogo([("C:/jogos/lol.exe", "C:/jogos/lol.exe")])
        self.assertEqual(dialogo.lista.currentRow(), 0)
        self.clicar(dialogo, "Adicionar")
        self.assertEqual(dialogo.escolha(), ("C:/jogos/lol.exe", None))

    def test_cancelar_nao_devolve_nada(self):
        dialogo = self.dialogo()
        dialogo.lista.setCurrentRow(0)
        self.clicar(dialogo, "Cancelar")
        self.assertFalse(self.aceito(dialogo))
        self.assertIsNone(dialogo.escolha())

    def test_validacao_do_chamador_mantem_o_dialogo_aberto_com_o_erro(self):
        chamadas = []

        def validar(exe, destino):
            chamadas.append((exe, destino))
            return "Esse programa já tem contador." if len(chamadas) == 1 else None

        dialogo = self.dialogo(validar=validar)
        dialogo.lista.setCurrentRow(0)
        self.clicar(dialogo, "Adicionar")
        self.assertTrue(dialogo.isVisible())
        self.assertEqual(dialogo.l_aviso.text(), "Esse programa já tem contador.")
        dialogo.lista.setCurrentRow(1)
        self.clicar(dialogo, "Adicionar")
        self.assertTrue(self.aceito(dialogo))
        self.assertEqual(chamadas, [("Discord.exe", None), ("chrome.exe", None)])


class Tema(ComDialogo):
    def todos(self, paleta):
        qapp()
        return [
            DialogoAtividade(paleta),
            DialogoGravar(paleta, 2832.0, ["Curso online"], "Curso online"),
            DialogoPrograma(paleta, Programa.PROGRAMAS, Programa.DESTINOS),
            DialogoLimite(paleta, "Discord", 60),
        ]

    def test_o_qss_sai_da_paleta(self):
        for paleta in (PEDRA, SALVIA):
            folha = qss(paleta)
            for cor in (paleta.fundo, paleta.texto, paleta.suave, paleta.alerta, paleta.alerta_texto):
                self.assertIn(css(cor), folha)

    def test_cada_dialogo_recebe_o_qss_da_paleta(self):
        for paleta in (PEDRA, SALVIA):
            for dialogo in self.todos(paleta):
                self.addCleanup(dialogo.close)
                self.assertEqual(dialogo.styleSheet(), qss(paleta))

    def test_aplicar_paleta_troca_o_qss_e_os_botoes(self):
        dialogo = self.abrir(DialogoLimite(PEDRA, "Discord", 60))
        dialogo.aplicar_paleta(SALVIA)
        self.assertEqual(dialogo.styleSheet(), qss(SALVIA))
        self.assertTrue(all(b._paleta is SALVIA for b in dialogo.findChildren(BotaoTexto)))

    def test_alvos_de_clique_de_pelo_menos_36_px(self):
        for dialogo in self.todos(PEDRA):
            self.abrir(dialogo)
            for botao in dialogo.findChildren(BotaoTexto):
                self.assertGreaterEqual(botao.height(), 36, (type(dialogo).__name__, botao.text()))
            for lista in dialogo.findChildren(QListWidget):
                if lista.count():
                    self.assertGreaterEqual(lista.sizeHintForRow(0), 36, type(dialogo).__name__)

    def test_imagens_dos_quatro_dialogos_nos_dois_temas(self):
        nomes = ("atividade", "gravar", "programa", "limite")
        for paleta, tema in ((PEDRA, "pedra"), (SALVIA, "salvia")):
            dialogos = self.todos(paleta)
            dialogos[0].receber(OPCOES)
            for nome, dialogo in zip(nomes, dialogos):
                self.abrir(dialogo)
                self.assertTrue(renderizar(dialogo, f"dialogo-{tema}-{nome}").exists())


if __name__ == "__main__":
    unittest.main()
