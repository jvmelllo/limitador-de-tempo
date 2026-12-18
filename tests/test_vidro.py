import ctypes
import sys
import unittest
from unittest import mock

from limitador.ui import vidro


class DwmFalso:
    def __init__(self, resultados=None):
        self.chamadas = []
        self.margens = []
        self.resultados = resultados or {}

    def DwmSetWindowAttribute(self, hwnd, atributo, referencia, tamanho):
        self.chamadas.append((hwnd, atributo, referencia._obj.value))
        return self.resultados.get(atributo, 0)

    def DwmExtendFrameIntoClientArea(self, hwnd, margens):
        self.margens.append(hwnd)
        return self.resultados.get("margens", 0)


class Constantes(unittest.TestCase):
    def test_numeros_da_api_do_windows(self):
        self.assertEqual(vidro.DWMWA_USE_IMMERSIVE_DARK_MODE, 20)
        self.assertEqual(vidro.DWMWA_WINDOW_CORNER_PREFERENCE, 33)
        self.assertEqual(vidro.DWMWA_SYSTEMBACKDROP_TYPE, 38)
        self.assertEqual(vidro.DWMSBT_TRANSIENTWINDOW, 3)


class AplicarVidro(unittest.TestCase):
    def test_fora_do_windows_devolve_falso(self):
        with mock.patch.object(sys, "platform", "linux"):
            self.assertIs(vidro.aplicar_vidro(0, True), False)

    def test_no_windows_aplica_os_tres_atributos(self):
        dwm = DwmFalso()
        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(vidro, "_dwmapi", lambda: dwm):
            self.assertIs(vidro.aplicar_vidro(5, True), True)
        self.assertEqual(
            {(a, v) for _, a, v in dwm.chamadas},
            {(20, 1), (33, 2), (38, 3)},
        )
        self.assertTrue(all(h == 5 for h, _, _ in dwm.chamadas))
        self.assertEqual(dwm.margens, [5])

    def test_tema_claro_manda_zero_no_modo_escuro(self):
        dwm = DwmFalso()
        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(vidro, "_dwmapi", lambda: dwm):
            vidro.aplicar_vidro(5, False)
        self.assertIn((20, 0), {(a, v) for _, a, v in dwm.chamadas})

    def test_uma_recusa_do_windows_devolve_falso(self):
        dwm = DwmFalso({38: 0x80070057})
        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(vidro, "_dwmapi", lambda: dwm):
            self.assertIs(vidro.aplicar_vidro(5, True), False)

    def test_biblioteca_ausente_devolve_falso(self):
        def quebrar():
            raise OSError("sem dwmapi")

        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(vidro, "_dwmapi", quebrar):
            self.assertIs(vidro.aplicar_vidro(5, True), False)


class RemoverVidro(unittest.TestCase):
    def test_fora_do_windows_devolve_falso(self):
        with mock.patch.object(sys, "platform", "linux"):
            self.assertIs(vidro.remover_vidro(0), False)

    def test_no_windows_tira_o_efeito_de_fundo_e_a_extensao_da_moldura(self):
        dwm = DwmFalso()
        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(vidro, "_dwmapi", lambda: dwm):
            self.assertIs(vidro.remover_vidro(7), True)
        self.assertEqual([(h, a, v) for h, a, v in dwm.chamadas], [(7, 38, vidro.DWMSBT_NENHUM)])
        self.assertEqual(dwm.margens, [7])
        self.assertEqual(vidro.DWMSBT_NENHUM, 1)

    def test_recusa_do_windows_devolve_falso(self):
        dwm = DwmFalso({38: 0x80070057})
        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(vidro, "_dwmapi", lambda: dwm):
            self.assertIs(vidro.remover_vidro(7), False)

    def test_biblioteca_ausente_devolve_falso(self):
        def quebrar():
            raise OSError("sem dwmapi")

        with mock.patch.object(sys, "platform", "win32"), mock.patch.object(vidro, "_dwmapi", quebrar):
            self.assertIs(vidro.remover_vidro(7), False)


if __name__ == "__main__":
    unittest.main()
