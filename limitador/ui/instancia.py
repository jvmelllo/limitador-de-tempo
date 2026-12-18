"""Instância única por soquete local: quem chega depois pede à primeira e sai.

O pedido é uma linha de texto (`painel`, `cronometro` ou `pc`). Qualquer outra coisa é ignorada: o soquete
só aceita o que a própria pessoa pode pedir pelos atalhos, nada de executar o que vier.
"""
from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from ..comandos import COMANDOS
TAMANHO_MAXIMO = 64  # bytes; um comando válido tem no máximo 11
ESPERA_DO_PEDIDO_MS = 500


class Servidor(QObject):
    """Escuta pedidos de outras execuções do programa. `pedido(comando)` só sai com comandos conhecidos."""

    pedido = Signal(str)

    def __init__(self, nome: str) -> None:
        super().__init__()
        self._nome = nome
        self._servidor: QLocalServer | None = None
        self._leituras: dict[QLocalSocket, bytearray] = {}

    def iniciar(self) -> bool:
        """True se este processo passou a atender o nome. False se outro processo vivo já atende."""
        if self._servidor is not None and self._servidor.isListening():
            return True
        if _alguem_atende(self._nome):
            return False
        QLocalServer.removeServer(self._nome)  # sobra de uma queda anterior (no Unix é um arquivo)
        servidor = QLocalServer(self)
        servidor.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)  # só este usuário
        servidor.newConnection.connect(self._nova_conexao)
        if not servidor.listen(self._nome):
            servidor.deleteLater()
            return False
        self._servidor = servidor
        return True

    def fechar(self) -> None:
        if self._servidor is not None:
            self._servidor.close()
            self._servidor.deleteLater()
            self._servidor = None
        for soquete in list(self._leituras):
            soquete.abort()
        self._leituras.clear()
        QLocalServer.removeServer(self._nome)

    # ---------- recebimento ----------

    def _nova_conexao(self) -> None:
        assert self._servidor is not None
        while self._servidor.hasPendingConnections():
            soquete = self._servidor.nextPendingConnection()
            if soquete is None:
                return
            self._leituras[soquete] = bytearray()
            soquete.readyRead.connect(lambda s=soquete: self._ler(s))
            soquete.disconnected.connect(lambda s=soquete: self._encerrar(s))

    def _ler(self, soquete: QLocalSocket) -> None:
        buffer = self._leituras.get(soquete)
        if buffer is None:
            return
        buffer += bytes(soquete.readAll().data())
        if len(buffer) > TAMANHO_MAXIMO:  # lixo ou ataque: larga a conexão sem repassar nada
            soquete.abort()
            return
        if b"\n" in buffer:
            linha, _, _resto = bytes(buffer).partition(b"\n")
            self._responder(soquete, linha)

    def _responder(self, soquete: QLocalSocket, linha: bytes) -> None:
        try:
            comando = linha.decode("utf-8").strip()
        except UnicodeDecodeError:
            comando = ""
        soquete.write(b"ok\n")  # quem pediu só precisa saber que alguém atendeu
        soquete.flush()
        soquete.disconnectFromServer()
        if comando in COMANDOS:
            self.pedido.emit(comando)

    def _encerrar(self, soquete: QLocalSocket) -> None:
        self._leituras.pop(soquete, None)
        soquete.deleteLater()


def _alguem_atende(nome: str, espera_ms: int = 150) -> bool:
    soquete = QLocalSocket()
    soquete.connectToServer(nome)
    atendeu = soquete.waitForConnected(espera_ms)
    soquete.abort()
    return atendeu


def enviar_pedido(nome: str, comando: str, espera_ms: int = ESPERA_DO_PEDIDO_MS) -> bool:
    """Pede à instância que está rodando. True se alguém atendeu (mesmo que ignore o comando)."""
    soquete = QLocalSocket()
    soquete.connectToServer(nome)
    if not soquete.waitForConnected(espera_ms):
        return False
    soquete.write(comando.replace("\n", " ").encode("utf-8") + b"\n")
    soquete.flush()
    soquete.waitForBytesWritten(espera_ms)
    soquete.waitForReadyRead(espera_ms)  # espera o "ok" para o servidor não perder o pedido ao sairmos
    soquete.abort()
    return True
