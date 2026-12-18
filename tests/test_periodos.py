import unittest
from datetime import datetime, timedelta

from limitador.periodos import (
    DIAS_GUARDADOS,
    FAIXA_PC,
    LACUNA_VISUAL_SEG,
    TOLERANCIA_SEG,
    LinhaDoTempo,
    segundos_do_dia,
)

T0 = datetime(2026, 12, 16, 7, 46, 0)  # 9960 s depois das 05:00
DIA = "2026-12-16"


def depois(segundos: float) -> datetime:
    return T0 + timedelta(seconds=segundos)


class Segundos(unittest.TestCase):
    def test_desde_as_cinco_da_manha(self):
        self.assertEqual(segundos_do_dia(T0), 9960)
        self.assertEqual(segundos_do_dia(datetime(2026, 12, 16, 5, 0, 0)), 0)
        self.assertEqual(segundos_do_dia(datetime(2026, 12, 16, 4, 59, 59)), 86399)

    def test_constantes(self):
        self.assertEqual((TOLERANCIA_SEG, LACUNA_VISUAL_SEG, DIAS_GUARDADOS), (10, 90, 60))


class Marcar(unittest.TestCase):
    def test_marcas_de_um_em_um_segundo_formam_um_periodo(self):
        linha = LinhaDoTempo()
        for s in range(6):
            linha.marcar(FAIXA_PC, depois(s))
        self.assertEqual(linha.periodos(DIA, FAIXA_PC), [(9960, 9965)])
        self.assertEqual(linha.total_seg(DIA, FAIXA_PC), 5)

    def test_lacuna_de_11_segundos_abre_outro_periodo(self):
        linha = LinhaDoTempo()
        linha.marcar(FAIXA_PC, depois(0))
        linha.marcar(FAIXA_PC, depois(11))
        self.assertEqual(linha.periodos(DIA, FAIXA_PC), [(9960, 9960), (9971, 9971)])

    def test_lacuna_de_10_segundos_continua_o_periodo(self):
        linha = LinhaDoTempo()
        linha.marcar(FAIXA_PC, depois(0))
        linha.marcar(FAIXA_PC, depois(10))
        self.assertEqual(linha.periodos(DIA, FAIXA_PC), [(9960, 9970)])

    def test_relogio_voltando_abre_outro_periodo(self):
        linha = LinhaDoTempo()
        linha.marcar(FAIXA_PC, depois(100))
        linha.marcar(FAIXA_PC, depois(50))
        self.assertEqual(len(linha.periodos(DIA, FAIXA_PC)), 2)

    def test_faixas_sao_independentes(self):
        linha = LinhaDoTempo()
        linha.marcar("pc", depois(0))
        linha.marcar("lol", depois(1))
        self.assertEqual(linha.periodos(DIA, "pc"), [(9960, 9960)])
        self.assertEqual(linha.periodos(DIA, "lol"), [(9961, 9961)])

    def test_virada_das_cinco_separa_os_dias(self):
        linha = LinhaDoTempo()
        linha.marcar(FAIXA_PC, datetime(2026, 12, 16, 4, 59, 59))
        linha.marcar(FAIXA_PC, datetime(2026, 12, 16, 5, 0, 0))
        linha.marcar(FAIXA_PC, datetime(2026, 12, 16, 5, 0, 1))
        self.assertEqual(linha.periodos("2026-12-15", FAIXA_PC), [(86399, 86399)])
        self.assertEqual(linha.periodos("2026-12-16", FAIXA_PC), [(0, 1)])
        self.assertEqual(linha.desde("2026-12-16", FAIXA_PC), 0)


class Consultas(unittest.TestCase):
    def linha_com(self, periodos):
        return LinhaDoTempo("pc-de-teste", {DIA: {FAIXA_PC: [list(p) for p in periodos]}})

    def test_blocos_juntam_lacunas_de_ate_90_segundos(self):
        linha = self.linha_com([(0, 100), (160, 200), (291, 300)])
        self.assertEqual(linha.blocos(DIA, FAIXA_PC), [(0, 200), (291, 300)])
        linha = self.linha_com([(0, 100), (190, 200)])
        self.assertEqual(linha.blocos(DIA, FAIXA_PC), [(0, 200)])

    def test_total_soma_so_os_periodos_brutos(self):
        linha = self.linha_com([(0, 100), (160, 200)])
        self.assertEqual(linha.total_seg(DIA, FAIXA_PC), 140)

    def test_desde_e_faixa_vazia(self):
        linha = self.linha_com([(9960, 9970)])
        self.assertEqual(linha.desde(DIA, FAIXA_PC), 9960)
        self.assertIsNone(linha.desde(DIA, "lol"))
        self.assertEqual(linha.total_seg(DIA, "lol"), 0)
        self.assertEqual(linha.periodos("2026-01-01", FAIXA_PC), [])

    def test_podar_guarda_60_dias(self):
        linha = LinhaDoTempo("x", {"2026-10-16": {"pc": [[0, 1]]}, "2026-10-17": {"pc": [[0, 1]]}, DIA: {"pc": [[0, 1]]}})
        linha.podar(DIA)
        self.assertEqual(sorted(linha.dias), ["2026-10-17", DIA])


class Serializacao(unittest.TestCase):
    def test_ida_e_volta(self):
        linha = LinhaDoTempo("pc-de-teste", {DIA: {"pc": [[1, 2]], "lol": [[3, 4], [5, 6]]}})
        copia = LinhaDoTempo.de_dict(linha.para_dict())
        self.assertEqual(copia.dispositivo, "pc-de-teste")
        self.assertEqual(copia.periodos(DIA, "lol"), [(3, 4), (5, 6)])

    def test_formato_errado_levanta_erro(self):
        for ruim in ([], {"dias": []}, {"dias": {"2026-12-16": {"pc": [[1]]}}}, {"dias": {"2026-12-16": {"pc": [["a", 2]]}}}):
            with self.assertRaises((ValueError, TypeError)):
                LinhaDoTempo.de_dict(ruim)


if __name__ == "__main__":
    unittest.main()
