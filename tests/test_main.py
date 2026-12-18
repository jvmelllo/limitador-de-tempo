import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from limitador import app as modulo


class Linha(unittest.TestCase):
    def test_comando_pedido(self):
        casos = {
            (): "",
            ("--minimizado",): "",
            ("--mostrar", "pc"): "pc",
            ("--mostrar", "cronometro"): "cronometro",
            ("--mostrar=painel",): "painel",
            ("--minimizado", "--mostrar", "pc"): "pc",
            ("--mostrar", "apagar"): "",  # só os três comandos conhecidos
            ("--mostrar",): "",
            ("--mostrar=",): "",
        }
        for argv, esperado in casos.items():
            with self.subTest(argv=argv):
                self.assertEqual(modulo.comando_pedido(list(argv)), esperado)

    def test_qt_disponivel(self):
        with mock.patch.object(modulo.importlib, "import_module", return_value=object()):
            self.assertTrue(modulo.qt_disponivel())
        with mock.patch.object(modulo.importlib, "import_module", side_effect=ImportError("sem Qt")):
            self.assertFalse(modulo.qt_disponivel())


class Executar(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name)
        self.ordem: list[str] = []
        self.mensagens: list[tuple[str, str, bool]] = []
        self.respostas_do_pedido = [False]  # ninguém atende
        self.mutex_livre = True
        self.iniciou: list[tuple] = []
        self.dormiu = 0

        def pedido(nome, comando, *a, **k):
            self.ordem.append(f"pedido:{comando}")
            return self.respostas_do_pedido.pop(0) if len(self.respostas_do_pedido) > 1 else self.respostas_do_pedido[0]

        patches = [
            mock.patch.object(modulo, "qt_disponivel", lambda: self.com_qt),
            mock.patch.object(modulo, "enviar_pedido", pedido),
            mock.patch.object(modulo, "permitir_primeiro_plano", lambda: self.ordem.append("permitir")),
            mock.patch.object(modulo, "instancia_unica", lambda nome: self.mutex_livre),
            mock.patch.object(modulo, "_mensagem", lambda t, x, erro=False: self.mensagens.append((t, x, erro))),
            mock.patch.object(modulo, "_iniciar_qt", lambda *a: self.iniciou.append(a) or 0),
            mock.patch.object(modulo.time, "sleep", lambda s: setattr(self, "dormiu", self.dormiu + 1)),
        ]
        self.com_qt = True
        for p in patches:
            p.start()
            self.addCleanup(p.stop)

    def test_sem_pyside6_explica_como_instalar_e_nao_abre(self):
        self.com_qt = False
        self.assertEqual(modulo._executar(self.pasta, []), 1)
        self.assertEqual(len(self.mensagens), 1)
        self.assertIn("Instalar.bat", self.mensagens[0][1])
        self.assertTrue(self.mensagens[0][2])
        self.assertEqual(self.iniciou, [])

    def test_primeira_copia_abre_o_painel_por_padrao(self):
        self.assertEqual(modulo._executar(self.pasta, []), 0)
        self.assertEqual(self.iniciou, [(self.pasta, False, "painel")])

    def test_na_abertura_com_o_windows_nao_mostra_o_painel(self):
        modulo._executar(self.pasta, ["--minimizado"])
        self.assertEqual(self.iniciou, [(self.pasta, True, "")])

    def test_atalho_do_cronometro_pede_a_janelinha(self):
        modulo._executar(self.pasta, ["--mostrar", "pc"])
        self.assertEqual(self.iniciou, [(self.pasta, False, "pc")])

    def test_copia_ja_aberta_recebe_o_pedido_e_a_segunda_sai(self):
        self.respostas_do_pedido = [True]
        self.mutex_livre = False
        self.assertEqual(modulo._executar(self.pasta, ["--mostrar", "cronometro"]), 0)
        self.assertEqual(self.ordem, ["permitir", "pedido:cronometro"])  # libera o primeiro plano antes de pedir
        self.assertEqual(self.iniciou, [])
        self.assertEqual(self.mensagens, [])

    def test_sem_comando_a_segunda_copia_pede_o_painel(self):
        self.respostas_do_pedido = [True]
        self.mutex_livre = False
        modulo._executar(self.pasta, [])
        self.assertEqual(self.ordem, ["permitir", "pedido:painel"])

    def test_primeira_copia_ainda_subindo_e_esperada(self):
        self.respostas_do_pedido = [False, False, True]
        self.mutex_livre = False
        self.assertEqual(modulo._executar(self.pasta, []), 0)
        self.assertEqual(self.ordem.count("pedido:painel"), 3)
        self.assertEqual(self.dormiu, 2)
        self.assertEqual(self.iniciou, [])
        self.assertEqual(self.mensagens, [])

    def test_dono_do_mutex_que_nao_responde_pede_para_fechar_o_limitador_antigo(self):
        self.respostas_do_pedido = [False]
        self.mutex_livre = False
        self.assertEqual(modulo._executar(self.pasta, []), 0)
        self.assertEqual(self.dormiu, 2)
        self.assertEqual(len(self.mensagens), 1)
        self.assertIn("antigo", self.mensagens[0][1])
        self.assertEqual(self.iniciou, [])

    def test_a_copia_que_acabou_de_ganhar_o_mutex_na_segunda_tentativa_abre(self):
        valores = iter([False, True])
        with mock.patch.object(modulo, "instancia_unica", lambda nome: next(valores)):
            modulo._executar(self.pasta, [])
        self.assertEqual(self.dormiu, 1)
        self.assertEqual(self.iniciou, [(self.pasta, False, "painel")])

    def test_abertura_com_o_windows_e_outra_copia_rodando_sai_calada(self):
        self.mutex_livre = False
        self.assertEqual(modulo._executar(self.pasta, ["--minimizado"]), 0)
        self.assertEqual(self.mensagens, [])
        self.assertEqual(self.dormiu, 0)
        self.assertEqual(self.ordem, [])
        self.assertEqual(self.iniciou, [])


class Principal(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.appdata = Path(temporaria.name)
        ambiente = mock.patch.dict(os.environ, {"APPDATA": str(self.appdata)})
        ambiente.start()
        self.addCleanup(ambiente.stop)
        modulo._ultimo_erro = ""

    def test_main_usa_a_pasta_de_dados_e_devolve_o_resultado(self):
        with mock.patch.object(modulo, "_executar", return_value=0) as executar:
            self.assertEqual(modulo.main(["--minimizado"]), 0)
        executar.assert_called_once_with(self.appdata / "LimitadorDeTempo", ["--minimizado"])

    def test_erro_na_abertura_vai_para_o_log_e_para_a_tela(self):
        mensagens = []
        with mock.patch.object(modulo, "_executar", side_effect=RuntimeError("quebrou feio")), mock.patch.object(
            modulo, "_mensagem", lambda t, x, erro=False: mensagens.append((x, erro))
        ):
            self.assertEqual(modulo.main([]), 1)
        self.assertIn("quebrou feio", (self.appdata / "LimitadorDeTempo" / "erro.log").read_text(encoding="utf-8"))
        self.assertEqual(len(mensagens), 1)
        self.assertIn("quebrou feio", mensagens[0][0])
        self.assertIn("erro.log", mensagens[0][0])
        self.assertTrue(mensagens[0][1])


if __name__ == "__main__":
    unittest.main()
