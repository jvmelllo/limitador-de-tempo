"""Regras de contagem e de exibição dos avisos. Não depende do Windows."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from .modelo import Estado, Item

HORA_DE_VIRADA = 5
INTERVALO_MAXIMO_SEG = 10  # acima disso o PC esteve suspenso ou travado
AVISOS_PREVIOS_MIN = (30, 10)
PROCESSOS_DE_PARTIDA = frozenset({"league of legends.exe"})


@dataclass
class Situacao:
    item: Item
    aberto: bool
    usado_seg: float
    restante_seg: float
    esgotado: bool


@dataclass
class Resultado:
    situacoes: list[Situacao]
    pre_avisos: list[tuple[Item, int]]


@dataclass
class Exibicao:
    faixa: list[Situacao]
    centro: list[Situacao]


def dia_logico(agora: datetime) -> str:
    """O dia vira às 05:00, para a madrugada contar no dia anterior."""
    return (agora - timedelta(hours=HORA_DE_VIRADA)).date().isoformat()


def avancar(
    estado: Estado,
    itens: list[Item],
    abertos: set[str],
    agora: datetime,
    delta_seg: float,
    bloqueado: bool,
    externo: dict[str, float] | None = None,
) -> Resultado:
    """Soma o tempo decorrido nos itens abertos. `abertos` vem em minúsculas.

    `externo` é o uso de hoje em outros aparelhos: entra no limite, mas não é guardado aqui."""
    dia = dia_logico(agora)
    if estado.dia != dia:
        estado.dia = dia
        estado.usado.clear()
        estado.avisos.clear()

    if bloqueado or not 0 <= delta_seg <= INTERVALO_MAXIMO_SEG:
        delta_seg = 0

    situacoes: list[Situacao] = []
    pre_avisos: list[tuple[Item, int]] = []
    for item in itens:
        aberto = any(processo.lower() in abertos for processo in item.processos)
        usado = estado.usado.get(item.id, 0.0) + (delta_seg if aberto else 0)
        estado.usado[item.id] = usado
        usado += (externo or {}).get(item.id, 0.0)
        restante = item.limite_min * 60 - usado
        esgotado = restante <= 0

        # Se o limite aumentou, um aviso já mostrado volta a valer.
        mostrados = [m for m in estado.avisos.get(item.id, []) if restante <= m * 60]
        if aberto and not bloqueado and not esgotado:
            devidos = [
                m
                for m in AVISOS_PREVIOS_MIN
                if m < item.limite_min and restante <= m * 60 and m not in mostrados
            ]
            if devidos:
                pre_avisos.append((item, min(devidos)))
                mostrados.extend(devidos)
        estado.avisos[item.id] = mostrados

        situacoes.append(Situacao(item, aberto, usado, restante, esgotado))
    return Resultado(situacoes, pre_avisos)


def decidir_exibicao(situacoes: list[Situacao], abertos: set[str]) -> Exibicao:
    """Durante uma partida nada vai para o centro da tela, só para a faixa do topo."""
    estourados = [s for s in situacoes if s.aberto and s.esgotado]
    if PROCESSOS_DE_PARTIDA & abertos:
        return Exibicao(faixa=estourados, centro=[])
    return Exibicao(faixa=[], centro=estourados)


def formatar_duracao(segundos: float) -> str:
    minutos = int(max(segundos, 0)) // 60
    return f"{minutos // 60}h{minutos % 60:02d}"


def formatar_excesso(segundos: float) -> str:
    total = int(max(segundos, 0))
    horas, resto = divmod(total, 3600)
    minutos, segundos_finais = divmod(resto, 60)
    if horas:
        return f"+{horas}:{minutos:02d}:{segundos_finais:02d}"
    return f"+{minutos:02d}:{segundos_finais:02d}"


def validar_limite(horas: int | str, minutos: int | str) -> int:
    """Converte horas e minutos digitados em um limite entre 1 minuto e 24 horas."""
    erro = "Informe um limite entre 1 minuto e 24 horas (minutos de 0 a 59)."
    try:
        h, m = int(horas), int(minutos)
    except ValueError:
        raise ValueError(erro) from None
    total = h * 60 + m
    if h < 0 or not 0 <= m <= 59 or not 1 <= total <= 24 * 60:
        raise ValueError(erro)
    return total
