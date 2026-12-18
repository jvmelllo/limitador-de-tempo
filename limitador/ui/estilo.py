"""Fontes e conversão de cores para o Qt."""
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import QWidget

from ..tema import Cor, Paleta

FAMILIAS = ["Segoe UI Variable Text", "Segoe UI", "Inter", "Helvetica Neue", "Arial"]


def qcor(cor: Cor) -> QColor:
    return QColor(cor[0], cor[1], cor[2], cor[3])


def fonte(px: int, negrito: bool = False) -> QFont:
    letra = QFont()
    letra.setFamilies(FAMILIAS)
    letra.setPixelSize(px)
    letra.setWeight(QFont.Weight.DemiBold if negrito else QFont.Weight.Normal)
    return letra


def css(cor: Cor) -> str:
    return f"rgba({cor[0]}, {cor[1]}, {cor[2]}, {cor[3]})"


def pintar_texto(widget: QWidget, cor: Cor) -> None:
    widget.setStyleSheet(f"color: {css(cor)}; background: transparent;")


def qss_rolagem(paleta: Paleta) -> str:
    """Área de rolagem sem moldura, transparente, com barra fina."""
    puxador = css((*paleta.suave[:3], 90))
    return (
        "QScrollArea { background: transparent; border: none; }"
        "QScrollArea > QWidget > QWidget { background: transparent; }"
        "QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }"
        f"QScrollBar::handle:vertical {{ background: {puxador}; border-radius: 3px; min-height: 30px; }}"
        "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
        "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }"
    )


def _barra_de_rolagem(paleta: Paleta) -> str:
    puxador = css((*paleta.suave[:3], 90))
    return (
        "QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }"
        f"QScrollBar::handle:vertical {{ background: {puxador}; border-radius: 3px; min-height: 30px; }}"
        "QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }"
        "QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }"
    )


def qss(paleta: Paleta) -> str:
    """Folha de estilo dos diálogos, do menu da bandeja e das dicas, toda gerada a partir da paleta."""
    linha = css((*paleta.suave[:3], 90))
    foco = css(paleta.acento_texto)
    selecao = css((*paleta.acento[:3], 70))
    return (
        f"QDialog {{ background: {css(paleta.fundo)}; }}"
        f"QLabel {{ color: {css(paleta.texto)}; background: transparent; }}"
        f"QLabel#suave {{ color: {css(paleta.suave)}; }}"
        f"QLabel#titulo {{ font-size: 20px; font-weight: 600; }}"
        f"QLabel#aviso {{ background: {css(paleta.alerta)}; color: {css(paleta.alerta_texto)};"
        " border-radius: 10px; padding: 8px 12px; }"
        f"QListWidget {{ background: {css(paleta.cartao)}; border: 1px solid {linha}; border-radius: 12px;"
        f" padding: 4px; outline: none; color: {css(paleta.texto)}; }}"
        "QListWidget::item { padding: 0 12px; border-radius: 8px; }"
        f"QListWidget::item:hover {{ background: {css(paleta.trilha)}; }}"
        f"QListWidget::item:selected {{ background: {selecao}; color: {css(paleta.texto)}; }}"
        f"QLineEdit, QSpinBox {{ background: {css(paleta.cartao)}; border: 1px solid {linha}; border-radius: 10px;"
        f" padding: 0 12px; min-height: 38px; color: {css(paleta.texto)}; selection-background-color: {selecao};"
        f" selection-color: {css(paleta.texto)}; }}"
        f"QLineEdit:focus, QSpinBox:focus {{ border: 2px solid {foco}; }}"
        f"QToolTip {{ background: {css(paleta.fundo)}; color: {css(paleta.texto)}; border: 1px solid {linha};"
        " padding: 6px 8px; }"
        f"QMenu {{ background: {css(paleta.fundo)}; color: {css(paleta.texto)}; border: 1px solid {linha}; padding: 6px; }}"
        "QMenu::item { padding: 9px 22px; border-radius: 6px; }"
        f"QMenu::item:selected {{ background: {css(paleta.trilha)}; }}"
        f"QMenu::separator {{ height: 1px; background: {linha}; margin: 6px 8px; }}"
        + _barra_de_rolagem(paleta)
    )
