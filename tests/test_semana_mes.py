import unittest
from datetime import date

from limitador.periodos import FAIXA_CRONOMETRO, FAIXA_PC, LinhaDoTempo
from limitador.resumo import (
    SEGUNDOS_NO_DIA,
    dias_da_semana,
    faixas_da_semana,
    faixas_dos_outros,
    mes_calendario,
    meta_batida_em,
)
from limitador.tema import PEDRA


def linha_com(dias: dict[str, dict[str, list[list[int]]]]) -> LinhaDoTempo:
    return LinhaDoTempo("PC", dias)


class Semana(unittest.TestCase):
    def test_sete_dias_terminando_hoje_do_mais_antigo_ao_mais_novo(self) -> None:
        dias = dias_da_semana(date(2026, 12, 18))
        self.assertEqual(dias[0], date(2026, 12, 12))
        self.assertEqual(dias[-1], date(2026, 12, 18))
        self.assertEqual(len(dias), 7)

    def test_uma_faixa_por_dia_com_pc_ligado(self) -> None:
        linha = linha_com({"2026-12-17": {FAIXA_PC: [[3600, 7200]]}, "2026-12-18": {FAIXA_PC: [[0, 1800]]}})
        faixas = faixas_da_semana(linha, date(2026, 12, 18), PEDRA)
        self.assertEqual(len(faixas), 7)
        self.assertEqual(faixas[-1].nome, "Sex 18")
        self.assertEqual(faixas[-2].nome, "Qui 17")
        self.assertEqual(faixas[-2].total_seg, 3600)
        self.assertEqual(faixas[-2].blocos, [(3600 / SEGUNDOS_NO_DIA, 7200 / SEGUNDOS_NO_DIA)])
        self.assertEqual(faixas[0].total_seg, 0)
        self.assertEqual(faixas[0].blocos, [])
        self.assertEqual(faixas[-1].cor, PEDRA.acento2)


class Outros(unittest.TestCase):
    def test_uma_faixa_por_aparelho_com_o_nome_dele(self):
        n = LinhaDoTempo("notebook", {"2026-12-18": {FAIXA_PC: [[0, 3600]]}})
        faixas = faixas_dos_outros([("Notebook", n)], "2026-12-18", PEDRA)
        self.assertEqual([(f.nome, f.total_seg) for f in faixas], [("Notebook ligado", 3600)])
        self.assertEqual(faixas[0].blocos, [(0.0, 3600 / SEGUNDOS_NO_DIA)])
        self.assertEqual(faixas[0].cor, PEDRA.outro)
        self.assertEqual(faixas_dos_outros([], "2026-12-18", PEDRA), [])


class MetaBatida(unittest.TestCase):
    def test_hora_em_que_o_cronometro_somou_a_meta(self) -> None:
        # 05:00 + 3600 s = 06:00; meta de 90 min: 60 min no 1º bloco + 30 min do 2º (que começa às 08:00)
        linha = linha_com({"2026-12-18": {FAIXA_CRONOMETRO: [[3600, 7200], [10800, 14400]]}})
        self.assertEqual(meta_batida_em(linha, "2026-12-18", 90), "08:30")

    def test_meta_exatamente_no_fim_de_um_bloco(self) -> None:
        linha = linha_com({"2026-12-18": {FAIXA_CRONOMETRO: [[0, 3600]]}})
        self.assertEqual(meta_batida_em(linha, "2026-12-18", 60), "06:00")

    def test_meta_nao_batida_ou_dia_sem_dados(self) -> None:
        linha = linha_com({"2026-12-18": {FAIXA_CRONOMETRO: [[0, 1800]]}})
        self.assertIsNone(meta_batida_em(linha, "2026-12-18", 60))
        self.assertIsNone(meta_batida_em(linha, "2026-12-01", 60))

    def test_blocos_fora_de_ordem_contam_pelo_horario(self) -> None:
        linha = linha_com({"2026-12-18": {FAIXA_CRONOMETRO: [[7200, 9000], [0, 1800]]}})
        self.assertEqual(meta_batida_em(linha, "2026-12-18", 45), "07:15")


class Mes(unittest.TestCase):
    def setUp(self) -> None:
        self.linha = linha_com(
            {
                "2026-12-16": {FAIXA_PC: [[0, 6 * 3600]], FAIXA_CRONOMETRO: [[0, 3 * 3600]]},
                "2026-12-17": {FAIXA_PC: [[0, 3600]]},
            }
        )
        self.semanas = mes_calendario(self.linha, 2026, 12, lambda _dia: 180, date(2026, 12, 18))

    def test_semanas_comecam_no_domingo_e_dias_de_fora_ficam_vazios(self) -> None:
        # 1º de dezembro de 2026 é terça-feira
        primeira = self.semanas[0]
        self.assertEqual(len(primeira), 7)
        self.assertEqual([d is None for d in primeira], [True, True, False, False, False, False, False])
        achatado = [d for semana in self.semanas for d in semana if d is not None]
        self.assertEqual(len(achatado), 31)
        self.assertEqual(achatado[0].dia, date(2026, 12, 1))

    def test_tela_meta_e_futuro(self) -> None:
        achatado = {d.dia: d for semana in self.semanas for d in semana if d is not None}
        d16 = achatado[date(2026, 12, 16)]
        self.assertEqual(d16.tela_seg, 6 * 3600)
        self.assertEqual(d16.meta_batida, "08:00")
        d17 = achatado[date(2026, 12, 17)]
        self.assertEqual(d17.tela_seg, 3600)
        self.assertIsNone(d17.meta_batida)
        self.assertTrue(achatado[date(2026, 12, 18)].hoje)
        self.assertFalse(achatado[date(2026, 12, 18)].futuro)
        self.assertTrue(achatado[date(2026, 12, 19)].futuro)

    def test_usa_a_meta_de_cada_dia(self) -> None:
        semanas = mes_calendario(self.linha, 2026, 12, lambda dia: 60 if dia.day == 16 else 180, date(2026, 12, 18))
        achatado = {d.dia: d for semana in semanas for d in semana if d is not None}
        self.assertEqual(achatado[date(2026, 12, 16)].meta_batida, "06:00")


if __name__ == "__main__":
    unittest.main()
