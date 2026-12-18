"""TESTE DESCARTÁVEL: mostra duas janelas (Pedra e Sálvia) para ver se o vidro do Windows funciona.

Rode com "Testar vidro.bat". Esc fecha. Cada janela diz se o vidro ligou e quanto de memória o
programa está usando. Com --png CAMINHO desenha sem tela, salva a imagem e sai (usado para conferir
o visual fora do Windows).
"""
import ctypes
import sys
from ctypes import wintypes
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QRectF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from limitador.tema import PEDRA, SALVIA, Cor, Paleta  # noqa: E402
from limitador.ui.vidro import aplicar_vidro  # noqa: E402


class _Contadores(ctypes.Structure):
    _fields_ = [
        ("cb", wintypes.DWORD),
        ("PageFaultCount", wintypes.DWORD),
        ("PeakWorkingSetSize", ctypes.c_size_t),
        ("WorkingSetSize", ctypes.c_size_t),
        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPagedPoolUsage", ctypes.c_size_t),
        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
        ("PagefileUsage", ctypes.c_size_t),
        ("PeakPagefileUsage", ctypes.c_size_t),
    ]


def memoria_mb() -> float | None:
    if sys.platform != "win32":
        return None
    kernel32 = ctypes.WinDLL("kernel32")
    psapi = ctypes.WinDLL("psapi")
    kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Contadores), wintypes.DWORD]
    contadores = _Contadores()
    contadores.cb = ctypes.sizeof(contadores)
    if not psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(contadores), contadores.cb):
        return None
    return contadores.WorkingSetSize / (1024 * 1024)


def cor(c: Cor) -> QColor:
    return QColor(c[0], c[1], c[2], c[3])


class Janela(QWidget):
    def __init__(self, paleta: Paleta, x: int) -> None:
        super().__init__()
        self.paleta = paleta
        self.vidro = False
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.resize(360, 220)
        self.move(x, 120)
        self.show()
        self.vidro = aplicar_vidro(int(self.winId()), paleta.escuro)
        self.update()

    def keyPressEvent(self, evento) -> None:  # type: ignore[no-untyped-def]
        if evento.key() == Qt.Key.Key_Escape:
            QApplication.quit()

    def paintEvent(self, _evento) -> None:  # type: ignore[no-untyped-def]
        p = self.paleta
        pintor = QPainter(self)
        pintor.setRenderHint(QPainter.RenderHint.Antialiasing)
        pintor.setPen(Qt.PenStyle.NoPen)
        pintor.setBrush(cor(p.vidro_forte if self.vidro else p.fundo))
        pintor.drawRoundedRect(QRectF(self.rect()), 16, 16)
        pintor.setBrush(cor(p.cartao))
        pintor.drawRoundedRect(QRectF(16, 16, 328, 120), 14, 14)
        caixa = QRectF(34, 34, 84, 84)
        caneta = QPen(cor(p.trilha if not p.escuro else p.trilha), 8)
        caneta.setCapStyle(Qt.PenCapStyle.RoundCap)
        pintor.setPen(caneta)
        pintor.setBrush(Qt.BrushStyle.NoBrush)
        pintor.drawEllipse(caixa)
        caneta.setColor(cor(p.acento))
        pintor.setPen(caneta)
        pintor.drawArc(caixa, 90 * 16, -int(0.64 * 360 * 16))
        pintor.setPen(cor(p.texto))
        fonte = QFont("Segoe UI Variable Text", 20)
        fonte.setBold(True)
        pintor.setFont(fonte)
        pintor.drawText(QRectF(138, 36, 200, 40), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, "00:47:12")
        pintor.setFont(QFont("Segoe UI Variable Text", 10))
        pintor.setPen(cor(p.suave))
        pintor.drawText(QRectF(138, 78, 200, 30), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, p.nome)
        memoria = memoria_mb()
        linhas = [f"Vidro: {'sim' if self.vidro else 'não (cor sólida)'}"]
        linhas.append(f"Memória do programa: {memoria:.0f} MB" if memoria else "Memória: só no Windows")
        linhas.append("Esc fecha")
        pintor.setPen(cor(p.texto))
        pintor.drawText(QRectF(24, 142, 320, 66), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, "\n".join(linhas))


def main(argv: list[str]) -> int:
    app = QApplication(sys.argv)
    janelas = [Janela(PEDRA, 80), Janela(SALVIA, 480)]
    if "--png" in argv:
        destino = argv[argv.index("--png") + 1]
        quadro = QPixmap(800, 260)
        quadro.fill(QColor(120, 140, 150))
        pintor = QPainter(quadro)
        for i, janela in enumerate(janelas):
            pintor.drawPixmap(20 + i * 390, 20, janela.grab())
        pintor.end()
        quadro.save(destino)
        return 0
    relogio = QTimer()
    relogio.timeout.connect(lambda: [j.update() for j in janelas])
    relogio.start(5000)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
