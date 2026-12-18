import unittest
from datetime import date, datetime

from cronometro.banco import estado_do_dia, montar_resumo
from cronometro.config import Config
from cronometro.tempo import Sessao

DIA = date(2026, 12, 15)


class Resumo(unittest.TestCase):
    def test_dia_sem_sessoes(self):
        self.assertEqual(
            montar_resumo([], Config(), DIA),
            {"meta": "3h00", "feito": "0h00", "percentual": "0%", "saldo": "faltam 3h00"},
        )

    def test_acima_da_meta(self):
        sessoes = [Sessao("a", datetime(2026, 12, 15, 9, 0), 4 * 3600)]
        resumo = montar_resumo(sessoes, Config(), DIA)
        self.assertEqual(resumo["percentual"], "133%")
        self.assertEqual(resumo["saldo"], "+1h00 extra")

    def test_meta_do_dia_alterada(self):
        resumo = montar_resumo([], Config(metas_min={"2026-12-15": 240}), DIA)
        self.assertEqual(resumo["meta"], "4h00")


class EstadoDoDia(unittest.TestCase):
    def test_em_andamento_soma_as_sessoes_e_o_cronometro_rodando(self):
        sessoes = [Sessao("a", datetime(2026, 12, 15, 9, 0), 3900)]
        estado = estado_do_dia(sessoes, Config(), DIA, 600)
        self.assertEqual(estado.feito_seg, 4500)
        self.assertAlmostEqual(estado.fracao, 0.4167, places=4)
        self.assertEqual(
            (estado.percentual, estado.feito, estado.meta, estado.saldo, estado.saldo_rotulo, estado.meta_min),
            ("42%", "1h15", "3h00", "1h45", "faltam", 180),
        )

    def test_acima_da_meta_e_extra_e_a_fracao_fica_em_1(self):
        sessoes = [Sessao("a", datetime(2026, 12, 15, 9, 0), 11400)]
        estado = estado_do_dia(sessoes, Config(), DIA, 0)
        self.assertEqual((estado.saldo, estado.saldo_rotulo, estado.fracao, estado.percentual), ("0h10", "extra", 1.0, "106%"))

    def test_so_conta_o_dia_pedido_e_usa_a_meta_alterada(self):
        sessoes = [Sessao("a", datetime(2026, 12, 14, 9, 0), 3600)]
        estado = estado_do_dia(sessoes, Config(metas_min={"2026-12-15": 240}), DIA, 0)
        self.assertEqual((estado.feito_seg, estado.meta, estado.saldo), (0, "4h00", "4h00"))

    def test_meta_batida_na_conta_certa(self):
        estado = estado_do_dia([], Config(), DIA, 10800)
        self.assertEqual((estado.saldo, estado.saldo_rotulo, estado.fracao), ("0h00", "extra", 1.0))


if __name__ == "__main__":
    unittest.main()
