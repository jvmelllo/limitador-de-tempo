"""Os testes de janela rodam sem tela: o Qt desenha em memória."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


# Os testes foram escritos com um contador de exemplo ("lol"), uma meta de 3 h e uma base do Notion falsa.
# A versão pública não traz nada disso de fábrica, então os testes montam esse cenário aqui.
from limitador import armazenamento as _armazenamento  # noqa: E402
from limitador.modelo import Item as _Item  # noqa: E402
from cronometro import config as _config_cronometro  # noqa: E402

PADRAO_PUBLICO_META_MIN = _config_cronometro.META_PADRAO_MIN
_armazenamento.ITENS_PADRAO[:] = [_Item("lol", "League of Legends", ["LeagueClient.exe", "LeagueClientUx.exe", "League of Legends.exe"])]
_config_cronometro.META_PADRAO_MIN = 180
_config_cronometro.BASE_REGISTROS_PADRAO = "00000000000000000000000000000000"
_config_cronometro.FONTES_PADRAO = (
    _config_cronometro.FonteNotion("Estudos", "00000000-0000-0000-0000-000000000000", "Sessão", "Data"),
)
