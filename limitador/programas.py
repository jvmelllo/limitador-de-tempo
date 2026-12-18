"""Inclusão e remoção de programas nos contadores."""
from pathlib import PureWindowsPath

from .modelo import Config, Item

PROCESSOS_LOL = ("LeagueClient.exe", "LeagueClientUx.exe", "League of Legends.exe")
ID_LOL = "lol"


def item_lol() -> Item:
    return Item(ID_LOL, "League of Legends", list(PROCESSOS_LOL))


def _item_com_processo(config: Config, exe: str) -> Item | None:
    for item in config.itens:
        if exe.lower() in (p.lower() for p in item.processos):
            return item
    return None


def _item_por_id(config: Config, item_id: str) -> Item | None:
    return next((item for item in config.itens if item.id == item_id), None)


def adicionar(config: Config, exe: str, destino_id: str | None = None) -> Item:
    """Cria um contador para `exe` ou junta o executável ao contador `destino_id`."""
    arquivo = PureWindowsPath(exe.strip())
    nome_exe = arquivo.name
    if arquivo.suffix.lower() != ".exe":
        raise ValueError("Escolha um arquivo .exe.")
    existente = _item_com_processo(config, nome_exe)
    if existente:
        raise ValueError(f'{nome_exe} já está no contador "{existente.nome}".')

    eh_lol = nome_exe.lower() in (p.lower() for p in PROCESSOS_LOL)
    if eh_lol:
        novos = [p for p in PROCESSOS_LOL if not _item_com_processo(config, p)]
    else:
        novos = [nome_exe]

    if destino_id:
        destino = _item_por_id(config, destino_id)
        if destino is None:
            raise ValueError("O contador escolhido não existe mais.")
    elif eh_lol and _item_por_id(config, ID_LOL):
        destino = _item_por_id(config, ID_LOL)
    else:
        destino = None

    if destino:
        destino.processos.extend(novos)
        return destino

    if eh_lol:
        item = item_lol()
        item.processos = novos
    else:
        # O id vem do executável: remover e adicionar de novo não zera o uso do dia.
        item = Item(nome_exe.lower(), arquivo.stem, novos)
    config.itens.append(item)
    return item


def remover(config: Config, item_id: str) -> None:
    config.itens[:] = [item for item in config.itens if item.id != item_id]
