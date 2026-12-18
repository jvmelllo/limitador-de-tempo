import unittest

from cronometro.posicao import MARGEM, canto_superior_esquerdo, escolher_monitor, posicao_visivel


class Escolha(unittest.TestCase):
    def test_prefere_o_secundario(self):
        monitores = [(0, 0, 1920, 1080, True), (1920, 0, 1920, 1080, False)]
        self.assertEqual(escolher_monitor(monitores), (1920, 0, 1920, 1080))

    def test_so_um_monitor_usa_o_principal(self):
        self.assertEqual(escolher_monitor([(0, 0, 1920, 1080, True)]), (0, 0, 1920, 1080))

    def test_secundario_a_esquerda_com_coordenadas_negativas(self):
        monitores = [(0, 0, 1920, 1080, True), (-1920, 0, 1920, 1080, False)]
        self.assertEqual(escolher_monitor(monitores), (-1920, 0, 1920, 1080))

    def test_sem_monitor_nenhum_erro(self):
        with self.assertRaises(ValueError):
            escolher_monitor([])


class Canto(unittest.TestCase):
    def test_canto_superior_esquerdo_com_folga(self):
        self.assertEqual(canto_superior_esquerdo((-1920, 0, 1920, 1080)), (-1908, 12))


MONITORES = [(0, 0, 1920, 1080, True), (1920, 0, 1920, 1080, False)]
TAMANHO = (330, 200)


class Visivel(unittest.TestCase):
    def test_dentro_do_monitor_fica_igual(self):
        self.assertEqual(posicao_visivel((2000, 100), TAMANHO, MONITORES), (2000, 100))

    def test_monitor_desligado_vai_para_o_canto_do_escolhido(self):
        self.assertEqual(posicao_visivel((5000, 100), TAMANHO, MONITORES), (1920 + MARGEM, MARGEM))
        self.assertEqual(posicao_visivel((-4000, 100), TAMANHO, MONITORES), (1920 + MARGEM, MARGEM))

    def test_parcialmente_fora_e_empurrada_para_dentro(self):
        self.assertEqual(posicao_visivel((3700, 100), TAMANHO, MONITORES), (3840 - 330, 100))
        self.assertEqual(posicao_visivel((-100, 50), TAMANHO, MONITORES), (0, 50))
        self.assertEqual(posicao_visivel((100, -50), TAMANHO, MONITORES), (100, 0))
        self.assertEqual(posicao_visivel((100, 1000), TAMANHO, MONITORES), (100, 1080 - 200))

    def test_entre_dois_monitores_fica_no_que_tem_mais_area(self):
        self.assertEqual(posicao_visivel((1700, 100), TAMANHO, MONITORES), (1920 - 330, 100))
        self.assertEqual(posicao_visivel((1800, 100), TAMANHO, MONITORES), (1920, 100))

    def test_sem_monitores_usa_so_a_margem(self):
        self.assertEqual(posicao_visivel((500, 500), TAMANHO, []), (MARGEM, MARGEM))

    def test_janela_maior_que_o_monitor_cola_no_canto(self):
        self.assertEqual(posicao_visivel((50, 50), (4000, 300), [(0, 0, 1920, 1080, True)]), (0, 50))


if __name__ == "__main__":
    unittest.main()
