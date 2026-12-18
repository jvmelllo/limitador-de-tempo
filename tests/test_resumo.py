import unittest
from datetime import datetime

from limitador.modelo import Item
from limitador.periodos import FAIXA_CRONOMETRO, FAIXA_PC, LinhaDoTempo
from limitador.resumo import Faixa, arco_pc, faixas_do_dia, fracao_do_dia, frase_resumo, hhmm, pc_ligado, texto_do_dia
from limitador.tema import PEDRA

DIA = "2026-12-16"
LOL = Item("lol", "League of Legends", ["LeagueClient.exe"], 180)
DISCORD = Item("discord.exe", "Discord", ["Discord.exe"], 60)
STEAM = Item("steam.exe", "Steam", ["Steam.exe"], 60)


def linha_com(**faixas):
    return LinhaDoTempo("pc-de-teste", {DIA: {nome: [list(p) for p in periodos] for nome, periodos in faixas.items()}})


class Relogio(unittest.TestCase):
    def test_hhmm_conta_desde_as_cinco(self):
        self.assertEqual(hhmm(9960), "07:46")
        self.assertEqual(hhmm(0), "05:00")
        self.assertEqual(hhmm(86400 - 1), "04:59")

    def test_hhmm_passa_de_24_horas_e_volta(self):
        self.assertEqual(hhmm(86400 + 60), "05:01")

    def test_arco_do_pc_e_fracao_de_24_horas(self):
        self.assertEqual(arco_pc(43200), 0.5)
        self.assertEqual(arco_pc(0), 0.0)
        self.assertEqual(arco_pc(100000), 1.0)


class PcLigado(unittest.TestCase):
    def test_total_e_hora_de_inicio(self):
        linha = linha_com(pc=[(9960, 9960 + 23040)])
        self.assertEqual(pc_ligado(linha, DIA), (23040, "07:46"))

    def test_sem_periodos(self):
        self.assertEqual(pc_ligado(LinhaDoTempo(), DIA), (0, None))

    def test_dias_diferentes_nao_se_misturam(self):
        linha = LinhaDoTempo("x", {"2026-12-15": {"pc": [[0, 100]]}, DIA: {"pc": [[200, 260]]}})
        self.assertEqual(pc_ligado(linha, DIA), (60, hhmm(200)))
        self.assertEqual(pc_ligado(linha, "2026-12-15")[0], 100)


class Faixas(unittest.TestCase):
    def test_ordem_nomes_e_cores(self):
        linha = linha_com(pc=[(9960, 33000)], cronometro=[(10000, 13900)], lol=[(20000, 30000)], **{"discord.exe": [(500, 800)]})
        faixas = faixas_do_dia(linha, DIA, [LOL, DISCORD, STEAM], PEDRA)
        self.assertEqual(
            [(f.nome, f.cor, f.total_seg) for f in faixas],
            [
                ("PC ligado", PEDRA.acento2, 23040),
                ("Cronômetro", PEDRA.acento, 3900),
                ("League of Legends", PEDRA.jogo, 10000),
                ("Discord", PEDRA.outro, 300),
            ],
        )

    def test_programa_com_total_zero_nao_aparece_mas_a_cor_segue_o_item(self):
        linha = linha_com(pc=[(0, 10)], **{"discord.exe": [(0, 5)]})
        nomes = [(f.nome, f.cor) for f in faixas_do_dia(linha, DIA, [LOL, DISCORD], PEDRA)]
        self.assertEqual(nomes, [("PC ligado", PEDRA.acento2), ("Cronômetro", PEDRA.acento), ("Discord", PEDRA.outro)])

    def test_pc_e_cronometro_aparecem_mesmo_vazios(self):
        faixas = faixas_do_dia(LinhaDoTempo(), DIA, [LOL], PEDRA)
        self.assertEqual([(f.nome, f.total_seg, f.blocos) for f in faixas], [("PC ligado", 0, []), ("Cronômetro", 0, [])])

    def test_blocos_em_fracao_do_dia_com_lacunas_curtas_fechadas(self):
        linha = linha_com(pc=[(9960, 20000), (20060, 33000), (50000, 50100)])
        pc = faixas_do_dia(linha, DIA, [], PEDRA)[0]
        self.assertEqual(pc.blocos, [(9960 / 86400, 33000 / 86400), (50000 / 86400, 50100 / 86400)])
        self.assertEqual(pc.total_seg, (20000 - 9960) + (33000 - 20060) + 100)
        self.assertIsInstance(pc, Faixa)


class Frase(unittest.TestCase):
    def test_frase_completa(self):
        self.assertEqual(
            frase_resumo(23040, 3900, 13560),
            "PC ligado por 6h24. Você registrou 1h05 no cronômetro e passou 3h46 nos programas contados.",
        )

    def test_sem_dados(self):
        self.assertEqual(frase_resumo(0, 0, 0), "Ainda não há dados de hoje. A linha do tempo começa a partir de agora.")

    def test_so_pc(self):
        self.assertEqual(frase_resumo(2700, 0, 0), "PC ligado por 0h45.")

    def test_so_um_dos_dois(self):
        self.assertEqual(frase_resumo(7200, 3600, 0), "PC ligado por 2h00. Você registrou 1h00 no cronômetro.")
        self.assertEqual(frase_resumo(7200, 0, 600), "PC ligado por 2h00. Você passou 0h10 nos programas contados.")


if __name__ == "__main__":
    unittest.main()


class DiaNaTela(unittest.TestCase):
    def test_texto_do_dia_em_portugues(self):
        self.assertEqual(texto_do_dia(datetime(2026, 12, 16, 15, 0)), "Quarta, 16 de dezembro. O dia vira às 05:00.")
        self.assertEqual(texto_do_dia(datetime(2027, 3, 6, 9, 0)), "Sábado, 6 de março. O dia vira às 05:00.")
        self.assertEqual(texto_do_dia(datetime(2027, 1, 3, 9, 0)), "Domingo, 3 de janeiro. O dia vira às 05:00.")

    def test_de_madrugada_ainda_e_o_dia_anterior(self):
        self.assertEqual(texto_do_dia(datetime(2026, 12, 17, 3, 30)), "Quarta, 16 de dezembro. O dia vira às 05:00.")
        self.assertEqual(texto_do_dia(datetime(2026, 12, 17, 5, 0)), "Quinta, 17 de dezembro. O dia vira às 05:00.")

    def test_todos_os_meses_e_dias_da_semana_existem(self):
        nomes = {texto_do_dia(datetime(2026, m, 15, 12, 0)).split(" de ")[1].split(".")[0] for m in range(1, 13)}
        self.assertEqual(len(nomes), 12)
        dias = {texto_do_dia(datetime(2026, 12, d, 12, 0)).split(",")[0] for d in range(7, 14)}
        self.assertEqual(len(dias), 7)

    def test_fracao_do_dia_conta_desde_as_cinco(self):
        self.assertEqual(fracao_do_dia(datetime(2026, 12, 16, 5, 0, 0)), 0.0)
        self.assertAlmostEqual(fracao_do_dia(datetime(2026, 12, 16, 17, 0, 0)), 0.5)
        self.assertAlmostEqual(fracao_do_dia(datetime(2026, 12, 17, 4, 59, 59)), 86399 / 86400)
        self.assertAlmostEqual(fracao_do_dia(datetime(2026, 12, 17, 0, 0, 0)), 19 / 24)
