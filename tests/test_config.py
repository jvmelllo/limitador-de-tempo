import json
import tempfile
import unittest
from datetime import date
from pathlib import Path

from cronometro import config
from cronometro.config import Config


class ComPasta(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name) / "dados"


class Carregar(ComPasta):
    def test_primeira_execucao_vem_com_padroes(self):
        cfg, avisos = config.carregar(self.pasta)
        self.assertEqual(cfg, Config())
        self.assertEqual(cfg.notion_base_id, config.BASE_REGISTROS_PADRAO)
        self.assertEqual(avisos, [])

    def test_ida_e_volta(self):
        cfg = Config(
            ical_url="https://exemplo.com/agenda.ics",
            notion_chave="chave-de-teste",
            metas_min={"2026-12-15": 240},
            atividades=["Curso online"],
        )
        config.salvar(self.pasta, cfg)
        novo, avisos = config.carregar(self.pasta)
        self.assertEqual(novo, cfg)
        self.assertEqual(avisos, [])

    def test_arquivo_corrompido_volta_ao_padrao_e_guarda_copia(self):
        self.pasta.mkdir(parents=True)
        ruim = "{pela metade"
        (self.pasta / "cronometro.json").write_text(ruim, encoding="utf-8")
        cfg, avisos = config.carregar(self.pasta)
        self.assertEqual(cfg, Config())
        self.assertEqual(len(avisos), 1)
        copia = self.pasta / "cronometro.json.corrompido"
        self.assertEqual(copia.read_text(encoding="utf-8"), ruim)

    def test_tipos_errados_contam_como_corrompidos(self):
        self.pasta.mkdir(parents=True)
        (self.pasta / "cronometro.json").write_text(json.dumps({"metas_min": ["x"]}), encoding="utf-8")
        cfg, avisos = config.carregar(self.pasta)
        self.assertEqual(cfg, Config())
        self.assertEqual(len(avisos), 1)


class Fontes(ComPasta):
    def test_padrao_traz_so_as_sessoes_de_estudo(self):
        nomes = [f.nome for f in config.FONTES_PADRAO]
        self.assertEqual(nomes, ["Estudos"])
        (estudos,) = config.FONTES_PADRAO
        self.assertEqual(estudos.base_id, "00000000-0000-0000-0000-000000000000")
        self.assertEqual((estudos.titulo, estudos.data), ("Sessão", "Data"))
        self.assertEqual(Config().notion_fontes, list(config.FONTES_PADRAO))

    def test_ida_e_volta_com_fonte_personalizada(self):
        minha = config.FonteNotion("Leituras", "abc123", "Título", "Quando")
        config.salvar(self.pasta, Config(notion_fontes=[minha]))
        novo, avisos = config.carregar(self.pasta)
        self.assertEqual(novo.notion_fontes, [minha])
        self.assertEqual(avisos, [])

    def test_arquivo_antigo_sem_a_chave_usa_os_padroes(self):
        self.pasta.mkdir(parents=True)
        antigo = {"ical_url": "", "notion_chave": "x", "metas_min": {}, "atividades": []}
        (self.pasta / "cronometro.json").write_text(json.dumps(antigo), encoding="utf-8")
        cfg, avisos = config.carregar(self.pasta)
        self.assertEqual(cfg.notion_fontes, list(config.FONTES_PADRAO))
        self.assertEqual(avisos, [])

    def test_fontes_com_formato_errado_contam_como_corrompidas(self):
        self.pasta.mkdir(parents=True)
        ruim = {"notion_fontes": [{"nome": "Só o nome"}]}
        (self.pasta / "cronometro.json").write_text(json.dumps(ruim), encoding="utf-8")
        cfg, avisos = config.carregar(self.pasta)
        self.assertEqual(cfg, Config())
        self.assertEqual(len(avisos), 1)
        self.assertTrue((self.pasta / "cronometro.json.corrompido").exists())


class GarantirArquivo(ComPasta):
    def test_cria_o_arquivo_modelo_na_primeira_execucao(self):
        config.garantir_arquivo(self.pasta)
        caminho = self.pasta / "cronometro.json"
        self.assertTrue(caminho.exists())
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        self.assertEqual(dados["notion_chave"], "")
        self.assertEqual(dados["ical_url"], "")
        self.assertEqual(dados["notion_base_id"], config.BASE_REGISTROS_PADRAO)

    def test_nao_sobrescreve_arquivo_existente(self):
        config.salvar(self.pasta, Config(notion_chave="chave-de-teste", atividades=["Curso online"]))
        config.garantir_arquivo(self.pasta)
        cfg, avisos = config.carregar(self.pasta)
        self.assertEqual(cfg.notion_chave, "chave-de-teste")
        self.assertEqual(cfg.atividades, ["Curso online"])
        self.assertEqual(avisos, [])

    def test_modelo_criado_pode_ser_carregado(self):
        config.garantir_arquivo(self.pasta)
        cfg, avisos = config.carregar(self.pasta)
        self.assertEqual(cfg, Config())
        self.assertEqual(avisos, [])


class MetaDoDia(unittest.TestCase):
    def test_padrao_e_180_minutos(self):
        self.assertEqual(config.meta_do_dia(Config(), date(2026, 12, 15)), 180)

    def test_meta_do_dia_sobrescreve_so_aquele_dia(self):
        cfg = Config(metas_min={"2026-12-15": 240})
        self.assertEqual(config.meta_do_dia(cfg, date(2026, 12, 15)), 240)
        self.assertEqual(config.meta_do_dia(cfg, date(2026, 12, 16)), 180)


class Atividades(unittest.TestCase):
    def test_lembrar_coloca_no_inicio_sem_repetir(self):
        cfg = Config(atividades=["Curso online", "Inglês"])
        config.lembrar_atividade(cfg, "inglês")
        self.assertEqual(cfg.atividades, ["inglês", "Curso online"])

    def test_ignora_nome_vazio(self):
        cfg = Config(atividades=["Curso online"])
        config.lembrar_atividade(cfg, "   ")
        self.assertEqual(cfg.atividades, ["Curso online"])

    def test_guarda_no_maximo_30(self):
        cfg = Config()
        for i in range(35):
            config.lembrar_atividade(cfg, f"a{i}")
        self.assertEqual(len(cfg.atividades), 30)
        self.assertEqual(cfg.atividades[0], "a34")


if __name__ == "__main__":
    unittest.main()
