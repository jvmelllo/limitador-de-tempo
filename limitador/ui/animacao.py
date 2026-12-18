"""Animação de uma propriedade. Só roda quando o valor muda; com animações desligadas aplica na hora."""
from PySide6.QtCore import QEasingCurve, QObject, QPropertyAnimation


def animar(objeto: QObject, propriedade: bytes, de: float, para: float, ms: int, ligado: bool) -> None:
    chave = "_animacao_" + propriedade.decode()
    anterior = getattr(objeto, chave, None)
    if anterior is not None:
        anterior.stop()
    if not ligado or ms <= 0:
        objeto.setProperty(propriedade.decode(), para)
        return
    animacao = QPropertyAnimation(objeto, propriedade, objeto)  # filha do objeto: vive e morre com ele
    animacao.setDuration(ms)
    animacao.setStartValue(de)
    animacao.setEndValue(para)
    animacao.setEasingCurve(QEasingCurve.Type.OutCubic)
    setattr(objeto, chave, animacao)
    animacao.start()
