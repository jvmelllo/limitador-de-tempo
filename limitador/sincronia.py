"""Sincronização entre aparelhos por uma pasta do Google Drive (ou qualquer pasta sincronizada).

Cada aparelho grava só o próprio arquivo e lê os dos outros: nunca há dois escrevendo no mesmo arquivo.
Não depende de tela nem de Windows.
"""
import json
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from cronometro.tempo import Sessao

from .armazenamento import _salvar
from .modelo import Estado
from .periodos import LinhaDoTempo

VERSAO = 1
SUBPASTA = "LimitadorDeTempo"
NOMES_DO_DRIVE = ("Meu Drive", "My Drive")
LETRAS = "GHIJKLMNOPQRSTUVWXYZ"


@dataclass
class Aparelho:
    """O que um outro aparelho contou, como estava da última vez que ele gravou."""

    nome: str
    atualizado_em: str
    dia: str
    usado: dict[str, float]
    linha: LinhaDoTempo
    sessoes: list[Sessao]  # as sessões do cronômetro de hoje, para o banco de horas somar


def detectar_drive(existe: Callable[[str], bool], casa: str) -> str:
    """Onde o Google Drive para computador mostra o 'Meu Drive'; vazio se não achar."""
    candidatos = [f"{letra}:\\{nome}" for letra in LETRAS for nome in NOMES_DO_DRIVE]
    candidatos += [f"{casa}\\{nome}" for nome in (*NOMES_DO_DRIVE, "Google Drive")]
    return next((c for c in candidatos if existe(c)), "")


def nome_do_arquivo(dispositivo: str) -> str:
    return re.sub(r"[^\w\- ]", "_", dispositivo, flags=re.UNICODE) + ".json"


def escrever_aparelho(
    pasta: Path,
    dispositivo: str,
    estado: Estado,
    linha: LinhaDoTempo,
    agora: datetime,
    sessoes: Sequence[Sessao] = (),
) -> None:
    _salvar(
        pasta / nome_do_arquivo(dispositivo),
        {
            "versao": VERSAO,
            "dispositivo": dispositivo,
            "atualizado_em": agora.isoformat(timespec="seconds"),
            "dia": estado.dia,
            "usado": estado.usado,
            "linha": linha.para_dict(),
            "sessoes": [[x.atividade, x.inicio.isoformat(), x.segundos] for x in sessoes],
        },
    )


def _aparelho_de(dados: Any) -> Aparelho:
    if not isinstance(dados, dict) or dados.get("versao") != VERSAO:
        raise ValueError("formato desconhecido")
    nome = dados["dispositivo"]
    if not isinstance(nome, str) or not nome:
        raise ValueError("sem nome")
    return Aparelho(
        nome=nome,
        atualizado_em=str(dados["atualizado_em"]),
        dia=str(dados["dia"]),
        usado={str(k): float(v) for k, v in dados["usado"].items()},
        linha=LinhaDoTempo.de_dict(dados["linha"]),
        sessoes=[Sessao(str(a), datetime.fromisoformat(str(i)), float(d)) for a, i, d in dados.get("sessoes", [])],
    )


def ler_outros(pasta: Path, dispositivo: str) -> list[Aparelho]:
    """Os outros aparelhos. Arquivo quebrado (o Drive ainda copiando, por exemplo) é pulado e lido na próxima vez."""
    proprio = nome_do_arquivo(dispositivo)
    outros: list[Aparelho] = []
    if not pasta.is_dir():
        return outros
    for caminho in sorted(pasta.glob("*.json")):
        if caminho.name == proprio:
            continue
        try:
            outros.append(_aparelho_de(json.loads(caminho.read_text(encoding="utf-8"))))
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue
    return outros
