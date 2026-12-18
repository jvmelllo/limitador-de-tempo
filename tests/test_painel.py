import unittest

from tests.ajuda_qt import pixel, qapp, renderizar  # primeiro: pula tudo se não houver PySide6

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QAbstractButton, QLabel

from limitador.contador import Situacao
from limitador.modelo import Item
from limitador.resumo import Faixa
from limitador.tema import PEDRA, SALVIA
from limitador.ui.linha_widget import LinhaDoTempoWidget
from limitador.ui.painel import AcoesPainel, EstadoPainel, Painel


def situacoes():
    lol = Item("lol", "League of Legends", ["LeagueClient.exe", "League of Legends.exe"], limite_min=180)
    discord = Item("discord", "Discord", ["Discord.exe"], limite_min=60)
    youtube = Item("yt", "YouTube", ["chrome.exe"], limite_min=120)
    return [
        Situacao(lol, True, 9660, 1140, False),  # contando, restam 0h19
        Situacao(discord, False, 300, 3300, False),  # fechado, restam 0h55
        Situacao(youtube, False, 7500, -300, True),  # esgotado
    ]


def faixas(paleta=PEDRA):
    return [
        Faixa("PC ligado", paleta.acento2, 23040, [(0.08, 0.5), (0.55, 0.75)]),
        Faixa("Cronômetro", paleta.acento, 3900, [(0.2, 0.27)]),
        Faixa("League of Legends", paleta.jogo, 9660, [(0.55, 0.72)]),
    ]


def estado(**mudancas):
    base = dict(
        situacoes=situacoes(),
        faixas=faixas(),
        agora_frac=0.76,
        dia_texto="Quarta, 16 de dezembro. O dia vira às 05:00.",
        resumo="PC ligado por 6h24. Você registrou 1h05 no cronômetro e passou 2h41 nos programas contados.",
        alertas=[],
        tema="automatico",
        vidro=True,
        inicia_com_windows=True,
    )
    base.update(mudancas)
    return EstadoPainel(**base)


class Gancho:
    def __init__(self):
        self.chamadas = []
        anotar = lambda nome: lambda *args: self.chamadas.append((nome, *args))  # noqa: E731
        self.acoes = AcoesPainel(
            adicionar_aberto=anotar("adicionar_aberto"),
            adicionar_arquivo=anotar("adicionar_arquivo"),
            alterar_limite=anotar("alterar_limite"),
            remover=anotar("remover"),
            mudar_tema=anotar("mudar_tema"),
            mudar_vidro=anotar("mudar_vidro"),
            mudar_inicio=anotar("mudar_inicio"),
            mudar_sync=anotar("mudar_sync"),
            fechou=anotar("fechou"),
            sair=anotar("sair"),
        )


def botoes(janela, texto):
    achados = [b for b in janela.findChildren(QAbstractButton) if b.text() == texto]
    return achados


def textos(janela, so_visiveis=True):
    return [r.text() for r in janela.findChildren(QLabel) if (r.isVisible() or not so_visiveis) and r.text()]


class ComPainel(unittest.TestCase):
    def abrir(self, paleta=PEDRA, **mudancas):
        qapp()
        self.gancho = Gancho()
        painel = Painel(paleta, self.gancho.acoes)
        painel.definir_animacoes(False)
        painel.atualizar(estado(**mudancas))
        painel.show()
        self.addCleanup(painel.close)
        qapp().processEvents()
        return painel

    def clicar(self, botao):
        QTest.mouseClick(botao, Qt.MouseButton.LeftButton)

    def um_botao(self, painel, texto):
        achados = [b for b in botoes(painel, texto) if b.isVisible()]
        self.assertEqual(len(achados), 1, f"botão {texto!r}: {len(achados)} visíveis")
        return achados[0]


class Navegacao(ComPainel):
    def test_comeca_em_hoje_com_tamanho_minimo(self):
        painel = self.abrir()
        self.assertEqual(painel.vista_atual(), "hoje")
        self.assertGreaterEqual(painel.minimumWidth(), 920)
        self.assertGreaterEqual(painel.minimumHeight(), 620)

    def test_so_a_linha_do_tempo_e_voltar_para_hoje(self):
        painel = self.abrir()
        self.clicar(self.um_botao(painel, "Só a linha do tempo"))
        self.assertEqual(painel.vista_atual(), "linha")
        self.clicar(self.um_botao(painel, "Voltar para Hoje"))
        self.assertEqual(painel.vista_atual(), "hoje")

    def test_os_quatro_itens_do_menu_trocam_a_vista(self):
        painel = self.abrir()
        for rotulo, vista in (("Linha do tempo", "linha"), ("Programas", "programas"), ("Ajustes", "ajustes"), ("Hoje", "hoje")):
            menu = [b for b in painel.menu if b.text() == rotulo]
            self.assertEqual(len(menu), 1, rotulo)
            self.clicar(menu[0])
            self.assertEqual(painel.vista_atual(), vista)

    def test_o_item_ativo_do_menu_fica_marcado(self):
        painel = self.abrir()
        painel.mostrar_vista("programas")
        marcados = [b.text() for b in painel.menu if b.isChecked()]
        self.assertEqual(marcados, ["Programas"])

    def test_vista_desconhecida_e_recusada(self):
        painel = self.abrir()
        with self.assertRaises(ValueError):
            painel.mostrar_vista("nada")
        self.assertEqual(painel.vista_atual(), "hoje")

    def test_subtitulo_e_resumo_vem_do_estado(self):
        painel = self.abrir()
        self.assertIn("Quarta, 16 de dezembro. O dia vira às 05:00.", textos(painel))
        painel.mostrar_vista("linha")
        self.assertIn(estado().resumo, textos(painel))


class Alertas(ComPainel):
    def test_faixa_de_alerta_so_aparece_com_alertas(self):
        painel = self.abrir()
        self.assertFalse(painel.faixa_alerta.isVisible())
        painel.atualizar(estado(alertas=["League of Legends: limite de 3h00 atingido. Termine e feche.  +04:12"]))
        self.assertTrue(painel.faixa_alerta.isVisible())
        self.assertIn("League of Legends: limite de 3h00 atingido. Termine e feche.  +04:12", textos(painel))
        painel.atualizar(estado(alertas=[]))
        self.assertFalse(painel.faixa_alerta.isVisible())

    def test_varios_alertas_viram_varias_linhas_na_faixa(self):
        painel = self.abrir(alertas=["um", "dois"])
        self.assertEqual(painel.l_alerta.text(), "um\ndois")


class Programas(ComPainel):
    def test_hoje_mostra_um_cartao_por_programa_com_estado(self):
        painel = self.abrir()
        self.assertEqual(len(painel.cartoes_programa), 3)
        visiveis = textos(painel)
        for esperado in (
            "League of Legends",
            "Discord",
            "YouTube",
            "Contando, restam 0h19",
            "Fechado, restam 0h55",
            "Esgotado",
        ):
            self.assertIn(esperado, visiveis)
        self.assertTrue(any("uso de limite" in t or "de 3h00" in t for t in visiveis))

    def test_o_cartao_mostra_quanto_foi_usado_do_limite(self):
        painel = self.abrir()
        primeiro = painel.cartoes_programa[0]
        self.assertEqual(primeiro.l_uso.text(), "2h41 de 3h00")
        self.assertAlmostEqual(primeiro.anel.fracao, 9660 / 10800, places=3)

    def test_menos_cartoes_quando_o_estado_encolhe(self):
        painel = self.abrir()
        painel.atualizar(estado(situacoes=situacoes()[:1]))
        self.assertEqual(len(painel.cartoes_programa), 1)
        painel.atualizar(estado(situacoes=[]))
        self.assertEqual(len(painel.cartoes_programa), 0)
        self.assertTrue(painel.l_sem_programas.isVisible())

    def test_botoes_de_adicionar_na_vista_hoje(self):
        painel = self.abrir()
        self.clicar(self.um_botao(painel, "Adicionar programa aberto"))
        self.clicar(self.um_botao(painel, "Arquivo .exe"))
        self.assertEqual(self.gancho.chamadas, [("adicionar_aberto",), ("adicionar_arquivo",)])

    def test_vista_programas_altera_limite_e_remove_pelo_id(self):
        painel = self.abrir()
        painel.mostrar_vista("programas")
        qapp().processEvents()
        self.assertEqual(len(painel.linhas_programa), 3)
        self.clicar(painel.linhas_programa[1].b_limite)
        self.clicar(painel.linhas_programa[2].b_remover)
        self.assertEqual(self.gancho.chamadas, [("alterar_limite", "discord"), ("remover", "yt")])

    def test_vista_programas_lista_nome_executaveis_e_limite(self):
        painel = self.abrir()
        painel.mostrar_vista("programas")
        qapp().processEvents()  # o layout da vista recém-aberta se acomoda no ciclo seguinte
        visiveis = textos(painel)
        self.assertIn("Discord", visiveis)
        self.assertIn("Discord.exe", visiveis)
        self.assertIn("1h00", visiveis)
        self.assertIn("LeagueClient.exe, League of Legends.exe", visiveis)

    def test_vista_programas_tambem_adiciona(self):
        painel = self.abrir()
        painel.mostrar_vista("programas")
        self.clicar(self.um_botao(painel, "Adicionar programa aberto"))
        self.clicar(self.um_botao(painel, "Arquivo .exe"))
        self.assertEqual([c[0] for c in self.gancho.chamadas], ["adicionar_aberto", "adicionar_arquivo"])


class TrocaDeTema(ComPainel):
    def test_o_anel_do_programa_muda_de_cor_na_hora_ao_trocar_o_tema(self):
        painel = self.abrir(PEDRA)
        anel = painel.cartoes_programa[0].anel
        quase = lambda a, b: all(abs(x - y) <= 6 for x, y in zip(a[:3], b[:3]))  # noqa: E731
        self.assertTrue(quase(pixel(anel, 22, 2), PEDRA.jogo))
        painel.aplicar_paleta(SALVIA)  # sem nenhum atualizar no meio
        self.assertTrue(quase(pixel(anel, 22, 2), SALVIA.jogo))
        self.assertTrue(quase(pixel(painel.cartoes_programa[2].anel, 22, 2), SALVIA.alerta))  # esgotado

    def test_cartoes_criados_depois_ja_nascem_no_tema_atual(self):
        painel = self.abrir(SALVIA, situacoes=situacoes()[:1])
        painel.atualizar(estado(situacoes=situacoes()))
        novo = painel.cartoes_programa[1].anel
        self.assertTrue(all(abs(a - b) <= 6 for a, b in zip(pixel(novo, 22, 2)[:3], SALVIA.outro[:3])))


class Ajustes(ComPainel):
    def test_escolher_escuro_chama_mudar_tema(self):
        painel = self.abrir()
        painel.mostrar_vista("ajustes")
        self.clicar(self.um_botao(painel, "Escuro"))
        self.assertEqual(self.gancho.chamadas, [("mudar_tema", "escuro")])

    def test_as_tres_opcoes_de_tema_e_a_marcada_vem_do_estado(self):
        painel = self.abrir(tema="claro")
        painel.mostrar_vista("ajustes")
        self.assertEqual({b.text() for b in painel.opcoes_tema}, {"Automático", "Claro", "Escuro"})
        self.assertEqual([b.text() for b in painel.opcoes_tema if b.isChecked()], ["Claro"])
        painel.atualizar(estado(tema="escuro"))
        self.assertEqual([b.text() for b in painel.opcoes_tema if b.isChecked()], ["Escuro"])

    def test_atualizar_nao_dispara_as_acoes(self):
        painel = self.abrir()
        painel.mostrar_vista("ajustes")
        painel.atualizar(estado(tema="escuro", vidro=False, inicia_com_windows=False))
        self.assertEqual(self.gancho.chamadas, [])

    def test_vidro_e_inicio_com_o_windows_chamam_as_acoes(self):
        painel = self.abrir()
        painel.mostrar_vista("ajustes")
        self.assertTrue(painel.chave_vidro.isChecked())
        self.assertTrue(painel.chave_inicio.isChecked())
        self.clicar(painel.chave_vidro)
        self.clicar(painel.chave_inicio)
        self.assertEqual(self.gancho.chamadas, [("mudar_vidro", False), ("mudar_inicio", False)])

    def test_sair_do_limitador_fica_nos_ajustes_e_chama_a_acao(self):
        painel = self.abrir()
        painel.mostrar_vista("ajustes")
        self.assertIn("Sair do limitador", textos(painel))
        self.assertIn("o tempo não é contado", " ".join(textos(painel)))
        self.clicar(painel.b_sair)
        self.assertEqual(self.gancho.chamadas, [("sair",)])
        self.assertGreaterEqual(painel.b_sair.height(), 36)

    def test_sair_nao_aparece_fora_dos_ajustes(self):
        painel = self.abrir()
        for vista in ("hoje", "linha", "programas"):
            painel.mostrar_vista(vista)
            self.assertFalse(painel.b_sair.isVisible(), vista)

    def test_inicio_com_o_windows_tambem_aparece_na_vista_hoje(self):
        painel = self.abrir()
        self.assertTrue(painel.chave_inicio_hoje.isVisible())
        self.clicar(painel.chave_inicio_hoje)
        self.assertEqual(self.gancho.chamadas, [("mudar_inicio", False)])
        self.assertIn("Iniciar com o Windows", textos(painel))


class Fechar(ComPainel):
    def test_x_da_barra_so_esconde_e_avisa(self):
        painel = self.abrir()
        alvo = painel.b_fechar
        self.assertGreaterEqual(alvo.width(), 40)
        self.assertGreaterEqual(alvo.height(), 40)
        self.clicar(alvo)
        self.assertFalse(painel.isVisible())
        self.assertEqual(self.gancho.chamadas, [("fechou",)])
        painel.show()  # o objeto continua vivo
        self.assertTrue(painel.isVisible())

    def test_fechar_pelo_sistema_tambem_so_esconde(self):
        painel = self.abrir()
        painel.close()
        self.assertFalse(painel.isVisible())
        self.assertEqual(self.gancho.chamadas, [("fechou",)])

    def test_minimizar_tem_alvo_de_40_px_e_minimiza(self):
        painel = self.abrir()
        self.assertGreaterEqual(painel.b_minimizar.width(), 40)
        self.clicar(painel.b_minimizar)
        self.assertTrue(painel.isMinimized())


class SoAVistaVisible(ComPainel):
    def test_so_a_vista_visivel_e_atualizada(self):
        painel = self.abrir()
        painel.mostrar_vista("hoje")
        marca = len(painel.linhas_programa)
        painel.atualizar(estado(situacoes=situacoes()[:2]))
        self.assertEqual(len(painel.linhas_programa), marca)  # "Programas" não foi tocada
        painel.mostrar_vista("programas")  # ao abrir, ela se põe em dia
        self.assertEqual(len(painel.linhas_programa), 2)

    def test_o_estado_guardado_aparece_ao_trocar_de_vista(self):
        painel = self.abrir()
        painel.atualizar(estado(resumo="Resumo novo."))
        painel.mostrar_vista("linha")
        self.assertIn("Resumo novo.", textos(painel))


class LinhaDoTempo(unittest.TestCase):
    def widget(self, ampliada, paleta=PEDRA, **cores):
        qapp()
        w = LinhaDoTempoWidget(paleta, ampliada)
        w.resize(640, 400)
        w.definir(faixas(paleta), 0.76)
        w.show()
        self.addCleanup(w.close)
        return w

    def test_a_ampliada_e_mais_alta_que_a_compacta(self):
        compacta = self.widget(False)
        ampliada = self.widget(True)
        self.assertGreater(ampliada.sizeHint().height(), compacta.sizeHint().height())
        self.assertGreater(ampliada.altura_da_faixa, compacta.altura_da_faixa)

    def test_a_altura_acompanha_o_numero_de_faixas(self):
        w = self.widget(True)
        com_tres = w.sizeHint().height()
        w.definir(faixas()[:1], 0.5)
        self.assertLess(w.sizeHint().height(), com_tres)

    def test_blocos_sao_desenhados_na_cor_da_faixa(self):
        w = self.widget(True)
        for indice, faixa in enumerate(faixas()):
            x_ini, x_fim = w.coluna_do_dia()
            bloco = faixa.blocos[0]
            x = int(x_ini + (bloco[0] + bloco[1]) / 2 * (x_fim - x_ini))
            y = w.centro_da_faixa(indice)
            achada = pixel(w, x, y)
            self.assertTrue(
                all(abs(achada[i] - faixa.cor[i]) <= 6 for i in range(3)),
                f"{faixa.nome}: {achada} != {faixa.cor}",
            )

    def test_fora_dos_blocos_fica_a_trilha(self):
        w = self.widget(True)
        x_ini, x_fim = w.coluna_do_dia()
        x = int(x_ini + 0.95 * (x_fim - x_ini))  # nenhum bloco chega a 95% do dia
        achada = pixel(w, x, w.centro_da_faixa(1))
        self.assertNotEqual(achada[:3], PEDRA.acento[:3])

    def test_marcador_de_agora_fica_na_fracao_do_dia(self):
        w = self.widget(True)
        x_ini, x_fim = w.coluna_do_dia()
        esperado = x_ini + 0.76 * (x_fim - x_ini)
        self.assertAlmostEqual(w.x_do_agora(), esperado, delta=1.0)
        achada = pixel(w, round(w.x_do_agora()), w.centro_da_faixa(1) + w.altura_da_faixa // 2 + 1)
        self.assertGreater(achada[3], 0)

    def test_marcador_fica_visivel_em_cima_de_um_bloco_quando_agora_esta_dentro_dele(self):
        w = self.widget(True)
        x = round(w.x_do_agora())
        achada = pixel(w, x, w.centro_da_faixa(0))  # o PC ficou ligado até 0.5 e voltou em 0.55-0.75; 0.76 já passou
        self.assertTrue(achada[3] > 0)

    def test_horas_na_regua_comecam_e_terminam_em_05h(self):
        w = self.widget(True)
        self.assertEqual(w.horas_da_regua()[0], "05h")
        self.assertEqual(w.horas_da_regua()[-1], "05h")
        self.assertEqual(len(w.horas_da_regua()), 9)

    def test_sem_faixas_nao_quebra(self):
        qapp()
        w = LinhaDoTempoWidget(PEDRA, True)
        w.definir([], 0.0)
        w.resize(400, 120)
        w.show()
        self.addCleanup(w.close)
        self.assertTrue(renderizar(w, "linha-vazia").exists())

    def test_fracao_fora_de_0_a_1_e_limitada(self):
        w = self.widget(True)
        w.definir(faixas(), 1.7)
        x_ini, x_fim = w.coluna_do_dia()
        self.assertLessEqual(w.x_do_agora(), x_fim)

    def test_aplicar_paleta_troca_as_cores_sem_recriar(self):
        w = self.widget(True)
        w.aplicar_paleta(SALVIA)
        w.definir(faixas(SALVIA), 0.76)
        x_ini, x_fim = w.coluna_do_dia()
        bloco = faixas(SALVIA)[1].blocos[0]
        x = int(x_ini + (bloco[0] + bloco[1]) / 2 * (x_fim - x_ini))
        achada = pixel(w, x, w.centro_da_faixa(1))
        self.assertTrue(all(abs(achada[i] - SALVIA.acento[i]) <= 6 for i in range(3)))


class Imagens(ComPainel):
    def test_renderizar_as_vistas_nos_dois_temas(self):
        for paleta, nome in ((PEDRA, "pedra"), (SALVIA, "salvia")):
            painel = self.abrir(paleta, faixas=faixas(paleta), alertas=["League of Legends: limite de 3h00 atingido. Termine e feche.  +04:12"])
            painel.resize(940, 640)
            for vista in ("hoje", "linha", "programas", "ajustes"):
                painel.mostrar_vista(vista)
                self.assertTrue(renderizar(painel, f"painel-{nome}-{vista}").exists())
            painel.close()


if __name__ == "__main__":
    unittest.main()


class SemanaEMes(ComPainel):
    def dados(self):
        from datetime import date

        from limitador.periodos import FAIXA_CRONOMETRO, FAIXA_PC, LinhaDoTempo
        from limitador.resumo import faixas_da_semana, mes_calendario

        hoje = date(2026, 12, 18)
        linha = LinhaDoTempo("PC", {
            "2026-12-16": {FAIXA_PC: [[0, 6 * 3600]], FAIXA_CRONOMETRO: [[0, 3 * 3600]]},
            "2026-12-17": {FAIXA_PC: [[3600, 7200]]},
        })
        return dict(
            semana=faixas_da_semana(linha, hoje, PEDRA),
            mes=lambda ano, mes: mes_calendario(linha, ano, mes, lambda _d: 180, hoje),
            hoje=hoje,
        )

    def test_menu_tem_semana_e_mes(self):
        painel = self.abrir(**self.dados())
        self.assertEqual([b.text() for b in painel.menu], ["Hoje", "Linha do tempo", "Semana", "Mês", "Programas", "Ajustes"])

    def test_semana_mostra_sete_dias_com_o_marcador_so_no_ultimo(self):
        painel = self.abrir(**self.dados())
        painel.mostrar_vista("semana")
        qapp().processEvents()
        self.assertEqual([f.nome for f in painel.linha_semana._faixas][-2:], ["Qui 17", "Sex 18"])
        self.assertEqual(len(painel.linha_semana._faixas), 7)
        self.assertEqual(painel.linha_semana.agora_na_faixa, 6)

    def test_mes_mostra_meta_batida_e_tela_de_cada_dia(self):
        painel = self.abrir(**self.dados())
        painel.mostrar_vista("mes")
        qapp().processEvents()
        celulas = {c.dia.dia.day: c for c in painel.celulas_do_mes if c.dia is not None}
        self.assertEqual(len(celulas), 31)
        self.assertEqual(celulas[16].texto_meta, "meta 08:00")
        self.assertEqual(celulas[16].texto_tela, "6h00")
        self.assertEqual(celulas[17].texto_meta, "")
        self.assertEqual(celulas[17].texto_tela, "1h00")
        self.assertEqual(celulas[25].texto_tela, "")  # futuro
        self.assertIn("Dezembro de 2026", textos(painel))

    def test_navegar_entre_meses_e_nao_passar_do_atual(self):
        painel = self.abrir(**self.dados())
        painel.mostrar_vista("mes")
        self.assertFalse(self.um_botao(painel, "Mês seguinte").isEnabled())
        self.clicar(self.um_botao(painel, "Mês anterior"))
        self.assertIn("Novembro de 2026", textos(painel))
        self.assertTrue(self.um_botao(painel, "Mês seguinte").isEnabled())
        self.clicar(self.um_botao(painel, "Mês seguinte"))
        self.assertIn("Dezembro de 2026", textos(painel))

    def test_resumo_do_mes(self):
        painel = self.abrir(**self.dados())
        painel.mostrar_vista("mes")
        self.assertIn("Meta batida em 1 dia", " ".join(textos(painel)))

    def test_sem_dados_as_vistas_abrem_vazias(self):
        painel = self.abrir()
        for vista in ("semana", "mes"):
            painel.mostrar_vista(vista)
            qapp().processEvents()
        self.assertEqual(painel.celulas_do_mes, [])

    def test_imagens_para_conferir_a_olho(self):
        for paleta in (PEDRA, SALVIA):
            painel = self.abrir(paleta, **self.dados())
            for vista in ("semana", "mes"):
                painel.mostrar_vista(vista)
                qapp().processEvents()
                imagem = renderizar(painel, f"painel_{vista}_{paleta.nome}")
                self.assertTrue(imagem.exists())


class Sincronia(ComPainel):
    def test_chave_de_sincronia_chama_a_acao_e_mostra_a_pasta(self):
        painel = self.abrir(sync_pasta="G:\\Meu Drive\\LimitadorDeTempo", sync_aparelhos=["Notebook"])
        painel.mostrar_vista("ajustes")
        qapp().processEvents()
        self.assertTrue(painel.chave_sync.isChecked())
        junto = " ".join(textos(painel))
        self.assertIn("G:\\Meu Drive\\LimitadorDeTempo", junto)
        self.assertIn("Notebook", junto)
        self.clicar(painel.chave_sync)
        self.assertEqual(self.gancho.chamadas[-1], ("mudar_sync", False))

    def test_desligada_explica_como_ligar(self):
        painel = self.abrir()
        painel.mostrar_vista("ajustes")
        self.assertFalse(painel.chave_sync.isChecked())
        self.assertIn("Meu Drive", " ".join(textos(painel)))

    def test_erro_de_sincronia_aparece_na_descricao(self):
        painel = self.abrir(sync_pasta="G:\\x", sync_erro="pasta indisponível")
        painel.mostrar_vista("ajustes")
        self.assertIn("pasta indisponível", " ".join(textos(painel)))
