"""Tudo do cronômetro que não é tela: configuração, histórico, fila do Notion e buscas de hoje.

Sem Qt e sem tkinter. Os métodos que usam a internet (`opcoes_hoje`, `eventos_hoje`, `gravar`,
`enviar_pendentes`) bloqueiam: quem chama os roda fora da thread da interface (ver `limitador.ui.rede`).
Erros são anotados no erro.log, que nunca recebe a chave do Notion nem o link secreto da agenda.
"""
import threading
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

from limitador.app import registrar_erro

from . import calendario, config, opcoes
from .fila import Fila, Historico
from .notion import ItemNotion, consultar_itens, enviar, montar_pagina
from .tempo import Sessao

META_MINIMA_MIN = 1
META_MAXIMA_MIN = 1440


def _eventos_do_dia(texto: str, dia: date) -> list[calendario.Evento]:
    return calendario.eventos_do_dia(calendario.ler_ics(texto), dia)


class Servico:
    def __init__(
        self,
        pasta: Path,
        *,
        enviar_pagina: Callable[[str, dict[str, Any]], None] = enviar,
        consultar: Callable[[str, config.FonteNotion, date], list[ItemNotion]] = consultar_itens,
        buscar_calendario: Callable[[str], str] = calendario.buscar,
        ler_eventos: Callable[[str, date], list[calendario.Evento]] = _eventos_do_dia,
        relogio: Callable[[], datetime] = datetime.now,
    ) -> None:
        self.pasta = pasta
        self.cfg, self.avisos = config.carregar(pasta)
        config.garantir_arquivo(pasta)
        self.fila = Fila(pasta)
        self.historico = Historico(pasta)
        self._enviar_pagina = enviar_pagina
        self._consultar = consultar
        self._buscar_calendario = buscar_calendario
        self._ler_eventos = ler_eventos
        self._relogio = relogio
        self._opcoes: list[opcoes.Opcao] = []
        self._envio = threading.Lock()  # uma gravação ou envio por vez: a fila é reescrita inteira
        self._arquivo_cfg = threading.Lock()  # a configuração é pequena e salva depressa

    # ---------- configuração ----------

    @property
    def caminho_da_configuracao(self) -> Path:
        return self.pasta / config.ARQUIVO

    def falta_configurar(self) -> bool:
        return not self.cfg.notion_chave

    def mudar_meta(self, dia: date, minutos: int) -> None:
        if not META_MINIMA_MIN <= minutos <= META_MAXIMA_MIN:
            raise ValueError("Informe uma meta entre 1 e 1440 minutos.")
        with self._arquivo_cfg:
            self.cfg.metas_min[dia.isoformat()] = minutos
            config.salvar(self.pasta, self.cfg)

    # ---------- opções do play (internet) ----------

    def eventos_hoje(self) -> list[calendario.Evento]:
        if not self.cfg.ical_url:
            return []
        texto = self._buscar_calendario(self.cfg.ical_url)
        return self._ler_eventos(texto, self._relogio().date())

    def opcoes_hoje(self) -> list[opcoes.Opcao]:
        """Eventos da agenda e itens do Notion de hoje, buscados ao mesmo tempo."""
        dia = self._relogio().date()
        chave = self.cfg.notion_chave
        fontes = [
            (lambda fonte=fonte: self._consultar(chave, fonte, dia))
            for fonte in (self.cfg.notion_fontes if chave else [])
        ]
        self._opcoes = opcoes.buscar_opcoes(
            self.eventos_hoje, fontes, lambda erro: registrar_erro(self.pasta, erro)
        )
        return self._opcoes

    def atividades_sugeridas(self) -> list[str]:
        return opcoes.sugestoes(self._opcoes, self.cfg.atividades)

    # ---------- registros ----------

    def sessoes_do_dia(self, dia: date) -> list[Sessao]:
        return self.historico.do_dia(dia)

    def gravar(self, sessao: Sessao) -> None:
        """Guarda no PC (histórico e fila), lembra a atividade e tenta enviar ao Notion."""
        with self._envio:
            self.historico.adicionar(sessao)
            self.fila.adicionar(sessao)
            with self._arquivo_cfg:
                config.lembrar_atividade(self.cfg, sessao.atividade)
                config.salvar(self.pasta, self.cfg)
            self._enviar()

    def enviar_pendentes(self) -> int:
        with self._envio:
            return self._enviar()

    def _enviar(self) -> int:
        if not self.cfg.notion_chave or not self.cfg.notion_base_id:
            return 0  # sem chave ou sem a base de registros, as sessões esperam na fila
        chave = self.cfg.notion_chave
        base = self.cfg.notion_base_id
        try:
            return self.fila.enviar_pendentes(lambda s: self._enviar_pagina(chave, montar_pagina(base, s)))
        except Exception as erro:  # um erro inesperado não pode travar o cronômetro
            registrar_erro(self.pasta, erro)
            return 0
