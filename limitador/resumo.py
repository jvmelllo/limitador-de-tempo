"""Textos e números do resumo do dia para o painel e a janelinha. Não depende de tela nem de Windows."""
import calendar
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from .contador import HORA_DE_VIRADA, formatar_duracao
from .modelo import Item
from .periodos import FAIXA_CRONOMETRO, FAIXA_PC, LinhaDoTempo, segundos_do_dia
from .tema import Cor, Paleta

SEGUNDOS_NO_DIA = 24 * 3600
_DIAS_DA_SEMANA = ("Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo")
_DIAS_CURTOS = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")
_MESES = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)  # fmt: skip


@dataclass
class Faixa:
    """Uma linha da linha do tempo; `blocos` em fração do dia (0 a 1) a partir das 05:00."""

    nome: str
    cor: Cor
    total_seg: int
    blocos: list[tuple[float, float]]


def hhmm(segundos_desde_05h: int) -> str:
    """Hora do relógio de um instante contado desde as 05:00."""
    minutos = (HORA_DE_VIRADA * 3600 + segundos_desde_05h) % SEGUNDOS_NO_DIA // 60
    return f"{minutos // 60:02d}:{minutos % 60:02d}"


def texto_do_dia(agora: datetime) -> str:
    """"Quarta, 16 de dezembro. O dia vira às 05:00." — de madrugada ainda é o dia anterior."""
    dia = (agora - timedelta(hours=HORA_DE_VIRADA)).date()
    return f"{_DIAS_DA_SEMANA[dia.weekday()]}, {dia.day} de {_MESES[dia.month - 1]}. O dia vira às {HORA_DE_VIRADA:02d}:00."


def fracao_do_dia(agora: datetime) -> float:
    """Quanto do dia (que começa às 05:00) já passou, de 0 a 1."""
    return segundos_do_dia(agora) / SEGUNDOS_NO_DIA


def arco_pc(total_seg: int) -> float:
    """Quanto das 24 horas o PC ficou ligado, de 0 a 1."""
    return min(total_seg / SEGUNDOS_NO_DIA, 1.0)


def pc_ligado(linha: LinhaDoTempo, dia: str) -> tuple[int, str | None]:
    inicio = linha.desde(dia, FAIXA_PC)
    return linha.total_seg(dia, FAIXA_PC), (hhmm(inicio) if inicio is not None else None)


def _faixa(linha: LinhaDoTempo, dia: str, id_faixa: str, nome: str, cor: Cor) -> Faixa:
    blocos = [(ini / SEGUNDOS_NO_DIA, fim / SEGUNDOS_NO_DIA) for ini, fim in linha.blocos(dia, id_faixa)]
    return Faixa(nome, cor, linha.total_seg(dia, id_faixa), blocos)


def faixas_do_dia(linha: LinhaDoTempo, dia: str, itens: list[Item], paleta: Paleta) -> list[Faixa]:
    """PC ligado, Cronômetro e, depois, cada programa contado que foi usado no dia."""
    faixas = [
        _faixa(linha, dia, FAIXA_PC, "PC ligado", paleta.acento2),
        _faixa(linha, dia, FAIXA_CRONOMETRO, "Cronômetro", paleta.acento),
    ]
    for posicao, item in enumerate(itens):
        if linha.total_seg(dia, item.id) > 0:
            cor = paleta.jogo if posicao == 0 else paleta.outro  # a cor segue o item, não a ordem de hoje
            faixas.append(_faixa(linha, dia, item.id, item.nome, cor))
    return faixas


def faixas_dos_outros(outros: list[tuple[str, LinhaDoTempo]], dia: str, paleta: Paleta) -> list[Faixa]:
    """Uma faixa "<aparelho> ligado" para cada outro aparelho que sincroniza com este."""
    return [_faixa(linha, dia, FAIXA_PC, f"{nome} ligado", paleta.outro) for nome, linha in outros]


def frase_resumo(pc_seg: int, cronometro_seg: int, programas_seg: int) -> str:
    if not (pc_seg or cronometro_seg or programas_seg):
        return "Ainda não há dados de hoje. A linha do tempo começa a partir de agora."
    partes = []
    if cronometro_seg:
        partes.append(f"registrou {formatar_duracao(cronometro_seg)} no cronômetro")
    if programas_seg:
        partes.append(f"passou {formatar_duracao(programas_seg)} nos programas contados")
    frase = f"PC ligado por {formatar_duracao(pc_seg)}."
    if partes:
        frase += " Você " + " e ".join(partes) + "."
    return frase


# ---------- semana e mês ----------


@dataclass
class DiaDoMes:
    """Uma célula do calendário do mês: tempo de tela (PC ligado) e a hora em que a meta foi batida."""

    dia: date
    tela_seg: int
    meta_batida: str | None
    hoje: bool
    futuro: bool


def nome_do_mes(ano: int, mes: int) -> str:
    """"Dezembro de 2026"."""
    return f"{_MESES[mes - 1].capitalize()} de {ano}"


def dias_da_semana(hoje: date) -> list[date]:
    """Os 7 dias que terminam em `hoje`, do mais antigo ao mais novo."""
    return [hoje - timedelta(days=atras) for atras in range(6, -1, -1)]


def faixas_da_semana(linha: LinhaDoTempo, hoje: date, paleta: Paleta) -> list[Faixa]:
    """Uma faixa por dia, com os períodos em que o PC esteve ligado."""
    faixas = []
    for dia in dias_da_semana(hoje):
        nome = f"{_DIAS_CURTOS[dia.weekday()]} {dia.day}"
        faixas.append(_faixa(linha, dia.isoformat(), FAIXA_PC, nome, paleta.acento2))
    return faixas


def meta_batida_em(linha: LinhaDoTempo, dia: str, meta_min: int) -> str | None:
    """A hora do relógio em que o cronômetro do dia somou a meta; None se não chegou lá."""
    meta_seg = meta_min * 60
    somado = 0
    for inicio, fim in sorted(linha.periodos(dia, FAIXA_CRONOMETRO)):
        if somado + (fim - inicio) >= meta_seg:
            return hhmm(inicio + (meta_seg - somado))
        somado += fim - inicio
    return None


def mes_calendario(
    linha: LinhaDoTempo, ano: int, mes: int, meta_do_dia: Callable[[date], int], hoje: date
) -> list[list[DiaDoMes | None]]:
    """Semanas (domingo a sábado) do mês; os dias de fora do mês ficam None."""
    semanas: list[list[DiaDoMes | None]] = []
    for datas in calendar.Calendar(firstweekday=6).monthdatescalendar(ano, mes):
        semana: list[DiaDoMes | None] = []
        for dia in datas:
            if dia.month != mes:
                semana.append(None)
                continue
            chave = dia.isoformat()
            semana.append(
                DiaDoMes(
                    dia=dia,
                    tela_seg=linha.total_seg(chave, FAIXA_PC),
                    meta_batida=meta_batida_em(linha, chave, meta_do_dia(dia)),
                    hoje=dia == hoje,
                    futuro=dia > hoje,
                )
            )
        semanas.append(semana)
    return semanas
