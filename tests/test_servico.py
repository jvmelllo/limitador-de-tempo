import tempfile
import threading
import unittest
from datetime import date, datetime
from pathlib import Path

from cronometro import config
from cronometro.calendario import Evento
from cronometro.config import FonteNotion
from cronometro.notion import ItemNotion, NotionErro
from cronometro.servico import Servico
from cronometro.tempo import Sessao

CHAVE = "secret_CHAVE_SECRETA_DO_NOTION_123"
LINK = "https://calendar.google.com/calendar/ical/LINK_SECRETO_DA_AGENDA/basic.ics"
HOJE = date(2026, 12, 16)


def sessao(atividade="Curso online", hora=9, segundos=2700.0):
    return Sessao(atividade, datetime(2026, 12, 16, hora, 0), segundos)


class ComPasta(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)
        self.enviadas: list[tuple[str, dict]] = []
        self.consultas: list[str] = []
        self.falhas_de_envio = False
        self.itens_do_notion: list[ItemNotion] = []
        self.eventos: list[Evento] = []
        self.erro_do_calendario: Exception | None = None

    def servico(self, chave=CHAVE, link=LINK, fontes=None):
        cfg = config.Config(ical_url=link, notion_chave=chave)
        if fontes is not None:
            cfg.notion_fontes = fontes
        config.salvar(self.pasta, cfg)

        def enviar(chave_usada, corpo):
            if self.falhas_de_envio:
                raise NotionErro("Notion recusou (HTTP 500).")
            self.enviadas.append((chave_usada, corpo))

        def consultar(chave_usada, fonte, dia):
            self.consultas.append(fonte.nome)
            return list(self.itens_do_notion)

        def calendario(url):
            if self.erro_do_calendario:
                raise self.erro_do_calendario
            return "ICS"

        return Servico(
            self.pasta,
            enviar_pagina=enviar,
            consultar=consultar,
            buscar_calendario=calendario,
            ler_eventos=lambda texto, dia: list(self.eventos),
            relogio=lambda: datetime(2026, 12, 16, 15, 0),
        )

    def log(self) -> str:
        arquivo = self.pasta / "erro.log"
        return arquivo.read_text(encoding="utf-8") if arquivo.exists() else ""


class Gravar(ComPasta):
    def test_grava_no_historico_na_fila_lembra_a_atividade_e_envia(self):
        servico = self.servico()
        servico.gravar(sessao("Inglês"))
        self.assertEqual([s.atividade for s in servico.sessoes_do_dia(HOJE)], ["Inglês"])
        self.assertEqual(len(self.enviadas), 1)
        self.assertEqual(self.enviadas[0][0], CHAVE)
        self.assertEqual(servico.fila.pendentes(), [])  # o que foi aceito sai da fila
        recarregada, _ = config.carregar(self.pasta)
        self.assertEqual(recarregada.atividades, ["Inglês"])

    def test_sem_chave_do_notion_nao_envia_e_a_sessao_fica_guardada(self):
        servico = self.servico(chave="")
        servico.gravar(sessao())
        self.assertEqual(self.enviadas, [])
        self.assertEqual(len(servico.fila.pendentes()), 1)
        self.assertEqual(len(servico.sessoes_do_dia(HOJE)), 1)

    def test_chave_sem_base_de_registros_nao_envia_e_a_sessao_fica_guardada(self):
        servico = self.servico()
        servico.cfg.notion_base_id = ""
        servico.gravar(sessao())
        self.assertEqual(self.enviadas, [])
        self.assertEqual(len(servico.fila.pendentes()), 1)
        self.assertEqual(servico.enviar_pendentes(), 0)

    def test_envio_recusado_mantem_na_fila_e_nao_levanta(self):
        servico = self.servico()
        self.falhas_de_envio = True
        servico.gravar(sessao())
        self.assertEqual(len(servico.fila.pendentes()), 1)
        self.assertEqual(len(servico.sessoes_do_dia(HOJE)), 1)
        self.falhas_de_envio = False
        self.assertEqual(servico.enviar_pendentes(), 1)
        self.assertEqual(servico.fila.pendentes(), [])

    def test_sem_chave_enviar_pendentes_devolve_zero(self):
        servico = self.servico(chave="")
        servico.gravar(sessao())
        self.assertEqual(servico.enviar_pendentes(), 0)

    def test_erro_inesperado_no_envio_vai_para_o_log_sem_a_chave(self):
        servico = self.servico()

        def estoura(chave, corpo):
            raise RuntimeError("falha inesperada")

        servico._enviar_pagina = estoura
        servico.gravar(sessao())
        self.assertIn("falha inesperada", self.log())
        self.assertNotIn(CHAVE, self.log())
        self.assertEqual(len(servico.sessoes_do_dia(HOJE)), 1)  # a sessão nunca se perde

    def test_gravar_em_duas_threads_ao_mesmo_tempo_nao_perde_nenhuma(self):
        servico = self.servico()
        threads = [threading.Thread(target=servico.gravar, args=(sessao(f"A{i}", hora=8 + i),)) for i in range(5)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(len(servico.sessoes_do_dia(HOJE)), 5)
        self.assertEqual(len(self.enviadas), 5)
        self.assertEqual(servico.fila.pendentes(), [])

    def test_sessoes_do_dia_filtra_por_dia(self):
        servico = self.servico()
        servico.gravar(sessao())
        servico.gravar(Sessao("Ontem", datetime(2026, 12, 15, 9, 0), 600.0))
        self.assertEqual([s.atividade for s in servico.sessoes_do_dia(date(2026, 12, 15))], ["Ontem"])


class Meta(ComPasta):
    def test_mudar_meta_grava_no_arquivo(self):
        servico = self.servico()
        servico.mudar_meta(HOJE, 195)
        recarregada, _ = config.carregar(self.pasta)
        self.assertEqual(config.meta_do_dia(recarregada, HOJE), 195)
        self.assertEqual(config.meta_do_dia(servico.cfg, HOJE), 195)

    def test_mudar_meta_nao_perde_a_atividade_gravada_em_paralelo(self):
        servico = self.servico()
        servico.gravar(sessao("Curso online"))
        servico.mudar_meta(HOJE, 120)
        recarregada, _ = config.carregar(self.pasta)
        self.assertEqual(recarregada.atividades, ["Curso online"])
        self.assertEqual(config.meta_do_dia(recarregada, HOJE), 120)


class Opcoes(ComPasta):
    def test_junta_agenda_e_notion_de_hoje(self):
        self.eventos = [Evento("Google Data Analytics", datetime(2026, 12, 16, 19), datetime(2026, 12, 16, 20))]
        self.itens_do_notion = [
            ItemNotion("Inglês", datetime(2026, 12, 16, 20), datetime(2026, 12, 16, 21), False, "Estudos")
        ]
        servico = self.servico()
        opcoes = servico.opcoes_hoje()
        self.assertEqual([o.titulo for o in opcoes], ["Google Data Analytics", "Inglês"])

    def test_sem_chave_nao_consulta_o_notion(self):
        servico = self.servico(chave="")
        servico.opcoes_hoje()
        self.assertEqual(self.consultas, [])

    def test_sem_link_nao_consulta_a_agenda(self):
        self.erro_do_calendario = AssertionError("não devia buscar")
        servico = self.servico(link="")
        self.assertEqual(servico.eventos_hoje(), [])
        self.assertEqual(servico.opcoes_hoje(), [])

    def test_falha_da_agenda_nao_derruba_o_notion_e_o_erro_vai_ao_log_sem_o_link(self):
        self.erro_do_calendario = OSError("sem rede")
        self.itens_do_notion = [ItemNotion("Inglês", datetime(2026, 12, 16, 20), datetime(2026, 12, 16, 21), False, "Sessões")]
        servico = self.servico()
        opcoes = servico.opcoes_hoje()
        self.assertEqual([o.titulo for o in opcoes], ["Inglês"])
        self.assertIn("sem rede", self.log())
        self.assertNotIn(LINK, self.log())
        self.assertNotIn(CHAVE, self.log())

    def test_falha_de_uma_fonte_do_notion_nao_derruba_as_outras(self):
        fontes = [
            FonteNotion("Quebrada", "id1", "Sessão", "Data"),
            FonteNotion("Boa", "id2", "Sessão", "Data"),
        ]
        servico = self.servico(fontes=fontes)

        def consultar(chave, fonte, dia):
            if fonte.nome == "Quebrada":
                raise NotionErro("Notion recusou (HTTP 404).")
            return [ItemNotion("Item bom", datetime(2026, 12, 16, 20), datetime(2026, 12, 16, 21), False, fonte.nome)]

        servico._consultar = consultar
        opcoes = servico.opcoes_hoje()
        self.assertEqual([o.titulo for o in opcoes], ["Item bom"])
        self.assertIn("HTTP 404", self.log())
        self.assertNotIn(CHAVE, self.log())

    def test_atividades_sugeridas_trazem_hoje_primeiro_e_depois_as_lembradas(self):
        self.eventos = [Evento("Google Data Analytics", datetime(2026, 12, 16, 19), datetime(2026, 12, 16, 20))]
        servico = self.servico()
        servico.gravar(sessao("Curso online"))
        servico.opcoes_hoje()
        self.assertEqual(servico.atividades_sugeridas(), ["Google Data Analytics", "Curso online"])

    def test_atividades_sugeridas_antes_de_buscar_so_tem_as_lembradas(self):
        servico = self.servico()
        servico.gravar(sessao("Curso online"))
        self.assertEqual(servico.atividades_sugeridas(), ["Curso online"])


class Configuracao(ComPasta):
    def test_arquivo_corrompido_volta_ao_padrao_e_guarda_aviso(self):
        (self.pasta / config.ARQUIVO).write_text("{ isto não é json", encoding="utf-8")
        servico = Servico(self.pasta)
        self.assertEqual(servico.cfg.notion_chave, "")
        self.assertEqual(len(servico.avisos), 1)
        self.assertIn("danificada", servico.avisos[0])

    def test_cria_o_arquivo_modelo_quando_nao_existe(self):
        Servico(self.pasta)
        self.assertTrue((self.pasta / config.ARQUIVO).exists())

    def test_sem_chave_pede_configuracao(self):
        self.assertTrue(Servico(self.pasta).falta_configurar())
        self.assertFalse(self.servico().falta_configurar())

    def test_caminho_do_arquivo_de_configuracao(self):
        self.assertEqual(Servico(self.pasta).caminho_da_configuracao, self.pasta / config.ARQUIVO)


if __name__ == "__main__":
    unittest.main()
