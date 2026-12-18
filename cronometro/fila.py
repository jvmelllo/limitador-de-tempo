"""Registros guardados no PC: a fila dos que ainda não chegaram ao Notion e o histórico do dia."""
import json
import os
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

from .notion import NotionErro
from .tempo import Sessao


def _para_dict(s: Sessao) -> dict[str, Any]:
    return {
        "atividade": s.atividade,
        "inicio": s.inicio.isoformat(timespec="seconds"),
        "segundos": s.duracao_seg(),
        "evento": s.evento,
    }


def _de_dict(d: dict[str, Any]) -> Sessao:
    return Sessao(
        str(d["atividade"]),
        datetime.fromisoformat(str(d["inicio"])),
        float(d["segundos"]),
        str(d.get("evento", "")),
    )


def _ler(arquivo: Path) -> list[dict[str, Any]]:
    try:
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return dados if isinstance(dados, list) else []


def _gravar(arquivo: Path, itens: list[dict[str, Any]]) -> None:
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    temporario = arquivo.with_name(arquivo.name + ".tmp")
    temporario.write_text(json.dumps(itens, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporario, arquivo)


def _sessoes(itens: list[dict[str, Any]]) -> list[Sessao]:
    saida = []
    for d in itens:
        try:
            saida.append(_de_dict(d))
        except (KeyError, TypeError, ValueError):
            continue
    return saida


class Fila:
    """Registros ainda não enviados ao Notion."""

    def __init__(self, pasta: Path) -> None:
        self._arquivo = pasta / "pendentes.json"

    def adicionar(self, sessao: Sessao) -> None:
        itens = _ler(self._arquivo)
        itens.append(_para_dict(sessao))
        _gravar(self._arquivo, itens)

    def pendentes(self) -> list[Sessao]:
        return _sessoes(_ler(self._arquivo))

    def enviar_pendentes(self, enviar: Callable[[Sessao], None]) -> int:
        """Tenta enviar tudo. Tira da fila só o que foi aceito; devolve quantos foram."""
        pendentes = self.pendentes()
        restantes: list[dict[str, Any]] = []
        enviados = 0
        for sessao in pendentes:
            try:
                enviar(sessao)
                enviados += 1
            except NotionErro:
                restantes.append(_para_dict(sessao))
        if pendentes:
            _gravar(self._arquivo, restantes)
        return enviados


class Historico:
    """Todos os registros feitos neste PC, enviados ou não. Alimenta o banco de horas."""

    def __init__(self, pasta: Path) -> None:
        self._arquivo = pasta / "historico.json"

    def adicionar(self, sessao: Sessao) -> None:
        itens = _ler(self._arquivo)
        itens.append(_para_dict(sessao))
        _gravar(self._arquivo, itens)

    def do_dia(self, dia: date) -> list[Sessao]:
        return [s for s in _sessoes(_ler(self._arquivo)) if s.inicio.date() == dia]
