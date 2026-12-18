import unittest
from datetime import datetime, timedelta

from cronometro.controle import Cronometro


class Relogio:
    def __init__(self):
        self.agora = datetime(2026, 12, 15, 19, 0)

    def __call__(self):
        return self.agora

    def passar(self, segundos):
        self.agora += timedelta(seconds=segundos)


class Cronometragem(unittest.TestCase):
    def setUp(self):
        self.relogio = Relogio()
        self.cronometro = Cronometro(self.relogio)

    def test_play_conta_o_tempo_rodando(self):
        self.cronometro.play()
        self.relogio.passar(10)
        self.assertEqual(self.cronometro.decorrido_seg(), 10)
        self.assertTrue(self.cronometro.em_andamento())

    def test_pausa_nao_conta(self):
        self.cronometro.play()
        self.relogio.passar(10)
        self.cronometro.pausar()
        self.relogio.passar(100)
        self.assertEqual(self.cronometro.decorrido_seg(), 10)
        self.assertFalse(self.cronometro.em_andamento())

    def test_retomar_soma_os_trechos(self):
        self.cronometro.play()
        self.relogio.passar(10)
        self.cronometro.pausar()
        self.relogio.passar(100)
        self.cronometro.play()
        self.relogio.passar(5)
        self.assertEqual(self.cronometro.decorrido_seg(), 15)

    def test_parar_grava_so_o_tempo_efetivo(self):
        self.cronometro.play()
        self.relogio.passar(10)
        self.cronometro.pausar()
        self.relogio.passar(100)
        self.cronometro.play()
        self.relogio.passar(5)
        self.cronometro.pausar()
        sessao = self.cronometro.parar("Curso online", "Estudo")
        self.assertEqual(sessao.atividade, "Curso online")
        self.assertEqual(sessao.segundos, 15)
        self.assertEqual(sessao.inicio, datetime(2026, 12, 15, 19, 0))
        self.assertEqual(sessao.evento, "Estudo")

    def test_menos_de_um_segundo_nao_grava(self):
        self.cronometro.play()
        self.relogio.passar(0.5)
        self.assertIsNone(self.cronometro.parar("Curso online"))

    def test_sem_atividade_nao_grava(self):
        self.cronometro.play()
        self.relogio.passar(10)
        self.assertIsNone(self.cronometro.parar("   "))

    def test_parar_zera_o_cronometro(self):
        self.cronometro.play()
        self.relogio.passar(10)
        self.cronometro.parar("Curso online")
        self.assertEqual(self.cronometro.decorrido_seg(), 0)
        self.assertFalse(self.cronometro.em_andamento())
        self.assertFalse(self.cronometro.iniciado())

    def test_parar_sem_nunca_ter_dado_play(self):
        self.assertIsNone(self.cronometro.parar("Curso online"))


if __name__ == "__main__":
    unittest.main()
