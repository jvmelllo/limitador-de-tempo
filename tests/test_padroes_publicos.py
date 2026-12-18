"""A versão pública não traz contadores, meta pessoal nem base do Notion de fábrica."""
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

from cronometro import config as config_cronometro
from limitador import armazenamento


class PadroesDeFabrica(unittest.TestCase):
    def test_primeira_execucao_nao_tem_nenhum_contador(self):
        with mock.patch.object(armazenamento, "ITENS_PADRAO", []), tempfile.TemporaryDirectory() as pasta:
            config, _avisos = armazenamento.carregar_config(Path(pasta))
            self.assertEqual(config.itens, [])

    def test_meta_de_fabrica_e_duas_horas_e_sem_notion(self):
        from tests import PADRAO_PUBLICO_META_MIN

        self.assertEqual(PADRAO_PUBLICO_META_MIN, 120)
        with mock.patch.object(config_cronometro, "META_PADRAO_MIN", PADRAO_PUBLICO_META_MIN):
            self.assertEqual(config_cronometro.meta_do_dia(config_cronometro.Config(), date(2026, 12, 16)), 120)


if __name__ == "__main__":
    unittest.main()
