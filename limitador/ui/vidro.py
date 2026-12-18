"""Vidro do Windows 11 atrás das janelas sem moldura.

Usa o efeito de fundo oficial do sistema (acrílico). Fora do Windows 11, ou se o sistema
recusar qualquer passo, devolve False e a janela usa a cor sólida da paleta.
"""
import ctypes
import sys
from ctypes import wintypes
from typing import Any

DWMWA_USE_IMMERSIVE_DARK_MODE = 20
DWMWA_WINDOW_CORNER_PREFERENCE = 33
DWMWA_SYSTEMBACKDROP_TYPE = 38
DWMWCP_ROUND = 2
DWMSBT_NENHUM = 1  # sem efeito de fundo
DWMSBT_TRANSIENTWINDOW = 3  # acrílico


class _Margens(ctypes.Structure):
    _fields_ = [
        ("esquerda", ctypes.c_int),
        ("direita", ctypes.c_int),
        ("topo", ctypes.c_int),
        ("base", ctypes.c_int),
    ]


def _dwmapi() -> Any:
    dwm = ctypes.WinDLL("dwmapi")
    dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
    dwm.DwmSetWindowAttribute.restype = ctypes.c_long
    dwm.DwmExtendFrameIntoClientArea.argtypes = [wintypes.HWND, ctypes.POINTER(_Margens)]
    dwm.DwmExtendFrameIntoClientArea.restype = ctypes.c_long
    return dwm


def _definir(dwm: Any, hwnd: int, atributo: int, valor: int) -> bool:
    numero = ctypes.c_int(valor)
    return bool(dwm.DwmSetWindowAttribute(hwnd, atributo, ctypes.byref(numero), ctypes.sizeof(numero)) == 0)


def aplicar_vidro(hwnd: int, escuro: bool) -> bool:
    """Liga o vidro na janela `hwnd`. False fora do Windows ou se o Windows recusar."""
    if sys.platform != "win32":
        return False
    try:
        dwm = _dwmapi()
        if not _definir(dwm, hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE, 1 if escuro else 0):
            return False
        if not _definir(dwm, hwnd, DWMWA_WINDOW_CORNER_PREFERENCE, DWMWCP_ROUND):
            return False
        # Sem moldura nativa, o vidro precisa ocupar a janela inteira.
        margens = _Margens(-1, -1, -1, -1)
        if dwm.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margens)) != 0:
            return False
        return _definir(dwm, hwnd, DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_TRANSIENTWINDOW)
    except OSError:
        return False


def remover_vidro(hwnd: int) -> bool:
    """Tira o vidro da janela `hwnd` (o contrário de `aplicar_vidro`). False fora do Windows ou se recusar."""
    if sys.platform != "win32":
        return False
    try:
        dwm = _dwmapi()
        if not _definir(dwm, hwnd, DWMWA_SYSTEMBACKDROP_TYPE, DWMSBT_NENHUM):
            return False
        return dwm.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(_Margens(0, 0, 0, 0))) == 0
    except OSError:
        return False
