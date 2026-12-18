import ctypes
import os
import sys
import unittest
from unittest import mock

from limitador.sistema import (
    ASFW_QUALQUER,
    HWND_TOPMOST,
    SPI_GETCLIENTAREAANIMATION,
    SWP_NOSIZE_NOMOVE_NOACTIVATE,
    SistemaWindows,
    animacoes_ligadas,
    comando_inicio,
    filtrar_programas,
    nome_do_computador,
    permitir_primeiro_plano,
)


class Sistema(unittest.TestCase):
    def test_comando_de_inicio_com_espacos_no_caminho(self):
        comando = comando_inicio(r"C:\Program Files\Python\pythonw.exe", r"C:\dev\limitador\iniciar.pyw")
        self.assertEqual(
            comando,
            '"C:\\Program Files\\Python\\pythonw.exe" "C:\\dev\\limitador\\iniciar.pyw" --minimizado',
        )

    def test_filtrar_programas_remove_repetidos_e_itens_do_windows(self):
        janelas = [
            ("opera.exe", "Aba 1"),
            ("explorer.exe", "Downloads"),
            ("Code.exe", "projeto"),
            ("OPERA.EXE", "Aba 2"),
            ("ApplicationFrameHost.exe", "Calculadora"),
            ("TextInputHost.exe", "Entrada"),
        ]
        self.assertEqual(filtrar_programas(janelas), [("Code.exe", "projeto"), ("opera.exe", "Aba 1")])


class AvisosNoTopo(unittest.TestCase):
    def test_topo_poe_a_janela_por_cima_sem_ativar_nem_mexer(self):
        sistema = SistemaWindows.__new__(SistemaWindows)  # sem carregar o Windows
        sistema._posicionar = mock.Mock()
        sistema.topo(1234)
        sistema._posicionar.assert_called_once_with(1234, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOSIZE_NOMOVE_NOACTIVATE)


class Plataforma(unittest.TestCase):
    def test_animacoes_ligadas_fora_do_windows(self):
        with mock.patch.object(sys, "platform", "linux"):
            self.assertTrue(animacoes_ligadas())

    def test_animacoes_no_windows_leem_a_configuracao_do_sistema(self):
        for valor in (0, 1):
            with self.subTest(valor=valor):
                chamadas = []

                def consultar(acao, inteiro, ponteiro, flags, valor=valor):
                    chamadas.append(acao)
                    ponteiro.contents.value = valor
                    return 1

                class Dll:
                    SystemParametersInfoW = staticmethod(consultar)

                with mock.patch.object(sys, "platform", "win32"), mock.patch.object(
                    ctypes, "WinDLL", create=True, return_value=Dll()
                ):
                    self.assertEqual(animacoes_ligadas(), bool(valor))
                self.assertEqual(chamadas, [SPI_GETCLIENTAREAANIMATION])

    def test_animacoes_ligadas_se_o_windows_recusar_a_consulta(self):
        class Dll:
            SystemParametersInfoW = staticmethod(lambda *args: 0)

        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(
            ctypes, "WinDLL", create=True, return_value=Dll()
        ):
            self.assertTrue(animacoes_ligadas())

    def test_primeiro_plano_fora_do_windows_nao_faz_nada(self):
        with mock.patch.object(sys, "platform", "linux"):
            permitir_primeiro_plano()

    def test_no_windows_libera_o_primeiro_plano_para_qualquer_processo(self):
        chamadas = []

        class Dll:
            AllowSetForegroundWindow = staticmethod(lambda quem: chamadas.append(quem) or 1)

        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(
            ctypes, "WinDLL", create=True, return_value=Dll()
        ):
            permitir_primeiro_plano()
        self.assertEqual(chamadas, [ASFW_QUALQUER])

    def test_primeiro_plano_negado_pelo_windows_nao_derruba(self):
        class Dll:
            AllowSetForegroundWindow = staticmethod(lambda quem: (_ for _ in ()).throw(OSError("recusado")))

        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(
            ctypes, "WinDLL", create=True, return_value=Dll()
        ):
            permitir_primeiro_plano()

    def test_nome_do_computador_le_computername(self):
        with mock.patch.dict(os.environ, {"COMPUTERNAME": "PC-TESTE"}):
            self.assertEqual(nome_do_computador(), "PC-TESTE")

    def test_nome_do_computador_sem_a_variavel_usa_o_hostname(self):
        ambiente = {k: v for k, v in os.environ.items() if k != "COMPUTERNAME"}
        with mock.patch.dict(os.environ, ambiente, clear=True), mock.patch(
            "limitador.sistema.socket.gethostname", return_value="notebook"
        ):
            self.assertEqual(nome_do_computador(), "notebook")


if __name__ == "__main__":
    unittest.main()
