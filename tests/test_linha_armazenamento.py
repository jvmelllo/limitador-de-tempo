import json
import tempfile
import unittest
from pathlib import Path

from limitador.armazenamento import ARQUIVO_LINHA, carregar_linha, salvar_linha
from limitador.periodos import LinhaDoTempo


class ArquivoDaLinha(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)

    def test_arquivo_ausente_devolve_linha_vazia_sem_mensagem(self):
        linha, mensagens = carregar_linha(self.pasta, "pc-de-teste")
        self.assertEqual((linha.dias, linha.dispositivo, mensagens), ({}, "pc-de-teste", []))

    def test_ida_e_volta(self):
        linha = LinhaDoTempo("pc-de-teste", {"2026-12-16": {"pc": [[9960, 9970]]}})
        salvar_linha(self.pasta, linha)
        lida, mensagens = carregar_linha(self.pasta, "pc-de-teste")
        self.assertEqual(lida.periodos("2026-12-16", "pc"), [(9960, 9970)])
        self.assertEqual(mensagens, [])
        dados = json.loads((self.pasta / ARQUIVO_LINHA).read_text(encoding="utf-8"))
        self.assertEqual(dados["dispositivo"], "pc-de-teste")

    def test_json_invalido_vira_linha_vazia_com_copia_e_aviso(self):
        (self.pasta / ARQUIVO_LINHA).write_text("{ isso nao e json", encoding="utf-8")
        linha, mensagens = carregar_linha(self.pasta, "pc-de-teste")
        self.assertEqual(linha.dias, {})
        self.assertEqual(len(mensagens), 1)
        self.assertIn("linha do tempo", mensagens[0])
        self.assertTrue((self.pasta / (ARQUIVO_LINHA + ".corrompido")).exists())

    def test_formato_errado_tambem_e_tratado_como_danificado(self):
        (self.pasta / ARQUIVO_LINHA).write_text(json.dumps({"dias": {"2026-12-16": {"pc": [[1]]}}}), encoding="utf-8")
        linha, mensagens = carregar_linha(self.pasta, "pc-de-teste")
        self.assertEqual((linha.dias, len(mensagens)), ({}, 1))


if __name__ == "__main__":
    unittest.main()
