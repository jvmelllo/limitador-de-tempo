"""Gera as imagens de exemplo do README (docs/telas/*.png) com dados inventados.

Rode da pasta do projeto: `python ferramentas/gerar_telas.py`. Não abre janela nenhuma na tela
(usa a plataforma "offscreen" do Qt) e não toca nos seus dados.
"""
import os
import random
import sys
from datetime import date, datetime
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QColor, QImage  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from cronometro.banco import estado_do_dia  # noqa: E402
from cronometro.config import Config as ConfigCronometro  # noqa: E402
from cronometro.tempo import Sessao  # noqa: E402
from limitador.contador import Exibicao, Situacao  # noqa: E402
from limitador.modelo import Item  # noqa: E402
from limitador.periodos import FAIXA_CRONOMETRO, FAIXA_PC, LinhaDoTempo  # noqa: E402
from limitador.resumo import (  # noqa: E402
    faixas_da_semana,
    faixas_do_dia,
    faixas_dos_outros,
    fracao_do_dia,
    frase_resumo,
    mes_calendario,
    texto_do_dia,
)
from limitador.tema import PEDRA, SALVIA  # noqa: E402
from limitador.ui.avisos import Avisos  # noqa: E402
from limitador.ui.dialogos import DialogoGravar  # noqa: E402
from limitador.ui.janelinha import AcoesJanelinha, EstadoJanelinha, Janelinha  # noqa: E402
from limitador.ui.painel import AcoesPainel, EstadoPainel, Painel  # noqa: E402

DESTINO = Path(__file__).resolve().parent.parent / "docs" / "telas"
AGORA = datetime(2026, 12, 16, 17, 40)  # uma quarta-feira qualquer, às 17:40
HOJE = date(2026, 12, 16)
META_MIN = 120
TEMAS = (("claro", PEDRA, (205, 211, 207)), ("escuro", SALVIA, (28, 34, 32)))

JOGO = Item("jogo.exe", "Jogo de exemplo", ["jogo.exe"], 120)
STREAMING = Item("streaming.exe", "Streaming", ["streaming.exe"], 90)
REDE = Item("rede.exe", "Rede social", ["rede.exe"], 45)
ITENS = [JOGO, STREAMING, REDE]
H = 3600


def inicio_do_dia_seg(hora: float) -> int:
    """Segundos desde as 05:00 para uma hora do relógio (ex.: 17.5 = 17:30)."""
    return int(((hora - 5) % 24) * H)


def linha_de_exemplo() -> LinhaDoTempo:
    """Um mês inventado: dias úteis com PC ligado de manhã e à noite, estudo no cronômetro e um jogo à noite."""
    sorteio = random.Random(7)
    linha = LinhaDoTempo("PC de exemplo")
    for dia in range(1, 17):
        data = date(2026, 12, dia)
        chave = data.isoformat()
        fim_de_semana = data.weekday() >= 5
        faixas = linha.dias.setdefault(chave, {})
        manha = 8.0 + sorteio.random() * 1.5
        faixas[FAIXA_PC] = [[inicio_do_dia_seg(manha), inicio_do_dia_seg(manha + 3.5 + sorteio.random())]]
        noite = 19.0 + sorteio.random() * 0.8
        faixas[FAIXA_PC].append([inicio_do_dia_seg(noite), inicio_do_dia_seg(noite + 2.5 + sorteio.random())])
        if not fim_de_semana or sorteio.random() < 0.4:
            estudo = manha + 0.3
            faixas[FAIXA_CRONOMETRO] = [[inicio_do_dia_seg(estudo), inicio_do_dia_seg(estudo + 1.0 + sorteio.random())]]
            if sorteio.random() < 0.6:
                faixas[FAIXA_CRONOMETRO].append([inicio_do_dia_seg(15.0), inicio_do_dia_seg(15.5 + sorteio.random() * 0.8)])
        faixas[JOGO.id] = [[inicio_do_dia_seg(noite + 0.3), inicio_do_dia_seg(noite + 1.3 + sorteio.random())]]
        if data.weekday() in (1, 3):
            faixas[STREAMING.id] = [[inicio_do_dia_seg(21.5), inicio_do_dia_seg(22.2)]]
    hoje = linha.dias[HOJE.isoformat()]
    hoje[FAIXA_PC] = [[inicio_do_dia_seg(7.8), inicio_do_dia_seg(12.0)], [inicio_do_dia_seg(14.0), inicio_do_dia_seg(17.67)]]
    hoje[FAIXA_CRONOMETRO] = [[inicio_do_dia_seg(8.2), inicio_do_dia_seg(9.1)], [inicio_do_dia_seg(15.0), inicio_do_dia_seg(15.75)]]
    hoje[JOGO.id] = [[inicio_do_dia_seg(16.0), inicio_do_dia_seg(17.67)]]
    hoje[REDE.id] = [[inicio_do_dia_seg(10.0), inicio_do_dia_seg(10.4)], [inicio_do_dia_seg(13.0), inicio_do_dia_seg(13.5)]]
    return linha


def notebook_de_exemplo() -> LinhaDoTempo:
    return LinhaDoTempo(
        "Notebook de exemplo",
        {HOJE.isoformat(): {FAIXA_PC: [[inicio_do_dia_seg(9.5), inicio_do_dia_seg(11.0)], [inicio_do_dia_seg(15.5), inicio_do_dia_seg(17.67)]]}},
    )


def situacoes() -> list[Situacao]:
    return [
        Situacao(JOGO, True, 100 * 60, 20 * 60, False),
        Situacao(STREAMING, False, 35 * 60, 55 * 60, False),
        Situacao(REDE, False, 45 * 60 + 252, -252, True),
    ]


def foto(widget: QWidget, nome: str, fundo: tuple[int, int, int]) -> None:
    for _ in range(4):
        QApplication.processEvents()
    imagem = QImage(widget.size(), QImage.Format.Format_ARGB32)
    imagem.fill(QColor(*fundo))
    widget.render(imagem)
    DESTINO.mkdir(parents=True, exist_ok=True)
    imagem.save(str(DESTINO / f"{nome}.png"))
    print("gerada:", nome)


def estado_painel(paleta, linha: LinhaDoTempo, notebook: LinhaDoTempo, sincronia: bool) -> EstadoPainel:
    dia = HOJE.isoformat()
    todas = linha.unir([notebook]) if sincronia else linha
    programas_seg = sum(linha.total_seg(dia, i.id) for i in ITENS)
    faixas = faixas_do_dia(linha, dia, ITENS, paleta)
    if sincronia:
        faixas += faixas_dos_outros([("Notebook", notebook)], dia, paleta)
    return EstadoPainel(
        situacoes=situacoes(),
        faixas=faixas,
        agora_frac=fracao_do_dia(AGORA),
        dia_texto=texto_do_dia(AGORA),
        resumo=frase_resumo(linha.total_seg(dia, FAIXA_PC), linha.total_seg(dia, FAIXA_CRONOMETRO), programas_seg),
        alertas=[],
        tema="automatico",
        vidro=True,
        inicia_com_windows=True,
        semana=faixas_da_semana(todas, HOJE, paleta),
        mes=lambda ano, mes: mes_calendario(todas, ano, mes, lambda _d: META_MIN, HOJE),
        hoje=HOJE,
        sync_pasta="G:\\Meu Drive\\LimitadorDeTempo" if sincronia else "",
        sync_aparelhos=["Notebook"] if sincronia else [],
    )


def main() -> None:
    qt = QApplication.instance() or QApplication(["gerar_telas"])
    linha, notebook = linha_de_exemplo(), notebook_de_exemplo()
    cfg = ConfigCronometro(metas_min={HOJE.isoformat(): META_MIN})
    sessoes = [Sessao("Estudar inglês", datetime(2026, 12, 16, 8, 12), 54 * 60.0), Sessao("Leitura", datetime(2026, 12, 16, 15, 0), 16 * 60.0)]
    for tema, paleta, fundo in TEMAS:
        estado = EstadoJanelinha(
            tempo_seg=42 * 60 + 10,
            atividade="Estudar inglês",
            estado="Contando",
            dia=estado_do_dia(sessoes, cfg, HOJE, 42 * 60 + 10),
            pc_total_seg=linha.total_seg(HOJE.isoformat(), FAIXA_PC),
            pc_desde="07:48",
        )
        janelinha = Janelinha(paleta, AcoesJanelinha())
        janelinha.definir_animacoes(False)
        janelinha.atualizar(estado)
        janelinha.show()
        foto(janelinha, f"janelinha-{tema}", fundo)
        janelinha.recolher(True, notificar=False)
        janelinha.atualizar(estado)
        foto(janelinha, f"pilula-{tema}", fundo)
        janelinha.close()

        painel = Painel(paleta, AcoesPainel())
        painel.definir_animacoes(False)
        painel.atualizar(estado_painel(paleta, linha, notebook, sincronia=True))
        painel.show()
        for vista in ("hoje", "linha", "semana", "mes", "programas", "ajustes"):
            painel.mostrar_vista(vista)
            foto(painel, f"painel-{vista}-{tema}", fundo)
        painel.close()

        avisos = Avisos(type("S", (), {"bipe": lambda s: None, "topo": lambda s, h: None})(), paleta, lambda: False)
        avisos.atualizar(Exibicao(faixa=[situacoes()[2]], centro=[situacoes()[2]]))
        avisos.pre_avisos([(JOGO, 10)])
        for rotulo, janela in (("faixa", avisos.faixa), ("previo", avisos.previo), ("centro", avisos.centro)):
            foto(janela, f"aviso-{rotulo}-{tema}", fundo)
        avisos.fechar()

        gravar = DialogoGravar(paleta, 42 * 60 + 10, ["Estudar inglês", "Leitura", "Exercícios"], "Estudar inglês")
        gravar.show()
        foto(gravar, f"registrar-tempo-{tema}", fundo)
        gravar.close()
    qt.quit()


if __name__ == "__main__":
    main()
