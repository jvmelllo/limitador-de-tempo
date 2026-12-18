import struct
import unittest
from pathlib import Path

from ferramentas import gerar_icones

RAIZ = Path(__file__).resolve().parent.parent
PS1 = RAIZ / "ferramentas" / "criar_atalhos.ps1"
BAT = RAIZ / "Criar atalhos.bat"


class MontarIco(unittest.TestCase):
    def test_cabecalho_entradas_e_deslocamentos_batem_com_os_bytes(self):
        pngs = [(16, b"PNG16"), (256, b"PNG256-maior")]
        ico = gerar_icones.montar_ico(pngs)
        reservado, tipo, quantidade = struct.unpack_from("<HHH", ico, 0)
        self.assertEqual((reservado, tipo, quantidade), (0, 1, 2))
        self.assertEqual(ico[:4], b"\x00\x00\x01\x00")
        esperado_largura = [16, 0]  # 256 é gravado como 0
        for posicao, (lado, png) in enumerate(pngs):
            largura, altura, cores, zero, planos, bits, tamanho, deslocamento = struct.unpack_from(
                "<BBBBHHII", ico, 6 + 16 * posicao
            )
            self.assertEqual((largura, altura), (esperado_largura[posicao],) * 2)
            self.assertEqual((cores, zero, planos, bits), (0, 0, 1, 32))
            self.assertEqual(tamanho, len(png))
            self.assertEqual(ico[deslocamento : deslocamento + tamanho], png)
        self.assertEqual(len(ico), 6 + 16 * 2 + sum(len(png) for _, png in pngs))

    def test_sem_imagens_e_recusado(self):
        with self.assertRaises(ValueError):
            gerar_icones.montar_ico([])

    def test_lado_fora_de_1_a_256_e_recusado(self):
        for lado in (0, 257):
            with self.subTest(lado=lado), self.assertRaises(ValueError):
                gerar_icones.montar_ico([(lado, b"x")])


class ArquivosGerados(unittest.TestCase):
    def test_os_tres_icones_existem_com_quatro_tamanhos(self):
        for nome in ("limitador", "cronometro", "pc"):
            with self.subTest(nome=nome):
                dados = (RAIZ / "icones" / f"{nome}.ico").read_bytes()
                self.assertEqual(dados[:4], b"\x00\x00\x01\x00")
                self.assertEqual(struct.unpack_from("<H", dados, 4)[0], 4)
                larguras = [struct.unpack_from("<B", dados, 6 + 16 * i)[0] for i in range(4)]
                self.assertEqual(larguras, [16, 32, 48, 0])
                for i in range(4):  # cada imagem é um PNG de verdade
                    tamanho, deslocamento = struct.unpack_from("<II", dados, 6 + 16 * i + 8)
                    self.assertEqual(dados[deslocamento : deslocamento + 8], b"\x89PNG\r\n\x1a\n")
                    self.assertGreater(tamanho, 100)


class Atalhos(unittest.TestCase):
    def setUp(self):
        self.ps1 = PS1.read_text(encoding="utf-8")

    def test_tres_atalhos_com_os_argumentos_certos(self):
        for texto in (
            "Limitador de Tempo",
            "Cronômetro",
            "PC ligado",
            "--mostrar painel",
            "--mostrar cronometro",
            "--mostrar pc",
        ):
            with self.subTest(texto=texto):
                self.assertIn(texto, self.ps1)

    def test_usa_a_area_de_trabalho_do_usuario_e_nao_caminhos_fixos(self):
        self.assertIn("[Environment]::GetFolderPath('Desktop')", self.ps1)
        for fixo in ("C:\\Users", "C:\\dev", "pc-de-teste", "fulano"):
            with self.subTest(fixo=fixo):
                self.assertNotIn(fixo, self.ps1)

    def test_aponta_para_o_pythonw_o_lancador_e_os_icones(self):
        for texto in ("pythonw.exe", "iniciar.pyw", "icones", "WScript.Shell", "WorkingDirectory"):
            with self.subTest(texto=texto):
                self.assertIn(texto, self.ps1)

    def test_o_bat_chama_o_ps1_sem_perfil_e_sem_travar_na_politica_de_execucao(self):
        bat = BAT.read_text(encoding="utf-8")
        self.assertIn("-NoProfile", bat)
        self.assertIn("-ExecutionPolicy Bypass", bat)
        self.assertIn("criar_atalhos.ps1", bat)

    def test_o_bat_termina_com_crlf_e_o_ps1_tem_bom_para_os_acentos(self):
        self.assertIn(b"\r\n", BAT.read_bytes())
        self.assertTrue(PS1.read_bytes().startswith(b"\xef\xbb\xbf"))  # PowerShell 5 lê UTF-8 só com BOM


if __name__ == "__main__":
    unittest.main()
