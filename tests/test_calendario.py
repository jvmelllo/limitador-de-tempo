import traceback
import unittest
from datetime import date, datetime, timezone

from unittest import mock

from cronometro import calendario
from cronometro.calendario import eventos_do_dia, ler_ics

ICS = "\r\n".join(
    [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "BEGIN:VEVENT",
        "SUMMARY:Estudo Curso online",
        "DTSTART;TZID=America/Sao_Paulo:20261215T190000",
        "DTEND;TZID=America/Sao_Paulo:20261215T200000",
        "END:VEVENT",
        "BEGIN:VEVENT",
        "SUMMARY:Virada longa",
        "DTSTART:20261215T230000",
        "DTEND:20261216T010000",
        "END:VEVENT",
        "BEGIN:VEVENT",
        "SUMMARY:Dia todo",
        "DTSTART;VALUE=DATE:20261215",
        "DTEND;VALUE=DATE:20261216",
        "END:VEVENT",
        "BEGIN:VEVENT",
        "SUMMARY:Reunião muito longa demais para uma ",
        " linha só",
        "DTSTART:20261215T100000",
        "DTEND:20261215T110000",
        "RRULE:FREQ=WEEKLY",
        "END:VEVENT",
        "BEGIN:VEVENT",
        "SUMMARY:Em UTC",
        "DTSTART:20261215T120000Z",
        "DTEND:20261215T130000Z",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
) + "\r\n"


class Leitura(unittest.TestCase):
    def setUp(self):
        self.eventos = ler_ics(ICS)

    def test_le_todos_os_eventos(self):
        self.assertEqual(len(self.eventos), 5)

    def test_horario_sem_fuso_fica_como_esta(self):
        estudo = next(e for e in self.eventos if e.titulo == "Estudo Curso online")
        self.assertEqual(estudo.inicio, datetime(2026, 12, 15, 19, 0))
        self.assertEqual(estudo.fim, datetime(2026, 12, 15, 20, 0))

    def test_dia_todo(self):
        dia = next(e for e in self.eventos if e.titulo == "Dia todo")
        self.assertEqual(dia.inicio, datetime(2026, 12, 15, 0, 0))
        self.assertEqual(dia.fim, datetime(2026, 12, 16, 0, 0))

    def test_utc_vira_horario_local(self):
        utc = next(e for e in self.eventos if e.titulo == "Em UTC")
        esperado = datetime(2026, 12, 15, 12, 0, tzinfo=timezone.utc).astimezone().replace(tzinfo=None)
        self.assertEqual(utc.inicio, esperado)

    def test_linha_dobrada_e_juntada(self):
        titulos = [e.titulo for e in self.eventos]
        self.assertIn("Reunião muito longa demais para uma linha só", titulos)


class Dia(unittest.TestCase):
    def setUp(self):
        self.eventos = ler_ics(ICS)

    def titulos(self, dia):
        return [e.titulo for e in eventos_do_dia(self.eventos, dia)]

    def test_inclui_eventos_que_tocam_o_dia(self):
        titulos = self.titulos(date(2026, 12, 15))
        for esperado in ("Estudo Curso online", "Virada longa", "Dia todo", "Reunião muito longa demais para uma linha só"):
            self.assertIn(esperado, titulos)

    def test_virada_aparece_no_dia_seguinte(self):
        self.assertIn("Virada longa", self.titulos(date(2026, 12, 16)))

    def test_dia_todo_nao_aparece_no_dia_seguinte(self):
        self.assertNotIn("Dia todo", self.titulos(date(2026, 12, 16)))

    def test_eventos_saem_em_ordem_de_inicio(self):
        dia = eventos_do_dia(self.eventos, date(2026, 12, 15))
        inicios = [e.inicio for e in dia]
        self.assertEqual(inicios, sorted(inicios))




class SegredoDoLink(unittest.TestCase):
    """O endereço do calendário é secreto: nenhuma falha pode repeti-lo (o erro.log é colado em conversas)."""

    SEGREDO = "SEGREDO-do-link-123"
    LINK = f"https://calendar.google.com/calendar/ical/{SEGREDO}/private-abc/basic.ics"

    def texto_da_falha(self, erro):
        return str(erro) + "".join(traceback.format_exception(erro))

    def test_link_com_espaco_nao_vaza_na_mensagem_nem_no_traceback(self):
        with self.assertRaises(ValueError) as contexto:
            calendario.buscar(self.LINK + " x")  # o http.client cita o endereço inteiro nesta falha
        self.assertNotIn(self.SEGREDO, self.texto_da_falha(contexto.exception))
        self.assertIn("inválidos", str(contexto.exception))

    def test_qualquer_valueerror_do_download_e_trocado_por_mensagem_sem_o_link(self):
        falha = ValueError(f"unknown url type: {self.LINK!r}")
        with mock.patch.object(calendario.urllib.request, "urlopen", side_effect=falha):
            with self.assertRaises(ValueError) as contexto:
                calendario.buscar(self.LINK)
        self.assertNotIn(self.SEGREDO, self.texto_da_falha(contexto.exception))

    def test_link_sem_https_continua_com_a_mensagem_propria(self):
        with self.assertRaises(ValueError) as contexto:
            calendario.buscar("http://exemplo.com/a.ics")
        self.assertIn("https://", str(contexto.exception))


if __name__ == "__main__":
    unittest.main()