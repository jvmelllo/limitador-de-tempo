"""Trabalho de rede (Notion, calendário) fora da thread da interface.

`em_segundo_plano(funcao, ao_terminar, ao_falhar)` roda `funcao` numa thread do pool do Qt. Os dois
callbacks voltam sempre na thread da interface, então podem mexer em janelas. Uma chamada lenta nunca
trava a tela, e um defeito dentro de um callback é anotado sem derrubar o programa.
"""
import sys
import traceback
from collections.abc import Callable
from typing import Generic, TypeVar

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal, Slot

T = TypeVar("T")

# Quem monta o aplicativo troca isto para gravar no erro.log; o padrão só imprime.
defeito_em_callback: Callable[[BaseException], None] = lambda erro: traceback.print_exception(erro, file=sys.stderr)

_vivas: set["_Entrega[object]"] = set()  # mantém cada pedido vivo até a resposta voltar


class _Entrega(QObject, Generic[T]):
    """Mora na thread da interface; seus slots recebem as respostas vindas das threads do pool."""

    chegou = Signal(object)
    falhou = Signal(object)

    def __init__(self, ao_terminar: Callable[[T], None], ao_falhar: Callable[[BaseException], None]) -> None:
        super().__init__()
        self._ao_terminar = ao_terminar
        self._ao_falhar = ao_falhar
        self.chegou.connect(self._resultado)
        self.falhou.connect(self._erro)

    @Slot(object)
    def _resultado(self, valor: object) -> None:
        self._chamar(self._ao_terminar, valor)  # type: ignore[arg-type]

    @Slot(object)
    def _erro(self, erro: object) -> None:
        self._chamar(self._ao_falhar, erro)  # type: ignore[arg-type]

    def _chamar(self, callback: Callable[[T], None], argumento: T) -> None:
        try:
            callback(argumento)
        except Exception as erro:  # um callback com defeito não pode travar os outros pedidos
            try:
                defeito_em_callback(erro)
            except Exception:
                pass
        finally:
            _vivas.discard(self)  # type: ignore[arg-type]
            self.deleteLater()


class _Tarefa(QRunnable):
    def __init__(self, funcao: Callable[[], object], entrega: _Entrega[object]) -> None:
        super().__init__()
        self._funcao = funcao
        self._entrega = entrega

    def run(self) -> None:
        try:
            valor = self._funcao()
        except BaseException as erro:  # noqa: BLE001 - tudo volta para quem pediu, até KeyboardInterrupt
            self._entrega.falhou.emit(erro)
        else:
            self._entrega.chegou.emit(valor)


def em_segundo_plano(
    funcao: Callable[[], T],
    ao_terminar: Callable[[T], None],
    ao_falhar: Callable[[BaseException], None],
) -> None:
    """Chame da thread da interface. Não bloqueia; os callbacks voltam na mesma thread."""
    entrega: _Entrega[object] = _Entrega(ao_terminar, ao_falhar)  # type: ignore[arg-type]
    _vivas.add(entrega)
    QThreadPool.globalInstance().start(_Tarefa(funcao, entrega))
