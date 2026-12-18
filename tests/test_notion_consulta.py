import json
import unittest
import urllib.error
from datetime import date, datetime

from cronometro.config import FonteNotion
from cronometro.notion import ItemNotion, NotionErro, consultar_itens

DIA = date(2026, 12, 15)
FONTE = FonteNotion("Estudos", "00000000-0000-0000-0000-000000000000", "Sessão", "Data")


def pagina(titulo, inicio, fim=None, titulo_prop="Sessão", data_prop="Data"):
    data = {"start": inicio, "end": fim} if inicio else None
    return {
        "properties": {
            titulo_prop: {"title": [{"plain_text": titulo}] if titulo else []},
            data_prop: {"date": data},
        }
    }


class RespostaJson:
    def __init__(self, resultados):
        self._corpo = json.dumps({"results": resultados, "has_more": False}).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return self._corpo


def abridor(resultados, registro=None):
    def abrir(req, timeout=0):
        if registro is not None:
            registro.append(req)
        return RespostaJson(resultados)

    return abrir


def abridor_falha(erro):
    def abrir(req, timeout=0):
        raise erro

    return abrir


class Requisicao(unittest.TestCase):
    def test_consulta_a_base_certa_com_chave_e_versao(self):
        registro = []
        consultar_itens("secret_abc", FONTE, DIA, abridor([], registro))
        req = registro[0]
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(
            req.full_url,
            "https://api.notion.com/v1/databases/00000000-0000-0000-0000-000000000000/query",
        )
        self.assertEqual(req.get_header("Authorization"), "Bearer secret_abc")
        self.assertEqual(req.get_header("Notion-version"), "2022-06-28")

    def test_filtro_usa_janela_de_ontem_a_amanha_na_propriedade_de_data(self):
        registro = []
        consultar_itens("secret_abc", FONTE, DIA, abridor([], registro))
        corpo = json.loads(registro[0].data.decode("utf-8"))
        self.assertEqual(
            corpo["filter"]["and"],
            [
                {"property": "Data", "date": {"on_or_after": "2026-12-14"}},
                {"property": "Data", "date": {"on_or_before": "2026-12-16"}},
            ],
        )


class Leitura(unittest.TestCase):
    def test_le_titulo_e_horario(self):
        itens = consultar_itens(
            "k", FONTE, DIA, abridor([pagina("Curso online", "2026-12-15T19:00:00", "2026-12-15T20:00:00")])
        )
        self.assertEqual(
            itens,
            [
                ItemNotion(
                    "Curso online",
                    datetime(2026, 12, 15, 19, 0),
                    datetime(2026, 12, 15, 20, 0),
                    False,
                    "Estudos",
                )
            ],
        )

    def test_data_sem_hora_marca_so_data(self):
        (item,) = consultar_itens("k", FONTE, DIA, abridor([pagina("Entregar A3", "2026-12-15")]))
        self.assertTrue(item.so_data)
        self.assertEqual(item.inicio, datetime(2026, 12, 15, 0, 0))
        self.assertEqual(item.fim, item.inicio)

    def test_hora_com_fuso_vira_horario_local_sem_fuso(self):
        valor = "2026-12-15T19:00:00.000-03:00"
        (item,) = consultar_itens("k", FONTE, DIA, abridor([pagina("Curso online", valor)]))
        esperado = datetime.fromisoformat(valor).astimezone().replace(tzinfo=None)
        self.assertEqual(item.inicio, esperado)
        self.assertIsNone(item.inicio.tzinfo)

    def test_ignora_o_que_cai_em_outro_dia(self):
        paginas = [
            pagina("Ontem", "2026-12-14T19:00:00"),
            pagina("Hoje", "2026-12-15T19:00:00"),
            pagina("Amanhã", "2026-12-16T19:00:00"),
        ]
        itens = consultar_itens("k", FONTE, DIA, abridor(paginas))
        self.assertEqual([i.titulo for i in itens], ["Hoje"])

    def test_intervalo_de_varios_dias_aparece_no_dia_do_meio(self):
        paginas = [pagina("Viagem", "2026-12-14", "2026-12-17")]
        itens = consultar_itens("k", FONTE, DIA, abridor(paginas))
        self.assertEqual([i.titulo for i in itens], ["Viagem"])

    def test_pagina_sem_data_e_ignorada(self):
        itens = consultar_itens("k", FONTE, DIA, abridor([pagina("Sem data", None)]))
        self.assertEqual(itens, [])

    def test_titulo_vazio_vira_sem_titulo(self):
        (item,) = consultar_itens("k", FONTE, DIA, abridor([pagina("", "2026-12-15T09:00:00")]))
        self.assertEqual(item.titulo, "(sem título)")

    def test_usa_os_nomes_de_propriedade_da_fonte(self):
        outra = FonteNotion("Minhas Tarefas", "ab2a7db6", "Nome da tarefa", "Prazo")
        paginas = [pagina("Estudar SQL", "2026-12-15", titulo_prop="Nome da tarefa", data_prop="Prazo")]
        (item,) = consultar_itens("k", outra, DIA, abridor(paginas))
        self.assertEqual((item.titulo, item.base), ("Estudar SQL", "Minhas Tarefas"))


class Falhas(unittest.TestCase):
    def test_http_404_vira_erro_sem_a_chave(self):
        erro = urllib.error.HTTPError("u", 404, "Not Found", {}, None)
        with self.assertRaises(NotionErro) as ctx:
            consultar_itens("secret_abc", FONTE, DIA, abridor_falha(erro))
        mensagem = str(ctx.exception)
        self.assertIn("404", mensagem)
        self.assertIn("Estudos", mensagem)
        self.assertNotIn("secret_abc", mensagem)

    def test_sem_rede_vira_erro(self):
        with self.assertRaises(NotionErro):
            consultar_itens("secret_abc", FONTE, DIA, abridor_falha(urllib.error.URLError("sem rede")))

    def test_resposta_que_nao_e_json_vira_erro(self):
        class Lixo(RespostaJson):
            def read(self):
                return b"<html>"

        def abrir(req, timeout=0):
            return Lixo([])

        with self.assertRaises(NotionErro):
            consultar_itens("secret_abc", FONTE, DIA, abrir)


    def test_json_que_nao_e_objeto_vira_erro(self):
        class Lista(RespostaJson):
            def read(self):
                return b"[1, 2]"

        def abrir(req, timeout=0):
            return Lista([])

        with self.assertRaises(NotionErro):
            consultar_itens("secret_abc", FONTE, DIA, abrir)


if __name__ == "__main__":
    unittest.main()
