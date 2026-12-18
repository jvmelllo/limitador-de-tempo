"""Envio de registros à base "Registros de tempo" do Notion (API 2022-06-28, só biblioteca padrão)."""
import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any

from .config import FonteNotion
from .tempo import Sessao

API_BASE = "https://api.notion.com/v1"
API = f"{API_BASE}/pages"
VERSAO = "2022-06-28"
TEMPO_LIMITE_CONSULTA_S = 8


class NotionErro(Exception):
    """Falha ao gravar. A mensagem nunca traz a chave."""


def _texto(conteudo: str) -> list[dict[str, Any]]:
    conteudo = conteudo.strip()
    return [{"text": {"content": conteudo[:2000]}}] if conteudo else []


def montar_pagina(base_id: str, sessao: Sessao) -> dict[str, Any]:
    inicio = sessao.inicio.astimezone().isoformat(timespec="seconds")
    fim = sessao.fim.astimezone().isoformat(timespec="seconds")
    return {
        "parent": {"database_id": base_id},
        "properties": {
            "Atividade": {"title": _texto(sessao.atividade)},
            "Data": {"date": {"start": inicio, "end": fim}},
            "Duração (h)": {"number": round(sessao.duracao_seg() / 3600, 2)},
            "Tarefa": {"rich_text": _texto(sessao.atividade)},
            "Evento do calendário": {"rich_text": _texto(sessao.evento)},
        },
    }


def enviar(
    chave: str,
    corpo: dict[str, Any],
    abrir: Callable[..., Any] = urllib.request.urlopen,
) -> None:
    requisicao = urllib.request.Request(
        API,
        data=json.dumps(corpo).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {chave}",
            "Notion-Version": VERSAO,
            "Content-Type": "application/json",
        },
    )
    try:
        with abrir(requisicao, timeout=15) as resposta:
            resposta.read()
    except urllib.error.HTTPError as erro:
        raise NotionErro(f"O Notion recusou o registro (código {erro.code}).") from None
    except OSError:
        raise NotionErro("Sem conexão com o Notion.") from None
    except ValueError:
        # o http.client cita o valor do cabeçalho (a chave inteira) quando ele tem quebra de linha
        raise NotionErro("A chave do Notion tem caracteres inválidos (espaço ou quebra de linha?).") from None


@dataclass(frozen=True)
class ItemNotion:
    """Um item do Notion (sessão de estudo, tarefa) com data de hoje."""

    titulo: str
    inicio: datetime
    fim: datetime
    so_data: bool  # True quando o Notion só tem a data, sem horário
    base: str  # nome da base de onde veio


def _data(valor: str) -> tuple[datetime, bool]:
    """Converte a data do Notion em horário local sem fuso. Devolve também se vinha sem hora."""
    if len(valor) == 10:
        return datetime.combine(date.fromisoformat(valor), time()), True
    momento = datetime.fromisoformat(valor)
    if momento.tzinfo is not None:
        momento = momento.astimezone().replace(tzinfo=None)
    return momento, False


def _item(pagina: dict[str, Any], fonte: FonteNotion) -> ItemNotion | None:
    propriedades = pagina.get("properties", {})
    data = (propriedades.get(fonte.data) or {}).get("date")
    if not data or not data.get("start"):
        return None
    inicio, so_data = _data(data["start"])
    fim = _data(data["end"])[0] if data.get("end") else inicio
    partes = (propriedades.get(fonte.titulo) or {}).get("title", [])
    titulo = "".join(parte.get("plain_text", "") for parte in partes).strip() or "(sem título)"
    return ItemNotion(titulo, inicio, fim, so_data, fonte.nome)


def consultar_itens(
    chave: str,
    fonte: FonteNotion,
    dia: date,
    abrir: Callable[..., Any] = urllib.request.urlopen,
) -> list[ItemNotion]:
    """Itens da base que caem em `dia`.

    O Notion recebe uma janela larga (ontem a amanhã) e o corte exato por dia é feito aqui,
    no horário local, para não errar perto da meia-noite.
    """
    corpo = {
        "page_size": 50,
        "filter": {
            "and": [
                {"property": fonte.data, "date": {"on_or_after": (dia - timedelta(days=1)).isoformat()}},
                {"property": fonte.data, "date": {"on_or_before": (dia + timedelta(days=1)).isoformat()}},
            ]
        },
    }
    requisicao = urllib.request.Request(
        f"{API_BASE}/databases/{fonte.base_id}/query",
        data=json.dumps(corpo).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": f"Bearer {chave}",
            "Notion-Version": VERSAO,
            "Content-Type": "application/json",
        },
    )
    try:
        with abrir(requisicao, timeout=TEMPO_LIMITE_CONSULTA_S) as resposta:
            dados = json.loads(resposta.read().decode("utf-8"))
    except urllib.error.HTTPError as erro:
        raise NotionErro(
            f"O Notion recusou a consulta a '{fonte.nome}' (código {erro.code}). "
            "Confira se a conexão tem acesso a essa base."
        ) from None
    except OSError:
        raise NotionErro("Sem conexão com o Notion.") from None
    except ValueError:
        raise NotionErro(f"Resposta inesperada do Notion para '{fonte.nome}'.") from None
    if not isinstance(dados, dict):
        raise NotionErro(f"Resposta inesperada do Notion para '{fonte.nome}'.")
    itens: list[ItemNotion] = []
    for pagina in dados.get("results", []):
        try:
            item = _item(pagina, fonte)
        except (ValueError, AttributeError, TypeError):
            continue  # página com data em formato estranho: não derruba a lista
        if item and item.inicio.date() <= dia <= item.fim.date():
            itens.append(item)
    return itens
