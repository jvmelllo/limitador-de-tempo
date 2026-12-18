import json
import os
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

from limitador.app import Motor
from limitador.periodos import FAIXA_CRONOMETRO, FAIXA_PC

DIA = "2026-12-04"
S15H = 10 * 3600  # 15:00 em segundos desde as 05:00


class SistemaFalso:
    def __init__(self):
        self.abertos = set()
        self.bloqueado = False
        self.inicio = []

    def processos(self):
        return set(self.abertos)

    def tela_bloqueada(self):
        return self.bloqueado

    def inicio_automatico(self, ativo, comando):
        self.inicio.append((ativo, comando))


class ComMotor(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)
        self.sistema = SistemaFalso()
        self.segundos = 0.0

    def motor(self):
        return Motor(
            self.pasta,
            self.sistema,
            relogio=lambda: datetime(2026, 12, 4, 15, 0) + timedelta(seconds=self.segundos),
            monotonico=lambda: self.segundos,
            comando="cmd",
        )

    def passar(self, motor, vezes):
        for _ in range(vezes):
            self.segundos += 1
            saida = motor.passo()
        return saida

    def test_primeira_execucao_grava_a_configuracao_e_conta(self):
        motor = self.motor()
        self.assertTrue((self.pasta / "config.json").exists())
        self.sistema.abertos = {"leagueclient.exe"}
        self.passar(motor, 3)
        self.assertEqual(motor.estado.usado["lol"], 3)

    def test_uso_continua_depois_de_reiniciar(self):
        self.sistema.abertos = {"leagueclient.exe"}
        motor = self.motor()
        self.passar(motor, 3)
        motor.salvar()
        novo = self.motor()
        self.passar(novo, 1)
        self.assertEqual(novo.estado.usado["lol"], 4)

    def test_grava_sozinho_a_cada_15_segundos(self):
        self.sistema.abertos = {"leagueclient.exe"}
        self.passar(self.motor(), 15)
        self.assertEqual(self.motor().estado.usado["lol"], 15)

    def test_estourar_o_limite_mostra_o_aviso_ate_fechar(self):
        motor = self.motor()
        motor.mudar_limite("lol", 1)
        self.sistema.abertos = {"leagueclient.exe"}
        _, exibicao = self.passar(motor, 60)
        self.assertEqual([s.item.id for s in exibicao.centro], ["lol"])
        self.sistema.abertos = set()
        _, exibicao = self.passar(motor, 1)
        self.assertEqual(exibicao.centro, [])
        self.sistema.abertos = {"leagueclient.exe"}
        _, exibicao = self.passar(motor, 1)
        self.assertEqual([s.item.id for s in exibicao.centro], ["lol"])

    def test_tela_bloqueada_nao_conta(self):
        motor = self.motor()
        self.sistema.abertos = {"leagueclient.exe"}
        self.sistema.bloqueado = True
        self.passar(motor, 5)
        self.assertEqual(motor.estado.usado["lol"], 0)

    def test_alteracoes_sao_gravadas(self):
        motor = self.motor()
        motor.adicionar("Discord.exe")
        motor.mudar_limite("discord.exe", 45)
        motor.remover("lol")
        motor.definir_inicio(False)
        novo = self.motor()
        self.assertEqual([(i.id, i.limite_min) for i in novo.config.itens], [("discord.exe", 45)])
        self.assertFalse(novo.config.iniciar_com_windows)
        self.assertEqual(self.sistema.inicio[-1], (False, "cmd"))


class Linha(ComMotor):
    def test_pc_e_marcado_a_cada_passo_mesmo_com_tela_bloqueada(self):
        motor = self.motor()
        self.sistema.bloqueado = True
        self.passar(motor, 3)
        self.assertEqual(motor.linha.periodos(DIA, FAIXA_PC), [(S15H + 1, S15H + 3)])

    def test_programa_aberto_marca_a_faixa_do_item(self):
        motor = self.motor()
        self.sistema.abertos = {"leagueclient.exe"}
        self.passar(motor, 3)
        self.assertEqual(motor.linha.total_seg(DIA, "lol"), 2)
        self.assertEqual(motor.linha.total_seg(DIA, FAIXA_CRONOMETRO), 0)

    def test_tela_bloqueada_nao_marca_a_faixa_do_item(self):
        motor = self.motor()
        self.sistema.abertos = {"leagueclient.exe"}
        self.sistema.bloqueado = True
        self.passar(motor, 3)
        self.assertEqual(motor.linha.periodos(DIA, "lol"), [])

    def test_cronometro_ativo_marca_a_faixa_do_cronometro(self):
        motor = self.motor()
        for _ in range(3):
            self.segundos += 1
            motor.passo(cronometro_ativo=True)
        self.segundos += 1
        motor.passo()
        self.assertEqual(motor.linha.periodos(DIA, FAIXA_CRONOMETRO), [(S15H + 1, S15H + 3)])

    def test_salto_de_30_segundos_gera_dois_periodos_de_pc(self):
        motor = self.motor()
        self.passar(motor, 2)
        self.segundos += 30
        motor.passo()
        self.assertEqual(len(motor.linha.periodos(DIA, FAIXA_PC)), 2)

    def test_o_salvamento_de_15_segundos_grava_a_linha_junto(self):
        self.passar(self.motor(), 15)
        dados = json.loads((self.pasta / "linha.json").read_text(encoding="utf-8"))
        self.assertEqual(dados["dias"][DIA]["pc"], [[S15H + 1, S15H + 15]])

    def test_salvar_grava_a_linha(self):
        motor = self.motor()
        self.passar(motor, 2)
        motor.salvar()
        novo = self.motor()
        self.assertEqual(novo.linha.periodos(DIA, FAIXA_PC), [(S15H + 1, S15H + 2)])

    def test_linha_corrompida_abre_vazia_com_aviso(self):
        (self.pasta / "linha.json").write_text("{ nao e json", encoding="utf-8")
        motor = self.motor()
        self.assertEqual(motor.linha.dias, {})
        self.assertTrue(any("linha do tempo" in m for m in motor.mensagens))

    def test_dias_com_mais_de_60_dias_sao_podados_ao_abrir(self):
        antigo = {"2026-09-01": {"pc": [[0, 5]]}, DIA: {"pc": [[0, 5]]}}
        (self.pasta / "linha.json").write_text(json.dumps({"dispositivo": "x", "dias": antigo}), encoding="utf-8")
        self.assertEqual(list(self.motor().linha.dias), [DIA])


class Preferencias(ComMotor):
    def test_dispositivo_vazio_vira_o_nome_do_computador_e_e_gravado(self):
        with mock.patch.dict(os.environ, {"COMPUTERNAME": "PC-TESTE"}):
            motor = self.motor()
        self.assertEqual((motor.config.dispositivo, motor.linha.dispositivo), ("PC-TESTE", "PC-TESTE"))
        dados = json.loads((self.pasta / "config.json").read_text(encoding="utf-8"))
        self.assertEqual(dados["dispositivo"], "PC-TESTE")

    def test_dispositivo_ja_gravado_nao_muda(self):
        with mock.patch.dict(os.environ, {"COMPUTERNAME": "PC-TESTE"}):
            self.motor()
        with mock.patch.dict(os.environ, {"COMPUTERNAME": "OUTRO"}):
            self.assertEqual(self.motor().config.dispositivo, "PC-TESTE")

    def test_definir_tema_grava_e_persiste(self):
        motor = self.motor()
        motor.definir_tema("escuro")
        self.assertEqual(self.motor().config.tema, "escuro")

    def test_tema_desconhecido_e_recusado(self):
        motor = self.motor()
        with self.assertRaises(ValueError):
            motor.definir_tema("roxo")
        self.assertEqual(motor.config.tema, "automatico")

    def test_definir_vidro_persiste(self):
        motor = self.motor()
        motor.definir_vidro(False)
        self.assertFalse(self.motor().config.vidro)

    def test_lembrar_janelinha_persiste_estado_e_posicao(self):
        motor = self.motor()
        motor.lembrar_janelinha(True, (120, 40))
        novo = self.motor().config
        self.assertEqual((novo.janelinha_recolhida, novo.janelinha_pos), (True, [120, 40]))
        motor.lembrar_janelinha(False, None)
        novo = self.motor().config
        self.assertEqual((novo.janelinha_recolhida, novo.janelinha_pos), (False, None))


if __name__ == "__main__":
    unittest.main()
