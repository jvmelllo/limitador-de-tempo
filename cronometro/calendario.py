"""Leitura somente leitura de um calendário iCal (link secreto do Google Calendar)."""
import http.client
import urllib.request
from dataclasses import dataclass
from datetime import datetime, time, timedelta, timezone
from typing import Any


@dataclass
class Evento:
    titulo: str
    inicio: datetime
    fim: datetime


def _desdobrar(texto: str) -> list[str]:
    """Junta as linhas que o iCal quebra com um espaço no começo."""
    linhas: list[str] = []
    for linha in texto.replace("\r\n", "\n").split("\n"):
        if linha[:1] in (" ", "\t") and linhas:
            linhas[-1] += linha[1:]
        elif linha:
            linhas.append(linha)
    return linhas


def _campo(linha: str) -> tuple[str, dict[str, str], str]:
    cabeca, _, valor = linha.partition(":")
    partes = cabeca.split(";")
    parametros = {}
    for parte in partes[1:]:
        chave, _, v = parte.partition("=")
        parametros[chave.upper()] = v.upper() if chave.upper() == "VALUE" else v
    return partes[0].upper(), parametros, valor


def _data_e_hora(valor: str, parametros: dict[str, str]) -> datetime:
    if parametros.get("VALUE") == "DATE" or len(valor) == 8:
        return datetime.combine(datetime.strptime(valor, "%Y%m%d").date(), time())
    if valor.endswith("Z"):
        utc = datetime.strptime(valor, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        return utc.astimezone().replace(tzinfo=None)
    # Sem Z, o horário já vem no fuso local (inclusive com TZID de São Paulo).
    return datetime.strptime(valor, "%Y%m%dT%H%M%S")


def ler_ics(texto: str) -> list[Evento]:
    """Lê os eventos de um iCal. Recorrências (RRULE) não são expandidas nesta versão."""
    eventos: list[Evento] = []
    atual: dict[str, Any] | None = None
    for linha in _desdobrar(texto):
        if linha == "BEGIN:VEVENT":
            atual = {}
        elif linha == "END:VEVENT":
            if atual is not None and "DTSTART" in atual:
                inicio: datetime = atual["DTSTART"]
                fim: datetime = atual.get("DTEND") or (
                    inicio + timedelta(days=1) if atual.get("DIA") else inicio
                )
                eventos.append(Evento(atual.get("SUMMARY", "(sem título)"), inicio, fim))
            atual = None
        elif atual is not None:
            nome, parametros, valor = _campo(linha)
            if nome in ("DTSTART", "DTEND"):
                atual[nome] = _data_e_hora(valor, parametros)
                if nome == "DTSTART":
                    atual["DIA"] = parametros.get("VALUE") == "DATE" or len(valor) == 8
            elif nome == "SUMMARY":
                atual["SUMMARY"] = (
                    valor.replace("\\,", ",").replace("\\;", ";").replace("\\n", " ").replace("\\N", " ")
                )
    eventos.sort(key=lambda e: e.inicio)
    return eventos


def eventos_do_dia(eventos: list[Evento], dia: Any) -> list[Evento]:
    """Eventos que tocam o dia, inclusive os que começaram antes e terminam nele."""
    inicio_do_dia = datetime.combine(dia, time())
    fim_do_dia = inicio_do_dia + timedelta(days=1)
    return [
        e
        for e in eventos
        if (e.inicio < fim_do_dia and e.fim > inicio_do_dia)
        or (e.inicio == e.fim and inicio_do_dia <= e.inicio < fim_do_dia)
    ]


def buscar(url: str, tempo_limite_s: float = 10.0) -> str:
    """Baixa o calendário. Aceita webcal:// e exige https://."""
    if url.startswith("webcal://"):
        url = "https://" + url[len("webcal://") :]
    if not url.startswith("https://"):
        raise ValueError("O link do calendário precisa começar com https://")
    try:
        with urllib.request.urlopen(url, timeout=tempo_limite_s) as resposta:
            return resposta.read().decode("utf-8", errors="replace")
    except (ValueError, http.client.InvalidURL):
        # InvalidURL e parecidas citam o endereço inteiro na mensagem, e o endereço é secreto
        raise ValueError("O link do calendário tem caracteres inválidos (espaço ou quebra de linha?).") from None
