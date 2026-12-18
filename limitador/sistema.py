"""Tudo o que conversa com o Windows. Só lê a lista de processos e janelas."""
import ctypes
import os
import socket
import sys
from ctypes import wintypes
from typing import Any

NOME_NA_INICIALIZACAO = "LimitadorDeTempo"
CHAVE_RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"
IGNORADOS = frozenset(
    {"explorer.exe", "applicationframehost.exe", "textinputhost.exe", "systemsettings.exe"}
)

TH32CS_SNAPPROCESS = 0x2
ERRO_JA_EXISTE = 183
ASFW_QUALQUER = 0xFFFFFFFF  # AllowSetForegroundWindow: qualquer processo pode vir para a frente
WTS_SESSAO_ATUAL = 0xFFFFFFFF
WTS_SESSION_INFO_EX = 25
WTS_SESSAO_BLOQUEADA = 0
GA_ROOT = 2
GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020  # cliques atravessam a janela
WS_EX_TOOLWINDOW = 0x00000080  # fica fora do Alt+Tab
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000  # não rouba o foco do jogo
HWND_TOPMOST = -1
SPI_GETCLIENTAREAANIMATION = 0x1042
SWP_NOSIZE_NOMOVE_NOACTIVATE = 0x0001 | 0x0002 | 0x0010

_mutex: Any = None  # mantido vivo enquanto o programa roda


class _Processo(ctypes.Structure):
    _fields_ = [
        ("dwSize", wintypes.DWORD),
        ("cntUsage", wintypes.DWORD),
        ("th32ProcessID", wintypes.DWORD),
        ("th32DefaultHeapID", ctypes.c_size_t),
        ("th32ModuleID", wintypes.DWORD),
        ("cntThreads", wintypes.DWORD),
        ("th32ParentProcessID", wintypes.DWORD),
        ("pcPriClassBase", wintypes.LONG),
        ("dwFlags", wintypes.DWORD),
        ("szExeFile", wintypes.WCHAR * 260),
    ]


class _InfoSessao(ctypes.Structure):
    """Começo da estrutura WTSINFOEXW: só interessa saber se está bloqueada."""

    _fields_ = [
        ("Level", wintypes.DWORD),
        ("Alinhamento", wintypes.DWORD),
        ("SessionId", wintypes.ULONG),
        ("SessionState", ctypes.c_int),
        ("SessionFlags", wintypes.LONG),
    ]


def comando_inicio(pythonw: str, script: str) -> str:
    return f'"{pythonw}" "{script}" --minimizado'


def filtrar_programas(janelas: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Um registro por executável, sem as janelas do próprio Windows, em ordem alfabética."""
    unicos: dict[str, tuple[str, str]] = {}
    for exe, titulo in janelas:
        if exe.lower() not in IGNORADOS:
            unicos.setdefault(exe.lower(), (exe, titulo))
    return [unicos[chave] for chave in sorted(unicos)]


def _funcao(dll: Any, nome: str, retorno: Any, *argumentos: Any) -> Any:
    funcao = getattr(dll, nome)
    funcao.restype = retorno
    funcao.argtypes = list(argumentos)
    return funcao


def nome_do_computador() -> str:
    return os.environ.get("COMPUTERNAME") or socket.gethostname()


def animacoes_ligadas() -> bool:
    """Falso quando o usuário desligou as animações do Windows (acessibilidade); o app então não anima."""
    if sys.platform != "win32":
        return True
    try:
        user32 = ctypes.WinDLL("user32")
        consultar = _funcao(
            user32,
            "SystemParametersInfoW",
            wintypes.BOOL,
            wintypes.UINT,
            wintypes.UINT,
            ctypes.POINTER(wintypes.BOOL),
            wintypes.UINT,
        )
        ligadas = wintypes.BOOL(1)
        if not consultar(SPI_GETCLIENTAREAANIMATION, 0, ctypes.pointer(ligadas), 0):
            return True
        return bool(ligadas.value)
    except (OSError, AttributeError):
        return True


def instancia_unica(nome: str) -> bool:
    """False se já houver outra cópia do limitador aberta."""
    global _mutex
    if sys.platform != "win32":
        return True
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    criar = _funcao(
        kernel32, "CreateMutexW", wintypes.HANDLE, ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR
    )
    _mutex = criar(None, False, nome)
    return ctypes.get_last_error() != ERRO_JA_EXISTE


def permitir_primeiro_plano() -> None:
    """A segunda cópia chama isto antes de pedir à primeira: só assim a primeira pode trazer a janela à frente."""
    if sys.platform != "win32":
        return
    try:
        user32 = ctypes.WinDLL("user32")
        permitir = _funcao(user32, "AllowSetForegroundWindow", wintypes.BOOL, wintypes.DWORD)
        permitir(ASFW_QUALQUER)
    except (AttributeError, OSError):
        pass  # sem isto a janela só pisca na barra de tarefas; nada além disso se perde


def preparar_dpi() -> None:
    """Evita janelas borradas ou deslocadas com a escala do Windows acima de 100%."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass


class SistemaWindows:
    def __init__(self) -> None:
        if sys.platform != "win32":
            raise OSError("Este programa funciona apenas no Windows.")
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        wtsapi32 = ctypes.WinDLL("wtsapi32", use_last_error=True)
        processo = ctypes.POINTER(_Processo)

        self._snapshot = _funcao(
            kernel32, "CreateToolhelp32Snapshot", wintypes.HANDLE, wintypes.DWORD, wintypes.DWORD
        )
        self._primeiro = _funcao(kernel32, "Process32FirstW", wintypes.BOOL, wintypes.HANDLE, processo)
        self._proximo = _funcao(kernel32, "Process32NextW", wintypes.BOOL, wintypes.HANDLE, processo)
        self._fechar = _funcao(kernel32, "CloseHandle", wintypes.BOOL, wintypes.HANDLE)

        self._tipo_enum = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        self._enumerar = _funcao(user32, "EnumWindows", wintypes.BOOL, self._tipo_enum, wintypes.LPARAM)
        self._visivel = _funcao(user32, "IsWindowVisible", wintypes.BOOL, wintypes.HWND)
        self._tamanho_titulo = _funcao(user32, "GetWindowTextLengthW", ctypes.c_int, wintypes.HWND)
        self._titulo = _funcao(
            user32, "GetWindowTextW", ctypes.c_int, wintypes.HWND, wintypes.LPWSTR, ctypes.c_int
        )
        self._pid_da_janela = _funcao(
            user32,
            "GetWindowThreadProcessId",
            wintypes.DWORD,
            wintypes.HWND,
            ctypes.POINTER(wintypes.DWORD),
        )
        self._ancestral = _funcao(user32, "GetAncestor", wintypes.HWND, wintypes.HWND, wintypes.UINT)
        self._ler_estilo = _funcao(user32, "GetWindowLongW", wintypes.LONG, wintypes.HWND, ctypes.c_int)
        self._gravar_estilo = _funcao(
            user32, "SetWindowLongW", wintypes.LONG, wintypes.HWND, ctypes.c_int, wintypes.LONG
        )
        self._posicionar = _funcao(
            user32,
            "SetWindowPos",
            wintypes.BOOL,
            wintypes.HWND,
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        )

        self._consultar_sessao = _funcao(
            wtsapi32,
            "WTSQuerySessionInformationW",
            wintypes.BOOL,
            wintypes.HANDLE,
            wintypes.DWORD,
            ctypes.c_int,
            ctypes.POINTER(ctypes.c_void_p),
            ctypes.POINTER(wintypes.DWORD),
        )
        self._liberar = _funcao(wtsapi32, "WTSFreeMemory", None, ctypes.c_void_p)

    def _processos_por_pid(self) -> dict[int, str]:
        foto = self._snapshot(TH32CS_SNAPPROCESS, 0)
        if foto == ctypes.c_void_p(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            entrada = _Processo()
            entrada.dwSize = ctypes.sizeof(entrada)
            encontrados: dict[int, str] = {}
            continua = self._primeiro(foto, ctypes.byref(entrada))
            while continua:
                encontrados[entrada.th32ProcessID] = entrada.szExeFile
                continua = self._proximo(foto, ctypes.byref(entrada))
            return encontrados
        finally:
            self._fechar(foto)

    def processos(self) -> set[str]:
        return {nome.lower() for nome in self._processos_por_pid().values()}

    def programas_abertos(self) -> list[tuple[str, str]]:
        """Programas com janela visível, como (executável, título)."""
        por_pid = self._processos_por_pid()
        janelas: list[tuple[str, str]] = []

        def visitar(hwnd: int, _: int) -> bool:
            tamanho = self._tamanho_titulo(hwnd)
            if self._visivel(hwnd) and tamanho:
                pid = wintypes.DWORD()
                self._pid_da_janela(hwnd, ctypes.byref(pid))
                if pid.value != os.getpid() and pid.value in por_pid:
                    texto = ctypes.create_unicode_buffer(tamanho + 1)
                    self._titulo(hwnd, texto, tamanho + 1)
                    janelas.append((por_pid[pid.value], texto.value))
            return True

        self._enumerar(self._tipo_enum(visitar), 0)
        return filtrar_programas(janelas)

    def animacoes_ligadas(self) -> bool:
        return animacoes_ligadas()

    def tela_bloqueada(self) -> bool:
        dados = ctypes.c_void_p()
        tamanho = wintypes.DWORD()
        if not self._consultar_sessao(
            None, WTS_SESSAO_ATUAL, WTS_SESSION_INFO_EX, ctypes.byref(dados), ctypes.byref(tamanho)
        ):
            return False
        try:
            if tamanho.value < ctypes.sizeof(_InfoSessao):
                return False
            info = ctypes.cast(dados, ctypes.POINTER(_InfoSessao)).contents
            return info.SessionFlags == WTS_SESSAO_BLOQUEADA
        finally:
            self._liberar(dados)

    def inicio_automatico(self, ativo: bool, comando: str) -> None:
        """Liga ou desliga a abertura junto com o Windows (só para este usuário)."""
        if sys.platform != "win32":
            return
        import winreg

        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, CHAVE_RUN) as chave:
            if ativo:
                winreg.SetValueEx(chave, NOME_NA_INICIALIZACAO, 0, winreg.REG_SZ, comando)
                return
            try:
                winreg.DeleteValue(chave, NOME_NA_INICIALIZACAO)
            except FileNotFoundError:
                pass

    def estilo_aviso(self, janela: Any, atravessa_cliques: bool) -> None:
        janela.update_idletasks()
        hwnd = self._ancestral(janela.winfo_id(), GA_ROOT)
        estilo = self._ler_estilo(hwnd, GWL_EXSTYLE)
        estilo |= WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
        if atravessa_cliques:
            estilo |= WS_EX_TRANSPARENT
        else:
            estilo &= ~WS_EX_TRANSPARENT
        self._gravar_estilo(hwnd, GWL_EXSTYLE, estilo)

    def manter_no_topo(self, janela: Any) -> None:
        hwnd = self._ancestral(janela.winfo_id(), GA_ROOT)
        self._posicionar(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOSIZE_NOMOVE_NOACTIVATE)

    def topo(self, hwnd: int) -> None:
        """Põe uma janela por cima de todas, sem ativá-la nem tirar o foco do que está em uso."""
        self._posicionar(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOSIZE_NOMOVE_NOACTIVATE)

    def bipe(self) -> None:
        if sys.platform != "win32":
            return
        import winsound

        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
