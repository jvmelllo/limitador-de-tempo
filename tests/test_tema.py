import unittest

from limitador.tema import MODOS, PEDRA, SALVIA, contraste, escolher_paleta, hex_cor


class Cores(unittest.TestCase):
    def test_hex_cor_com_e_sem_alfa(self):
        self.assertEqual(hex_cor("#7c9c85"), (124, 156, 133, 255))
        self.assertEqual(hex_cor("#ffffff", 0.68), (255, 255, 255, 173))

    def test_hex_cor_invalida(self):
        with self.assertRaises(ValueError):
            hex_cor("#abc")

    def test_pedra_claro(self):
        p = PEDRA
        self.assertFalse(p.escuro)
        self.assertEqual(p.fundo, hex_cor("#e1e3df"))
        self.assertEqual(p.texto, hex_cor("#2d302e"))
        self.assertEqual(p.suave, hex_cor("#5d6461"))
        self.assertEqual(p.acento, hex_cor("#7c9c85"))
        self.assertEqual(p.acento_texto, hex_cor("#4c6b55"))
        self.assertEqual(p.botao, hex_cor("#4c6b55"))
        self.assertEqual(p.acento2, hex_cor("#7a90aa"))
        self.assertEqual(p.jogo, hex_cor("#c4955c"))
        self.assertEqual(p.jogo_texto, hex_cor("#7d5626"))
        self.assertEqual(p.outro, hex_cor("#a1a7a3"))
        self.assertEqual(p.alerta, hex_cor("#ad5a4f"))
        self.assertEqual(p.alerta_texto, hex_cor("#ffffff"))
        self.assertEqual(p.botao_texto, hex_cor("#ffffff"))
        self.assertEqual(p.vidro_forte, hex_cor("#fafaf8", 0.72))
        self.assertEqual(p.cartao, hex_cor("#ffffff", 0.68))
        self.assertEqual(p.conteudo, hex_cor("#ffffff", 0.5))
        self.assertEqual(p.trilha, hex_cor("#2d302e", 0.09))
        self.assertEqual(p.borda, hex_cor("#ffffff", 0.8))

    def test_salvia_escuro(self):
        p = SALVIA
        self.assertTrue(p.escuro)
        self.assertEqual(p.fundo, hex_cor("#1b2220"))
        self.assertEqual(p.texto, hex_cor("#e8efeb"))
        self.assertEqual(p.suave, hex_cor("#b2c1ba"))
        for cor in (p.acento, p.acento_texto, p.botao):
            self.assertEqual(cor, hex_cor("#9cc8b2"))
        self.assertEqual(p.acento2, hex_cor("#a6c0d8"))
        self.assertEqual(p.jogo, hex_cor("#e0c18f"))
        self.assertEqual(p.jogo_texto, hex_cor("#e0c18f"))
        self.assertEqual(p.outro, hex_cor("#8e9c96"))
        self.assertEqual(p.alerta, hex_cor("#c98e86"))
        self.assertEqual(p.alerta_texto, hex_cor("#2a1512"))
        self.assertEqual(p.botao_texto, hex_cor("#13241c"))
        self.assertEqual(p.vidro_forte, hex_cor("#181f1d", 0.66))
        self.assertEqual(p.cartao, hex_cor("#e2ece7", 0.06))
        self.assertEqual(p.trilha, hex_cor("#e2ece7", 0.12))
        self.assertEqual(p.borda, hex_cor("#e2ece7", 0.14))
        self.assertEqual(p.conteudo, hex_cor("#e2ece7", 0.05))


class Escolha(unittest.TestCase):
    def test_automatico_segue_o_sistema(self):
        self.assertIs(escolher_paleta("automatico", True), SALVIA)
        self.assertIs(escolher_paleta("automatico", False), PEDRA)

    def test_automatico_com_esquema_desconhecido_vira_claro(self):
        self.assertIs(escolher_paleta("automatico", None), PEDRA)

    def test_modo_forcado_ignora_o_sistema(self):
        self.assertIs(escolher_paleta("claro", True), PEDRA)
        self.assertIs(escolher_paleta("escuro", False), SALVIA)

    def test_modo_invalido(self):
        with self.assertRaises(ValueError):
            escolher_paleta("roxo", False)

    def test_modos(self):
        self.assertEqual(MODOS, ("automatico", "claro", "escuro"))


class Contraste(unittest.TestCase):
    def test_preto_no_branco(self):
        self.assertAlmostEqual(contraste((0, 0, 0, 255), (255, 255, 255, 255)), 21.0, places=1)

    def test_pares_de_leitura_nas_duas_paletas(self):
        for p in (PEDRA, SALVIA):
            for a, b in (
                (p.texto, p.fundo),
                (p.suave, p.fundo),
                (p.alerta_texto, p.alerta),
                (p.botao_texto, p.botao),
            ):
                self.assertGreaterEqual(contraste(a, b), 4.5, p.nome)


if __name__ == "__main__":
    unittest.main()
