"""Monitores e canto da tela onde o cronômetro aparece."""
import ctypes
import sys
from ctypes import wintypes
from typing import Any

# (esquerda, topo, largura, altura, é_principal)
Monitor = tuple[int, int, int, int, bool]

MARGEM = 12
MONITORINFOF_PRIMARY = 1


class _RECT(ctypes.Structure):
    _fields_ = [
        ("left", ctypes.c_long),
        ("top", ctypes.c_long),
        ("right", ctypes.c_long),
        ("bottom", ctypes.c_long),
    ]


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", _RECT),
        ("rcWork", _RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def listar_monitores() -> list[Monitor]:
    if sys.platform != "win32":
        return []
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    tipo = ctypes.WINFUNCTYPE(
        wintypes.BOOL,
        wintypes.HMONITOR,
        wintypes.HDC,
        ctypes.POINTER(_RECT),
        wintypes.LPARAM,
    )
    encontrados: list[Monitor] = []

    def visitar(hmonitor: int, _hdc: int, _rect: Any, _lparam: int) -> bool:
        info = _MONITORINFO()
        info.cbSize = ctypes.sizeof(_MONITORINFO)
        if user32.GetMonitorInfoW(hmonitor, ctypes.byref(info)):
            r = info.rcMonitor
            principal = bool(info.dwFlags & MONITORINFOF_PRIMARY)
            encontrados.append((r.left, r.top, r.right - r.left, r.bottom - r.top, principal))
        return True

    retorno = tipo(visitar)
    user32.EnumDisplayMonitors(None, None, retorno, 0)
    return encontrados


def escolher_monitor(monitores: list[Monitor]) -> tuple[int, int, int, int]:
    """Prefere o primeiro monitor que não é o principal; se só houver um, usa ele."""
    if not monitores:
        raise ValueError("Nenhum monitor encontrado.")
    secundarios = [m for m in monitores if not m[4]]
    escolhido = secundarios[0] if secundarios else monitores[0]
    return escolhido[0], escolhido[1], escolhido[2], escolhido[3]


def canto_superior_esquerdo(monitor: tuple[int, int, int, int]) -> tuple[int, int]:
    esquerda, topo, _largura, _altura = monitor
    return esquerda + MARGEM, topo + MARGEM


def _sobreposicao(pos: tuple[int, int], tamanho: tuple[int, int], monitor: Monitor) -> int:
    esquerda, topo, largura, altura, _ = monitor
    horizontal = min(pos[0] + tamanho[0], esquerda + largura) - max(pos[0], esquerda)
    vertical = min(pos[1] + tamanho[1], topo + altura) - max(pos[1], topo)
    return max(horizontal, 0) * max(vertical, 0)


def posicao_visivel(
    pos: tuple[int, int], tamanho: tuple[int, int], monitores: list[Monitor]
) -> tuple[int, int]:
    """Traz para a tela uma posição guardada: monitor desligado ou janela cortada na borda."""
    if not monitores:
        return MARGEM, MARGEM
    melhor = max(monitores, key=lambda m: _sobreposicao(pos, tamanho, m))
    if _sobreposicao(pos, tamanho, melhor) == 0:
        return canto_superior_esquerdo(escolher_monitor(monitores))
    esquerda, topo, largura, altura, _ = melhor
    x = max(esquerda, min(pos[0], esquerda + largura - tamanho[0]))
    y = max(topo, min(pos[1], topo + altura - tamanho[1]))
    return x, y
