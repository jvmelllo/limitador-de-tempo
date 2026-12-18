import unittest

from limitador.contador import Situacao
from limitador.modelo import Item
from limitador.textos import linha_do_item, texto_centro, texto_faixa, texto_previo


def situacao(usado, aberto=True, limite=180, nome="League of Legends"):
    item = Item("x", nome, ["a.exe", "b.exe"], limite)
    restante = limite * 60 - usado
    return Situacao(item, aberto, usado, restante, restante <= 0)


class Textos(unittest.TestCase):
    def test_faixa_traz_nome_limite_e_excesso(self):
        self.assertEqual(
            texto_faixa([situacao(180 * 60 + 12)]),
            "League of Legends: limite de 3h00 atingido. Termine e feche.  +00:12",
        )

    def test_faixa_com_dois_programas_usa_uma_linha_para_cada(self):
        texto = texto_faixa([situacao(180 * 60), situacao(60, limite=1, nome="Discord")])
        self.assertEqual(len(texto.splitlines()), 2)

    def test_centro_pede_para_fechar(self):
        texto = texto_centro([situacao(192 * 60)])
        for trecho in ("TEMPO ESGOTADO", "League of Legends", "3h12", "+12:00", "Feche o programa", "arraste"):
            self.assertIn(trecho, texto)

    def test_aviso_previo(self):
        item = situacao(0).item
        self.assertEqual(
            texto_previo([(item, 30)]),
            "League of Legends: restam menos de 30 minutos do limite de hoje.",
        )

    def test_linha_da_tabela(self):
        self.assertEqual(
            linha_do_item(situacao(12 * 60)),
            ("League of Legends", "a.exe, b.exe", "0h12", "3h00", "Contando, restam 2h48"),
        )
        self.assertEqual(linha_do_item(situacao(0, aberto=False))[4], "Fechado, restam 3h00")
        self.assertEqual(linha_do_item(situacao(180 * 60))[4], "Esgotado")


if __name__ == "__main__":
    unittest.main()
