import itertools
import os
import sys
import threading
import time
import unittest

from tests.ajuda_qt import esperar, qapp  # primeiro: pula tudo se não houver PySide6

from PySide6.QtCore import QTimer
from PySide6.QtNetwork import QLocalServer

from limitador.ui import instancia, rede

_contador = itertools.count()


def nome_unico() -> str:
    return f"limitador-teste-{os.getpid()}-{next(_contador)}"


class EmSegundoPlano(unittest.TestCase):
    def setUp(self):
        qapp()

    def test_funcao_roda_em_outra_thread_e_o_resultado_volta_na_principal(self):
        threads: dict[str, int] = {}
        resultados: list[int] = []

        def trabalho() -> int:
            threads["trabalho"] = threading.get_ident()
            return 42

        def terminou(valor: int) -> None:
            threads["retorno"] = threading.get_ident()
            resultados.append(valor)

        rede.em_segundo_plano(trabalho, terminou, lambda erro: self.fail(f"falhou: {erro!r}"))
        self.assertTrue(esperar(lambda: resultados))
        self.assertEqual(resultados, [42])
        self.assertNotEqual(threads["trabalho"], threading.get_ident())
        self.assertEqual(threads["retorno"], threading.get_ident())

    def test_excecao_chama_ao_falhar_com_a_mesma_excecao_e_nao_chama_ao_terminar(self):
        erro = RuntimeError("sem internet")
        falhas: list[BaseException] = []
        terminou: list[object] = []
        threads: list[int] = []

        def trabalho() -> int:
            raise erro

        def falhou(excecao: BaseException) -> None:
            threads.append(threading.get_ident())
            falhas.append(excecao)

        rede.em_segundo_plano(trabalho, terminou.append, falhou)
        self.assertTrue(esperar(lambda: falhas))
        esperar(lambda: False, 100)  # dá tempo de um ao_terminar indevido aparecer
        self.assertIs(falhas[0], erro)
        self.assertEqual(terminou, [])
        self.assertEqual(threads, [threading.get_ident()])

    def test_defeito_no_ao_terminar_nao_derruba_os_outros_pedidos(self):
        resultados: list[int] = []
        anotados: list[BaseException] = []
        original = rede.defeito_em_callback
        rede.defeito_em_callback = anotados.append
        self.addCleanup(setattr, rede, "defeito_em_callback", original)

        def estraga(_valor: int) -> None:
            raise ValueError("defeito do chamador")

        rede.em_segundo_plano(lambda: 1, estraga, lambda erro: None)
        rede.em_segundo_plano(lambda: 2, resultados.append, lambda erro: self.fail(repr(erro)))
        self.assertTrue(esperar(lambda: resultados))
        self.assertEqual(resultados, [2])
        self.assertEqual([str(e) for e in anotados], ["defeito do chamador"])  # anotado, não perdido

    def test_cem_chamadas_seguidas_nao_travam_a_interface(self):
        batidas: list[float] = []
        relogio = QTimer()
        relogio.setInterval(10)
        relogio.timeout.connect(lambda: batidas.append(time.monotonic()))
        relogio.start()
        terminadas: list[int] = []
        inicio = time.monotonic()
        for i in range(100):
            rede.em_segundo_plano(
                lambda i=i: (time.sleep(0.3) if i == 0 else None, i)[1],
                terminadas.append,
                lambda erro: self.fail(repr(erro)),
            )
        pedidas_em = time.monotonic() - inicio
        self.assertLess(pedidas_em, 0.25, "pedir as 100 chamadas não pode esperar por nenhuma delas")
        self.assertTrue(esperar(lambda: len(terminadas) == 100, 8000))
        relogio.stop()
        self.assertEqual(sorted(terminadas), list(range(100)))
        # enquanto a função de 300 ms dormia, o timer de 10 ms continuou disparando
        durante = [t for t in batidas if t - inicio < 0.3]
        self.assertGreaterEqual(len(durante), 10)

    def test_ao_falhar_com_excecao_que_nao_e_exception_tambem_chega(self):
        falhas: list[BaseException] = []

        def trabalho() -> None:
            raise KeyboardInterrupt()

        rede.em_segundo_plano(trabalho, lambda _v: None, falhas.append)
        self.assertTrue(esperar(lambda: falhas))
        self.assertIsInstance(falhas[0], KeyboardInterrupt)


class InstanciaUnica(unittest.TestCase):
    def setUp(self):
        qapp()
        self.nome = nome_unico()
        self.servidores: list[instancia.Servidor] = []

    def tearDown(self):
        for servidor in self.servidores:
            servidor.fechar()
        QLocalServer.removeServer(self.nome)

    def servidor(self) -> instancia.Servidor:
        servidor = instancia.Servidor(self.nome)
        self.servidores.append(servidor)
        return servidor

    def test_os_comandos_aceitos(self):
        self.assertEqual(instancia.COMANDOS, ("painel", "cronometro", "pc"))

    def test_pedido_chega_como_sinal(self):
        servidor = self.servidor()
        recebidos: list[str] = []
        servidor.pedido.connect(recebidos.append)
        self.assertTrue(servidor.iniciar())
        self.assertTrue(instancia.enviar_pedido(self.nome, "painel"))
        self.assertTrue(esperar(lambda: recebidos))
        self.assertEqual(recebidos, ["painel"])

    def test_cada_comando_valido_chega(self):
        servidor = self.servidor()
        recebidos: list[str] = []
        servidor.pedido.connect(recebidos.append)
        servidor.iniciar()
        for comando in instancia.COMANDOS:
            self.assertTrue(instancia.enviar_pedido(self.nome, comando))
        self.assertTrue(esperar(lambda: len(recebidos) == 3))
        self.assertEqual(sorted(recebidos), sorted(instancia.COMANDOS))

    def test_comando_fora_da_lista_e_ignorado(self):
        servidor = self.servidor()
        recebidos: list[str] = []
        servidor.pedido.connect(recebidos.append)
        servidor.iniciar()
        self.assertTrue(instancia.enviar_pedido(self.nome, "apagar tudo"))  # alguém atendeu...
        self.assertTrue(instancia.enviar_pedido(self.nome, ""))
        self.assertTrue(instancia.enviar_pedido(self.nome, "painel\ncronometro"))
        esperar(lambda: False, 300)
        self.assertEqual(recebidos, [])  # ...mas nada foi repassado ao aplicativo

    def test_lixo_enviado_ao_soquete_nao_derruba_o_servidor(self):
        from PySide6.QtNetwork import QLocalSocket

        servidor = self.servidor()
        recebidos: list[str] = []
        servidor.pedido.connect(recebidos.append)
        servidor.iniciar()
        soquete = QLocalSocket()
        soquete.connectToServer(self.nome)
        self.assertTrue(soquete.waitForConnected(500))
        soquete.write(b"\xff\xfe" * 5000)  # sem quebra de linha, muito maior que um comando
        soquete.flush()
        soquete.disconnectFromServer()
        esperar(lambda: False, 200)
        self.assertTrue(instancia.enviar_pedido(self.nome, "pc"))
        self.assertTrue(esperar(lambda: recebidos))
        self.assertEqual(recebidos, ["pc"])

    def test_sem_servidor_devolve_falso_rapido(self):
        inicio = time.monotonic()
        self.assertFalse(instancia.enviar_pedido(self.nome, "painel", espera_ms=300))
        self.assertLess(time.monotonic() - inicio, 0.3 + 0.2)

    def test_soquete_velho_de_queda_anterior_nao_impede_iniciar(self):
        # Uma instância que caiu sem limpar deixa o nome ocupado: o 1º servidor "morre" sem removeServer.
        velho = QLocalServer()
        self.assertTrue(velho.listen(self.nome))
        caminho = velho.fullServerName()
        velho.close()
        if sys.platform != "win32":  # no Unix o soquete é um arquivo, e o close() o apaga: recria como numa queda
            with open(caminho, "wb"):
                pass
            self.assertTrue(os.path.exists(caminho))
        servidor = self.servidor()
        self.assertTrue(servidor.iniciar())
        recebidos: list[str] = []
        servidor.pedido.connect(recebidos.append)
        self.assertTrue(instancia.enviar_pedido(self.nome, "cronometro"))
        self.assertTrue(esperar(lambda: recebidos))

    def test_iniciar_duas_vezes_o_mesmo_servidor_continua_verdadeiro(self):
        servidor = self.servidor()
        self.assertTrue(servidor.iniciar())
        self.assertTrue(servidor.iniciar())

    def test_segunda_instancia_com_a_primeira_viva_nao_assume_o_nome(self):
        primeiro = self.servidor()
        self.assertTrue(primeiro.iniciar())
        segundo = self.servidor()
        self.assertFalse(segundo.iniciar(), "com a primeira viva, quem chega depois só pede e sai")
        recebidos: list[str] = []
        primeiro.pedido.connect(recebidos.append)
        self.assertTrue(instancia.enviar_pedido(self.nome, "painel"))
        self.assertTrue(esperar(lambda: recebidos))

    def test_fechar_libera_o_nome(self):
        servidor = self.servidor()
        servidor.iniciar()
        servidor.fechar()
        self.assertFalse(instancia.enviar_pedido(self.nome, "painel", espera_ms=200))
        outro = self.servidor()
        self.assertTrue(outro.iniciar())


if __name__ == "__main__":
    unittest.main()
