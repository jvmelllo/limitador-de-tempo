import unittest
from datetime import datetime

from limitador.contador import (
    avancar,
    decidir_exibicao,
    dia_logico,
    formatar_duracao,
    formatar_excesso,
    validar_limite,
)
from limitador.modelo import Estado, Item

TARDE = datetime(2026, 12, 4, 15, 0)
CLIENTE = {"leagueclient.exe"}
PARTIDA = {"leagueclient.exe", "league of legends.exe"}


def lol(limite=180):
    return Item("lol", "League of Legends", ["LeagueClient.exe", "League of Legends.exe"], limite)


def discord(limite=180):
    return Item("discord.exe", "Discord", ["Discord.exe"], limite)


def estado_com(usado=0.0, avisos=None):
    return Estado("2026-12-04", {"lol": usado}, {"lol": list(avisos or [])})


def passo(estado, item, abertos=CLIENTE, delta=1, agora=TARDE, bloqueado=False):
    return avancar(estado, [item], abertos, agora, delta, bloqueado)


class Contagem(unittest.TestCase):
    def test_conta_enquanto_aberto(self):
        estado = Estado()
        resultado = passo(estado, lol())
        self.assertEqual(estado.usado["lol"], 1)
        self.assertTrue(resultado.situacoes[0].aberto)
        self.assertEqual(resultado.situacoes[0].restante_seg, 180 * 60 - 1)

    def test_nao_conta_fechado(self):
        estado = Estado()
        resultado = passo(estado, lol(), abertos=set())
        self.assertEqual(estado.usado.get("lol", 0), 0)
        self.assertFalse(resultado.situacoes[0].aberto)

    def test_varios_processos_do_mesmo_item_contam_uma_vez(self):
        estado = Estado()
        passo(estado, lol(), abertos=PARTIDA)
        self.assertEqual(estado.usado["lol"], 1)

    def test_nao_conta_com_tela_bloqueada(self):
        estado = Estado()
        passo(estado, lol(), bloqueado=True)
        self.assertEqual(estado.usado.get("lol", 0), 0)

    def test_intervalo_de_suspensao_ou_negativo_nao_conta(self):
        estado = Estado()
        passo(estado, lol(), delta=3600)
        passo(estado, lol(), delta=-5)
        self.assertEqual(estado.usado.get("lol", 0), 0)


class ViradaDoDia(unittest.TestCase):
    def test_dia_vira_as_5h(self):
        self.assertEqual(dia_logico(datetime(2026, 12, 5, 4, 59)), "2026-12-04")
        self.assertEqual(dia_logico(datetime(2026, 12, 5, 5, 0)), "2026-12-05")

    def test_virada_zera_uso_e_avisos(self):
        estado = estado_com(5000, [30])
        passo(estado, lol(), agora=datetime(2026, 12, 5, 5, 0))
        self.assertEqual(estado.dia, "2026-12-05")
        self.assertEqual(estado.usado["lol"], 1)
        self.assertEqual(estado.avisos.get("lol", []), [])


class AvisosPrevios(unittest.TestCase):
    def test_aviso_de_30_dispara_uma_vez(self):
        item = lol()
        estado = estado_com(150 * 60 - 1)
        self.assertEqual(passo(estado, item).pre_avisos, [(item, 30)])
        self.assertEqual(passo(estado, item).pre_avisos, [])

    def test_aviso_de_10(self):
        item = lol()
        estado = estado_com(170 * 60 - 1, [30])
        self.assertEqual(passo(estado, item).pre_avisos, [(item, 10)])

    def test_abrir_perto_do_fim_dispara_so_o_mais_urgente(self):
        item = lol()
        estado = estado_com(175 * 60)
        self.assertEqual(passo(estado, item).pre_avisos, [(item, 10)])
        self.assertEqual(passo(estado, item).pre_avisos, [])

    def test_limite_menor_que_o_aviso_so_dispara_o_aplicavel(self):
        item = lol(20)
        estado = estado_com(0)
        self.assertEqual(passo(estado, item).pre_avisos, [])
        estado.usado["lol"] = 10 * 60 - 1
        self.assertEqual(passo(estado, item).pre_avisos, [(item, 10)])

    def test_aumentar_o_limite_rearma_o_aviso(self):
        item = lol(60)
        estado = estado_com(31 * 60)
        self.assertEqual(passo(estado, item).pre_avisos, [(item, 30)])
        item.limite_min = 180
        self.assertEqual(passo(estado, item).pre_avisos, [])
        estado.usado["lol"] = 150 * 60
        self.assertEqual(passo(estado, item).pre_avisos, [(item, 30)])

    def test_fechado_ou_esgotado_nao_gera_aviso_previo(self):
        self.assertEqual(passo(estado_com(175 * 60), lol(), abertos=set()).pre_avisos, [])
        resultado = passo(estado_com(180 * 60), lol())
        self.assertEqual(resultado.pre_avisos, [])
        self.assertTrue(resultado.situacoes[0].esgotado)


class Exibicao(unittest.TestCase):
    def exibir(self, estado, itens, abertos):
        resultado = avancar(estado, itens, abertos, TARDE, 1, False)
        exibicao = decidir_exibicao(resultado.situacoes, abertos)
        return [s.item.id for s in exibicao.faixa], [s.item.id for s in exibicao.centro]

    def test_esgotado_fora_de_partida_vai_para_o_centro(self):
        self.assertEqual(self.exibir(estado_com(180 * 60), [lol()], CLIENTE), ([], ["lol"]))

    def test_esgotado_durante_partida_vai_para_a_faixa(self):
        self.assertEqual(self.exibir(estado_com(180 * 60), [lol()], PARTIDA), (["lol"], []))

    def test_outro_programa_esgotado_durante_partida_nao_cobre_o_centro(self):
        estado = Estado("2026-12-04", {"discord.exe": 180 * 60}, {})
        abertos = PARTIDA | {"discord.exe"}
        self.assertEqual(self.exibir(estado, [lol(), discord()], abertos), (["discord.exe"], []))

    def test_esgotado_e_fechado_nao_mostra_nada(self):
        self.assertEqual(self.exibir(estado_com(180 * 60), [lol()], set()), ([], []))


class Textos(unittest.TestCase):
    def test_formatar_duracao(self):
        self.assertEqual(formatar_duracao(300), "0h05")
        self.assertEqual(formatar_duracao(3 * 3600 + 12 * 60 + 59), "3h12")
        self.assertEqual(formatar_duracao(-5), "0h00")

    def test_formatar_excesso(self):
        self.assertEqual(formatar_excesso(12), "+00:12")
        self.assertEqual(formatar_excesso(3723), "+1:02:03")

    def test_validar_limite(self):
        self.assertEqual(validar_limite(3, 0), 180)
        self.assertEqual(validar_limite("0", "1"), 1)
        self.assertEqual(validar_limite(24, 0), 1440)
        for horas, minutos in [(0, 0), (24, 1), (1, 75), (-1, 30), ("a", 0), ("", 0)]:
            with self.subTest(horas=horas, minutos=minutos):
                with self.assertRaises(ValueError):
                    validar_limite(horas, minutos)


if __name__ == "__main__":
    unittest.main()
