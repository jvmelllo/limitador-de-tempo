"""Tempo gasto em cada atividade e progresso do dia. Não depende do Windows."""
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from collections.abc import Iterable

META_PADRAO_MIN = 120


@dataclass
class Sessao:
    """Um trecho de tempo efetivo: os intervalos em pausa não entram."""

    atividade: str
    inicio: datetime
    segundos: float
    evento: str = ""

    def duracao_seg(self) -> float:
        return max(self.segundos, 0.0)

    @property
    def fim(self) -> datetime:
        return self.inicio + timedelta(seconds=self.duracao_seg())


@dataclass
class Dia:
    data: date
    meta_min: int
    feito_seg: float

    def percentual(self) -> float:
        meta_seg = self.meta_min * 60
        return self.feito_seg / meta_seg * 100 if meta_seg else 0.0

    def saldo_seg(self) -> float:
        """Negativo: falta. Positivo: horas extras."""
        return self.feito_seg - self.meta_min * 60

    def extra_seg(self) -> float:
        return max(self.saldo_seg(), 0.0)


def somar_dia(sessoes: Iterable[Sessao], dia: date) -> float:
    """Soma só as sessões que começaram naquele dia."""
    return sum(s.duracao_seg() for s in sessoes if s.inicio.date() == dia)


def formatar_duracao(segundos: float) -> str:
    minutos = int(max(segundos, 0)) // 60
    return f"{minutos // 60}h{minutos % 60:02d}"


def formatar_hms(segundos: float) -> str:
    """Relógio do cronômetro: 00:47:12."""
    total = int(max(segundos, 0))
    return f"{total // 3600:02d}:{total % 3600 // 60:02d}:{total % 60:02d}"


def formatar_saldo(segundos: float) -> str:
    if segundos < 0:
        return f"faltam {formatar_duracao(-segundos)}"
    if segundos > 0:
        return f"+{formatar_duracao(segundos)} extra"
    return "meta cumprida"
