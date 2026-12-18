"""Leitura e gravação da configuração e do uso do dia, em JSON."""
import json
import os
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any, TypeVar

from .modelo import Config, Estado, Item
from .periodos import LinhaDoTempo
from .tema import MODOS

ARQUIVO_CONFIG = "config.json"
ITENS_PADRAO: list[Item] = []  # a primeira execução não traz nenhum contador
ARQUIVO_ESTADO = "estado.json"
ARQUIVO_LINHA = "linha.json"

T = TypeVar("T")


def _posicao_de(bruto: Any) -> list[int] | None:
    """Posição salva da janelinha; qualquer coisa fora de [x, y] vale como 'nunca arrastada'."""
    if (
        isinstance(bruto, list)
        and len(bruto) == 2
        and all(isinstance(n, int) and not isinstance(n, bool) for n in bruto)
    ):
        return [bruto[0], bruto[1]]
    return None


def _config_de(dados: Any) -> Config:
    itens = []
    for bruto in dados["itens"]:
        item = Item(
            str(bruto["id"]),
            str(bruto["nome"]),
            [str(p) for p in bruto["processos"]],
            int(bruto["limite_min"]),
        )
        if not 1 <= item.limite_min <= 24 * 60:
            raise ValueError("limite fora do intervalo")
        itens.append(item)
    tema = dados.get("tema")
    return Config(
        itens,
        bool(dados.get("iniciar_com_windows", True)),
        tema if tema in MODOS else "automatico",
        bool(dados.get("vidro", True)),
        str(dados.get("dispositivo") or ""),
        bool(dados.get("janelinha_recolhida", False)),
        _posicao_de(dados.get("janelinha_pos")),
        str(dados.get("pasta_sync") or ""),
    )


def _estado_de(dados: Any) -> Estado:
    return Estado(
        str(dados["dia"]),
        {str(k): float(v) for k, v in dados["usado"].items()},
        {str(k): [int(m) for m in v] for k, v in dados["avisos"].items()},
    )


def _carregar(
    caminho: Path, converter: Callable[[Any], T], padrao: Callable[[], T], mensagem: str
) -> tuple[T, list[str]]:
    try:
        bruto = caminho.read_bytes()
    except FileNotFoundError:
        return padrao(), []
    try:
        return converter(json.loads(bruto.decode("utf-8"))), []
    except (ValueError, KeyError, TypeError, AttributeError):
        copia = caminho.with_name(caminho.name + ".corrompido")
        os.replace(caminho, copia)
        return padrao(), [f"{mensagem} Uma cópia do arquivo antigo ficou em {copia}."]


def _salvar(caminho: Path, dados: dict[str, Any]) -> None:
    caminho.parent.mkdir(parents=True, exist_ok=True)
    temporario = caminho.with_name(caminho.name + ".tmp")
    temporario.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(temporario, caminho)  # troca de uma vez: queda de energia não deixa meio arquivo


def carregar_config(pasta: Path) -> tuple[Config, list[str]]:
    return _carregar(
        pasta / ARQUIVO_CONFIG,
        _config_de,
        lambda: Config([Item(i.id, i.nome, list(i.processos), i.limite_min) for i in ITENS_PADRAO]),
        "A configuração estava danificada e voltou ao padrão.",
    )


def carregar_estado(pasta: Path) -> tuple[Estado, list[str]]:
    return _carregar(
        pasta / ARQUIVO_ESTADO,
        _estado_de,
        Estado,
        "O registro de uso de hoje estava danificado e foi zerado.",
    )


def carregar_linha(pasta: Path, dispositivo: str) -> tuple[LinhaDoTempo, list[str]]:
    def convertida(dados: Any) -> LinhaDoTempo:
        linha = LinhaDoTempo.de_dict(dados)
        linha.dispositivo = dispositivo  # o arquivo é deste PC, mesmo que ele tenha mudado de nome
        return linha

    return _carregar(
        pasta / ARQUIVO_LINHA,
        convertida,
        lambda: LinhaDoTempo(dispositivo),
        "A linha do tempo estava danificada e foi zerada.",
    )


def salvar_linha(pasta: Path, linha: LinhaDoTempo) -> None:
    _salvar(pasta / ARQUIVO_LINHA, linha.para_dict())


def salvar_config(pasta: Path, config: Config) -> None:
    _salvar(pasta / ARQUIVO_CONFIG, asdict(config))


def salvar_estado(pasta: Path, estado: Estado) -> None:
    _salvar(pasta / ARQUIVO_ESTADO, asdict(estado))
