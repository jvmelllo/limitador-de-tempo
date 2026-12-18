"""Contagem manual do tempo. Sem tkinter, para poder ser testada com relógio falso."""
from collections.abc import Callable
from datetime import datetime

from .tempo import Sessao

MINIMO_SEG = 1.0


class Cronometro:
    def __init__(self, relogio: Callable[[], datetime] = datetime.now) -> None:
        self._relogio = relogio
        self._acumulado = 0.0
        self._trecho: datetime | None = None  # começo do trecho que está rodando
        self._inicio: datetime | None = None  # começo da sessão inteira

    def em_andamento(self) -> bool:
        return self._trecho is not None

    def iniciado(self) -> bool:
        return self._inicio is not None

    def play(self) -> None:
        if self._trecho is not None:
            return
        agora = self._relogio()
        if self._inicio is None:
            self._inicio = agora
        self._trecho = agora

    def pausar(self) -> None:
        if self._trecho is None:
            return
        self._acumulado += (self._relogio() - self._trecho).total_seconds()
        self._trecho = None

    def decorrido_seg(self) -> float:
        total = self._acumulado
        if self._trecho is not None:
            total += (self._relogio() - self._trecho).total_seconds()
        return total

    def parar(self, atividade: str, evento: str = "") -> Sessao | None:
        """Encerra a sessão. Devolve None se não houver atividade ou se durou menos de 1 s."""
        total = self.decorrido_seg()
        inicio = self._inicio
        self._acumulado = 0.0
        self._trecho = None
        self._inicio = None
        nome = atividade.strip()
        if inicio is None or not nome or total < MINIMO_SEG:
            return None
        return Sessao(nome, inicio, total, evento)
