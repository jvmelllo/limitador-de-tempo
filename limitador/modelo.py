"""Dados guardados pelo limitador."""
from dataclasses import dataclass, field

LIMITE_PADRAO_MIN = 180


@dataclass
class Item:
    """Um contador. Todos os executáveis em `processos` dividem o mesmo tempo."""

    id: str
    nome: str
    processos: list[str]
    limite_min: int = LIMITE_PADRAO_MIN


@dataclass
class Estado:
    """Uso do dia: segundos por item e avisos prévios já mostrados."""

    dia: str = ""
    usado: dict[str, float] = field(default_factory=dict)
    avisos: dict[str, list[int]] = field(default_factory=dict)


@dataclass
class Config:
    itens: list[Item] = field(default_factory=list)
    iniciar_com_windows: bool = True
    tema: str = "automatico"  # automatico segue o Windows; ou claro / escuro
    vidro: bool = True
    dispositivo: str = ""  # nome deste computador; usado quando houver mais de um
    janelinha_recolhida: bool = False
    janelinha_pos: list[int] | None = None  # canto da janelinha, quando o usuário a arrastou
    pasta_sync: str = ""  # pasta do Drive compartilhada com os outros aparelhos; vazio = sem sincronia
