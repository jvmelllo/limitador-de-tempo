import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from limitador.app import Motor
from limitador.contador import avancar
from limitador.modelo import Estado, Item
from limitador.periodos import FAIXA_PC, LinhaDoTempo
from cronometro.tempo import Sessao
from limitador.sincronia import Aparelho, detectar_drive, escrever_aparelho, ler_outros, nome_do_arquivo

AGORA = datetime(2026, 12, 18, 15, 0)
DIA = "2026-12-18"


class Deteccao(unittest.TestCase):
    def test_acha_meu_drive_numa_letra_de_unidade(self):
        existentes = {"G:\\Meu Drive"}
        achado = detectar_drive(lambda caminho: caminho in existentes, "C:\\Users\\ana")
        self.assertEqual(achado, "G:\\Meu Drive")

    def test_acha_my_drive_em_ingles_e_a_pasta_do_usuario(self):
        self.assertEqual(detectar_drive(lambda c: c == "H:\\My Drive", "C:\\Users\\ana"), "H:\\My Drive")
        self.assertEqual(
            detectar_drive(lambda c: c == "C:\\Users\\ana\\Google Drive", "C:\\Users\\ana"),
            "C:\\Users\\ana\\Google Drive",
        )

    def test_sem_drive_devolve_vazio(self):
        self.assertEqual(detectar_drive(lambda _c: False, "C:\\Users\\ana"), "")


class Arquivos(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.pasta = Path(t.name) / "Sync"

    def test_nome_do_arquivo_nao_leva_caracteres_perigosos(self):
        self.assertEqual(nome_do_arquivo("NOTE/BOOK:1"), "NOTE_BOOK_1.json")

    def test_escreve_e_le_o_arquivo_de_outro_aparelho(self):
        linha = LinhaDoTempo("notebook", {DIA: {FAIXA_PC: [[0, 600]]}})
        escrever_aparelho(self.pasta, "notebook", Estado(DIA, {"jogo.exe": 1200.0}), linha, AGORA)
        outros = ler_outros(self.pasta, "pc")
        self.assertEqual(len(outros), 1)
        o = outros[0]
        self.assertEqual((o.nome, o.dia, o.usado), ("notebook", DIA, {"jogo.exe": 1200.0}))
        self.assertEqual(o.linha.periodos(DIA, FAIXA_PC), [(0, 600)])
        self.assertEqual(o.atualizado_em, AGORA.isoformat(timespec="seconds"))

    def test_as_sessoes_do_cronometro_vao_junto_e_arquivo_antigo_sem_sessoes_continua_valendo(self):
        sessoes = [Sessao("Estudo", datetime(2026, 12, 18, 9, 30), 1800.0)]
        escrever_aparelho(self.pasta, "notebook", Estado(DIA, {}), LinhaDoTempo("notebook"), AGORA, sessoes)
        lido = ler_outros(self.pasta, "pc")[0]
        self.assertEqual([(x.atividade, x.inicio, x.segundos) for x in lido.sessoes], [("Estudo", datetime(2026, 12, 18, 9, 30), 1800.0)])
        caminho = self.pasta / "notebook.json"
        dados = json.loads(caminho.read_text(encoding="utf-8"))
        del dados["sessoes"]
        caminho.write_text(json.dumps(dados), encoding="utf-8")
        self.assertEqual(ler_outros(self.pasta, "pc")[0].sessoes, [])

    def test_nao_le_o_proprio_arquivo_nem_arquivo_quebrado_nem_outros_formatos(self):
        escrever_aparelho(self.pasta, "pc", Estado(DIA, {}), LinhaDoTempo("pc"), AGORA)
        (self.pasta / "quebrado.json").write_text("{nao é json", encoding="utf-8")
        (self.pasta / "estranho.json").write_text(json.dumps({"versao": 1, "dispositivo": 3}), encoding="utf-8")
        (self.pasta / "notas.txt").write_text("oi", encoding="utf-8")
        self.assertEqual(ler_outros(self.pasta, "pc"), [])

    def test_pasta_que_nao_existe_nao_tem_outros(self):
        self.assertEqual(ler_outros(self.pasta / "nada", "pc"), [])


class LinhaUnida(unittest.TestCase):
    def test_une_periodos_de_dois_aparelhos_sem_contar_duas_vezes(self):
        a = LinhaDoTempo("a", {DIA: {FAIXA_PC: [[0, 1000], [5000, 6000]]}})
        b = LinhaDoTempo("b", {DIA: {FAIXA_PC: [[800, 2000]]}, "2026-12-17": {FAIXA_PC: [[0, 60]]}})
        u = a.unir([b])
        self.assertEqual(u.periodos(DIA, FAIXA_PC), [(0, 2000), (5000, 6000)])
        self.assertEqual(u.total_seg(DIA, FAIXA_PC), 3000)
        self.assertEqual(u.periodos("2026-12-17", FAIXA_PC), [(0, 60)])
        self.assertEqual(a.periodos(DIA, FAIXA_PC), [(0, 1000), (5000, 6000)])  # o original não muda


class LimiteSomado(unittest.TestCase):
    def test_o_uso_de_outro_aparelho_entra_no_restante(self):
        item = Item("jogo.exe", "Jogo", ["jogo.exe"], 60)
        estado = Estado(DIA, {})
        r = avancar(estado, [item], {"jogo.exe"}, AGORA, 5, False, externo={"jogo.exe": 3500.0})
        s = r.situacoes[0]
        self.assertEqual(estado.usado["jogo.exe"], 5)  # só o deste aparelho é guardado
        self.assertEqual(s.usado_seg, 3505)
        self.assertEqual(s.restante_seg, 95)
        r = avancar(estado, [item], {"jogo.exe"}, AGORA, 10, False, externo={"jogo.exe": 3590.0})
        self.assertTrue(r.situacoes[0].esgotado)


def jogo(resultado):
    return next(s for s in resultado.situacoes if s.item.id == "jogo.exe")


class ComMotor(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.pasta = Path(t.name) / "dados"
        self.sync = Path(t.name) / "Drive" / "LimitadorDeTempo"
        self.seg = 0.0

        class Sistema:
            abertos = {"jogo.exe"}

            def processos(self):
                return set(self.abertos)

            def tela_bloqueada(self):
                return False

            def inicio_automatico(self, *_a):
                pass

        self.sistema = Sistema()

    def motor(self):
        return Motor(
            self.pasta, self.sistema,
            relogio=lambda: AGORA + timedelta(seconds=self.seg), monotonico=lambda: self.seg, comando="c",
        )

    def passar(self, motor, n):
        for _ in range(n):
            self.seg += 1
            saida = motor.passo()
        return saida

    def test_ligar_a_sincronia_grava_o_arquivo_deste_aparelho(self):
        m = self.motor()
        m.config.dispositivo = "pc"
        m.adicionar("C:\\x\\jogo.exe")
        m.definir_sync(str(self.sync))
        self.passar(m, 16)
        dados = json.loads((self.sync / "pc.json").read_text(encoding="utf-8"))
        self.assertEqual(dados["dispositivo"], "pc")
        self.assertEqual(dados["usado"]["jogo.exe"], 15)  # gravado no ciclo de 15 s

    def test_uso_do_notebook_somado_e_desligar_para_de_somar(self):
        m = self.motor()
        m.config.dispositivo = "pc"
        m.adicionar("C:\\x\\jogo.exe")
        m.mudar_limite("jogo.exe", 60)
        escrever_aparelho(self.sync, "notebook", Estado(DIA, {"jogo.exe": 3000.0}), LinhaDoTempo("notebook"), AGORA)
        m.definir_sync(str(self.sync))
        resultado, _ = self.passar(m, 1)
        self.assertEqual(jogo(resultado).usado_seg, 3001)
        self.assertEqual([o.nome for o in m.outros], ["notebook"])
        m.definir_sync("")
        resultado, _ = self.passar(m, 1)
        self.assertEqual(jogo(resultado).usado_seg, 2)
        self.assertEqual(m.outros, [])

    def test_uso_de_outro_dia_nao_conta(self):
        m = self.motor()
        m.adicionar("C:\\x\\jogo.exe")
        escrever_aparelho(self.sync, "notebook", Estado("2026-12-17", {"jogo.exe": 9999.0}), LinhaDoTempo("n"), AGORA)
        m.definir_sync(str(self.sync))
        resultado, _ = self.passar(m, 1)
        self.assertEqual(jogo(resultado).usado_seg, 1)

    def test_pasta_que_nao_da_para_gravar_nao_derruba_o_motor(self):
        m = self.motor()
        (self.sync.parent).mkdir(parents=True)
        self.sync.write_text("sou um arquivo, não uma pasta", encoding="utf-8")
        m.definir_sync(str(self.sync))
        self.passar(m, 16)
        self.assertTrue(m.sync_erro)

    def test_configuracao_lembra_a_pasta(self):
        m = self.motor()
        m.definir_sync(str(self.sync))
        self.assertEqual(self.motor().config.pasta_sync, str(self.sync))


if __name__ == "__main__":
    unittest.main()
