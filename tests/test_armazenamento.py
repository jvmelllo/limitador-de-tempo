import json
import tempfile
import unittest
from pathlib import Path

from limitador import programas
from limitador.armazenamento import carregar_config, carregar_estado, salvar_config, salvar_estado
from limitador.modelo import Config, Estado


class ComPasta(unittest.TestCase):
    def setUp(self):
        temporaria = tempfile.TemporaryDirectory()
        self.addCleanup(temporaria.cleanup)
        self.pasta = Path(temporaria.name) / "dados"


class Armazenamento(ComPasta):
    def test_primeira_execucao_ja_vem_com_o_lol(self):
        config, avisos = carregar_config(self.pasta)
        self.assertEqual([i.id for i in config.itens], ["lol"])
        self.assertEqual(config.itens[0].limite_min, 180)
        self.assertTrue(config.iniciar_com_windows)
        self.assertEqual(avisos, [])

    def test_ida_e_volta(self):
        config = Config([], iniciar_com_windows=False)
        programas.adicionar(config, "Discord.exe")
        salvar_config(self.pasta, config)
        salvar_estado(self.pasta, Estado("2026-12-04", {"discord.exe": 12.5}, {"discord.exe": [30]}))
        self.assertEqual(carregar_config(self.pasta), (config, []))
        estado, avisos = carregar_estado(self.pasta)
        self.assertEqual(estado.usado, {"discord.exe": 12.5})
        self.assertEqual(estado.avisos, {"discord.exe": [30]})
        self.assertEqual(avisos, [])

    def test_lista_vazia_continua_vazia(self):
        salvar_config(self.pasta, Config([]))
        self.assertEqual(carregar_config(self.pasta)[0].itens, [])

    def test_arquivo_corrompido_abre_com_padrao_e_guarda_copia(self):
        self.pasta.mkdir(parents=True)
        ruins = ["{pela metade", "[]", '{"itens": [{"id": "x"}]}', ""]
        for conteudo in ruins:
            with self.subTest(conteudo=conteudo):
                (self.pasta / "config.json").write_text(conteudo, encoding="utf-8")
                config, avisos = carregar_config(self.pasta)
                self.assertEqual([i.id for i in config.itens], ["lol"])
                self.assertEqual(len(avisos), 1)
                copia = self.pasta / "config.json.corrompido"
                self.assertEqual(copia.read_text(encoding="utf-8"), conteudo)

    def test_limite_invalido_no_arquivo_conta_como_corrompido(self):
        self.pasta.mkdir(parents=True)
        item = {"id": "a.exe", "nome": "a", "processos": ["a.exe"], "limite_min": 0}
        (self.pasta / "config.json").write_text(json.dumps({"itens": [item]}), encoding="utf-8")
        self.assertEqual(len(carregar_config(self.pasta)[1]), 1)

    def test_estado_corrompido_comeca_zerado(self):
        self.pasta.mkdir(parents=True)
        (self.pasta / "estado.json").write_bytes(b"\xff\x00lixo")
        estado, avisos = carregar_estado(self.pasta)
        self.assertEqual(estado, Estado())
        self.assertEqual(len(avisos), 1)


class ConfigNova(ComPasta):
    def escrever(self, dados):
        self.pasta.mkdir(parents=True)
        (self.pasta / "config.json").write_text(json.dumps(dados), encoding="utf-8")

    def test_config_antiga_carrega_com_os_padroes_novos(self):
        item = {"id": "a.exe", "nome": "a", "processos": ["a.exe"], "limite_min": 30}
        self.escrever({"itens": [item], "iniciar_com_windows": False})
        config, avisos = carregar_config(self.pasta)
        self.assertEqual(avisos, [])
        self.assertEqual(
            (config.tema, config.vidro, config.dispositivo, config.janelinha_recolhida, config.janelinha_pos),
            ("automatico", True, "", False, None),
        )

    def test_tema_invalido_volta_para_automatico_sem_dar_o_arquivo_por_perdido(self):
        self.escrever({"itens": [], "tema": "roxo"})
        config, avisos = carregar_config(self.pasta)
        self.assertEqual((config.tema, avisos), ("automatico", []))

    def test_ida_e_volta_dos_campos_novos(self):
        config = Config([], tema="escuro", vidro=False, dispositivo="PC-TESTE", janelinha_recolhida=True, janelinha_pos=[10, 20])
        salvar_config(self.pasta, config)
        self.assertEqual(carregar_config(self.pasta), (config, []))

    def test_posicao_da_janelinha_malformada_vira_none(self):
        for ruim in ([1], "x", [1, 2, 3], ["a", 2], 5):
            with self.subTest(ruim=ruim):
                if self.pasta.exists():
                    (self.pasta / "config.json").unlink()
                else:
                    self.pasta.mkdir(parents=True)
                (self.pasta / "config.json").write_text(
                    json.dumps({"itens": [], "janelinha_pos": ruim}), encoding="utf-8"
                )
                self.assertIsNone(carregar_config(self.pasta)[0].janelinha_pos)


class Programas(unittest.TestCase):
    def test_adiciona_a_partir_do_caminho(self):
        config = Config([])
        item = programas.adicionar(config, r"C:\Apps\Discord\Discord.exe")
        self.assertEqual((item.id, item.nome, item.processos), ("discord.exe", "Discord", ["Discord.exe"]))
        self.assertEqual(config.itens, [item])

    def test_recusa_repetido_mesmo_com_outra_caixa(self):
        config = Config([])
        programas.adicionar(config, "Discord.exe")
        with self.assertRaisesRegex(ValueError, "já está"):
            programas.adicionar(config, r"D:\x\DISCORD.EXE")
        self.assertEqual(len(config.itens), 1)

    def test_recusa_o_que_nao_e_exe(self):
        with self.assertRaises(ValueError):
            programas.adicionar(Config([]), r"C:\x\foto.png")

    def test_qualquer_executavel_do_lol_cria_o_item_completo(self):
        config = Config([])
        item = programas.adicionar(config, r"C:\Riot Games\League of Legends\LeagueClient.exe")
        self.assertEqual(item.id, "lol")
        self.assertEqual(item.processos, list(programas.PROCESSOS_LOL))
        with self.assertRaises(ValueError):
            programas.adicionar(config, "League of Legends.exe")

    def test_juntar_ao_mesmo_contador(self):
        config = Config([programas.item_lol()])
        item = programas.adicionar(config, "Steam.exe", destino_id="lol")
        self.assertEqual(item.id, "lol")
        self.assertIn("Steam.exe", item.processos)
        self.assertEqual(len(config.itens), 1)

    def test_juntar_o_lol_a_outro_contador_leva_todos_os_executaveis(self):
        config = Config([])
        programas.adicionar(config, "Steam.exe")
        item = programas.adicionar(config, "LeagueClientUx.exe", destino_id="steam.exe")
        self.assertEqual(item.processos, ["Steam.exe", *programas.PROCESSOS_LOL])

    def test_destino_inexistente(self):
        with self.assertRaises(ValueError):
            programas.adicionar(Config([]), "a.exe", destino_id="nada")

    def test_remover(self):
        config = Config([programas.item_lol()])
        programas.remover(config, "lol")
        self.assertEqual(config.itens, [])


if __name__ == "__main__":
    unittest.main()
