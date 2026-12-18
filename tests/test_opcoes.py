import threading
import unittest
from datetime import datetime

from cronometro.calendario import Evento
from cronometro.notion import ItemNotion, NotionErro
from cronometro.opcoes import (
    ORIGEM_CALENDARIO,
    ORIGEM_NOTION,
    Opcao,
    buscar_opcoes,
    de_evento,
    de_item,
    juntar,
    sugestoes,
)


def hora(h, m=0):
    return datetime(2026, 12, 15, h, m)


def evento(titulo, h, fim_h=None):
    return Evento(titulo, hora(h), hora(fim_h or h + 1))


def item(titulo, h=None, base="Estudos"):
    if h is None:
        return ItemNotion(titulo, hora(0), hora(0), True, base)
    return ItemNotion(titulo, hora(h), hora(h + 1), False, base)


class Rotulos(unittest.TestCase):
    def test_evento_mostra_inicio_e_fim(self):
        o = de_evento(evento("Reunião", 14, 15))
        self.assertEqual(o, Opcao("Reunião", "14:00–15:00  Reunião", ORIGEM_CALENDARIO))

    def test_item_com_hora_mostra_hora_e_base(self):
        o = de_item(item("Curso online", 19))
        self.assertEqual(o, Opcao("Curso online", "19:00  Curso online  ·  Estudos", ORIGEM_NOTION))

    def test_item_so_com_data_nao_mostra_hora(self):
        o = de_item(item("Entregar A3", base="Minhas Tarefas"))
        self.assertEqual(o.rotulo, "Entregar A3  ·  Minhas Tarefas")
        self.assertNotIn("00:00", o.rotulo)


class Juntar(unittest.TestCase):
    def test_sem_nada_devolve_lista_vazia(self):
        self.assertEqual(juntar([], []), [])

    def test_ordena_por_horario_misturando_as_origens(self):
        opcoes = juntar([evento("Reunião", 14)], [item("Inglês", 20), item("Curso online", 9)])
        self.assertEqual([o.titulo for o in opcoes], ["Curso online", "Reunião", "Inglês"])

    def test_itens_so_com_data_vao_para_o_fim(self):
        opcoes = juntar([evento("Reunião", 14)], [item("Entregar A3"), item("Curso online", 19)])
        self.assertEqual([o.titulo for o in opcoes], ["Reunião", "Curso online", "Entregar A3"])

    def test_item_do_notion_igual_a_evento_do_agenda_nao_repete(self):
        opcoes = juntar([evento("Curso online", 19)], [item("curso online", 19), item("Inglês", 20)])
        self.assertEqual([(o.titulo, o.origem) for o in opcoes], [
            ("Curso online", ORIGEM_CALENDARIO),
            ("Inglês", ORIGEM_NOTION),
        ])

    def test_mesmo_titulo_em_horario_diferente_nao_e_duplicado(self):
        opcoes = juntar([evento("Curso online", 9)], [item("Curso online", 19)])
        self.assertEqual(len(opcoes), 2)


class Busca(unittest.TestCase):
    def test_junta_calendario_e_fontes(self):
        opcoes = buscar_opcoes(
            lambda: [evento("Reunião", 14)],
            [lambda: [item("Curso online", 19)], lambda: [item("Entregar A3", base="Minhas Tarefas")]],
            lambda erro: self.fail(f"não devia falhar: {erro}"),
        )
        self.assertEqual([o.titulo for o in opcoes], ["Reunião", "Curso online", "Entregar A3"])

    def test_fonte_que_falha_e_registrada_e_as_outras_seguem(self):
        falhas = []

        def quebrada():
            raise NotionErro("sem acesso")

        opcoes = buscar_opcoes(
            lambda: [evento("Reunião", 14)], [quebrada, lambda: [item("Curso online", 19)]], falhas.append
        )
        self.assertEqual([o.titulo for o in opcoes], ["Reunião", "Curso online"])
        self.assertEqual([str(f) for f in falhas], ["sem acesso"])

    def test_calendario_que_falha_nao_derruba_o_notion(self):
        falhas = []

        def agenda():
            raise OSError("sem rede")

        opcoes = buscar_opcoes(agenda, [lambda: [item("Curso online", 19)]], falhas.append)
        self.assertEqual([o.titulo for o in opcoes], ["Curso online"])
        self.assertEqual(len(falhas), 1)

    def test_as_buscas_rodam_ao_mesmo_tempo(self):
        barreira = threading.Barrier(3)

        def esperar():
            barreira.wait(timeout=5)  # só passa se as três buscas estiverem rodando juntas
            return []

        falhas = []
        buscar_opcoes(esperar, [esperar, esperar], falhas.append)
        self.assertEqual(falhas, [])


class Sugestoes(unittest.TestCase):
    def test_de_hoje_primeiro_depois_as_lembradas_sem_repetir(self):
        opcoes = [Opcao("Curso online", "r", ORIGEM_NOTION), Opcao("Reunião", "r", ORIGEM_CALENDARIO)]
        lembradas = ["Inglês", "curso online", "Reunião"]
        self.assertEqual(sugestoes(opcoes, lembradas), ["Curso online", "Reunião", "Inglês"])

    def test_sem_opcoes_so_as_lembradas(self):
        self.assertEqual(sugestoes([], ["Curso online"]), ["Curso online"])


if __name__ == "__main__":
    unittest.main()
