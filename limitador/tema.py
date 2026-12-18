"""Cores da interface: Pedra (claro) e Sálvia (escuro), do desenho escolhido pelo usuário.

Não depende do Qt: cada cor é uma tupla (vermelho, verde, azul, opacidade), de 0 a 255.
"""
from dataclasses import dataclass

MODOS = ("automatico", "claro", "escuro")
Cor = tuple[int, int, int, int]


def hex_cor(texto: str, alfa: float = 1.0) -> Cor:
    """'#7c9c85' (e uma opacidade de 0 a 1) vira uma tupla de cor."""
    limpo = texto.lstrip("#")
    if len(limpo) != 6:
        raise ValueError(f"Cor inválida: {texto!r}")
    return int(limpo[0:2], 16), int(limpo[2:4], 16), int(limpo[4:6], 16), round(alfa * 255)


@dataclass(frozen=True)
class Paleta:
    nome: str
    escuro: bool
    fundo: Cor
    vidro_forte: Cor  # véu sobre o vidro do painel
    texto: Cor
    suave: Cor
    acento: Cor  # cronômetro
    acento_texto: Cor
    acento2: Cor  # PC ligado
    jogo: Cor
    jogo_texto: Cor
    outro: Cor
    alerta: Cor
    alerta_texto: Cor
    botao: Cor
    botao_texto: Cor
    cartao: Cor
    conteudo: Cor
    trilha: Cor
    borda: Cor


_BRANCO = "#ffffff"

PEDRA = Paleta(
    nome="Pedra",
    escuro=False,
    fundo=hex_cor("#e1e3df"),
    vidro_forte=hex_cor("#fafaf8", 0.72),
    texto=hex_cor("#2d302e"),
    suave=hex_cor("#5d6461"),
    acento=hex_cor("#7c9c85"),
    acento_texto=hex_cor("#4c6b55"),
    acento2=hex_cor("#7a90aa"),
    jogo=hex_cor("#c4955c"),
    jogo_texto=hex_cor("#7d5626"),
    outro=hex_cor("#a1a7a3"),
    alerta=hex_cor("#ad5a4f"),
    alerta_texto=hex_cor(_BRANCO),
    botao=hex_cor("#4c6b55"),
    botao_texto=hex_cor(_BRANCO),
    cartao=hex_cor(_BRANCO, 0.68),
    conteudo=hex_cor(_BRANCO, 0.5),
    trilha=hex_cor("#2d302e", 0.09),
    borda=hex_cor(_BRANCO, 0.8),
)

SALVIA = Paleta(
    nome="Sálvia",
    escuro=True,
    fundo=hex_cor("#1b2220"),
    vidro_forte=hex_cor("#181f1d", 0.66),
    texto=hex_cor("#e8efeb"),
    suave=hex_cor("#b2c1ba"),
    acento=hex_cor("#9cc8b2"),
    acento_texto=hex_cor("#9cc8b2"),
    acento2=hex_cor("#a6c0d8"),
    jogo=hex_cor("#e0c18f"),
    jogo_texto=hex_cor("#e0c18f"),
    outro=hex_cor("#8e9c96"),
    alerta=hex_cor("#c98e86"),
    alerta_texto=hex_cor("#2a1512"),
    botao=hex_cor("#9cc8b2"),
    botao_texto=hex_cor("#13241c"),
    cartao=hex_cor("#e2ece7", 0.06),
    conteudo=hex_cor("#e2ece7", 0.05),
    trilha=hex_cor("#e2ece7", 0.12),
    borda=hex_cor("#e2ece7", 0.14),
)


def escolher_paleta(modo: str, sistema_escuro: bool | None) -> Paleta:
    """'automatico' segue o Windows; se o esquema for desconhecido, usa o claro."""
    if modo not in MODOS:
        raise ValueError(f"Tema desconhecido: {modo!r}")
    if modo == "claro":
        return PEDRA
    if modo == "escuro":
        return SALVIA
    return SALVIA if sistema_escuro else PEDRA


def _luminancia(cor: Cor) -> float:
    def canal(valor: int) -> float:
        v = valor / 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b, _ = cor
    return 0.2126 * canal(r) + 0.7152 * canal(g) + 0.0722 * canal(b)


def contraste(a: Cor, b: Cor) -> float:
    """Razão de contraste (WCAG), ignorando a opacidade."""
    maior, menor = sorted((_luminancia(a), _luminancia(b)), reverse=True)
    return (maior + 0.05) / (menor + 0.05)
