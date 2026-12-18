"""Textos mostrados nos avisos e na tabela."""
from .contador import Situacao, formatar_duracao, formatar_excesso
from .modelo import Item


def texto_faixa(situacoes: list[Situacao]) -> str:
    return "\n".join(
        f"{s.item.nome}: limite de {formatar_duracao(s.item.limite_min * 60)} atingido. "
        f"Termine e feche.  {formatar_excesso(-s.restante_seg)}"
        for s in situacoes
    )


def texto_centro(situacoes: list[Situacao]) -> str:
    blocos = [
        f"{s.item.nome}\n"
        f"Usado hoje: {formatar_duracao(s.usado_seg)}  "
        f"(limite {formatar_duracao(s.item.limite_min * 60)})  {formatar_excesso(-s.restante_seg)}"
        for s in situacoes
    ]
    return "\n\n".join(
        [
            "TEMPO ESGOTADO",
            *blocos,
            "Feche o programa para este aviso sumir.\nSe ele cobrir algum botão, arraste o aviso.",
        ]
    )


def texto_previo(avisos: list[tuple[Item, int]]) -> str:
    return "\n".join(
        f"{item.nome}: restam menos de {minutos} minutos do limite de hoje."
        for item, minutos in avisos
    )


def linha_do_item(situacao: Situacao) -> tuple[str, str, str, str, str]:
    if situacao.esgotado:
        estado = "Esgotado"
    else:
        rotulo = "Contando" if situacao.aberto else "Fechado"
        estado = f"{rotulo}, restam {formatar_duracao(situacao.restante_seg)}"
    return (
        situacao.item.nome,
        ", ".join(situacao.item.processos),
        formatar_duracao(situacao.usado_seg),
        formatar_duracao(situacao.item.limite_min * 60),
        estado,
    )
