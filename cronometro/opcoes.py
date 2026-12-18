"""Opções que o play oferece: eventos do Google Agenda e itens do Notion com data de hoje."""
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from .calendario import Evento
from .notion import ItemNotion

ORIGEM_CALENDARIO = "calendario"
ORIGEM_NOTION = "notion"


@dataclass(frozen=True)
class Opcao:
    titulo: str  # o que vira a atividade sugerida
    rotulo: str  # o que aparece na lista
    origem: str


def de_evento(evento: Evento) -> Opcao:
    rotulo = f"{evento.inicio:%H:%M}–{evento.fim:%H:%M}  {evento.titulo}"
    return Opcao(evento.titulo, rotulo, ORIGEM_CALENDARIO)


def de_item(item: ItemNotion) -> Opcao:
    if item.so_data:
        rotulo = f"{item.titulo}  ·  {item.base}"
    else:
        rotulo = f"{item.inicio:%H:%M}  {item.titulo}  ·  {item.base}"
    return Opcao(item.titulo, rotulo, ORIGEM_NOTION)


def juntar(eventos: Sequence[Evento], itens: Sequence[ItemNotion]) -> list[Opcao]:
    """Ordena por horário (itens só com data ficam no fim) e tira o que já veio do Agenda."""
    ja_no_agenda = {(e.titulo.casefold(), e.inicio) for e in eventos}
    itens_novos = [i for i in itens if (i.titulo.casefold(), i.inicio) not in ja_no_agenda]
    chaves = [((False, e.inicio), de_evento(e)) for e in eventos]
    chaves += [((i.so_data, i.inicio), de_item(i)) for i in itens_novos]
    chaves.sort(key=lambda par: par[0])
    return [opcao for _, opcao in chaves]


def buscar_opcoes(
    buscar_eventos: Callable[[], list[Evento]],
    fontes: Sequence[Callable[[], list[ItemNotion]]],
    ao_falhar: Callable[[Exception], None],
) -> list[Opcao]:
    """Roda as buscas ao mesmo tempo. Uma que falhar é avisada a `ao_falhar` e as outras seguem."""
    with ThreadPoolExecutor(max_workers=1 + len(fontes)) as pool:
        futuro_eventos = pool.submit(buscar_eventos)
        futuros_itens = [pool.submit(fonte) for fonte in fontes]
        eventos: list[Evento] = []
        itens: list[ItemNotion] = []
        try:
            eventos = futuro_eventos.result()
        except Exception as erro:  # a lista é um extra: nada aqui pode impedir o play
            ao_falhar(erro)
        for futuro in futuros_itens:
            try:
                itens += futuro.result()
            except Exception as erro:
                ao_falhar(erro)
    return juntar(eventos, itens)


def sugestoes(opcoes: Sequence[Opcao], atividades: Sequence[str]) -> list[str]:
    """Títulos de hoje primeiro, depois as atividades lembradas, sem repetir (ignora maiúsculas)."""
    vistos: set[str] = set()
    resultado: list[str] = []
    for nome in [o.titulo for o in opcoes] + list(atividades):
        if nome.casefold() not in vistos:
            vistos.add(nome.casefold())
            resultado.append(nome)
    return resultado
