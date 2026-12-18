"""Resumo do banco de horas do dia, em textos prontos para a janela."""
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

from .config import Config, meta_do_dia
from .tempo import Dia, Sessao, formatar_duracao, formatar_saldo, somar_dia


def montar_resumo(sessoes: Iterable[Sessao], cfg: Config, dia: date) -> dict[str, str]:
    meta = meta_do_dia(cfg, dia)
    dados = Dia(dia, meta, somar_dia(sessoes, dia))
    return {
        "meta": formatar_duracao(meta * 60),
        "feito": formatar_duracao(dados.feito_seg),
        "percentual": f"{dados.percentual():.0f}%",
        "saldo": formatar_saldo(dados.saldo_seg()),
    }


@dataclass
class EstadoDia:
    """O banco de horas do dia, pronto para o anel e os textos da janelinha."""

    meta_min: int
    feito_seg: float
    fracao: float  # 0 a 1; passar da meta não estica o anel
    percentual: str
    feito: str
    meta: str
    saldo: str  # sem sinal; o rótulo diz se falta ou sobra
    saldo_rotulo: str  # "faltam" ou "extra"


def estado_do_dia(sessoes: Iterable[Sessao], cfg: Config, dia: date, andamento_seg: float) -> EstadoDia:
    """`andamento_seg` é o cronômetro que ainda está rodando e não virou sessão."""
    meta = meta_do_dia(cfg, dia)
    dados = Dia(dia, meta, somar_dia(sessoes, dia) + max(andamento_seg, 0.0))
    saldo = dados.saldo_seg()
    meta_seg = meta * 60
    return EstadoDia(
        meta_min=meta,
        feito_seg=dados.feito_seg,
        fracao=min(dados.feito_seg / meta_seg, 1.0) if meta_seg else 0.0,
        percentual=f"{dados.percentual():.0f}%",
        feito=formatar_duracao(dados.feito_seg),
        meta=formatar_duracao(meta_seg),
        saldo=formatar_duracao(abs(saldo)),
        saldo_rotulo="faltam" if saldo < 0 else "extra",
    )
