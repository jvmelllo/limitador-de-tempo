import unittest
from datetime import date, datetime

from cronometro.tempo import Dia, Sessao, formatar_duracao, formatar_hms, formatar_saldo, somar_dia


class Sessoes(unittest.TestCase):
    def test_duracao_e_o_tempo_efetivo(self):
        s = Sessao("Estudo", datetime(2026, 12, 15, 10, 0), 1800)
        self.assertEqual(s.duracao_seg(), 1800)
        self.assertEqual(s.fim, datetime(2026, 12, 15, 10, 30))

    def test_duracao_nunca_negativa(self):
        self.assertEqual(Sessao("x", datetime(2026, 12, 15, 10, 0), -5).duracao_seg(), 0)

    def test_soma_so_as_sessoes_do_dia(self):
        sessoes = [
            Sessao("a", datetime(2026, 12, 15, 9, 0), 3600),
            Sessao("b", datetime(2026, 12, 15, 20, 0), 1800),
            Sessao("c", datetime(2026, 12, 16, 9, 0), 7200),
        ]
        self.assertEqual(somar_dia(sessoes, date(2026, 12, 15)), 5400)

    def test_sessao_que_cruza_meia_noite_entra_no_dia_do_inicio(self):
        sessoes = [Sessao("a", datetime(2026, 12, 15, 23, 30), 3600)]
        self.assertEqual(somar_dia(sessoes, date(2026, 12, 15)), 3600)
        self.assertEqual(somar_dia(sessoes, date(2026, 12, 16)), 0)


class Dias(unittest.TestCase):
    def test_percentual(self):
        self.assertAlmostEqual(Dia(date(2026, 12, 15), 180, 7200).percentual(), 66.67, places=2)

    def test_percentual_passa_de_100(self):
        self.assertAlmostEqual(Dia(date(2026, 12, 15), 180, 4 * 3600).percentual(), 133.33, places=2)

    def test_percentual_com_meta_zero(self):
        self.assertEqual(Dia(date(2026, 12, 15), 0, 100).percentual(), 0)

    def test_saldo_negativo_quando_falta(self):
        d = Dia(date(2026, 12, 15), 180, 3600)
        self.assertEqual(d.saldo_seg(), -7200)
        self.assertEqual(d.extra_seg(), 0)

    def test_saldo_positivo_e_extra(self):
        d = Dia(date(2026, 12, 15), 180, 3 * 3600 + 1800)
        self.assertEqual(d.saldo_seg(), 1800)
        self.assertEqual(d.extra_seg(), 1800)


class Textos(unittest.TestCase):
    def test_formatar_duracao(self):
        self.assertEqual(formatar_duracao(3 * 3600 + 12 * 60 + 59), "3h12")
        self.assertEqual(formatar_duracao(0), "0h00")

    def test_formatar_hms(self):
        self.assertEqual(formatar_hms(2832), "00:47:12")
        self.assertEqual(formatar_hms(0), "00:00:00")
        self.assertEqual(formatar_hms(100 * 3600 + 59.9), "100:00:59")
        self.assertEqual(formatar_hms(-5), "00:00:00")

    def test_formatar_saldo(self):
        self.assertEqual(formatar_saldo(-4800), "faltam 1h20")
        self.assertEqual(formatar_saldo(2100), "+0h35 extra")
        self.assertEqual(formatar_saldo(0), "meta cumprida")


if __name__ == "__main__":
    unittest.main()
