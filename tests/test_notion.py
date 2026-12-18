import json
import tempfile
import traceback
import unittest
import urllib.error
from datetime import datetime
from pathlib import Path

from cronometro.fila import Fila, Historico
from cronometro.notion import NotionErro, enviar, montar_pagina
from cronometro.tempo import Sessao

BASE = "00000000000000000000000000000000"
SESSAO = Sessao("Estudo Curso online", datetime(2026, 12, 15, 19, 0), 5400, "Estudo Curso online")


class Resposta:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def read(self):
        return b"{}"


def abridor_ok(registro):
    def abrir(req, timeout=0):
        registro.append(req)
        return Resposta()

    return abrir


def abridor_falha(erro):
    def abrir(req, timeout=0):
        raise erro

    return abrir


class Payload(unittest.TestCase):
    def test_monta_as_propriedades(self):
        p = montar_pagina(BASE, SESSAO)
        self.assertEqual(p["parent"], {"database_id": BASE})
        self.assertEqual(p["properties"]["Duração (h)"], {"number": 1.5})
        self.assertEqual(p["properties"]["Atividade"]["title"][0]["text"]["content"], "Estudo Curso online")
        self.assertEqual(
            p["properties"]["Data"]["date"]["start"],
            SESSAO.inicio.astimezone().isoformat(timespec="seconds"),
        )
        self.assertEqual(
            p["properties"]["Evento do calendário"]["rich_text"][0]["text"]["content"], "Estudo Curso online"
        )

    def test_evento_vazio_nao_manda_texto(self):
        p = montar_pagina(BASE, Sessao("x", datetime(2026, 12, 15, 9, 0), 60))
        self.assertEqual(p["properties"]["Evento do calendário"]["rich_text"], [])

    def test_duracao_arredondada_a_duas_casas(self):
        p = montar_pagina(BASE, Sessao("x", datetime(2026, 12, 15, 9, 0), 1000))
        self.assertEqual(p["properties"]["Duração (h)"], {"number": 0.28})


class Envio(unittest.TestCase):
    def test_envia_com_chave_versao_e_corpo(self):
        registro = []
        enviar("secret_abc", montar_pagina(BASE, SESSAO), abridor_ok(registro))
        req = registro[0]
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(req.get_header("Authorization"), "Bearer secret_abc")
        self.assertEqual(req.get_header("Notion-version"), "2022-06-28")
        self.assertEqual(json.loads(req.data)["parent"], {"database_id": BASE})

    def test_recusado_nao_mostra_a_chave(self):
        erro = urllib.error.HTTPError("https://api.notion.com/v1/pages", 401, "Unauthorized", None, None)
        with self.assertRaises(NotionErro) as contexto:
            enviar("secret_abc", montar_pagina(BASE, SESSAO), abridor_falha(erro))
        self.assertIn("401", str(contexto.exception))
        self.assertNotIn("secret_abc", str(contexto.exception))

    def test_sem_conexao_vira_erro_do_cronometro(self):
        with self.assertRaises(NotionErro):
            enviar("secret_abc", montar_pagina(BASE, SESSAO), abridor_falha(OSError("rede")))


class ChaveInvalida(unittest.TestCase):
    """Uma chave colada com quebra de linha faz o http.client citar a chave inteira; ela não pode ir para o log."""

    CHAVE = "secret_CHAVE-MUITO-SECRETA\n"

    def test_enviar_nao_vaza_a_chave(self):
        with self.assertRaises(NotionErro) as contexto:
            enviar(self.CHAVE, {"a": 1})  # usa o urlopen de verdade: a falha vem antes de qualquer conexão
        texto = str(contexto.exception) + "".join(traceback.format_exception(contexto.exception))
        self.assertNotIn("CHAVE-MUITO-SECRETA", texto)
        self.assertIn("chave", str(contexto.exception).lower())


class ComPasta(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)


class FilaDePendentes(ComPasta):
    def test_guarda_entre_instancias(self):
        Fila(self.pasta).adicionar(SESSAO)
        pendentes = Fila(self.pasta).pendentes()
        self.assertEqual(len(pendentes), 1)
        self.assertEqual(pendentes[0].atividade, "Estudo Curso online")
        self.assertEqual(pendentes[0].segundos, 5400)
        self.assertEqual(pendentes[0].inicio, SESSAO.inicio)

    def test_envia_e_tira_so_o_que_foi_aceito(self):
        fila = Fila(self.pasta)
        fila.adicionar(SESSAO)
        fila.adicionar(Sessao("Outra", datetime(2026, 12, 15, 21, 0), 60))

        def enviar_seletivo(sessao):
            if sessao.atividade == "Outra":
                raise NotionErro("sem conexão")

        enviados = fila.enviar_pendentes(enviar_seletivo)
        self.assertEqual(enviados, 1)
        self.assertEqual([s.atividade for s in Fila(self.pasta).pendentes()], ["Outra"])

    def test_arquivo_corrompido_vira_fila_vazia(self):
        (self.pasta / "pendentes.json").write_text("{x", encoding="utf-8")
        self.assertEqual(Fila(self.pasta).pendentes(), [])


class HistoricoDeRegistros(ComPasta):
    def test_guarda_e_filtra_por_dia(self):
        historico = Historico(self.pasta)
        historico.adicionar(SESSAO)
        historico.adicionar(Sessao("Outro dia", datetime(2026, 12, 16, 9, 0), 60))
        do_dia = Historico(self.pasta).do_dia(SESSAO.inicio.date())
        self.assertEqual([s.atividade for s in do_dia], ["Estudo Curso online"])


if __name__ == "__main__":
    unittest.main()
