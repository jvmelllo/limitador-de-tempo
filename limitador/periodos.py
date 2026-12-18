"""Linha do tempo: em que momentos do dia o PC, o cronômetro e cada programa estiveram ligados.

Cada faixa guarda períodos [início, fim] em segundos desde as 05:00 do dia lógico. Não depende de
Windows nem de tela.
"""
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from typing import Any

from .contador import HORA_DE_VIRADA, INTERVALO_MAXIMO_SEG, dia_logico

FAIXA_PC = "pc"
FAIXA_CRONOMETRO = "cronometro"
TOLERANCIA_SEG = INTERVALO_MAXIMO_SEG  # mesma regra do contador: acima disso houve pausa
LACUNA_VISUAL_SEG = 90  # só para desenhar: pausas menores que isso não aparecem na linha
DIAS_GUARDADOS = 60


def segundos_do_dia(agora: datetime) -> int:
    """Segundos desde as 05:00 do dia lógico."""
    inicio = (agora - timedelta(hours=HORA_DE_VIRADA)).replace(hour=0, minute=0, second=0, microsecond=0)
    return int((agora - timedelta(hours=HORA_DE_VIRADA) - inicio).total_seconds())


def _periodos_de(bruto: Any) -> list[list[int]]:
    if not isinstance(bruto, list):
        raise ValueError("períodos devem ser uma lista")
    periodos = []
    for par in bruto:
        if not isinstance(par, list) or len(par) != 2:
            raise ValueError("cada período tem início e fim")
        inicio, fim = int(par[0]), int(par[1])
        if inicio < 0 or fim < inicio:
            raise ValueError("período inválido")
        periodos.append([inicio, fim])
    return periodos


class LinhaDoTempo:
    def __init__(self, dispositivo: str = "", dias: dict[str, dict[str, list[list[int]]]] | None = None) -> None:
        self.dispositivo = dispositivo
        self.dias: dict[str, dict[str, list[list[int]]]] = dias if dias is not None else {}

    def marcar(self, faixa: str, agora: datetime) -> None:
        """Registra que a faixa está ativa agora; estende o período aberto ou abre outro."""
        segundo = segundos_do_dia(agora)
        periodos = self.dias.setdefault(dia_logico(agora), {}).setdefault(faixa, [])
        if periodos and 0 <= segundo - periodos[-1][1] <= TOLERANCIA_SEG:
            periodos[-1][1] = segundo
        else:
            periodos.append([segundo, segundo])

    def periodos(self, dia: str, faixa: str) -> list[tuple[int, int]]:
        return [(inicio, fim) for inicio, fim in self.dias.get(dia, {}).get(faixa, [])]

    def blocos(self, dia: str, faixa: str) -> list[tuple[int, int]]:
        """Períodos para desenhar: pausas de até LACUNA_VISUAL_SEG são fechadas."""
        blocos: list[tuple[int, int]] = []
        for inicio, fim in self.periodos(dia, faixa):
            if blocos and inicio - blocos[-1][1] <= LACUNA_VISUAL_SEG:
                blocos[-1] = (blocos[-1][0], max(blocos[-1][1], fim))
            else:
                blocos.append((inicio, fim))
        return blocos

    def total_seg(self, dia: str, faixa: str) -> int:
        return sum(fim - inicio for inicio, fim in self.periodos(dia, faixa))

    def desde(self, dia: str, faixa: str) -> int | None:
        periodos = self.periodos(dia, faixa)
        return periodos[0][0] if periodos else None

    def unir(self, outras: "Iterable[LinhaDoTempo]") -> "LinhaDoTempo":
        """Uma linha nova com os períodos de todos os aparelhos; tempo em que dois estiveram ligados conta uma vez."""
        todas = [self, *outras]
        dias: dict[str, dict[str, list[list[int]]]] = {}
        for linha in todas:
            for dia, faixas in linha.dias.items():
                for faixa, periodos in faixas.items():
                    dias.setdefault(dia, {}).setdefault(faixa, []).extend([i, f] for i, f in periodos)
        for faixas in dias.values():
            for faixa, periodos in faixas.items():
                juntos: list[list[int]] = []
                for inicio, fim in sorted(periodos):
                    if juntos and inicio <= juntos[-1][1]:
                        juntos[-1][1] = max(juntos[-1][1], fim)
                    else:
                        juntos.append([inicio, fim])
                faixas[faixa] = juntos
        return LinhaDoTempo(self.dispositivo, dias)

    def podar(self, hoje: str) -> None:
        """Apaga dias com mais de DIAS_GUARDADOS dias de idade."""
        limite = date.fromisoformat(hoje) - timedelta(days=DIAS_GUARDADOS)
        for dia in [d for d in self.dias if date.fromisoformat(d) < limite]:
            del self.dias[dia]

    def para_dict(self) -> dict[str, Any]:
        return {"dispositivo": self.dispositivo, "dias": self.dias}

    @classmethod
    def de_dict(cls, dados: Any) -> "LinhaDoTempo":
        if not isinstance(dados, dict) or not isinstance(dados.get("dias"), dict):
            raise ValueError("formato da linha do tempo inválido")
        dias: dict[str, dict[str, list[list[int]]]] = {}
        for dia, faixas in dados["dias"].items():
            if not isinstance(faixas, dict):
                raise ValueError("faixas inválidas")
            date.fromisoformat(str(dia))
            dias[str(dia)] = {str(faixa): _periodos_de(brutos) for faixa, brutos in faixas.items()}
        return cls(str(dados.get("dispositivo", "")), dias)
