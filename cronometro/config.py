"""Configuração do cronômetro: link do calendário, chave do Notion, metas e atividades.

Fica na mesma pasta do limitador (%APPDATA%\\LimitadorDeTempo), nunca no código.
"""
import json
import os
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from .tempo import META_PADRAO_MIN

ARQUIVO = "cronometro.json"
BASE_REGISTROS_PADRAO = ""  # cole o id da sua base em cronometro.json
MAXIMO_ATIVIDADES = 30


@dataclass(frozen=True)
class FonteNotion:
    """Uma base do Notion que alimenta a lista do play (itens com data de hoje)."""

    nome: str
    base_id: str
    titulo: str  # nome da propriedade de título
    data: str  # nome da propriedade de data


FONTES_PADRAO: tuple[FonteNotion, ...] = ()  # bases do Notion que alimentam a lista do play; veja o LEIA-ME


@dataclass
class Config:
    ical_url: str = ""
    notion_chave: str = ""
    notion_base_id: str = field(default_factory=lambda: BASE_REGISTROS_PADRAO)
    metas_min: dict[str, int] = field(default_factory=dict)
    atividades: list[str] = field(default_factory=list)
    notion_fontes: list[FonteNotion] = field(default_factory=lambda: list(FONTES_PADRAO))


def _so_textos(fonte: Any) -> dict[str, str]:
    """Garante que a fonte tem exatamente os quatro campos de texto (senão, arquivo danificado)."""
    campos = {"nome", "base_id", "titulo", "data"}
    if not isinstance(fonte, dict) or set(fonte) != campos:
        raise ValueError("fonte em formato inesperado")
    if not all(isinstance(v, str) and v for v in fonte.values()):
        raise ValueError("fonte com campo vazio ou que não é texto")
    return fonte


def _de_dados(dados: Any) -> Config:
    if not isinstance(dados, dict):
        raise ValueError("formato inesperado")
    metas_brutas = dados.get("metas_min", {})
    atividades_brutas = dados.get("atividades", [])
    if not isinstance(metas_brutas, dict) or not isinstance(atividades_brutas, list):
        raise ValueError("tipos inesperados")
    fontes_brutas = dados.get("notion_fontes")
    if fontes_brutas is None:
        fontes = list(FONTES_PADRAO)
    elif isinstance(fontes_brutas, list):
        fontes = [FonteNotion(**_so_textos(f)) for f in fontes_brutas]
    else:
        raise ValueError("fontes em formato inesperado")
    metas = {str(k): int(v) for k, v in metas_brutas.items()}
    if any(not 1 <= v <= 1440 for v in metas.values()):
        raise ValueError("meta fora do intervalo")
    return Config(
        ical_url=str(dados.get("ical_url", "")),
        notion_chave=str(dados.get("notion_chave", "")),
        notion_base_id=str(dados.get("notion_base_id", BASE_REGISTROS_PADRAO)),
        metas_min=metas,
        atividades=[str(a) for a in atividades_brutas],
        notion_fontes=fontes,
    )


def carregar(pasta: Path) -> tuple[Config, list[str]]:
    caminho = pasta / ARQUIVO
    try:
        bruto = caminho.read_bytes()
    except FileNotFoundError:
        return Config(), []
    try:
        return _de_dados(json.loads(bruto.decode("utf-8"))), []
    except (ValueError, TypeError, KeyError, AttributeError):
        copia = caminho.with_name(ARQUIVO + ".corrompido")
        os.replace(caminho, copia)
        aviso = (
            "A configuração do cronômetro estava danificada e voltou ao padrão. "
            f"Uma cópia do arquivo antigo ficou em {copia}."
        )
        return Config(), [aviso]


def salvar(pasta: Path, cfg: Config) -> None:
    pasta.mkdir(parents=True, exist_ok=True)
    caminho = pasta / ARQUIVO
    temporario = caminho.with_name(ARQUIVO + ".tmp")
    temporario.write_text(json.dumps(asdict(cfg), ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporario, caminho)


def garantir_arquivo(pasta: Path) -> bool:
    """Cria o arquivo modelo com os campos vazios se ele ainda não existir.

    Devolve True quando criou. Nunca mexe num arquivo que já exista.
    """
    if (pasta / ARQUIVO).exists():
        return False
    salvar(pasta, Config())
    return True


def meta_do_dia(cfg: Config, dia: date) -> int:
    return cfg.metas_min.get(dia.isoformat(), META_PADRAO_MIN)


def lembrar_atividade(cfg: Config, nome: str) -> None:
    """Põe a atividade no topo da lista, sem repetir (ignora maiúsculas)."""
    nome = nome.strip()
    if not nome:
        return
    cfg.atividades = [nome] + [a for a in cfg.atividades if a.casefold() != nome.casefold()]
    del cfg.atividades[MAXIMO_ATIVIDADES:]
