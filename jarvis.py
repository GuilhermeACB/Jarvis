# JARVIS - fase 3: janela própria (Windows 10)
# Instalar: py -3.12 -m pip install SpeechRecognition PyAudio pywin32
# Rodar:    py -3.12 jarvis.py

import ast
import base64
import audioop
import collections
import ctypes
import datetime
import email
import concurrent.futures
import difflib
import hashlib
import html
import json
import math
import os
import queue
import random
import re
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
import socket
import ssl
import threading
import time
import tkinter as tk
import tkinter.font
import types
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
import winreg
import winsound
import zipfile
import xml.etree.ElementTree
from email.header import decode_header, make_header
from email.utils import parseaddr, parsedate_to_datetime

try:
    import pywintypes
    import speech_recognition as sr
    import win32api
    import win32con
    import win32cred
    import win32gui
    import win32job
    import win32process
except ImportError as erro:
    print(f"Falta instalar uma biblioteca: {erro.name}")
    print("Rode: py -3.12 -m pip install SpeechRecognition PyAudio pywin32")
    input("Pressione Enter para sair...")
    raise SystemExit(1)

PASTA = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [PASTA]
sys.dont_write_bytecode = True
try:
    import voz as servico_de_voz
except ImportError:
    servico_de_voz = None  # o Jarvis continua funcionando, só que por escrito
try:
    import dicionario
except ImportError:
    dicionario = None  # sem ele, as gírias vão direto para a IA

# Jeitos diferentes de dizer a mesma coisa, para não soar repetitivo
VARIACOES = {
    "Sim, senhor?": ("Sim, senhor?", "Pois não?", "Às suas ordens.", "Estou ouvindo."),
    "Às ordens, senhor.": ("Às ordens, senhor.", "Disponha.", "Sempre que precisar."),
    "Certo.": ("Certo.", "Certamente.", "Pois não.", "Feito."),
    "Anotado, senhor.": ("Anotado, senhor.", "Está na sua lista.", "Devidamente anotado."),
    "Ainda não sei fazer isso.": ("Ainda não sei fazer isso.", "Receio que isso ainda esteja fora do meu alcance."),
    "Até logo, senhor.": ("Até logo, senhor.", "Encerrando os sistemas. Até breve.", "Até a próxima, senhor."),
}
SAUDACOES = {"Bom dia": "Bom dia. Estou à sua disposição.", "Boa tarde": "Boa tarde. Estou à sua disposição.",
             "Boa noite": "Boa noite. Estou à sua disposição."}
ARQUIVO_TRATAMENTO = os.path.join(PASTA, "tratamento.txt")  # como o usuário quer ser chamado; só neste computador


def ler_tratamento():
    try:
        with open(ARQUIVO_TRATAMENTO, encoding="utf-8-sig") as arquivo:
            return arquivo.read().strip()[:40] or "parceiro"
    except (OSError, UnicodeDecodeError):
        return "parceiro"


def ler_jeito():
    """"amigo", o de sempre, ou "formal", se o usuário pedir."""
    try:
        with open(os.path.join(PASTA, "ajustes.json"), encoding="utf-8") as arquivo:
            return json.load(arquivo).get("jeito", "amigo")
    except (OSError, ValueError, AttributeError):
        return "amigo"


tratamento = ler_tratamento()
ajuste_do_jeito = ler_jeito()


def com_tratamento(frase):
    """Troca o "senhor" das frases do próprio Jarvis pelo jeito que o usuário escolheu."""
    return re.sub(r"\b[Ss]enhor\b", lambda achado: tratamento[:1].upper() + tratamento[1:] if achado[0][0] == "S" else tratamento, frase)


# ---------- Jeito de amigo ----------
# As falas do código são neutras; aqui elas ganham o jeito de falar. "{t}" é como o usuário quer ser chamado.
AMIGO = {
    "Bom dia. Estou à sua disposição.": ("Bom dia, {t}! Bora?", "Fala, {t}! Bom dia.", "E aí, {t}, dormiu bem?"),
    "Boa tarde. Estou à sua disposição.": ("Fala, {t}! Qual é a boa?", "E aí, {t}, tranquilo? Cheguei.", "Opa, {t}! Tô na área."),
    "Boa noite. Estou à sua disposição.": ("Fala, {t}! Qual é a boa?", "E aí, {t}, tranquilo? Cheguei.", "Opa, {t}! Tô na área."),
    "Sim, senhor?": ("Fala, {t}!", "Diz aí, {t}.", "Qual foi, {t}?", "Manda.", "Tô aqui, fala tu."),
    "Às ordens, senhor.": ("É nóis, {t}!", "Que nada, {t}.", "Tamo junto, porra!", "Tá me devendo uma, hein."),
    "Certo.": ("Fechou.", "Tá na mão, {t}.", "Beleza.", "Feito."),
    "Anotado, senhor.": ("Anotado, {t}!", "Tá na lista, {t}.", "Anotei aqui."),
    "Ainda não sei fazer isso.": ("Aí tu me fode, essa eu ainda não aprendi.", "Essa eu não sei fazer ainda, {t}.", "Foi mal, {t}, isso aí eu não sei."),
    "Até logo, senhor.": ("Falou, {t}!", "Valeu, {t}, vou nessa.", "Fui! Até mais."),
    "Qual música, senhor?": ("Qual música, {t}?", "Bora! Qual som?", "Qual vai ser, {t}?"),
    "Qual playlist, senhor?": ("Qual playlist, {t}?", "Bora! Qual playlist?"),
    "Estes são alguns comandos, senhor.": ("Saca só o que eu sei fazer.", "Olha aí o que dá pra pedir, {t}."),
    "Para que horas?": ("Pra que horas, {t}?", "Beleza, que horas?"),
    "Alarme desligado.": ("Desliguei. Bora levantar, {t}!", "Pronto, desliguei. Levanta, preguiçoso!"),
    "Volume ajustado.": ("Mexi no volume.", "Volume ajustado, {t}."),
    "Nenhum e-mail novo.": ("Nada de e-mail novo, {t}.", "Caixa limpa, {t}."),
    "Sua lista está vazia.": ("Lista vazia. Vida boa do caralho, hein?", "Nada na lista, {t}."),
    "Você não tem lembretes.": ("Nada marcado, {t}.", "Não tem nenhum lembrete, {t}."),
    "Não encontrei essa tarefa.": ("Não achei essa tarefa, {t}.",),
    "Pesquisa interrompida.": ("Beleza, parei.", "Parei a pesquisa, {t}."),
    "Nenhuma pesquisa em andamento.": ("Não tô pesquisando nada agora.",),
    "Assunto encerrado. Podemos começar de novo.": ("Fechou, bora pra outra.", "Beleza, esquece isso. Manda a próxima."),
    "Conversa encerrada. Quando precisar, é só me chamar.": ("Fechou, {t}. Qualquer coisa, chama.", "Valeu, {t}! Tô por aqui."),
    "Voz definida. Estou à sua disposição.": ("Voz nova! Curtiu, {t}?",),
    "Ficarei em silêncio, apenas por escrito.": ("Beleza, fico quieto. Só escrevo.",),
    "Voz ativada. É bom poder falar novamente.": ("Voltei a falar, porra! Tava com saudade.",),
    "Assim está melhor?": ("E aí, ficou melhor assim?",),
    "Não encontrei essa música.": ("Não achei essa música, {t}.", "Que música é essa, {t}? Não achei."),
    "Não encontrei essa playlist.": ("Não achei essa playlist, {t}.",),
    "Não encontrei essa playlist na sua conta.": ("Não achei essa playlist na tua conta, {t}.",),
    "Não encontrei esse e-mail.": ("Não achei esse e-mail, {t}.",),
    "Não encontrei essa cidade.": ("Não achei essa cidade, {t}.",),
    "A música já está tocando.": ("Ué, já tá tocando, {t}!", "Já tá tocando, tá surdo?"),
    "A música já está pausada.": ("Já tá pausada, {t}.",),
    "Não há música tocando no Spotify.": ("Não tem nada tocando no Spotify.",),
    "Não vi nenhuma música tocando no Spotify.": ("Não vi nada tocando no Spotify, {t}.",),
    "Abra o Spotify neste computador e peça de novo.": ("Abre o Spotify aí no PC e pede de novo, {t}.",),
    "Não consegui tocar no Spotify.": ("O Spotify tá de sacanagem, não tocou.", "Foi mal, o Spotify não quis tocar essa merda."),
    "Olhando a sua tela.": ("Deixa eu ver tua tela.", "Peraí, {t}, tô olhando a tua tela."),
    "Posso olhar a sua tela?": ("Posso dar uma olhada na tua tela?",),
    "Certo, não vou olhar.": ("Tranquilo, não vou olhar.",),
    "Certo, deixei aberto.": ("Beleza, deixei aberto.",),
    "Certo, não apaguei nada.": ("Tranquilo, não apaguei nada.",),
    "Certo, deixei como estava.": ("Beleza, deixei como tava.",),
    "Não tenho isso guardado.": ("Isso eu não tenho guardado, {t}.",),
    "Não tenho nada guardado sobre você.": ("Não tenho nada guardado sobre você ainda.",),
    "Não entendi o que guardar. Diga em uma frase curta.": ("Não entendi, {t}. Fala numa frase curta.",),
    "Isso eu prefiro não guardar. Senhas, documentos e dados de banco não devem ficar comigo.":
        ("Isso aí é melhor eu não guardar, {t}. Senha, documento e dado de banco, deixa fora daqui.",),
    "O microfone está desligado.": ("O microfone tá desligado, {t}.",),
    "Ainda não disse nada para repetir.": ("Ainda não falei nada pra repetir.",),
    "Bloqueando a tela.": ("Tela bloqueada, {t}.", "Bloqueando a tela."),
    "Desligando. Até logo.": ("Desligando. Falou, {t}!",),
    "Reiniciando. Até já.": ("Reiniciando. Já volto, {t}!",),
    "Suspendendo. Até logo.": ("Botando o PC pra dormir. Vai descansar também, {t}!",),
}
# Falas com nome, hora ou número no meio: só muda o começo ou o fim, nunca o dado
AMIGO_COMECO = tuple((re.compile(padrao), jeitos) for padrao, jeitos in (
    (r"^Certo[.,] (?=\S)", ("Fechou, {t}! ", "Tá na mão! ", "Beleza! ")),
    (r"^Pronto[.,] (?=\S)", ("Feito, {t}! ", "Tá na mão! ", "Prontinho! ")),
    (r"^Abrindo (?=\S)", ("Bora! Abrindo ", "É pra já, {t}! Abrindo ", "Abrindo ")),
    (r"^Fechando (?=\S)", ("Fechando ", "Beleza, fechando ")),
    (r"^Ligando o modo (?=\S)", ("Bora! Modo ", "Aí sim, {t}! Modo ")),
    (r"^Tocando (?=\S)", ("Solta o som! Tocando ", "Essa é foda! Tocando ", "Boa escolha, {t}! Tocando ")),
    (r"^Não encontrei (?=\S)", ("Não achei ", "Foi mal, {t}, não achei ")),
    (r"^Não consegui (?=\S)", ("Foi mal, não consegui ", "Ih, {t}, não consegui ")),
    (r"^Falta configurar (?=\S)", ("Ó, {t}, falta configurar ",)),
    (r"^Vou lembrar: ", ("Fechou, vou lembrar: ", "Guardei aqui: ")),
    (r"^Salvei nas suas curtidas: ", ("Essa é foda pra caralho! Salvei nas suas curtidas: ", "Boa! Salvei nas suas curtidas: ")),
    (r"^Concluída: ", ("Aí sim, {t}! Concluída: ", "Boa, menos uma! Concluída: ")),
    (r"^Como quiser, ", ("Fechou, ", "Beleza, ")),
    (r"^Você tem (?=\S)", ("Ó, você tem ", "Você tem ")),
    (r"^Posso (?=\S)", ("Posso ", "Ó, posso "))))
# Com estas palavras a fala é séria: sem gracinha no meio
AMIGO_SERIO = re.compile(r"à força|apagar|Atenção")


def jeito_de_amigo():
    return ajuste_do_jeito != "formal"


def no_jeito(texto):
    """Passa uma fala do próprio Jarvis para o jeito de amigo."""
    if texto in AMIGO:
        return random.choice(AMIGO[texto]).format(t=tratamento)
    if AMIGO_SERIO.search(texto):
        return texto
    for padrao, jeitos in AMIGO_COMECO:
        if padrao.match(texto):
            comeco, resto = random.choice(jeitos).replace("{t}", tratamento), texto[padrao.match(texto).end():]
            return comeco + (resto[:1].upper() + resto[1:] if comeco.rstrip().endswith(("!", ".")) else resto)
    return texto


# Estas frases não mudam: são geradas uma vez e guardadas, para responder na hora.
# Só elas: textos com dados seus (e-mails, tarefas) nunca ficam guardados.
FRASES_FIXAS = frozenset((
    "Sem microfone. Digite os comandos.", "Alarme desligado.", "Para que horas?", "Qual música, senhor?", "Qual playlist, senhor?", "Volume ajustado.", "Estes são alguns comandos, senhor.",
    "Abrindo o WhatsApp", "Abrindo o navegador", "Abrindo o YouTube", "Abrindo o Google", "Abrindo o bloco de notas",
    "Abrindo a calculadora", "Nenhum e-mail novo.", "Sua lista está vazia.", "Você não tem lembretes.",
    "Não encontrei essa tarefa.", "Pesquisa interrompida.", "Assunto encerrado. Podemos começar de novo.",
    "Conversa encerrada. Quando precisar, é só me chamar.", *SAUDACOES.values(),
    *(frase for lista in VARIACOES.values() for frase in lista)))
locutor = servico_de_voz.Locutor(lambda texto: print(texto), FRASES_FIXAS | {com_tratamento(frase) for frase in FRASES_FIXAS}
                                   | {frase.format(t=tratamento) for jeitos in AMIGO.values() for frase in jeitos}) if servico_de_voz else None


def saudacao():
    hora = time.localtime().tm_hour
    return SAUDACOES["Bom dia" if 5 <= hora < 12 else "Boa tarde" if 12 <= hora < 18 else "Boa noite"]


def variar(texto):
    return random.choice(VARIACOES.get(texto, (texto,)))


ARQUIVO_MENSAGENS = os.path.join(PASTA, "mensagens.txt")  # os últimos pedidos e respostas; só neste computador


def registrar(quem, texto):
    """Guarda a conversa da tela, para dar para conferir depois o que foi pedido e o que ele fez. Nada particular entra aqui."""
    try:
        linhas = []
        if os.path.exists(ARQUIVO_MENSAGENS):
            with open(ARQUIVO_MENSAGENS, encoding="utf-8", errors="ignore") as arquivo:
                linhas = arquivo.read().splitlines()
        linhas.append(f"{datetime.datetime.now():%d/%m %H:%M} {quem}: {' '.join(str(texto).split())[:300]}")
        with open(ARQUIVO_MENSAGENS, "w", encoding="utf-8") as arquivo:
            arquivo.write("\n".join(linhas[-400:]) + "\n")
    except OSError:
        pass


def falar_neural(texto, tom="normal", pessoal=False, ao_comecar=None):
    """Fala e espera terminar. Devolve False se não houver como falar; o texto já está na tela."""
    return bool(locutor) and locutor.falar(texto, tom, pessoal=pessoal, ao_comecar=ao_comecar)


def mostrar_barra(estado, dados=None):
    """Mostra algo na barra do topo da tela. A janela troca esta função ao abrir."""


def falar(texto, na_barra=True, escrever=True, tom="normal", pessoal=False, de_fora=False):
    """Mostra o texto na hora e fala ao mesmo tempo. "de_fora": e-mail ou notícia, que fica como foi escrito."""
    if de_fora:
        pass
    elif jeito_de_amigo():
        texto = no_jeito(texto)
    else:
        texto = variar(texto)
    if not jeito_de_amigo() and texto in FRASES_FIXAS:  # só nas frases dele: e-mails e notícias ficam como foram escritos
        texto = com_tratamento(texto)
    if escrever:
        print(f"JARVIS: {texto}")
    if not pessoal and not de_fora:
        registrar("Jarvis", texto)
    if na_barra:
        mostrar_barra("fala", texto)
    if pelo_celular():
        celular.responder()  # vai por escrito para o celular; o PC não fala
        return
    falar_neural(texto, tom, pessoal)


# ---------- Som dos outros programas ----------
ARQUIVO_SOM = os.path.join(PASTA, "som.json")  # volumes a devolver, mesmo se o Jarvis fechar no meio
ABAIXAR_PARA = 0.2      # fica com 20% do volume que estava
tecla_chamou = threading.Event()  # Ctrl + Alt + J


class Com:
    """Um objeto do Windows, chamado pelo número da função. Evita instalar mais uma biblioteca."""
    def __init__(self, ponteiro):
        self.ponteiro = ponteiro

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.chamar(2)  # Release

    def chamar(self, numero, *dados, tipos=None):
        tabela = ctypes.cast(self.ponteiro, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        tipos = tipos or [type(item) if isinstance(item, ctypes._SimpleCData) else ctypes.c_void_p for item in dados]
        return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *tipos)(tabela[numero])(self.ponteiro, *dados)

    def pegar(self, numero, *dados):
        """Chama uma função que devolve outro objeto no último parâmetro."""
        saida = ctypes.c_void_p()
        if self.chamar(numero, *dados, ctypes.byref(saida)) != 0 or not saida.value:
            raise OSError("som indisponível")
        return Com(saida)

    def como(self, codigo):
        return self.pegar(0, guid(codigo))


def guid(codigo):
    return ctypes.create_string_buffer(uuid.UUID(codigo).bytes_le, 16)


def sessoes_de_som(usar):
    """Chama usar(identificação, tocando agora, controle do volume) para cada programa com som, menos o Jarvis."""
    ctypes.windll.ole32.CoInitializeEx(None, 0)
    saida = ctypes.c_void_p()
    if ctypes.windll.ole32.CoCreateInstance(guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 1,
                                            guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), ctypes.byref(saida)) != 0:
        return
    with Com(saida) as lista, lista.pegar(3, ctypes.c_int(0), ctypes.c_uint(1)) as aparelhos:
        quantos = ctypes.c_uint()
        aparelhos.chamar(3, ctypes.byref(quantos))
        for i in range(quantos.value):  # caixa de som, fone...
            try:
                with aparelhos.pegar(4, ctypes.c_uint(i)) as aparelho, \
                        aparelho.pegar(3, guid("77AA99A0-1BD6-484F-8BC7-2C654C9A9B6F"), ctypes.c_uint(1), None) as gerente, \
                        gerente.pegar(5) as sessoes:
                    total = ctypes.c_int()
                    sessoes.chamar(3, ctypes.byref(total))
                    for n in range(total.value):
                        with sessoes.pegar(4, ctypes.c_int(n)) as sessao, \
                                sessao.como("bfb7ff88-7239-4fc9-8fa2-07c950be9c6d") as controle, \
                                sessao.como("87CE5498-68D6-44E5-9215-6DA47EF883D8") as volume:
                            processo, estado, nome = ctypes.c_uint(), ctypes.c_int(), ctypes.c_void_p()
                            controle.chamar(14, ctypes.byref(processo))
                            controle.chamar(3, ctypes.byref(estado))
                            if processo.value in (0, os.getpid()) or controle.chamar(12, ctypes.byref(nome)) != 0:
                                continue
                            identificacao = ctypes.wstring_at(nome.value)
                            ctypes.windll.ole32.CoTaskMemFree(nome)
                            usar(identificacao, estado.value == 1, volume)
            except OSError:
                continue


def volume_de(controle):
    valor = ctypes.c_float()
    controle.chamar(4, ctypes.byref(valor))
    return valor.value


def por_volume(controle, valor):
    controle.chamar(3, ctypes.c_float(valor), None, tipos=[ctypes.c_float, ctypes.c_void_p])


class Som:
    """Abaixa os outros programas enquanto o Jarvis escuta e responde; depois devolve o volume de cada um."""
    def __init__(self):
        self.trava, self.baixos, self.desde, self.tentou = threading.RLock(), {}, 0, 0
        try:
            with open(ARQUIVO_SOM, encoding="utf-8") as arquivo:  # o Jarvis fechou com o som baixo
                self.baixos = {nome: (float(de), float(para)) for nome, (de, para) in json.load(arquivo).items()}
        except (OSError, ValueError, TypeError, AttributeError):
            pass
        self.abaixado = bool(self.baixos)

    def guardar(self):
        try:
            if self.baixos:
                with open(ARQUIVO_SOM, "w", encoding="utf-8") as arquivo:
                    json.dump(self.baixos, arquivo)
            elif os.path.exists(ARQUIVO_SOM):
                os.remove(ARQUIVO_SOM)
        except OSError:
            pass

    def abaixar(self):
        """Devolve True se abaixou alguma coisa agora."""
        with self.trava:
            self.desde, feitos = time.time(), []
            vistos = set()  # o mesmo programa pode ter mais de um som aberto: o segundo acompanha o primeiro

            def ver(nome, tocando, controle):
                agora = volume_de(controle)
                if not tocando or agora < 0.25:  # já está baixo: abaixar de novo iria sumindo com o som
                    return
                if nome in vistos:
                    por_volume(controle, self.baixos[nome][1])
                    return
                vistos.add(nome)
                if nome in self.baixos and abs(agora - self.baixos[nome][1]) < 0.02:
                    return  # este já está baixo
                self.baixos[nome] = agora, agora * ABAIXAR_PARA
                feitos.append((nome, controle))
                self.guardar()  # antes de mexer: se o Jarvis fechar agora, dá para devolver
                por_volume(controle, agora * ABAIXAR_PARA)
            try:
                sessoes_de_som(ver)
            except Exception as erro:
                print(f"(Não consegui abaixar o som: {erro})")
            self.abaixado = self.abaixado or bool(feitos)
            return bool(feitos)

    def ajustar(self, nome, controle, conta):
        """Muda o volume a pedido. Se estiver abaixado para escutar, o novo valor vale quando o som voltar."""
        with self.trava:
            atual = volume_de(controle)
            baixo = nome in self.baixos and abs(atual - self.baixos[nome][1]) < 0.02
            novo = conta(self.baixos[nome][0] if baixo else atual)
            if baixo:
                agora = min(novo, self.baixos[nome][1])
                self.baixos[nome] = novo, agora
                self.guardar()
                por_volume(controle, agora)
            else:
                self.baixos.pop(nome, None)
                por_volume(controle, novo)
            return novo

    def devolver(self):
        """Devolve True se acabou de devolver. Programa que fechou com o som baixo é devolvido quando reabrir."""
        with self.trava:
            if not self.baixos or (not self.abaixado and time.time() - self.tentou < 5):
                return False
            self.tentou, feitos = time.time(), set()

            def ver(nome, tocando, controle):
                if nome in self.baixos:
                    de, para = self.baixos[nome]
                    if abs(volume_de(controle) - para) < 0.02:  # se a pessoa mexeu no volume, vale o dela
                        por_volume(controle, de)
                    feitos.add(nome)
            try:
                sessoes_de_som(ver)
            except Exception:
                return False
            for nome in feitos:
                del self.baixos[nome]
            self.guardar()
            voltou, self.abaixado = self.abaixado, False
            return voltou


som = Som()


def microfone_padrao():
    """Nome do microfone que o Windows está usando agora, ou None se não houver ou não der para saber."""
    try:
        numero, opcoes = ctypes.c_uint32(0xFFFFFFFF), ctypes.c_uint32()
        winmm = ctypes.windll.winmm
        # 0x2015 = pergunta qual é o aparelho preferido; 0xFFFFFFFF = o padrão do Windows
        if winmm.waveInMessage(ctypes.c_void_p(0xFFFFFFFF), 0x2015, ctypes.byref(numero), ctypes.byref(opcoes)):
            return None
        dados = ctypes.create_string_buffer(80)  # WAVEINCAPSW: o nome começa no byte 8 e tem 32 letras
        if numero.value == 0xFFFFFFFF or winmm.waveInGetDevCapsW(ctypes.c_void_p(numero.value), dados, 80):
            return None
        return dados.raw[8:72].decode("utf-16-le", "ignore").split("\0")[0] or None
    except (AttributeError, OSError):
        return None


class Escuta:
    """Grava o microfone sem parar, para nada se perder enquanto a frase anterior é reconhecida.
    Com "gravar" devolvendo False (microfone desligado ou Jarvis falando), o som é jogado fora."""
    GUARDAR = 12    # segundos, no máximo, esperando para serem ouvidos
    COMECO = 0.5    # segundos devolvidos quando a escuta recomeça, para não cortar a primeira sílaba
    MUDO = 4        # segundos sem chegar som nenhum, nem silêncio: o aparelho foi desconectado
    atual = None    # a escuta ligada agora, para a onda de voz da barra

    def __init__(self, microfone, gravar):
        self.original, self.gravar = microfone.stream, gravar
        self.bloco, self.largura = microfone.CHUNK, microfone.SAMPLE_WIDTH
        por_segundo = microfone.SAMPLE_RATE / microfone.CHUNK
        self.fila = collections.deque(maxlen=int(self.GUARDAR * por_segundo))
        self.lidos = collections.deque(maxlen=int(self.COMECO * por_segundo))
        self.niveis = collections.deque(maxlen=int(8 * por_segundo))  # volume dos últimos 8 segundos
        self.aviso, self.aberta, self.erro, self.ceder = threading.Condition(), True, None, None
        self.ultimo = 0, 0.0  # volume do último pedaço de som e quando ele chegou
        Escuta.atual = self
        self.aparelho, self.conferido = microfone_padrao(), time.monotonic()
        self.tarefa = threading.Thread(target=self.capturar, daemon=True)
        self.tarefa.start()

    def capturar(self):
        try:
            while self.aberta:
                self.esperar_som()
                if not self.aberta:
                    break
                som = self.original.read(self.bloco)
                with self.aviso:
                    if self.gravar():
                        self.fila.append(som)
                        self.niveis.append(audioop.rms(som, self.largura))
                        self.ultimo = self.niveis[-1], time.monotonic()
                    else:
                        self.fila.clear()
                        self.lidos.clear()
                    self.aviso.notify_all()
        except Exception as erro:
            with self.aviso:
                self.erro = erro
                self.aviso.notify_all()

    def esperar_som(self):
        """Só lê quando já há som: se o fone desconecta, a leitura direta fica presa para sempre, sem dar erro."""
        desde = time.monotonic()
        while self.aberta:
            prontos = self.original.pyaudio_stream.get_read_available()
            if prontos < 0:
                raise OSError("o microfone foi desconectado")
            if prontos >= self.bloco:
                return
            if time.monotonic() - desde > self.MUDO:
                raise OSError("o microfone parou de mandar som")
            time.sleep(0.01)

    def caiu(self):
        """O microfone parou, ou o Windows passou a usar outro?"""
        if self.erro:
            return True
        if time.monotonic() - self.conferido < 3:
            return False
        self.conferido, atual = time.monotonic(), microfone_padrao()
        return bool(atual and atual != self.aparelho)

    def read(self, tamanho):
        with self.aviso:
            while not self.fila:
                if self.ceder and self.ceder():
                    raise sr.WaitTimeoutError("há resposta pronta")
                if self.erro:
                    raise sr.WaitTimeoutError("o microfone parou de responder")  # quem chamou religa: ver caiu()
                self.aviso.wait(0.1)
                if not self.gravar():
                    raise sr.WaitTimeoutError("microfone desligado")
            if self.ceder and self.ceder():
                raise sr.WaitTimeoutError("há resposta pronta")
            self.lidos.append(self.fila.popleft())
            return self.lidos[-1]

    def esquecer(self):
        """Joga fora o que foi gravado até agora, como o eco do fim da fala do Jarvis."""
        with self.aviso:
            self.fila.clear()
            self.lidos.clear()

    def abaixou(self):
        """A música baixou: o volume ao redor é outro. Guarda o de antes para quando ela voltar."""
        with self.aviso:
            self.niveis_altos = list(self.niveis)
            self.niveis.clear()

    def voltou(self):
        with self.aviso:
            if getattr(self, "niveis_altos", None):
                self.niveis.clear()
                self.niveis.extend(self.niveis_altos)
                self.niveis_altos = None

    def devolver(self):
        """Nada foi dito ainda: o finzinho do que já foi lido volta para a próxima escuta."""
        with self.aviso:
            self.fila.extendleft(reversed(self.lidos))
            self.lidos.clear()

    def limite(self):
        """Volume a partir do qual é fala: um pouco acima do ruído de fundo, sem ser puxado pela própria voz."""
        with self.aviso:
            niveis = sorted(self.niveis)
        return max(45, niveis[len(niveis) // 4] * 1.9) if len(niveis) > 10 else None

    def forca(self):
        """Força da voz agora, de 0 (só o ruído do lugar) a 1, para a animação."""
        volume, quando = self.ultimo
        if not self.aberta or time.monotonic() - quando > 0.25:
            return 0.0
        vezes = volume / (self.limite() or 300)
        return min(1.0, 0.25 + math.log(vezes) / 3) if vezes > 1 else 0.0

    def close(self):
        self.aberta = False
        self.tarefa.join(2)
        self.original.close()


def abrir_microfone(reconhecedor, gravar):
    """Liga o microfone padrão do Windows. Dá OSError se não houver nenhum."""
    microfone = sr.Microphone()
    microfone.__enter__()
    if not microfone.stream:  # a biblioteca não avisa quando não consegue abrir
        raise OSError("não consegui abrir o microfone")
    preparar_escuta(reconhecedor, microfone, gravar)
    return microfone


def fechar_microfone(microfone):
    """Fecha sem reclamar: um aparelho desconectado costuma dar erro ao fechar."""
    try:
        microfone.__exit__(None, None, None)
    except Exception:
        pass


def preparar_escuta(reconhecedor, microfone, gravar):
    microfone.stream = Escuta(microfone, gravar)
    reconhecedor.operation_timeout = 8


class Palpite:
    """Um pedaço de fala sendo reconhecido pelo Google em segundo plano."""
    def __init__(self, reconhecedor, microfone, pedacos):
        self.texto, self.versoes, self.sem_rede = "", [], False
        som = sr.AudioData(b"".join(pedacos), microfone.SAMPLE_RATE, microfone.SAMPLE_WIDTH)
        self.tarefa = threading.Thread(target=self.reconhecer, args=(reconhecedor, som), daemon=True)
        self.tarefa.start()

    def reconhecer(self, reconhecedor, som):
        try:
            achado = reconhecedor.recognize_google(som, language="pt-BR", show_all=True)
        except sr.UnknownValueError:
            return
        except (sr.RequestError, OSError):
            self.sem_rede = True
            return
        # O Google manda várias versões; se alguma delas ouviu o nome do Jarvis, é essa que vale
        versoes = [item.get("transcript", "") for item in achado.get("alternative", [])] if achado else []
        self.versoes = [item for item in versoes if item]
        self.texto = next((item for item in versoes if re.search(NOME, item.lower())), None) or next(
            (item for item in versoes[:3] if achar_nome(item)), versoes[0] if versoes else "")

    def pronto(self):
        return not self.tarefa.is_alive()


def aquecer():
    """O usuário está falando com o Jarvis: deixa prontas a ligação da voz e a pesquisa."""
    if locutor:
        locutor.aquecer()
    if pesquisador:
        pesquisador.aquecer()


def ditar(texto):
    """Mostra na janela o que está sendo falado agora."""
    if pesquisador:
        pesquisador.janela.fila_tela.put({"ditado": texto})


ouvidas = {"frase": "", "outras": []}  # a última frase falada e as outras versões dela


def achar_nome(texto, so_com_pedido=False):
    """Onde está o nome do Jarvis na frase. O microfone costuma escrever "Charles" ou "chaves" no lugar: no começo da frase, é ele.
    "so_com_pedido": o nome sozinho pode ser a resposta de uma pergunta (uma música chamada "Chaves")."""
    achado = re.search(NOME, texto.lower())
    if achado:
        return achado
    achado = NOME_TROCADO.match(texto.lower())
    return None if achado and (so_com_pedido or aguardando_musica) and achado.end() == len(texto) else achado


def depois_do_nome(texto, so_com_pedido=False):
    achado = achar_nome(texto, so_com_pedido)
    return texto[achado.end():].strip() if achado else None


PAUSA = 0.85         # segundos de silêncio que encerram a frase
PAUSA_PALPITE = 0.3  # com este silêncio já manda reconhecer; se a pessoa continuar, o palpite é descartado


def ouvir(reconhecedor, microfone, espera=5, ceder=None, atento=False):
    """Escuta uma frase, mostrando o texto enquanto ela é falada, e devolve em minúsculas ('' se não entender).
    "atento": o nome já foi dito, então tudo que vier é pedido. Com "conversa", o nome, se vier, continua na frase."""
    escuta, bloco = microfone.stream, microfone.CHUNK / microfone.SAMPLE_RATE
    escuta.ceder = ceder
    limite = escuta.limite() or reconhecedor.energy_threshold
    alto = lambda som: audioop.rms(som, microfone.SAMPLE_WIDTH) > limite
    antes, passou = collections.deque(maxlen=int(0.5 / bloco) + 1), 0
    try:
        while True:
            antes.append(escuta.read(microfone.CHUNK))
            passou += bloco
            if alto(antes[-1]):
                break
            if passou > espera:
                raise sr.WaitTimeoutError
    except sr.WaitTimeoutError:
        escuta.devolver()
        return ""
    escuta.lidos.clear()
    pedacos, chamado, mostrado = list(antes), atento, False
    falando, quieto, total, ultimo, parciais, parcial, final = bloco, 0, 0, 0, 0, None, None
    if atento:
        aquecer()
    try:
        while total < (15 if chamado else 8):
            pedacos.append(escuta.read(microfone.CHUNK))
            total += bloco
            if alto(pedacos[-1]):
                falando, quieto, final = falando + bloco, 0, None
            else:
                quieto += bloco
            if quieto >= PAUSA:
                break
            if quieto >= PAUSA_PALPITE and not final and falando >= 0.2:
                final = Palpite(reconhecedor, microfone, pedacos)
            if parcial and parcial.pronto():
                texto, parcial = parcial.texto, None
                resto = depois_do_nome(texto, bool(atento))
                if resto is not None or (atento and texto):
                    if not chamado or not mostrado:
                        aquecer()
                        if som.abaixar():
                            escuta.abaixou()
                        escuta.ceder = None  # está falando com o Jarvis: a resposta anterior espera
                    chamado = mostrado = True
                    ditar(arrumar(resto if resto is not None else texto).rstrip("?"))
                    mostrar_barra("ouvindo", resto if resto is not None else texto)
            # Sem o nome nas primeiras tentativas, é conversa dos outros: para de perguntar ao Google até a frase acabar
            if not parcial and not quieto and total - ultimo >= 0.6 and (chamado or parciais < 3):
                parcial, ultimo, parciais = Palpite(reconhecedor, microfone, pedacos), total, parciais + 1
    except sr.WaitTimeoutError:
        ditar("")
        return ""
    if falando < 0.2:
        return ""  # só um estalo
    final = final or Palpite(reconhecedor, microfone, pedacos)
    final.tarefa.join(12)
    if mostrado:
        ditar("")
    if final.sem_rede:
        print("Sem acesso ao reconhecimento de voz. Verifique a internet.")
    texto, resto = final.texto, depois_do_nome(final.texto, bool(atento))
    if not texto:
        if mostrado:
            mostrar_barra("fim")
        return ""
    if resto is None and not atento:
        if mostrado:
            mostrar_barra("fim")
        print(f"Você: {texto}")
        return texto.lower()
    certo = arrumar(texto if resto is None else resto)
    outras = []
    for versao in final.versoes:  # o que mais o microfone pode ter ouvido: a IA escolhe a que faz sentido
        depois = depois_do_nome(versao, bool(atento))
        outra = arrumar(versao if depois is None else depois).lower().rstrip("?")
        if outra and outra != certo.lower().rstrip("?") and outra not in outras:
            outras.append(outra)
    ouvidas["frase"], ouvidas["outras"] = certo.lower().rstrip("?").strip(), outras[:4]
    print(f"Você: {certo or 'Jarvis'}")
    return (("jarvis " if resto is not None and atento is not True else "") + certo.lower().rstrip("?")).strip()


# ---------- Conversa contínua ----------
CONVERSA = 12  # segundos ouvindo sem precisar do nome, depois de cada resposta
CONVERSA_INICIAL = 30  # depois do "boa noite" de quando abre: tempo para o primeiro pedido, sem precisar do nome
# Depois destes pedidos o som é da música ou do vídeo, e não do usuário
SEM_CONVERSA = (r"\b(?:to(?:c|qu)\w*|coloc\w+|coloque|bot(?:a|ar|e)|músicas?|play ?lists?|spotify|youtube|paus\w+|des ?paus\w+|continu\w+|volt\w+|retom\w+|solt\w+|play|som|"
                r"próxima|pula|pular)\b")
GENTILEZA = r"(?:(?:não|é|ok|está|certo|muito|beleza|então|tudo|bem|bom|ah|perfeito|legal|por enquanto|era|jarvis)[, ]+)*"
AGRADECER = re.compile(GENTILEZA + r"(?:obrigad[oa]|valeu|(?:é )?só isso|mais nada|nada não)"
                       r"(?:[, ]+(?:por enquanto|jarvis|mesmo|senhor|obrigad[oa]|valeu|por hoje|tchau|pela ajuda|é só isso|só isso))*")
# Sem o nome, estas palavras só encerram a conversa; desligar o Jarvis exige chamá-lo
ENCERRAR = re.compile(GENTILEZA + r"(?:tchau|até (?:logo|mais|já|amanhã)|sair|desligar?|encerrar?|(?:pode )?parar?|chega|silêncio|"
                      r"quieto|cala a boca|deixa(?: pra| para)?(?: lá)?|nada|pode descansar)(?:[, ]+(?:jarvis|obrigad[oa]|tchau))*")
DIA = (r"(?:(?:para |no |na |o )?(?:hoje|amanhã|depois de amanhã|(?:segunda|terça|quarta|quinta|sexta)(?:[- ]feira)?|sábado|domingo|"
       r"fim de semana|semana que vem))")


def completar(comando, anterior):
    """Junta uma continuação curta ao pedido anterior: depois do clima, "e amanhã" quer dizer o clima de amanhã."""
    if re.fullmatch(r"(?:pode |então )?continu(?:a|ar|e)(?: falando| explicando)?|(?:fala|conta|diga) mais", comando):
        return "me explica mais sobre isso"
    if re.search(PEDIDO_CLIMA, anterior):
        achado = re.fullmatch(rf"(?:(?:e|mas|então) )?(?:({DIA})|(?:em|no|na|lá em) ([^\W\d][\w ]{{2,40}}))", comando)
        if achado and achado[1]:
            lugar = lugar_do_clima(anterior)
            return f"previsão do tempo {achado[1]}" + (f" em {lugar}" if lugar else "")
        if achado:
            return f"previsão do tempo em {achado[2]}"
    return comando


def eco(frase):
    """O microfone ouviu o fim da fala do próprio Jarvis?"""
    if not (locutor and locutor.ultima):
        return False
    so_palavras = lambda texto: " ".join(re.findall(r"\w+", texto.lower()))
    dito, fim = so_palavras(frase), so_palavras(locutor.ultima[0]).split()[-15:]
    return len(dito.split()) >= 2 and f" {dito} " in f" {' '.join(fim)} "


# ---------- Correção do que foi falado ----------
INTERROGATIVA = (r"(?:quem|qual|quais|quant[oa]s?|quando|onde|aonde|como|por ?qu[eê]|o qu[eê]|(?:a |de )?que (?:horas?|dia)|"
                 r"(?:será que )?vai (?:chover|fazer|estar))\b")
# Aqui as palavras são do usuário (nome de música, tarefa, lembrete): nada é mexido
AO_PE_DA_LETRA = r"(?:(?:a )?nota|anot\w+|adicion\w+|toca\w*|coloca\w*|põe|bota|(?:me )?lembr\w+|conclu\w+|risc\w+)\b"


# O que o microfone já escreveu errado no histórico. Só entra o que não existe como fala normal
OUVIDO_ERRADO = ((r"\b(?:(?:racing|rock) league|(?:rock[ei]t?|roquete?) (?:league|ligue?|lig|leag))\b", "Rocket League"), (r"\b(?:felipe|filipe|flipe?|flippe?) (?:reset|resete|recete)\b", "flip reset"),
                 (r"\b(?:stim|estim|istim)\b", "Steam"), (r"\bspot ?fi(?:y|ne)?\b", "Spotify"))


def arrumar(texto):
    """Tira hesitações, repetições e palavras ditas sem querer, sem mexer no sentido."""
    certo = " ".join(texto.split()).strip(" ,.?")
    for errado, novo in OUVIDO_ERRADO:
        certo = re.sub(errado, novo, certo, flags=re.I)
    if not re.match(AO_PE_DA_LETRA, certo, re.I):
        troca = lambda padrao, novo: re.sub(padrao, novo, certo, flags=re.I).strip()
        certo = troca(r"\b(?:ã+h*n*|a+hn|hã+n?|hu+m+|hm+|é{2,}|u+h+|e+h+)\b[, ]*", "")
        certo = troca(r"^(?:(?:não|é|então|aí|ó|tipo|assim|bom|olha)[, ]+)+(?=" + INTERROGATIVA + ")", "")
        certo = troca(r"\b([^\W\d]+)(?: \1\b)+", r"\1")
        certo = troca(r"[, ]+(?:né|viu|entendeu|sabe)$", "")
        if re.match(INTERROGATIVA, certo, re.I):  # "que horas são não"; mas "vai chover ou não" e "por que não" ficam
            certo = troca(r"(?<!\bou)(?<!\bque)(?<!\bquê)(?<!\bainda) não$", "")
        certo = troca(r"\b(taxa (?:básica )?)(?:circo|c[ée]lica?|seli[qk]?|selique|s[ée]lica|cíclica)\b", r"\1Selic")
        for errado, novo in (("tá", "está"), ("tô", "estou"), ("cê", "você"), ("pra", "para"),
                             ("menas", "menos"), ("seje", "seja"), ("esteje", "esteja"), ("pobrema", "problema")):
            certo = troca(rf"\b{errado}\b", novo)
        certo = certo or " ".join(texto.split())
    pergunta = "?" if re.match(INTERROGATIVA, certo, re.I) else ""
    return certo[:1].upper() + certo[1:] + pergunta if certo else ""


# O nome, e os jeitos como o reconhecimento costuma escrevê-lo. Os pedaços só valem no começo da frase
NOME = r"(?:\b(?:(?:d|t)?j[aá]r?vis|j[aá]rvix|jarvi|jarv[eê]s|jarvas|jarbas|j[aá]r? vis|garvis|[cs]h[aá]rvis|[jg][eé]rvis|harvis)\b|^(?:jar|vis)\b)[,]?\s*"
# Nomes e palavras de verdade que o microfone escreve no lugar de "Jarvis": só valem no começo da frase, e não quando é a pessoa famosa ou as chaves mesmo
NOME_TROCADO = re.compile(r"(?:(?:fala(?: comigo| aí)?|ô|ou|oi|ei|opa|olá|e aí|aí|escuta|acorda|bom dia|boa tarde|boa noite|porra|caralho|cara|mano|pô|então)[, ]+)*"
                          r"(?:charles|charlis|charlies?|charlys?|chaves|ch[aá]vez|travis|davis|elvis)\b"
                          r"(?! (?:brown|chaplin|darwin|xavier|leclerc|bukowski|bronson|manson|dickens|babbage|oliveira|scott|presley|costello|"
                          r"d[aeo]s?|é|era|foi|são|está|tá|estava|disse|falou|morreu|e|ou|que|n[ao]|com|em|para|pra)\b)[,.!]?\s*")


ARQUIVO_EMAIL = os.path.join(PASTA, "email.txt")


def abrir_app(protocolo, site):
    """Abre o aplicativo instalado; se não houver, abre o site."""
    try:
        os.startfile(protocolo)
    except OSError:
        webbrowser.open(site)


def decodificar(valor):
    try:
        return str(make_header(decode_header(valor or "")))
    except (LookupError, ValueError):
        return "texto ilegível"


emails_vistos = []      # os últimos que ele falou, na ordem: {"uid", "nome", "origem", "assunto"}
emails_quando = 0       # quando falou
email_lido = None       # o último que ele leu inteiro
ORDEM = {"primeir": 1, "segund": 2, "terceir": 3, "quart": 4, "quint": 5, "sext": 6, "sétim": 7, "oitav": 8, "non": 9, "décim": 10}
EMAIL = r"\b(?:e-?mails?|imeio|imeil|gmail)\b"


def abrir_caixa(mexer=False):
    """Entra no Gmail. Sem "mexer", nada muda na caixa: nem marca como lido."""
    import imaplib
    with open(ARQUIVO_EMAIL, encoding="utf-8-sig") as arquivo:
        linhas = [linha.strip() for linha in arquivo if linha.strip()]
    caixa = imaplib.IMAP4_SSL("imap.gmail.com", timeout=20)
    try:
        caixa.login(linhas[0], linhas[1].replace(" ", ""))
        if caixa.select("INBOX", readonly=not mexer)[0] != "OK":
            raise OSError("caixa de entrada indisponível")
    except Exception:
        caixa.shutdown()
        raise
    return caixa


def procurar_emails(caixa, filtro):
    """Os números (UID) dos e-mails, do mais novo para o mais antigo."""
    _, dados = caixa.uid("SEARCH", None, filtro)
    return [numero.decode() for numero in reversed((dados[0] or b"").split())]


def cabecalhos(caixa, numeros):
    if not numeros:
        return []
    _, partes = caixa.uid("FETCH", ",".join(numeros), "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
    achados = {}
    for parte in partes:
        uid = re.search(rb"UID (\d+)", parte[0]) if isinstance(parte, tuple) else None
        if uid:
            mensagem = email.message_from_bytes(parte[1])
            nome, origem = parseaddr(decodificar(mensagem.get("From", "")))
            if not origem:
                nome, origem = parseaddr(mensagem.get("From", ""))
                nome = decodificar(nome)
            achados[uid[1].decode()] = {"uid": uid[1].decode(), "nome": nome or origem, "origem": origem,
                                        "assunto": " ".join(decodificar(mensagem.get("Subject")).split()) or "sem assunto"}
    return [achados[numero] for numero in numeros if numero in achados]


def html_para_texto(codigo):
    codigo = re.sub(r"(?is)<(style|script|head|title)\b.*?</\1\s*>|<!--.*?-->", " ", codigo)
    codigo = re.sub(r"(?i)<(?:br|/p|/div|/tr|/li|/h\d)\b[^>]*>", "\n", codigo)
    return html.unescape(re.sub(r"(?s)<[^>]*>", " ", codigo))


def texto_do_email(mensagem):
    """O que a pessoa escreveu, sem links, sem a conversa anterior e sem enfeites."""
    simples, rico = "", ""
    for parte in mensagem.walk():
        if parte.is_multipart() or parte.get_content_disposition() == "attachment" or parte.get_content_type() not in ("text/plain", "text/html"):
            continue
        conteudo = parte.get_payload(decode=True) or b""
        try:
            conteudo = conteudo.decode(parte.get_content_charset() or "utf-8", "replace")
        except LookupError:
            conteudo = conteudo.decode("utf-8", "replace")
        if parte.get_content_type() == "text/plain":
            simples = simples or conteudo
        else:
            rico = rico or html_para_texto(conteudo)
    for texto in (simples, rico):
        texto = "".join(c for c in texto if unicodedata.category(c) not in ("Cf", "Co", "Cn") and c != "\u034f")
        texto = re.split(r"(?m)^\s*(?:Em .{5,120}escreveu:|On .{5,120}wrote:|-{3,} ?(?:Original|Mensagem|Forwarded).*|De: .+@.+)\s*$", texto)[0]
        texto = "\n".join(linha for linha in texto.splitlines() if not linha.lstrip().startswith(">"))
        texto = re.sub(r"\[(?:image|cid|imagem)[^\]]*\]|[<(\[]?https?://\S+|www\.\S+", " ", texto)
        linhas = [" ".join(linha.split()) for linha in texto.splitlines()]
        texto = "\n".join(linha for linha in linhas if re.search(r"\w", linha))
        if len(re.findall(r"\w+", texto)) >= 3:
            return texto
    return ""


def ler_emails():
    """Fala remetente e assunto dos e-mails não lidos do Gmail, sem marcá-los como lidos."""
    global emails_vistos, emails_quando
    if not os.path.exists(ARQUIVO_EMAIL):
        falar("Falta configurar o e-mail. Vou abrir o Gmail.")
        webbrowser.open("https://mail.google.com")
        return
    try:
        with abrir_caixa() as caixa:
            numeros = procurar_emails(caixa, "UNSEEN")
            lista = cabecalhos(caixa, numeros[:3])
        if not lista:
            falar("Nenhum e-mail novo.")
            return
        emails_vistos = lista
        falar(f"E-mails não lidos: {len(numeros)}. " + ("Os mais recentes são:" if len(lista) > 1 else "É este:"))
        for i, item in enumerate(lista, 1):
            falar(f"{f'{i}, de' if len(lista) > 1 else 'De'} {item['nome']}: {item['assunto']}", pessoal=True)
        falar("Para ouvir um deles, diga: lê o primeiro." if len(lista) > 1 else "Para ouvir, diga: lê o e-mail.")
        emails_quando = time.time()
    except Exception as erro:
        print(f"Erro no e-mail: {erro}")
        falar("Não consegui acessar o e-mail.")


def numero_falado(texto):
    """"segundo", "2º", "número 2" -> 2"""
    achado = re.fullmatch(r"(?:número |numero )?(?:(\d{1,2})[ºª°]?|(\w+))", texto)
    if not achado:
        return 0
    if achado[1]:
        return int(achado[1])
    return next((numero for comeco, numero in ORDEM.items() if re.fullmatch(comeco + "[oa]", achado[2])), QUANTIDADES.get(achado[2], 0))


def escolher_email(caixa, qual):
    """O e-mail pedido: pela ordem, pelo remetente ou pelo assunto. None se não achar."""
    recentes = emails_vistos if time.time() - emails_quando < 300 else []
    if re.fullmatch(r"(?:último|mais (?:recente|novo)|último recebido)", qual):
        return next(iter(cabecalhos(caixa, procurar_emails(caixa, "ALL")[:1])), None)
    if numero := numero_falado(qual):
        lista = recentes or cabecalhos(caixa, (procurar_emails(caixa, "UNSEEN") or procurar_emails(caixa, "ALL"))[:10])
        return lista[numero - 1] if numero <= len(lista) else None
    so_assunto = re.match(r"(?:sobre|com (?:o )?assunto|que (?:fala|diz|é)|falando|do assunto|a respeito)\b(?: (?:sobre|de|do|da|o|a))*", qual)
    alvo = qual[so_assunto.end():] if so_assunto else re.sub(r"^(?:(?:que|o|a|do|da|de|dos|das|veio|chegou|mandou|enviou|me|último) )+", "", qual)
    alvo = re.sub(r"(?: (?:me )?(?:mandou|enviou|escreveu))$", "", alvo)
    palavras = {palavra for palavra in sem_enfeite(alvo).split() if palavra not in ("o", "a", "de", "do", "da", "e", "dos", "das", "sobre")}
    if not palavras:
        return None

    def combina(texto):
        texto = sem_enfeite(texto)
        return all(palavra in texto.split() or (len(palavra) > 3 and palavra in texto.replace(" ", "")) for palavra in palavras)
    lista = recentes + [item for item in cabecalhos(caixa, procurar_emails(caixa, "ALL")[:200]) if item not in recentes]
    for campo in (("assunto",) if so_assunto else ("nome", "origem", "assunto")):
        if achado := next((item for item in lista if combina(item[campo])), None):
            return achado
    if not so_assunto:  # o microfone pode ter entendido o nome um pouco diferente
        parecido = lambda item: max([difflib.SequenceMatcher(None, sem_enfeite(alvo), parte).ratio()
                                     for parte in [sem_enfeite(item["nome"]), *sem_enfeite(item["nome"]).split()]] or [0])
        melhor = max(lista, key=parecido, default=None)
        if melhor and len(alvo) > 3 and parecido(melhor) >= 0.7:
            return melhor
    for onde in ("subject",) if so_assunto else ("from", "subject"):  # os antigos: quem procura é o Gmail
        caixa.literal = f"{onde}:({sem_enfeite(alvo)})".encode()
        _, dados = caixa.uid("SEARCH", "CHARSET", "UTF-8", "X-GM-RAW")
        if numeros := (dados[0] or b"").split():
            return next(iter(cabecalhos(caixa, [numeros[-1].decode()])), None)
    return None


def ler_email_inteiro(caixa, item):
    global email_lido
    _, partes = caixa.uid("FETCH", item["uid"], "(BODY.PEEK[]<0.400000>)")
    dados = next((parte[1] for parte in partes if isinstance(parte, tuple)), None)
    if not dados:
        falar("Não consegui abrir esse e-mail.")
        return
    texto, email_lido = texto_do_email(email.message_from_bytes(dados)), item
    falar(f"De {item['nome']}: {item['assunto']}.", pessoal=True)
    if not texto:
        falar("Esse e-mail só tem imagens ou anexos.")
        return
    corrido = " ".join(linha if re.search(r"[.!?:;,]$", linha) else linha + "." for linha in texto.splitlines())
    if len(corrido) <= 900:
        falar(corrido, pessoal=True, de_fora=True)
        return
    print(texto[:6000])
    corte = max(corrido.rfind(fim, 300, 800) for fim in (". ", "! ", "? "))
    falar(corrido[:corte + 1 if corte > 0 else 800], escrever=False, pessoal=True, de_fora=True)
    falar("O e-mail continua. O texto está na janela.")


def marcar_como_lidos(numeros):
    try:
        with abrir_caixa(mexer=True) as caixa:
            for i in range(0, len(numeros), 500):  # em partes, para não passar do limite do Gmail
                if caixa.uid("STORE", ",".join(numeros[i:i + 500]), "+FLAGS.SILENT", r"(\Seen)")[0] != "OK":
                    raise OSError("o Gmail recusou")
        falar("Pronto. Marquei como lido." if len(numeros) == 1 else f"Pronto. Marquei {len(numeros)} e-mails como lidos.")
    except Exception as erro:
        print(f"Erro no e-mail: {erro}")
        falar("Não consegui marcar todos como lidos." if len(numeros) > 1 else "Não consegui marcar como lido.")


SOBRA_DE_EMAIL = r"(?:[, ]+(?:por favor|agora|aí|(?:pra|para) mim|jarvis|inteiro|completo|todo))+$"


def qual_email(texto):
    """Tira "o meu e-mail novo do" e deixa só o que diz qual é."""
    texto = re.sub(EMAIL + r"|\b(?:não lidos?|novos?|nov[oa] que chegou|mensagem)\b", " ", texto)
    texto = re.sub(SOBRA_DE_EMAIL, "", " ".join(texto.split()))
    return re.sub(r"^(?:(?:o|a|os|as|meu|meus|esse|este|esses|um|no|número|numero|ness[ae]|dess[ae]) ?\b)+", "", texto.strip(" .,!?")).strip()


def comando_de_email(comando):
    """Ler o e-mail pedido e marcar como lido. Devolve False se não for com ele."""
    global esperando_sim
    comando = " ".join(comando.split()).strip(" .,!?")
    lendo = LER_EMAIL.match(comando)
    marcando = MARCAR_LIDO.fullmatch(comando)
    fala_de_email, acabou_de_ouvir = re.search(EMAIL, comando), time.time() - max(emails_quando, 0) < 120
    if marcando:
        qual = qual_email(marcando["qual"])
        todos = re.search(r"\b(?:tod[oa]s?|tudo|e-?mails)\b", marcando["qual"]) and not re.search(r"\b(?:do|da|de|sobre) \w", qual)
    elif not lendo or re.search(ANOTAR, comando):
        return False
    else:
        qual, todos = qual_email(lendo["qual"]), False
        if not fala_de_email:  # "lê o segundo", "o do Nubank": só logo depois de ouvir a lista
            if not acabou_de_ouvir or not (numero_falado(qual) or re.match(r"(?:último|do|da|de|sobre)\b", qual)):
                return False
        elif not qual and re.search(r"\be-?mails\b", comando):
            return False  # "lê meus e-mails": a lista de sempre
    if not os.path.exists(ARQUIVO_EMAIL):
        ler_emails()
        return True
    try:
        if todos:
            with abrir_caixa() as caixa:
                numeros = procurar_emails(caixa, "UNSEEN")
            if not numeros:
                falar("Nenhum e-mail novo.")
                return True
            falar(f"{'São' if len(numeros) > 1 else 'É só'} {len(numeros)} não lido{'s' if len(numeros) > 1 else ''} na caixa de entrada. Posso marcar como lido{'s' if len(numeros) > 1 else ''}?")
            esperando_sim = "marcar os e-mails", numeros, time.time() + 30
            return True
        if marcando and not qual:
            item = email_lido
            if not item:
                falar("Qual deles? Diga, por exemplo: marca o primeiro como lido.")
                return True
        else:
            with abrir_caixa() as caixa:
                if qual:
                    item = escolher_email(caixa, qual)
                elif acabou_de_ouvir and len(emails_vistos) == 1:
                    item = emails_vistos[0]
                else:
                    novos = procurar_emails(caixa, "UNSEEN")
                    item = cabecalhos(caixa, novos)[0] if len(novos) == 1 else None
                if item and not marcando:
                    ler_email_inteiro(caixa, item)
            if not item and not qual:
                ler_emails()  # há mais de um: fala quais são
                return True
        if not item:
            falar("Não encontrei esse e-mail.")
        elif marcando:
            marcar_como_lidos([item["uid"]])
    except Exception as erro:
        print(f"Erro no e-mail: {erro}")
        falar("Não consegui acessar o e-mail.")
    return True


def tocar_musica(nome):
    """Abre no YouTube o primeiro vídeo encontrado para o nome pedido."""
    busca = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(nome)
    try:
        pedido = urllib.request.Request(busca, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(pedido, timeout=10) as resposta:
            pagina = resposta.read().decode("utf-8", errors="ignore")
        video = re.search(r'"videoRenderer":\{"videoId":"([\w-]{11})"', pagina)
    except OSError:
        video = None
    if video:
        webbrowser.open("https://www.youtube.com/watch?v=" + video.group(1))
    else:
        webbrowser.open(busca)


# ---------- Spotify (precisa de conta Premium) ----------
ARQUIVO_ID = os.path.join(PASTA, "spotify.txt")
ARQUIVO_TOKEN = os.path.join(PASTA, "spotify_token.json")
REDIRECIONAMENTO = "http://127.0.0.1:8888/callback"
aguardando_musica = False  # True: esperando o nome da música; "playlist": o da playlist
VER_PLAYLISTS = "playlist-read-private playlist-read-collaborative"  # para achar também as playlists do usuário


def gravar(caminho, texto):
    """Grava e espera chegar ao disco, com uma cópia reserva: se a luz cair no meio, sempre sobra uma das duas inteira."""
    for destino in (caminho, caminho + ".bak"):
        with open(destino + ".novo", "w", encoding="utf-8") as arquivo:
            arquivo.write(texto)
            arquivo.flush()
            os.fsync(arquivo.fileno())
        os.replace(destino + ".novo", destino)


def ler_gravado(caminho, entender):
    """Lê com "entender"; se o arquivo existir mas estiver estragado, usa a reserva. Sem arquivo, dá OSError."""
    try:
        with open(caminho, encoding="utf-8-sig") as arquivo:
            texto = arquivo.read()
        if "\0" in texto:
            raise ValueError("arquivo estragado")
        return entender(texto)
    except ValueError:
        with open(caminho + ".bak", encoding="utf-8-sig") as arquivo:
            return entender(arquivo.read().replace("\0", ""))


def pedir_token(dados):
    corpo = urllib.parse.urlencode(dados).encode()
    with urllib.request.urlopen("https://accounts.spotify.com/api/token", corpo, timeout=15) as resposta:
        token = json.load(resposta)
    token["expira"] = time.time() + token["expires_in"] - 60
    token.setdefault("refresh_token", dados.get("refresh_token"))
    gravar(ARQUIVO_TOKEN, json.dumps(token))
    return token["access_token"]


def autorizar(client_id):
    """Abre o navegador uma vez para você permitir o Jarvis no Spotify."""
    import http.server
    verificador = secrets.token_urlsafe(64)
    desafio = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).decode().rstrip("=")
    estado = secrets.token_urlsafe(16)
    recebido = {}

    class Retorno(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            dados = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if dados.get("state") == [estado]:
                recebido.update(dados)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write("Pode fechar esta aba e voltar ao Jarvis.".encode())

        def log_message(self, *args):
            pass

    with http.server.HTTPServer(("127.0.0.1", 8888), Retorno) as servidor:
        servidor.timeout = 5
        webbrowser.open("https://accounts.spotify.com/authorize?" + urllib.parse.urlencode({
            "client_id": client_id, "response_type": "code", "redirect_uri": REDIRECIONAMENTO,
            "scope": "user-read-playback-state user-modify-playback-state user-library-modify " + VER_PLAYLISTS, "state": estado,
            "code_challenge_method": "S256", "code_challenge": desafio}))
        limite = time.time() + 120
        while not recebido and time.time() < limite:
            servidor.handle_request()

    if "code" not in recebido:
        raise RuntimeError("autorização não concluída")
    return pedir_token({"grant_type": "authorization_code", "code": recebido["code"][0],
                        "redirect_uri": REDIRECIONAMENTO, "client_id": client_id,
                        "code_verifier": verificador})


def token_spotify():
    with open(ARQUIVO_ID, encoding="utf-8-sig") as arquivo:
        client_id = arquivo.read().strip()
    if os.path.exists(ARQUIVO_TOKEN):
        try:
            token = ler_gravado(ARQUIVO_TOKEN, json.loads)
            if time.time() < token["expira"]:
                return token["access_token"]
            return pedir_token({"grant_type": "refresh_token", "client_id": client_id,
                                "refresh_token": token["refresh_token"]})
        except (ValueError, KeyError, FileNotFoundError, urllib.error.HTTPError):
            pass  # token inválido: pede autorização de novo
    return autorizar(client_id)


class BuscaLimitada(Exception):
    """O Spotify pediu para parar de buscar por um tempo."""


def busca_limitada():
    """Até quando o Spotify não aceita buscas, ou 0."""
    ate = ler_ajustes().get("busca_ate", 0)
    return ate if isinstance(ate, (int, float)) and ate > time.time() else 0


def falha_spotify(erro, nome="", tipo="Não consegui tocar no Spotify."):
    print(f"Erro no Spotify: {erro}")
    registrar("Erro", f"Spotify: {erro}")
    if not isinstance(erro, BuscaLimitada):
        falar(tipo)
        return
    volta = dizer_quando(datetime.datetime.fromtimestamp(busca_limitada() or time.time()), datetime.datetime.now())
    if nome:
        abrir_app("spotify:search:" + urllib.parse.quote(nome), "https://open.spotify.com/search/" + urllib.parse.quote(nome))
    falar(f"O Spotify limitou minhas buscas e libera {volta}. " + ("Abri a busca no aplicativo, é só clicar na música." if nome else "Suas playlists e as músicas do meu gosto ainda funcionam."))


def api_spotify(metodo, caminho, corpo=None):
    buscando = caminho.startswith("/search")
    if buscando and busca_limitada():
        raise BuscaLimitada("busca limitada")  # insistir só aumentaria a espera
    try:
        return pedir_ao_spotify(metodo, caminho, corpo)
    except urllib.error.HTTPError as erro:
        if erro.code == 429 and buscando:
            espera = erro.headers.get("Retry-After") or ""
            salvar_ajuste("busca_ate", time.time() + (int(espera) if espera.isdigit() else 60) + 1)
            raise BuscaLimitada("busca limitada") from erro
        raise


def pedir_ao_spotify(metodo, caminho, corpo=None):
    pedido = urllib.request.Request(
        "https://api.spotify.com/v1" + caminho,
        data=None if corpo is None else json.dumps(corpo).encode(),
        method=metodo,
        headers={"Authorization": "Bearer " + token_spotify(), "Content-Type": "application/json"})
    with urllib.request.urlopen(pedido, timeout=15) as resposta:
        conteudo = resposta.read()
    try:
        return json.loads(conteudo)
    except ValueError:
        return {}


def dispositivo_spotify():
    """Acha este computador no Spotify, abrindo o aplicativo se preciso."""
    for tentativa in range(6):
        aparelhos = [a for a in api_spotify("GET", "/me/player/devices").get("devices", [])
                     if a.get("id") and not a.get("is_restricted")]
        computadores = [a for a in aparelhos if a.get("type") == "Computer"]
        if computadores:
            return computadores[0]["id"]
        if tentativa == 0:
            abrir_app("spotify:", "https://open.spotify.com")
        time.sleep(2)
    return None


def dar_play(aparelho, corpo):
    """Começa a tocar e guarda o que foi, para o "dá play" de depois ter o que continuar."""
    for tentativa in range(3):
        try:
            api_spotify("PUT", "/me/player/play?device_id=" + urllib.parse.quote(aparelho), corpo)
            break
        except urllib.error.HTTPError as erro:
            if erro.code not in (404, 500, 502, 503) or tentativa == 2:
                raise
            time.sleep(1.5)  # o Spotify acabou de abrir e ainda não aceita ordens
    salvar_ajuste("ultima_musica", corpo)


def tocando_mesmo():
    """Confere se saiu som. Sem conseguir saber, acredita que sim."""
    for _ in range(4):
        time.sleep(0.6)
        try:
            if (api_spotify("GET", "/me/player") or {}).get("is_playing"):
                return True
        except Exception:
            return True
    return False


def recomecar_musica():
    """Pediram play, mas não há nada pausado: toca a última que pediram ou, sem ela, uma escolhida por ele."""
    ultima = ler_ajustes().get("ultima_musica")
    if isinstance(ultima, dict) and ultima:
        try:
            aparelho = dispositivo_spotify()
            if aparelho:
                falar("Não tinha nada pausado. Vou tocar a última que você pediu.")
                dar_play(aparelho, ultima)
                return
        except Exception as erro:
            print(f"(Spotify: {erro})")
    tocar_do_gosto(escolher_do_gosto(None, 8), "Não tinha nada pausado, então escolhi: ")


def achar_sem_busca(nome, do_artista=False):
    """Acha músicas sem a busca do Spotify, por dois catálogos públicos e gratuitos: a Deezer diz qual é (a mais ouvida vem antes), o ListenBrainz diz o endereço no Spotify."""
    try:
        achadas = [(item["title"], item["artist"]["name"], item["album"]["title"]) for item in baixar_json("https://api.deezer.com/search", q=nome, limit=50 if do_artista else 25).get("data", [])]
        if do_artista:
            achadas = [item for item in achadas if parecidos(nome, item[1]) >= 0.8]
        if not achadas:
            return []
        pedido = urllib.request.Request("https://labs.api.listenbrainz.org/spotify-id-from-metadata/json", json.dumps([
            {"artist_name": artista, "release_name": album, "track_name": titulo} for titulo, artista, album in achadas]).encode(),
            {"Content-Type": "application/json", "User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(pedido, timeout=10) as resposta:
            enderecos = {(item["track_name"], item["artist_name"]): item.get("spotify_track_ids") for item in json.load(resposta) if item.get("spotify_track_ids")}
    except Exception as erro:
        print(f"(Não consegui procurar por fora do Spotify: {erro})")
        return []
    faixas, vistas = [], set()
    for titulo, artista, _ in achadas:
        codigos, chave = enderecos.get((titulo, artista)), (sem_enfeite(titulo), sem_enfeite(artista))
        if codigos and chave not in vistas:
            vistas.add(chave)
            faixas.append({"name": titulo, "artists": [{"name": artista}], "uri": "spotify:track:" + codigos[0]})
    return faixas


def tocar_spotify(nome, abertura="Tocando "):
    termo = urllib.parse.quote(nome)
    if not os.path.exists(ARQUIVO_ID):
        falar("Falta configurar o Spotify. Vou abrir a busca.")
        abrir_app(f"spotify:search:{termo}", f"https://open.spotify.com/search/{termo}")
        return
    try:
        faixas = achar_faixa(nome)
        if not faixas:
            falar("Não encontrei essa música.")
            return
        aparelho = dispositivo_spotify()
        if not aparelho:
            falar("Abra o Spotify neste computador e peça de novo.")
            return
        falar(f"{abertura}{faixas[0]['name']}, de {faixas[0]['artists'][0]['name']}")
        dar_play(aparelho, {"uris": [faixas[0]["uri"]]})
    except BuscaLimitada:  # nem por fora achou: o importante é a música tocar
        falar(f"O Spotify está sem busca agora. Tocando {nome} no YouTube")
        tocar_musica(nome)
    except Exception as erro:
        falha_spotify(erro, nome)


PLAYLIST = r"\b(?:play ?lists?|pl[ae]y ?listes?|pleilistes?)\b"
pediu_permissao = False


def nome_da_playlist(comando):
    """Devolve (nome, se é uma do próprio usuário)."""
    minha = bool(re.search(r"\bminhas? (?:\w+ )?" + PLAYLIST[2:], comando))
    nome = re.split(PLAYLIST, comando, maxsplit=1)[-1]
    nome = re.sub(r"\b(?:no|do|pelo) spotify\b|\b(?:pra|para) (?:mim|eu ouvir|tocar)\b|\bpor favor\b|\baí\b", " ", nome)
    nome = re.sub(r"^\s*(?:(?:que (?:se )?chama|chamada|com o nome(?: de)?|de nome|minha) )+", "", " ".join(nome.split()) + " ")
    return nome.strip(" .,!?"), minha


def sem_enfeite(texto):
    """Só letras e números, sem acento, para comparar nomes."""
    texto = "".join(c for c in unicodedata.normalize("NFKD", texto.lower()) if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", texto))


def escolher_playlist(nome, lista):
    """A playlist com o nome mais parecido, ou None."""
    pedido = sem_enfeite(nome)
    pedidos = {pedido, re.sub(r"^(?:de|do|da|dos|das|com|a|o) ", "", pedido)} - {""}
    melhor, nota = None, 0.74
    for item in lista:
        titulo = sem_enfeite(item["name"])
        for p in pedidos:
            esta = 2 if p == titulo else 1 if set(p.split()) <= set(titulo.split()) else difflib.SequenceMatcher(None, p, titulo).ratio()
            if titulo and esta > nota:
                melhor, nota = item, esta
    return melhor


def minhas_playlists():
    """As playlists da conta. Na primeira vez pede a permissão, no navegador. None se não puder ver."""
    global pediu_permissao
    try:
        token_spotify()
        with open(ARQUIVO_TOKEN, encoding="utf-8") as arquivo:
            pode = "playlist-read-private" in json.load(arquivo).get("scope", "")
        if not pode:
            if pediu_permissao:
                return None
            pediu_permissao = True  # uma vez só por abertura, para não incomodar
            falar("Para ver suas playlists, preciso da sua permissão. Aceite na página que abri no navegador.")
            with open(ARQUIVO_ID, encoding="utf-8-sig") as arquivo:
                autorizar(arquivo.read().strip())
        lista = []
        for pagina in range(4):
            parte = api_spotify("GET", f"/me/playlists?limit=50&offset={pagina * 50}")
            lista += [item for item in parte.get("items", []) if item]
            if not parte.get("next"):
                break
        return lista
    except Exception as erro:
        print(f"(Não consegui ver as suas playlists: {erro})")
        return None


def tocar_playlist(nome, minha=False):
    termo = urllib.parse.quote(nome)
    if not os.path.exists(ARQUIVO_ID):
        falar("Falta configurar o Spotify. Vou abrir a busca.")
        abrir_app(f"spotify:search:{termo}", f"https://open.spotify.com/search/{termo}/playlists")
        return
    try:
        lista = minhas_playlists()
        achada = escolher_playlist(nome, lista or [])
        if not achada and minha:
            falar("Não encontrei essa playlist na sua conta." if lista is not None else "Não consegui ver as suas playlists.")
            return
        if not achada:  # não é do usuário: a mais relevante entre as públicas
            busca = re.sub(r"^(?:de|do|da|dos|das|com) ", "", nome)
            publicas = api_spotify("GET", "/search?type=playlist&limit=10&q=" + urllib.parse.quote(busca))["playlists"]["items"]
            achada = next((item for item in publicas if item), None)  # o Spotify devolve vazias as que não libera
        if not achada:
            falar("Não encontrei essa playlist.")
            return
        aparelho = dispositivo_spotify()
        if not aparelho:
            falar("Abra o Spotify neste computador e peça de novo.")
            return
        titulo = " ".join(re.sub(r"[^\w\s.,&/'-]", " ", achada["name"]).split()) or nome
        falar(f"Tocando a playlist {titulo}")
        dar_play(aparelho, {"context_uri": achada["uri"]})
    except Exception as erro:
        falha_spotify(erro, nome)


def estado_spotify():
    """O que o Spotify está tocando; {} se estiver parado há tempo ou se não der para saber."""
    try:
        return api_spotify("GET", "/me/player") or {}
    except Exception:
        return {}


def controlar_spotify(acao):
    """Pausa ("pause") ou continua ("play") a mesma música, conferindo se funcionou."""
    if not os.path.exists(ARQUIVO_ID):
        apertar(win32con.VK_MEDIA_PLAY_PAUSE)
        return
    quer_tocar, caminho = acao == "play", "/me/player/" + acao
    for tentativa in range(2):
        try:
            api_spotify("PUT", caminho)
            if quer_tocar and not tocando_mesmo():
                recomecar_musica()
            return
        except Exception as falha:
            erro = falha
        estado = estado_spotify()
        if estado and bool(estado.get("is_playing")) == quer_tocar:
            if not tentativa:  # recusou porque já estava assim
                falar("A música já está tocando." if quer_tocar else "A música já está pausada.")
            return
        if quer_tocar and not (estado.get("device") or {}).get("id"):  # o Spotify dormiu ou está fechado
            try:
                aparelho = dispositivo_spotify()
            except Exception:
                aparelho = None
            if not aparelho:
                falar("Abra o Spotify neste computador e peça de novo.")
                return
            caminho = "/me/player/play?device_id=" + urllib.parse.quote(aparelho)
        time.sleep(0.4)
    estado = estado_spotify()
    if estado and bool(estado.get("is_playing")) == quer_tocar:
        return
    if estado:  # o Spotify recusou o pedido: usa a tecla de mídia do teclado
        apertar(win32con.VK_MEDIA_PLAY_PAUSE)
        return
    print(f"Erro no Spotify: {erro}")
    if quer_tocar:
        recomecar_musica()
    else:
        falar("Não há música tocando no Spotify.")


# Frases inteiras, para "volta a tocar" não virar o nome de uma música
EDUCADO = r"(?:(?:por favor|você|pode|poderia|consegue|eu|quero|queria|que|agora|vai|então|aí|e|ei|já|jarvis|me) )*"
RESTO = r"(?: (?:por favor|agora|aí|pra mim|para mim|já|jarvis|um pouco|um pouquinho|imediatamente|logo|chefe|no spotify|do spotify|rapidinho))*"
A_MUSICA = r"(?:(?:a|o|essa|esse|esta|este|minha|mesma|as) )*(?:músicas?|musicas?|som|faixa|canção|play ?list|spotify)"
PAUSAR = re.compile(EDUCADO + r"(?:(?:d[áaê]r? |coloc\w+ |bot\w+ |p[oõ]e )?(?:um |uma |em |na |no |o |a )?(?:paus(?:a|ar|e|ou|o|ada|es)|pauser?)(?: " + A_MUSICA + r")?|"
                    r"(?:par[ae]r?|interromp\w+|deslig\w+|fech\w+|encerr\w+|cort\w+|segur\w+|silenci\w+) (?:(?:de )?tocar(?: " + A_MUSICA + r")?|(?:com )?" + A_MUSICA + r"))" + RESTO)
ONDE_PAROU = (r"(?: (?:de )?(?:de novo|novamente|outra vez|de volta|onde (?:parou|estava|tava)|de onde (?:parou|estava|tava)|"
              r"(?:que|o que|a que) (?:eu |você |já |se )*(?:estava|tava|paus\w+|par\w+|ouvia|tocava)(?: (?:tocando|ouvindo|escutando|pausad\w+))?))*")
RETOMAR = re.compile(EDUCADO + r"(?:"
    r"(?:des ?paus\w+|retom\w+|(?:tir\w+|sai\w*) (?:(?:" + A_MUSICA + r") )?(?:d[oae] |o |a )?paus[ea])(?: " + A_MUSICA + r")?|"
    r"(?:(?:d[áaê]r?|apert\w+|mand\w*|met\w+|coloc\w+|bot\w+) )?(?:um |o |no )?play(?: n?" + A_MUSICA + r")?|"
    r"(?:inici|comec|começ)\w+ (?:a tocar )?" + A_MUSICA + r"|"
    r"(?:continu\w+|volt\w+|retorn\w+|solt\w+|segu\w+)(?: (?:a |à |com |para |pra )*(?:toc\w+|toqu\w+)?(?: ?" + A_MUSICA + r")?)?|"
    r"(?:to(?:ca|car|que)|coloc\w+|coloque|bot\w+|põe)(?: " + A_MUSICA + r")?(?: (?:pra|para|a) tocar)?(?= (?:de novo|novamente|outra vez|de volta|(?:o |a )?que (?:eu |você |já |se )*(?:estava|tava|paus|par)))|"
    r"(?:to(?:ca|car|que)|coloc\w+|coloque|bot\w+|põe) a mesma(?: música)?"
    r")\b" + ONDE_PAROU + RESTO)


_DAR_PLAY = r"(?:(?:d[áaê]r?|apert\w+|mand\w*|met\w+|coloc\w+|bot\w+) (?:um |o |no )?play|play|reproduz\w*)"
PLAY_EM = re.compile(EDUCADO + _DAR_PLAY + r" (?P<onde>n?uma?s? |n?[ao]s? |em |ness[ae] |de )?(?P<nome>.+)")
# Vídeo aberto no navegador: a tecla de mídia serve para qualquer um
PLAY_NO_VIDEO = re.compile(EDUCADO + _DAR_PLAY + r" (?:n?[ao] |ness[ae] |ness[ae] )?(?:vídeo|video|filme|série|episódio|youtube|netflix|live)" + RESTO)


def entender_play(comando):
    """"Dá play em Evidências" é "toca Evidências". O play sem nome continua sendo o de continuar."""
    limpo = " ".join(comando.split()).strip(" .,!?")
    if RETOMAR.fullmatch(limpo) or PLAY_NO_VIDEO.fullmatch(limpo):
        return comando
    achado = PLAY_EM.fullmatch(limpo)
    if not achado or re.match(r"(?:store|station|games?|boy|off|lists?)\b|(?:jogo|jogar|partida)\b", achado["nome"]) and not re.match(r"lists?\b", achado["nome"]):
        return comando
    onde = (achado["onde"] or "").strip()
    artigo = {"numa": "uma ", "uma": "uma ", "num": "um ", "um": "um ", "nas": "as ", "as": "as ", "nos": "os ", "os": "os ", "na": "a ", "a": "a ", "no": "o ", "o": "o "}.get(onde, "")
    if artigo in ("a ", "o ") and not re.match(r"(?:músicas?|musicas?|som|faixa|play ?list|álbum|album|disco|cd)\b", achado["nome"]):
        artigo = ""  # "dá play no Zeca Pagodinho"
    return "toca " + re.sub(r"^um[a]? uma ", "uma ", artigo + achado["nome"])


# ---------- O gosto musical do Jarvis ----------
# Os endereços no Spotify, para não precisar buscar de novo
FAIXAS_DO_GOSTO = {
    "AmarElo | Emicida": "5p3LIyy38s0QQNoSTwbZXX", "Another One Bites the Dust | Queen": "1KPuohcXPmJYQfdyg9zKmR",
    "Back in Black | AC/DC": "08mG3Y1vljYA6bvDt4Wqkj", "Boate Azul | Bruno & Marrone": "4Z20Nlp53CuArdsy0VbeTb",
    "Conselho | Almir Guineto": "432lLXJbE89oUGD6CQU89x", "Céu Azul | Charlie Brown Jr": "3cqeso9qMA6HoISorEoFfk",
    "Deixa a Vida Me Levar | Zeca Pagodinho": "7bdhM9AJqWAIHooF4sh3wW", "Do I Wanna Know | Arctic Monkeys": "5FVd6KXrgO9B3JPmC8OPst",
    "Don't Stop Me Now | Queen": "0jDae6m8gNlaeKJ3HTsQ1k", "Enter Sandman | Metallica": "3DwQ7AH3xGD9h65ezslm6q",
    "Evidências | Chitãozinho & Xororó": "1X95pCQG939KCbJL6yVQgw", "Glamurosa | MC Marcinho": "2UeJXZ4W2gQw94Jcm2BlQ9",
    "Gostava Tanto de Você | Tim Maia": "6eDMElxeeKXs4DHTb0dGP0", "Hear Me Now | Alok": "39cmB3ZoTOLwOTq7tMNqKa",
    "Highway to Hell | AC/DC": "2zYzyRzz6pRmhPzyfMEC8s", "Iron Man | Black Sabbath": "755bvJDSA3LNcNuFgBT9LK",
    "Levels | Avicii": "6Xe9wT5xeZETPwtaP2ynUz", "Livin' On A Prayer | Bon Jovi": "7vwxFi1ZGjYLQBWrzhlvSE",
    "Lose Yourself | Eminem": "1v7L65Lzy0j0vdpRjJewt1", "Maluco Beleza | Raul Seixas": "1qD6F4egXG4T8niy2nBi8U",
    "Mas Que Nada | Jorge Ben Jor": "6U03Orwr5Dxt8jahLnQpYV", "Mulher de Fases | Raimundos": "624ra5mDiibqvFYDK4yhmo",
    "Negro Drama | Racionais MC's": "3ytXzEJFeVydFfmUhHvti8", "O Show Tem Que Continuar | Fundo de Quintal": "1TDPhMmlFmHCwrCp5Z8lRy",
    "One More Time | Daft Punk": "0DiWol3AO6WpXZgp0goxAV", "Paint It, Black | The Rolling Stones": "1Xdhp215nsdETJ17AtC7ve",
    "Paranoid | Black Sabbath": "3Jnxngdff0lVu2rza1GVx6", "País Tropical | Jorge Ben Jor": "4877bJ149OUJZHTiU5Jg8P",
    "Pense em Mim | Leandro & Leonardo": "6b5IOeNjaRN6Vg7Y6bT1EZ", "Rap da Felicidade | Cidinho & Doca": "5SM9jV7MTsXx4gKAxHhfuh",
    "Rap das Armas | Cidinho & Doca": "5g4WnGa2m64BUW3tgYiAqt", "Shoot to Thrill | AC/DC": "0C80GCp0mMuBzLf3EAXqxv",
    "Should I Stay or Should I Go | The Clash": "3v8PlUFGQQDBIk1J86waCo", "Sina | Djavan": "5gQeBRDlFEreoxtojHnzn1",
    "Smoke on the Water | Deep Purple": "5MMnwYs0hIxkENRsbkWJ2G", "Sweet Child O' Mine | Guns N' Roses": "7snQQk1zcKl8gZ92AnueZW",
    "T.N.T. | AC/DC": "7LRMbd3LEoV5wZJvXT1Lwb", "Tempo Perdido | Legião Urbana": "0pK7xotcYmRlwnJQUTwi17",
    "Thunderstruck | AC/DC": "57bgtoPSgt236HzfBOd8kj", "Trem das Onze | Demônios da Garoa": "1WsXKsgHzaQKzCikD0LtQF",
    "Vida Loka, Pt. 1 | Racionais MC's": "6m8AgjfI28ER6odzMxmHtR", "Welcome to the Jungle | Guns N' Roses": "0G21yYKMZoHa30cYVi1iA8",
    "Whole Lotta Love | Led Zeppelin": "0hCB0YR03f6AmQaHbwWDe8", "You Shook Me All Night Long | AC/DC": "2SiXAy7TuUkycRVbbWDEpo",
}
GOSTO = {
    "rock": ("Céu Azul | Charlie Brown Jr", "Tempo Perdido | Legião Urbana", "Maluco Beleza | Raul Seixas", "Mulher de Fases | Raimundos",
             "Back in Black | AC/DC", "Thunderstruck | AC/DC", "Highway to Hell | AC/DC", "Shoot to Thrill | AC/DC",
             "T.N.T. | AC/DC", "You Shook Me All Night Long | AC/DC", "Iron Man | Black Sabbath", "Paranoid | Black Sabbath", "Should I Stay or Should I Go | The Clash",
             "Another One Bites the Dust | Queen", "Smoke on the Water | Deep Purple", "Enter Sandman | Metallica", "Whole Lotta Love | Led Zeppelin",
             "Paint It, Black | The Rolling Stones", "Welcome to the Jungle | Guns N' Roses", "Livin' On A Prayer | Bon Jovi", "Don't Stop Me Now | Queen", "Sweet Child O' Mine | Guns N' Roses", "Do I Wanna Know | Arctic Monkeys"),
    "rap": ("Vida Loka, Pt. 1 | Racionais MC's", "Negro Drama | Racionais MC's", "Lose Yourself | Eminem", "Still D.R.E. | Dr. Dre", "AmarElo | Emicida"),
    "samba": ("Deixa a Vida Me Levar | Zeca Pagodinho", "Trem das Onze | Demônios da Garoa", "Conselho | Almir Guineto", "O Show Tem Que Continuar | Fundo de Quintal"),
    "mpb": ("Gostava Tanto de Você | Tim Maia", "Não Quero Dinheiro | Tim Maia", "Mas Que Nada | Jorge Ben Jor", "País Tropical | Jorge Ben Jor", "Sina | Djavan"),
    "sertanejo": ("Evidências | Chitãozinho & Xororó", "Boate Azul | Bruno & Marrone", "Pense em Mim | Leandro & Leonardo"),
    "funk": ("Rap da Felicidade | Cidinho & Doca", "Rap das Armas | Cidinho & Doca", "Glamurosa | MC Marcinho"),
    "eletrônica": ("One More Time | Daft Punk", "Hear Me Now | Alok", "Levels | Avicii")}
GENERO = {"rock": r"rock(?:zinho|zão)?|roquinho", "rap": r"rap(?:zinho)?|hip ?hop|trap", "samba": r"samba|sambinha|pagode|pagodinho", "mpb": r"mpb|brasileira|nacional", "sertanejo": r"sertanej[oa]|modão|modinha",
          "funk": r"funk(?:zinho|zão)?", "eletrônica": r"eletr[oô]nic[oa]"}
ABERTURAS = ("Essa é das minhas: ", "Escuta essa aqui, {t}: ", "Essa eu não enjoo nunca: ", "Confia no pai: ", "Essa é foda: ")
_GOSTA = r"(?:(?:você|vc|tu) (?:mais )?(?:gost\w+|curt\w+|escolh\w+|quiser|quer|prefer\w+|ach\w+ (?:boa|maneira|foda|legal|melhor))|(?:seu|teu) gosto|(?:sua|tua) (?:preferida|favorita|escolha|cabeça))"
MUSICA_DO_GOSTO = re.compile(r"(?=.*\b(?:músicas?|musicas?|som|faixa|playlist|uma?|algo|alguma coisa|qualquer|aquela|a|o)\b)(?:.*\b(?:toc\w+|toqu\w+|coloc\w+|coloqu\w+|bot[ae]\w*|põe|manda|solta|quero (?:ouvir|escutar))\b.*\b" + _GOSTA + r"\b.*"
                             r"|.*\b(?:escolh[ae]\w*|decid[ae]\w*) (?:você |tu )?(?:uma|a|alguma|qualquer) (?:música|musica|som)\b.*"
                             r"|.*\b(?:toc\w+|toqu\w+|coloc\w+|coloqu\w+|bot[ae]\w*|põe) (?:aí )?(?:qualquer (?:uma?|música|musica|som|coisa)|uma? (?:música|musica|som) (?:qualquer|aleatóri[oa]))\b.*)")
# "Bota um sonzinho aí", "toca um rock": não disse qual, então ele escolhe
SEM_DIZER_QUAL = re.compile(r"(?:(?:jarvis|aí|então|cara|por favor|você|pode|eu quero|quero|queria|que|ouvir|escutar|agora) )*(?:(?:to(?:c|qu)|coloc|coloqu|bot|põe|mand|solt)\w* )(?:aí )?(?:(?:um|uma|uns|umas|aquele|aquela) )(?:(?:bom|boa|belo) )?"
                            r"(?:sonzinho|sonzão|musiquinha|musiquinhas|som aí|" + "|".join(GENERO.values()) + r")(?: (?:aí|agora|maneir[oa]|legal|brab[oa]|bo[am]|pra gente|para a gente|pra nós|pra mim|para mim|no spotify|por favor|jarvis))*")
# Resposta curta ao "qual música?"
VOCE_ESCOLHE = re.compile(r"(?:(?:ah|sei lá|pode|pode ser|então|uma|a|qualquer|tanto faz|do|de|que) ?[, ]*)*(?:qualquer (?:uma|música|coisa)|tanto faz|sei lá|(?:você|tu) (?:escolhe|que sabe|decide)|escolhe (?:você|tu|aí|uma)|me surpreend[ae]|surpreend[ae] aí|" + _GOSTA + r")(?: aí)?")


def musica_do_gosto(comando, respondendo=False):
    """"Coloca uma música do seu gosto": quem escolhe é o Jarvis, sem repetir as últimas. Devolve False se não for isso."""
    comando = " ".join(comando.split()).strip(" .,!?")
    # "Não é essa que eu quero não, coloca uma do seu gosto": o pedido é o que vem depois
    comando = re.sub(r"^não (?:é|era|foi|quero|gostei d)\w* ?(?:ess[ae]|iss?o|est[ae])\b.*?(?=\b(?:coloc|coloqu|bot[ae]|põe|toc|toqu|escolh))", "", comando)
    if re.search(ANOTAR, comando) or re.match(r"(?:qual|quais|que|o que|quem|por ?que|não)\b", comando):
        return False
    if not (MUSICA_DO_GOSTO.fullmatch(comando) or SEM_DIZER_QUAL.fullmatch(comando) or (respondendo and VOCE_ESCOLHE.fullmatch(comando))):
        return False
    genero = next((nome for nome, jeitos in GENERO.items() if re.search(rf"\b(?:{jeitos})\b", comando)), None)
    lista = escolher_do_gosto(genero, 1 if "youtube" in comando else 8)
    musica, artista = lista[0].split(" | ")
    if "youtube" in comando:
        falar(f"Essa é das minhas: {musica}, de {artista}")
        tocar_musica(f"{musica} {artista}")
    else:
        tocar_do_gosto(lista, random.choice(ABERTURAS).replace("{t}", tratamento) if jeito_de_amigo() else "Minha sugestão: ")
    return True


def escolher_do_gosto(genero, quantas):
    """Várias do gosto dele, começando pelas que não tocam há mais tempo. Sem estilo pedido, três em cada quatro são rock."""
    tocadas = [nome for nome in ler_ajustes().get("do_gosto", []) if isinstance(nome, str)]
    lista = []
    for _ in range(quantas):
        estilo = genero or ("rock" if random.random() < 0.75 else None)
        todas = [nome for chave, nomes in GOSTO.items() if estilo in (None, chave) for nome in nomes if nome not in lista]
        if not todas:
            break
        novas = [nome for nome in todas if nome not in tocadas]
        lista.append(random.choice(novas) if novas else min(todas, key=lambda nome: len(tocadas) - tocadas[::-1].index(nome)))
    salvar_ajuste("do_gosto", (tocadas + lista)[-24:])
    return lista


def tocar_do_gosto(lista, abertura):
    """Toca a lista em sequência. Os endereços achados ficam guardados, para as próximas vezes começarem na hora."""
    if not os.path.exists(ARQUIVO_ID):
        tocar_spotify(lista[0].replace(" | ", " "), abertura)
        return
    guardados = ler_ajustes().get("faixas", {})
    guardados = {**{nome: "spotify:track:" + codigo for nome, codigo in FAIXAS_DO_GOSTO.items()}, **(guardados if isinstance(guardados, dict) else {})}

    def achar(nome):
        if nome not in guardados:
            musica, artista = nome.split(" | ")
            achadas = buscar_no_spotify("track", f"track:{musica} artist:{artista}")
            return nome, achadas[0]["uri"] if achadas else None
        return nome, guardados[nome]

    def sem_parar(nome):
        try:
            return achar(nome)
        except Exception:  # uma que falhe não pode impedir as outras
            return nome, None

    try:
        token_spotify()  # antes das buscas ao mesmo tempo, para renovar o acesso uma vez só
        with concurrent.futures.ThreadPoolExecutor(4) as grupo:
            achadas = [(nome, uri) for nome, uri in grupo.map(sem_parar, lista) if uri]
        if not achadas:
            falar("Não consegui tocar no Spotify.")
            return
        if any(nome not in guardados for nome, _ in achadas):
            salvar_ajuste("faixas", {**guardados, **dict(achadas)})
        aparelho = dispositivo_spotify()
        if not aparelho:
            falar("Abra o Spotify neste computador e peça de novo.")
            return
        musica, artista = achadas[0][0].split(" | ")
        falar(f"{abertura}{musica}, de {artista}")
        dar_play(aparelho, {"uris": [uri for _, uri in achadas]})
    except Exception as erro:
        falha_spotify(erro, "")


# ---------- Mais do Spotify: fila, artista, álbum, o que está tocando ----------
_TOCA = r"(?:(?:jarvis|agora|então|cara|por favor|você|pode|eu quero|quero|queria|que|ouvir|escutar) )*(?:(?:to(?:c|qu)|coloc|coloqu|bot|põe|pôr|adicion|acrescent|mand|solt)\w* )?(?:aí |pra mim |para mim )?"
_FIM_DA_MUSICA = r"(?: (?:aí|agora|por favor|pra mim|para mim|no spotify|do spotify|jarvis))*"
NA_FILA = re.compile(_TOCA + r"(?:a (?:música|musica) )?(?P<a>.+?) (?:na|pra|para a|à) (?:fila|sequência)(?: de (?:músicas?|reprodução))?" + _FIM_DA_MUSICA +
                     r"|(?:(?:e )?(?:depois|em seguida|na sequência)(?: d?(?:essa|dessa|desta|esta|isso|disso)(?: (?:música|musica|aí))?)?,? )(?:to(?:c|qu)|coloc|coloqu|bot|põe)\w* (?:a (?:música|musica) )?(?P<b>.+?)" + _FIM_DA_MUSICA)
DO_ARTISTA = re.compile(_TOCA + r"(?:(?:só|as|uma?s|algumas|mais) )*(?:(?:músicas|musicas|sons|coisas|sucessos) (?:do|da|de|dos|das)|(?:o|a) (?:artista|banda|cantora?|grupo|dupla)) (?P<nome>.+?)" + _FIM_DA_MUSICA)
DO_ALBUM = re.compile(_TOCA + r"(?:o |um )?(?:álbum|album|disco|cd) (?:do |da |de )?(?P<nome>.+?)" + _FIM_DA_MUSICA)
QUE_MUSICA = re.compile(r"(?:(?:jarvis|e|me|fala|diz|cara|mano|aí) )*(?:(?:que|qual) (?:é )?(?:a |o )?(?:nome (?:da |dessa |desta )?)?(?:música|musica|som|faixa)?(?: (?:é|que))*(?: (?:essa|esta|esse|está|tá|tocando|aí|agora|a|o nome|dela))*|"
                        r"(?:o )?que (?:é que )?(?:está|tá) tocando|quem (?:é que )?(?:está |tá )?(?:canta(?:ndo)?|toca(?:ndo)?)(?: (?:essa|esta|isso|aí|agora|a))*(?: (?:música|musica|som))?|(?:de )?quem é (?:essa|esta|esse) (?:música|musica|som))(?: (?:aí|agora|jarvis))*")
_LIGA = r"(?:(?:jarvis|você|pode|quero|que|deix|coloc|coloqu|bot|põe|lig|ativ|o|a|as|no|em|essa|esta|na|toc|toqu)\w* )*"
ALEATORIO = re.compile(r"(?P<tira>(?:tir|desl|desativ|par|sem)\w* (?:de |o |do |da )*)?" + _LIGA + r"(?:(?:modo |ordem )?(?:aleatório|aleatória|shuffle)|embaralh\w*(?: (?:as|a|músicas|playlist|fila))*)" + _FIM_DA_MUSICA)
REPETICAO = re.compile(r"(?P<tira>(?:tir|desl|desativ|par|sem)\w* (?:de |o |do |da |a )*)?" + _LIGA + r"(?:(?:repet\w*|loop) (?:(?:essa|esta|a|da|dessa|sem parar) ?)*(?:música|musica|faixa|som)(?: sem parar)?|(?:música|musica|faixa|som) (?:em |no |na )?(?:loop|repetição|repetindo|repetir|pra repetir|para repetir)|(?:em |no )?(?:modo )?(?:loop|repetição))" + _FIM_DA_MUSICA)


def buscar_no_spotify(tipo, termo, limite=1):
    return [item for item in api_spotify("GET", f"/search?type={tipo}&limit={limite}&q={urllib.parse.quote(termo)}")[tipo + "s"]["items"] if item]


def parecidos(a, b):
    a, b = sem_enfeite(a).replace(" ", ""), sem_enfeite(b).replace(" ", "")
    return difflib.SequenceMatcher(None, a, b).ratio() if a and b else 0


def achar_faixa(nome):
    """A faixa que mais parece com o que foi pedido, entre as cinco primeiras. A primeira costuma ser a mais famosa: só perde para uma claramente mais parecida. Lista vazia se não houver."""
    def nota(item):
        titulo = re.sub(r"\s*[(\[].*?[)\]]|\s+-\s.*", "", item["name"]) or item["name"]
        titulo, artista = re.sub(r"(?i)\bpt\b\.?", "parte", titulo), item["artists"][0]["name"]
        return max(0.9 * parecidos(nome, artista), *(parecidos(pedido, texto) for pedido in (nome, re.sub(r"\b(?:do|da|de|dos|das)\b", "", nome)) for texto in (titulo, f"{titulo} {artista}", f"{artista} {titulo}")))

    guardadas = ler_ajustes().get("buscas", {})
    guardadas = guardadas if isinstance(guardadas, dict) else {}
    chave = sem_enfeite(nome)
    if chave in guardadas:
        titulo, artista, uri = guardadas[chave]
        return [{"name": titulo, "artists": [{"name": artista}], "uri": uri}]
    limitada = bool(busca_limitada())
    if limitada:  # sem poder buscar, ainda dá para tocar o que ele já conhece
        for dito, codigo in FAIXAS_DO_GOSTO.items():
            titulo, artista = dito.split(" | ")
            if max(parecidos(nome, titulo), parecidos(nome, f"{titulo} {artista}"), parecidos(re.sub(r"\b(?:do|da|de)\b", "", nome), f"{titulo} {artista}")) >= 0.85:
                return [{"name": titulo, "artists": [{"name": artista}], "uri": "spotify:track:" + codigo}]
    faixas = []
    if not limitada:
        try:
            faixas = buscar_no_spotify("track", nome, 5)
        except BuscaLimitada:
            limitada = True
    if limitada:
        faixas = achar_sem_busca(nome)
        if not faixas or max(map(nota, faixas)) < 0.5:
            raise BuscaLimitada("busca limitada")
    if not faixas:
        return []
    nome = re.sub(r"\bpt\b\.?", "parte", nome)
    notas = [nota(item) - 0.03 * posicao for posicao, item in enumerate(faixas)]
    melhor = max(range(len(faixas)), key=notas.__getitem__)
    achadas = [faixas[melhor] if notas[melhor] >= max(0.6, notas[0] + 0.2) else faixas[0]]
    if nota(achadas[0]) >= 0.6:  # só guarda quando é mesmo o que foi pedido
        melhor = achadas[0]
        guardadas.pop(chave, None)
        salvar_ajuste("buscas", dict(list({**guardadas, chave: (melhor["name"], melhor["artists"][0]["name"], melhor["uri"])}.items())[-300:]))
    return achadas


MOMENTOS = r"(?:treino|treinar|academia|festa|churrasco|balada|dormir|estudar|estudo|relaxar|relax|jogar|jogo|viagem|carro|trabalho|trabalhar|natal|ano novo|praia|amor|dor de cotovelo|sofrência|anos? \d+|\d+)"


def mais_do_spotify(comando):
    """Fila, artista, álbum, aleatório, repetição e "que música é essa?". Devolve False se não for nada disso."""
    comando = " ".join(comando.split()).strip(" .,!?")
    if re.search(ANOTAR, comando) or "youtube" in comando:
        return False
    pergunta, fila, album = QUE_MUSICA.fullmatch(comando), NA_FILA.fullmatch(comando), DO_ALBUM.fullmatch(comando)
    artista = None if fila or album or re.search(PLAYLIST, comando) else DO_ARTISTA.fullmatch(comando)
    aleatorio, repetir = ALEATORIO.fullmatch(comando), REPETICAO.fullmatch(comando)
    if pergunta and not re.search(r"músic|music|som|faixa|toca|cant", comando):
        pergunta = None
    if (album or artista) and not re.search(r"\b(?:to(?:c|qu)\w+|coloc\w+|coloqu\w+|bot\w+|põe|ouvir|escutar|solta|manda)\b", comando):
        album = artista = None  # "o disco da banda tal" solto é pergunta ou conversa
    if artista and re.search(r"\b(?:seu|teu) gosto\b|\bvocê\b", artista["nome"]):
        artista = None
    if not (pergunta or fila or album or artista or aleatorio or repetir):
        return False
    if not os.path.exists(ARQUIVO_ID):
        falar("Falta configurar o Spotify.")
        return True
    try:
        if pergunta:
            faixa = estado_spotify().get("item") or {}
            if faixa.get("artists"):
                falar(f"É {faixa['name']}, de {' e '.join(item['name'] for item in faixa['artists'][:2])}.")
            else:
                falar("Não vi nenhuma música tocando no Spotify.")
        elif aleatorio or repetir:
            tirar = bool((aleatorio or repetir)["tira"])
            if not estado_spotify().get("device"):
                falar("Não há música tocando no Spotify.")
            elif aleatorio:
                api_spotify("PUT", "/me/player/shuffle?state=" + ("false" if tirar else "true"))
                falar("Tirei do aleatório." if tirar else "Coloquei no aleatório.")
            else:
                api_spotify("PUT", "/me/player/repeat?state=" + ("off" if tirar else "track"))
                falar("Parei de repetir." if tirar else "Essa vai ficar repetindo.")
        elif fila:
            nome = fila["a"] or fila["b"]
            achadas = achar_faixa(nome)
            if not achadas:
                falar("Não encontrei essa música.")
            elif not estado_spotify().get("device"):  # nada tocando: não há fila, então começa por ela
                tocar_spotify(nome)
            else:
                api_spotify("POST", "/me/player/queue?uri=" + urllib.parse.quote(achadas[0]["uri"]))
                falar(f"Coloquei na fila: {achadas[0]['name']}, de {achadas[0]['artists'][0]['name']}.")
        else:
            tocar_artista_ou_album("album" if album else "artist", (album or artista)["nome"])
    except Exception as erro:
        falha_spotify(erro, (fila["a"] or fila["b"]) if fila else (album or artista)["nome"] if album or artista else "", "Não consegui fazer isso no Spotify.")
    return True


def tocar_artista_ou_album(tipo, nome):
    if tipo == "artist" and re.fullmatch(rf"(?:{MOMENTOS}|{'|'.join(GENERO.values())})(?: .*)?", nome):  # "músicas de treino" não é artista
        tocar_playlist(nome)
        return
    try:
        achados = buscar_no_spotify(tipo, nome, 5)
    except BuscaLimitada:
        faixas = achar_sem_busca(nome, do_artista=True) if tipo == "artist" else []
        aparelho = dispositivo_spotify() if faixas else None
        if not aparelho:
            raise
        falar(f"Tocando músicas de {faixas[0]['artists'][0]['name']}")
        dar_play(aparelho, {"uris": [item["uri"] for item in faixas]})
        return
    if tipo == "artist":
        achado = max(achados, key=lambda item: parecidos(nome, item["name"]), default=None)
        if not achado or parecidos(nome, achado["name"]) < 0.8:
            tocar_playlist(nome)
            return
    else:
        achado = achados[0] if achados else None
    if not achado:
        falar("Não encontrei esse álbum.")
        return
    aparelho = dispositivo_spotify()
    if not aparelho:
        falar("Abra o Spotify neste computador e peça de novo.")
        return
    falar(f"Tocando {achado['name']}" if tipo == "artist" else f"Tocando o álbum {achado['name']}, de {achado['artists'][0]['name']}")
    dar_play(aparelho, {"context_uri": achado["uri"]})


def comando_de_musica(comando):
    """Pausar e continuar, sem trocar de música. Devolve False se não for isso."""
    comando = " ".join(comando.split()).strip(" .,!?")
    if PLAY_NO_VIDEO.fullmatch(comando):
        apertar(win32con.VK_MEDIA_PLAY_PAUSE)
    elif PAUSAR.fullmatch(comando):
        controlar_spotify("pause")
    elif RETOMAR.fullmatch(comando):
        controlar_spotify("play")
    elif re.fullmatch(r"(?:par[ae]r?|chega|silêncio|quieto)" + RESTO, comando) and not (pesquisador and pesquisador.etapa):
        if not estado_spotify().get("is_playing"):
            return False
        controlar_spotify("pause")
    else:
        return False
    return True


ARQUIVO_CIDADE = os.path.join(PASTA, "cidade.txt")
CLIMAS = {0: ("céu limpo", "sol"), 1: ("quase sem nuvens", "sol"), 2: ("parcialmente nublado", "parcial"),
          3: ("nublado", "nuvem"), 45: ("neblina", "nuvem"), 48: ("neblina", "nuvem"),
          **dict.fromkeys((51, 53, 55, 56, 57), ("garoa", "chuva")),
          **dict.fromkeys((61, 63, 65, 66, 67), ("chuva", "chuva")),
          **dict.fromkeys((71, 73, 75, 77, 85, 86), ("neve", "nuvem")),
          **dict.fromkeys((80, 81, 82), ("pancadas de chuva", "chuva")),
          **dict.fromkeys((95, 96, 99), ("tempestade", "raio"))}


def descrever_clima(codigo, dia=1):
    texto, desenho = CLIMAS.get(codigo, ("tempo indefinido", "nuvem"))
    return texto, "lua" if desenho == "sol" and not dia else desenho


def baixar_json(endereco, **campos):
    with urllib.request.urlopen(endereco + "?" + urllib.parse.urlencode(campos), timeout=10) as resposta:
        return json.load(resposta)


PREVISOES = {}  # lugar -> (quando, previsão); a do painel é renovada a cada 15 minutos


def clima_recente(lugar):
    """A previsão guardada, se for recente; senão busca."""
    quando, clima = PREVISOES.get(lugar.lower(), (0, None))
    if time.time() - quando > 16 * 60:
        clima = buscar_clima(lugar)
        if clima:
            PREVISOES[lugar.lower()] = time.time(), clima
    return clima


def buscar_clima(lugar):
    """Previsão do Open-Meteo para 'Cidade' ou 'Cidade, Estado'. None se não achar a cidade."""
    nome, _, estado = (parte.strip() for parte in lugar.partition(","))
    achados, palavras = [], nome.split()
    for fim in range(len(palavras), 0, -1):  # "maricá rio de janeiro" vem sem vírgula: tenta nomes cada vez menores
        achados = baixar_json("https://geocoding-api.open-meteo.com/v1/search",
                              name=" ".join(palavras[:fim]), count=10, language="pt").get("results", [])
        if achados:
            estado = estado or re.sub(r"^(?:no|na|em|do|da) ", "", " ".join(palavras[fim:]))
            break
    if not achados:
        return None
    local = next((a for a in achados if estado and a.get("admin1", "").lower() == estado.lower()), achados[0])
    dados = baixar_json("https://api.open-meteo.com/v1/forecast",
                        latitude=local["latitude"], longitude=local["longitude"], timezone="auto", forecast_days=3,
                        current="temperature_2m,apparent_temperature,weather_code,is_day",
                        hourly="temperature_2m,precipitation_probability,weather_code,is_day",
                        daily="temperature_2m_max,temperature_2m_min,precipitation_probability_max,weather_code")
    agora, horas, dias = dados["current"], dados["hourly"], dados["daily"]
    inicio = next(i for i, hora in enumerate(horas["time"]) if hora > agora["time"])
    texto, desenho = descrever_clima(agora["weather_code"], agora["is_day"])
    return {
        "cidade": local["name"], "graus": round(agora["temperature_2m"]), "texto": texto, "desenho": desenho,
        "sensacao": round(agora["apparent_temperature"]),
        "dias": [{"max": round(dias["temperature_2m_max"][i]), "min": round(dias["temperature_2m_min"][i]),
                  "chuva": dias["precipitation_probability_max"][i] or 0,
                  "texto": descrever_clima(dias["weather_code"][i])[0]} for i in (0, 1)],
        "horas": [{"hora": horas["time"][i][11:13] + "h", "graus": round(horas["temperature_2m"][i]),
                   "chuva": horas["precipitation_probability"][i] or 0,
                   "desenho": descrever_clima(horas["weather_code"][i], horas["is_day"][i])[1]}
                  for i in range(inicio, inicio + 10, 2)],
    }


def minha_cidade():
    try:
        with open(ARQUIVO_CIDADE, encoding="utf-8-sig") as arquivo:
            return arquivo.read().strip()
    except OSError:
        return ""


def lugar_do_clima(comando):
    """O lugar citado no pedido, ou '' quando é a cidade do usuário."""
    resto = re.sub(r"\b(?:(?:n?ess[ea]|n?est[ea]|no|de|neste exato|nesse exato) (?:exato )?momento|depois de amanhã|(?:de |para |pra )?"
                   r"(?:hoje|amanhã|agora)|(?:de|à|da) (?:manhã|tarde|noite)|(?:d?o|d?e|de) (?:tempo|clima|chuva|calor|frio)|"
                   r"(?:d?a )?(?:temperatura|previsão)|atual(?:mente)?|por favor|jarvis|aqui|aí|lá fora|"
                   r"(?:n?a |d?a |em )?minha cidade|(?:n?a |em )?(?:rua|casa)|"
                   r"(?:para |pra )(?:eu |a gente )?(?:sair|ir|passear|viajar|correr|caminhar|pedalar|jogar|trabalhar|dar uma volta)(?: de casa)?|"
                   r"de (?:casa|moto|carro|bicicleta|bike|ônibus|a pé))\b", " ", comando)
    achado = re.search(r"\b(?:em|de|do|da|no|na|para|pra) (.+)", " ".join(resto.split()))
    return re.sub(r" (?:ou|se|que) .*", "", achado.group(1)).strip(" ?.,") if achado else ""


OUTRO_DIA = r"\b(?:segunda|terça|quarta|quinta|sexta|sábado|domingo|semana|depois de amanhã|próximos dias)\b"


def falar_clima(comando):
    if re.search(OUTRO_DIA, comando) and pesquisador and pesquisador.configurada():
        pesquisador.perguntar(comando)  # a IA tem a previsão da semana inteira
        return
    lugar, minha = lugar_do_clima(comando), minha_cidade()
    if lugar.lower() == minha.partition(",")[0].strip().lower():
        lugar = ""  # a própria cidade: usa a guardada, que tem o estado certo
    try:
        if not lugar:
            if not minha:
                falar("Falta configurar a sua cidade.")
                return
            lugar = minha
        clima = clima_recente(lugar)
    except Exception as erro:
        print(f"Erro no clima: {erro}")
        falar("Não consegui ver a previsão do tempo.")
        return
    if not clima:
        falar("Não encontrei essa cidade.")
        return
    mostrar_barra("clima", clima)
    hoje, amanha = clima["dias"]
    if pesquisador:  # "e se eu quiser sair amanhã?", logo depois, é sobre este mesmo lugar
        pesquisador.sessao.append({"quando": time.time(), "pergunta": comando, "texto": f"Tempo em {clima['cidade']}: {clima['graus']} graus, {clima['texto']}. Amanhã: {amanha['texto']}, "
                                   f"de {amanha['min']} a {amanha['max']} graus, {amanha['chuva']} por cento de chance de chuva."})
    if "amanhã" in comando:
        falar(f"Amanhã em {clima['cidade']}: {amanha['texto']}, com mínima de {amanha['min']} e máxima de "
              f"{amanha['max']} graus. Chance de chuva: {amanha['chuva']} por cento.", na_barra=False)
    else:
        falar(f"Agora em {clima['cidade']}: {clima['graus']} graus, {clima['texto']}. Hoje a máxima é de "
              f"{hoje['max']} graus, com {hoje['chuva']} por cento de chance de chuva.", na_barra=False)


# Temperatura e previsão de outras coisas não são o clima
NAO_E_CLIMA = (r"(?!.*\b(?:ângulo|círculo|triângulo|fahrenheit|kelvin|febre|corpo|corporal|ferve|ferver|forno|sol|lua|marte|vênus|"
               r"planeta|dólar|euro|inflação|selic|economia|pib|eleiç\w+)\b)")
PEDIDO_CLIMA = (r"\b(?:clima|temperatura|quantos graus|previsão|chover|chuva|chovendo)\b" + NAO_E_CLIMA +
                r"|\b(?:o|do) tempo\b|^tempo\b"
                r"|\b(?:fazendo|fazer|faz|está|tá|estar) (?:muito |bem |mais )?(?:frio|calor|quente|sol)\b")
# Só nestes casos a cidade do usuário vai junto com a pergunta para a IA
PERTO = (r"\b(?:aqui|perto|próxim[oa]s? (?:de mim|daqui)|minha (?:cidade|região)|moro|onde (?:eu )?(?:estou|vivo))\b|"
         r"\bquantos graus\b|\b(?:sair|passear|dar uma volta)\b.*\b(?:hoje|amanhã|agora|noite|tarde|manhã|tranquilo)\b|"
         r"\b(?:hoje|amanhã|agora|noite|tarde|manhã)\b.*\b(?:sair|passear|dar uma volta)\b|" + PEDIDO_CLIMA)


TRAVA = threading.Lock()  # a janela e a voz usam os mesmos arquivos
ARQUIVO_TAREFAS = os.path.join(PASTA, "tarefas.txt")
NUMEROS = {"um": 1, "uma": 1, "primeira": 1, "dois": 2, "duas": 2, "segunda": 2, "três": 3, "terceira": 3,
           "quatro": 4, "quarta": 4, "cinco": 5, "quinta": 5}
# O reconhecimento de voz às vezes escreve "a nota" no lugar de "anota"
ANOTAR = r"(?:^(?:a )?nota\b|\b(?:anot(?:a|ar|e)|adicion(?:a|ar|e))\b)(?: aí)?(?: (?:a |uma )?tarefa)?[:,]? (.+)"
CONCLUIR = (r"\b(?:conclu(?:ir|i|í|a)|terminei|risc(?:a|ar|que)|(?:remov(?:e|er|a)|apag(?:a|ar|ue)) (?:a )?tarefa)\b"
            r"(?: (?:a |de )?tarefa)?(?: (?:a|o|de|número))? (.+)")


def ler_tarefas():
    if not os.path.exists(ARQUIVO_TAREFAS):
        return []
    try:
        with TRAVA:
            return ler_gravado(ARQUIVO_TAREFAS, lambda texto: [linha.strip() for linha in texto.splitlines() if linha.strip()])
    except (OSError, ValueError):
        return []


def salvar_tarefas(tarefas):
    with TRAVA:
        gravar(ARQUIVO_TAREFAS, "".join(tarefa + "\n" for tarefa in tarefas))


def anotar_tarefa(texto):
    global esperando_tarefa, tarefa_recente
    # "Anota uma tarefa para mim" ainda não diz qual é a tarefa
    texto = re.sub(r"^(?:(?:(?:a |uma |minha |outra )?(?:nova )?tarefa|(?:para|pra) mim|por favor|aí|que é|de que)\b[:, ]*)+", "", texto).strip(" .,:")
    if not texto:
        falar("Qual é a tarefa?")
        esperando_tarefa = "nova", time.time() + 30
        return
    tarefa_recente = time.time()
    tarefas = ler_tarefas() + [texto[0].upper() + texto[1:]]
    salvar_tarefas(tarefas)
    mostrar_barra("tarefas", tarefas)
    falar("Anotado, senhor.", na_barra=False)


def concluir_tarefa(pedido):
    """Tira da lista pelo número ou pelas palavras; na dúvida, não mexe em nada."""
    tarefas = ler_tarefas()
    numero = int(pedido) if pedido.isdigit() else NUMEROS.get(pedido)
    if numero:
        achadas = [numero - 1] if numero <= len(tarefas) else []
    else:
        palavras = set(re.findall(r"\w{3,}", pedido))
        achadas = [i for i, tarefa in enumerate(tarefas)
                   if palavras and palavras <= set(re.findall(r"\w{3,}", tarefa.lower()))]
    if len(achadas) != 1:
        mostrar_barra("tarefas", tarefas)
        falar("Mais de uma tarefa combina. Diga o número." if achadas else "Não encontrei essa tarefa.",
              na_barra=False)
        return
    feita = tarefas.pop(achadas[0])
    salvar_tarefas(tarefas)
    mostrar_barra("tarefas", tarefas)
    falar(f"Concluída: {feita}.", na_barra=False, pessoal=True)


esperando_tarefa = None   # ("nova" ou "tirar", até quando vale a resposta)
tarefa_recente = 0        # quando falou de tarefas: logo depois, "apaga essa" é a tarefa
tarefas_tiradas = []      # as últimas que saíram, para "volta a tarefa"
_TIRAR_TAREFA = r"(?:tir|retir|remov|apag|exclu|delet|cancel|risc|elimin|limp|esvazi|zer|conclu|finaliz|termin|complet)\w*"
TIRAR_TAREFA = re.compile(r"(?:(?:jarvis|aí|cara|mano|então|por favor|você|pode|poderia|consegue|me|eu|já|quero|queria|preciso|que|agora|e|ó|olha) )*" + _TIRAR_TAREFA + r" (?P<alvo>.+)")
TAREFA_FEITA = re.compile(r"(?:(?:jarvis|marca|marcar|marque|pode|a|minha) )*tarefa (?P<alvo>.+?) (?:(?:já|está|tá|foi|como) )*(?:feita|concluída|pronta|terminada)")
VOLTAR_TAREFA = re.compile(r"(?:(?:jarvis|pode|por favor) )*(?:volt|recuper|desfaz|restaur|traz)\w* (?:de volta )?(?:(?:a|as|o|essa|minha|minhas|última|lista|de) )*tarefas?(?: de volta)?")
# O que não diz qual é a tarefa
_SOBRA_TAREFA = (r"\b(?:tarefas?|listas?|d?[ao]s?|de|n[ao]s?|minhas?|meus?|ess[ea]s?|est[ea]s?|dess[ea]s?|aquel[ea]s?|el[ea]s?|isso|uma|número|que|eu|você|acab\w+|anot\w+|salv\w+|coloc\w+|"
                 r"adicion\w+|cri(?:ei|ou)|está|tá|tem|aí|lá|ali|aqui|por favor|agora|já|jarvis|para mim|pra mim|chamada|feita|concluída)\b")


def qual_tarefa(alvo, tarefas):
    """Posições das tarefas pedidas; None se o pedido não diz qual."""
    if re.search(r"\b(?:tod[ao]s|tudo|toda a lista|lista (?:toda|inteira))\b", alvo):
        return list(range(len(tarefas)))
    if re.search(r"\búltima\b", alvo):
        return [len(tarefas) - 1]
    numero = re.fullmatch(r"(?:(?:a|o|as|minha|essa|de|da|lista) )*(?:tarefa )?(?:(?:de )?número )?(\d+|" + "|".join(NUMEROS) + r")(?: tarefa)?(?: (?:da (?:minha )?lista|por favor|aí))*", alvo)
    if numero and not re.match(r"(?:\w+ )*?uma? tarefa\b", alvo):  # "uma tarefa" não é a número um
        posicao = int(numero[1]) if numero[1].isdigit() else NUMEROS[numero[1]]
        return [posicao - 1] if 1 <= posicao <= len(tarefas) else []
    nomes = [sem_enfeite(tarefa) for tarefa in tarefas]
    dito = re.sub(r"^(?:(?:a|o|minha|essa|d[aeo]|tarefa) )+", "", alvo)
    iguais = [i for i, nome in enumerate(nomes) if nome == sem_enfeite(dito)]
    if iguais:
        return iguais[:1]
    palavras = set(sem_enfeite(re.sub(_SOBRA_TAREFA, " ", alvo)).split())
    if not palavras:
        return None
    return ([i for i, nome in enumerate(nomes) if palavras <= set(nome.split())]
            or [i for i, nome in enumerate(nomes) if parecidos(" ".join(palavras_em_ordem(alvo)), nome) >= 0.8])


def palavras_em_ordem(alvo):
    return sem_enfeite(re.sub(_SOBRA_TAREFA, " ", alvo)).split()


def tirar_tarefas(alvo):
    """Tira a tarefa pedida. Se houver mais de uma e não der para saber qual, pergunta."""
    global esperando_tarefa, tarefa_recente, tarefas_tiradas
    tarefas, tarefa_recente = ler_tarefas(), time.time()
    if not tarefas:
        mostrar_barra("tarefas", tarefas)
        falar("Sua lista está vazia.", na_barra=False)
        return
    achadas = qual_tarefa(alvo, tarefas)
    if achadas is None:  # não disse qual: "apaga a tarefa" com uma só, ou "apaga minhas tarefas"
        achadas = list(range(len(tarefas))) if len(tarefas) == 1 or re.search(r"\btarefas\b", alvo) and not re.search(r"\buma\b", alvo) else []
        vago = not achadas
    else:
        vago = len(achadas) > 1 and not re.search(r"\b(?:tod[ao]s?|tudo|inteira)\b", alvo)
    if vago:
        mostrar_barra("tarefas", tarefas)
        opcoes = achadas or range(len(tarefas))
        falar("Qual delas? " + "; ".join(f"{i + 1}, {tarefas[i]}" for i in list(opcoes)[:5]) + ".", na_barra=False, pessoal=True)
        esperando_tarefa = "tirar", time.time() + 30
        return
    if not achadas:
        mostrar_barra("tarefas", tarefas)
        falar("Não encontrei essa tarefa.", na_barra=False)
        return
    tarefas_tiradas = [tarefas[i] for i in achadas]
    ficam = [tarefa for i, tarefa in enumerate(tarefas) if i not in achadas]
    salvar_tarefas(ficam)
    mostrar_barra("tarefas", ficam)
    falar(f"Pronto, tirei {tarefas_tiradas[0]}." if len(achadas) == 1 else f"Pronto, tirei as {len(achadas)} tarefas. Se foi sem querer, diga: volta as tarefas.",
          na_barra=False, pessoal=True)


def comando_de_tarefa(comando):
    """Tirar e devolver tarefas, e a resposta de "qual tarefa?". Devolve False se não for com ele."""
    global esperando_tarefa, tarefas_tiradas
    comando = " ".join(comando.split()).strip(" .,!?")
    esperava, esperando_tarefa = esperando_tarefa, None
    if re.search(r"\b(?:gerenciador|barra) de tarefas\b", comando):
        return False
    if VOLTAR_TAREFA.fullmatch(comando) and tarefas_tiradas:
        tarefas = ler_tarefas() + tarefas_tiradas
        tarefas_tiradas = []
        salvar_tarefas(tarefas)
        mostrar_barra("tarefas", tarefas)
        falar("Pronto, está de volta na lista.", na_barra=False)
        return True
    outro = re.search(r"\b(?:lembretes?|alarmes?|despertador|timer|modos?|e-?mails?|memórias?|m[úu]sicas?|abas?)\b", comando)
    tirar = TIRAR_TAREFA.fullmatch(comando)
    if tirar and re.search(r"\btarefas?\b", tirar["alvo"]) and not re.search(r"\b(?:lembretes?|alarmes?|timer)\b", comando):
        tirar_tarefas(tirar["alvo"])
        return True
    if feita := TAREFA_FEITA.fullmatch(comando):
        tirar_tarefas(feita["alvo"])
        return True
    if tirar and not outro and time.time() - tarefa_recente < 120 and (qual_tarefa(tirar["alvo"], ler_tarefas()) or re.fullmatch(
            r"(?:ess[ae]|est[ae]|el[ae]|isso)(?: (?:aí|por favor|agora|pra mim|para mim))*", tirar["alvo"])):
        tirar_tarefas(tirar["alvo"])  # acabou de falar de tarefas: "apaga essa"
        return True
    if esperava and time.time() < esperava[1]:
        if re.fullmatch(r"(?:não|nenhuma|nada|cancela|cancelar|deixa|esquece)(?: (?:isso|não|quieto|pra lá|para lá|mais))*", comando):
            falar("Certo.")
            return True
        if esperava[0] == "nova" and not re.match(INTERROGATIVA, comando, re.I) and not re.search(ANOTAR, comando):
            anotar_tarefa(comando)
            return True
        if esperava[0] == "tirar" and qual_tarefa(comando, ler_tarefas()):
            tirar_tarefas(comando)
            return True
    return False


def falar_tarefas():
    global tarefa_recente
    tarefas, tarefa_recente = ler_tarefas(), time.time()
    mostrar_barra("tarefas", tarefas)
    if not tarefas:
        falar("Sua lista está vazia.", na_barra=False)
        return
    resto = f" E mais {len(tarefas) - 5}." if len(tarefas) > 5 else ""
    quantas = "uma tarefa" if len(tarefas) == 1 else f"{len(tarefas)} tarefas"
    falar(f"Você tem {quantas}: " + "; ".join(tarefas[:5]) + "." + resto, na_barra=False, pessoal=True)


ARQUIVO_LEMBRETES = os.path.join(PASTA, "lembretes.json")
QUANTIDADES = {**NUMEROS, "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10, "onze": 11, "doze": 12,
               "quinze": 15, "vinte": 20, "trinta": 30}
QUANTIDADE = r"(\d+|" + "|".join(QUANTIDADES) + ")"
LEMBRAR = (r"(?:por favor,? )?(?:me )?(?:lembr(?:a|e|ar)\b(?:[- ]me\b)?|(?P<alarme>acord(?:a|e|ar)\b(?:[- ]me\b)?)"
           r"|(?:(?:cri(?:a|e|ar)|coloc(?:a|ar)|coloque|bot(?:a|ar)|p[oõ]e|faz|marc(?:a|ar))(?: um| o)? )?"
           r"(?:lembrete\b|(?P<timer>timer|temporizador|alarme|despertador))\b)\s*(?P<pedido>.*)")


def quantidade(texto):
    return int(texto) if texto.isdigit() else QUANTIDADES[texto]


def entender_horario(pedido, agora, alarme=False):
    """Separa 'tomar água às 15 horas' em (quando, 'tomar água'). quando é None se não houver horário."""
    resto, quando = pedido, None
    duracao = re.search(r"\b(?:em|daqui(?: a)?|de|para|por)? ?(?:" + QUANTIDADE + r" (segundo|minuto|hora)s?( e meia)?|(meia hora))\b",
                        pedido)
    relogio = re.search(r"\b(?:às|as|à|ao|a) (?!(?:primeir|segund|terceir|quart|quint)a\b)(?:(meio[- ]dia)|(meia[- ]noite)|" + QUANTIDADE +
                        r"(?:(?::|h)(\d{2})|(?: horas?)? e (meia|\d{1,2})(?: minutos?)?)?(?: horas?|h)?)"
                        r"(?: da (manhã|tarde|noite|madrugada))?(?!\w)", pedido)
    if duracao and not (relogio and relogio.start() <= duracao.start()):
        segundos = 1800 if duracao[4] else quantidade(duracao[1]) * {"segundo": 1, "minuto": 60, "hora": 3600}[duracao[2]]
        if duracao[3]:
            segundos += 1800 if duracao[2] == "hora" else 30
        quando = agora + datetime.timedelta(seconds=segundos)
        resto = pedido[:duracao.start()] + " " + pedido[duracao.end():]
    elif relogio or "amanhã" in pedido:
        amanha = "amanhã" in pedido
        hora, minuto = 9, 0  # "amanhã", sem dizer a hora
        certa = True
        if relogio:
            dia, noite, numero, doispontos, e_tanto, periodo = relogio.groups()
            hora = 12 if dia else 0 if noite else quantidade(numero)
            minuto = 30 if e_tanto == "meia" else int(doispontos or e_tanto or 0)
            if hora == 24:
                hora = 0
            if hora > 23 or minuto > 59:
                return None, pedido
            if periodo in ("noite", "madrugada") and hora == 12:
                hora = 0
            elif periodo == "tarde" and hora < 12 or periodo == "noite" and 5 <= hora < 12:  # "2 da noite" é de madrugada
                hora += 12
            certa = bool(dia or noite or periodo) or hora > 12 or hora == 0
            resto = pedido[:relogio.start()] + " " + pedido[relogio.end():]
        quando = agora.replace(hour=hora, minute=minuto, second=0, microsecond=0)
        if amanha:
            quando += datetime.timedelta(days=1)
            if not certa and hora < 7 and not alarme:  # "amanhã às 3" costuma ser da tarde
                quando += datetime.timedelta(hours=12)
        elif quando <= agora:
            quando += datetime.timedelta(hours=12 if not certa and hora < 12 else 24)
            if quando <= agora:
                quando += datetime.timedelta(hours=12)
    resto = re.sub(r"\b(?:amanhã|hoje)\b", " ", resto)
    resto = re.sub(r"\s+", " ", resto).strip(" ,.")
    return quando, re.sub(r"^(?:(?:de|do|da|que|para|pra)\b\s*)+", "", resto).strip()


def ler_lembretes():
    try:
        with TRAVA:
            return ler_gravado(ARQUIVO_LEMBRETES, json.loads)
    except (OSError, ValueError):
        return []


def salvar_lembretes(lembretes):
    with TRAVA:
        gravar(ARQUIVO_LEMBRETES, json.dumps(lembretes, ensure_ascii=False, indent=1))


def dizer_quando(quando, agora):
    dias = (quando.date() - agora.date()).days
    return {0: "", 1: "amanhã "}.get(dias, f"dia {quando:%d/%m} ") + f"às {quando:%H:%M}"


def tipo_lembrete(palavra):
    if palavra.startswith(("timer", "temporizador")):
        return "timer"
    return "alarme" if palavra.startswith(("alarme", "despertador", "acord")) else "lembrete"


TIPOS = r"(?:lembrete|timer|temporizador|alarme|despertador)s?"
# "Você pode colocar um alarme, um despertador, para as 2:30": o pedido nem sempre começa pelo verbo
CRIAR = re.compile(r"\b(?:cri|coloc|coloq|bot|põe|poe|pôr|por|ponh|faz|faç|marc|marq|program|ativ|defin|ajust|configur|lig|quer|precis|"
                   r"adicion|deix|agend|toc|toq)\w*\b.*?\b(?P<tipo>" + TIPOS + r")\b(?:[ ,]+(?:(?:um|uma|ou|o|e) )*" + TIPOS + r"\b)*\s*(?P<pedido>.*)")
ME_ACORDA = re.compile(r"\bme (?P<tipo>acord)(?:a|e|ar)\b\s*(?P<pedido>.*)")
TIRAR = r"\b(?:cancel|apag|remov|deslig|tir|desativ|desmarc|exclu)\w*\b"
TROCAR = re.compile(r"\b(?:troc|troq|mud|alter|pass|adiant|atras|remarc|corrig|ajust)\w*\b(?P<antes>.*)\b(?:para|pra|pras|pro)\b(?P<depois>.*)")
CONSULTAR = (r"^(?:quais|qual|quantos|quando|que horas|cadê|(?:você|já|você já) (?:coloc|marc|salv|cri|program)ou)\b.*\b" + TIPOS + r"\b")
CONSULTAR_TALVEZ = r"^(?:eu )?(?:tem|tenho|ver|mostr\w+|list\w+|meus?|algum)\b.*\b" + TIPOS + r"\b"
HORA_SOLTA = (r"(?:\d|meio[- ]dia\b|meia[- ]noite\b|(?:" + "|".join(QUANTIDADES) + r")(?= horas?\b| e (?:meia|\d)| da |$))(?!\d* ?(?:segundo|minuto))")
ENCHIMENTO = (r"\b(?:correto|certo|por favor|tá(?: bom)?|ok|viu|beleza|(?:pra|para) mim|jarvis|entendeu|" + TIPOS + r"|(?:me )?acordar|tocar|"
              r"(?:de|da) (?:manhã|tarde|noite|madrugada)|um|uma|horas?|amanhã|hoje)\b")
# ---------- Alarme que se repete ----------
SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
_DIA_SEMANA = r"(?:segunda|terça|terca|quarta|quinta|sexta|s[áa]bado|domingo)(?:s\b|(?:[- ]feiras?)?\b)"
DE_ATE = re.compile(rf"\b(?:de |da |das )?({_DIA_SEMANA}) (?:a|à|até|ate)(?: a| o)? ({_DIA_SEMANA})")
TODO_DIA = re.compile(r"\b(?:(?:em )?todos os dias(?: da semana)?|todo (?:santo )?dia|diariamente|cada dia|(?:toda|todas as) (?P<parte>manhãs?|noites?|tardes?))\b")
DIA_UTIL = re.compile(r"\b(?:(?:em |nos |todos os |todo )?dias? (?:úteis|útil|de semana)|durante a semana)\b")
FIM_DE_SEMANA = re.compile(r"\b(?:no|nos|aos|todo|todos os|em)? ?(?:fim|fins|final|finais) de semana\b")
LISTA_DE_DIAS = re.compile(rf"\b(?P<cada>toda|todas as|todo|todos os|às|as|aos|nas|nos)? ?\b(?P<na>na|no)? ?(?P<dias>{_DIA_SEMANA}(?:(?:,| e|, e)(?: na| no| às| aos| nas| nos| toda| todo)? {_DIA_SEMANA})*)"
                           r"(?: que vem)?(?= *(?:$|,|às|as|à|a|ao|para|pra|pras|de|me|coloca|\d|meio|meia))")


def numero_do_dia(nome):
    return [sem_enfeite(dia)[:3] for dia in SEMANA].index(sem_enfeite(nome)[:3])


def tirar_dias(pedido):
    """"às 7 de segunda a sexta" -> ("às 7", [0, 1, 2, 3, 4], False). O último diz se é só na próxima vez."""
    dias, uma_vez = None, False
    if achado := DE_ATE.search(pedido):
        primeiro, ultimo = numero_do_dia(achado[1]), numero_do_dia(achado[2])
        dias = sorted({(primeiro + i) % 7 for i in range((ultimo - primeiro) % 7 + 1)})
    elif achado := DIA_UTIL.search(pedido):
        dias = [0, 1, 2, 3, 4]
    elif achado := TODO_DIA.search(pedido):
        dias = list(range(7))
    elif achado := FIM_DE_SEMANA.search(pedido):
        dias = [5, 6]
    elif achado := LISTA_DE_DIAS.search(pedido):
        nomes = re.findall(_DIA_SEMANA, achado["dias"])
        plural = any(re.search(r"s$", nome) for nome in nomes)
        if not (achado["cada"] or achado["na"] or plural or len(nomes) > 1 or "feira" in achado["dias"]):
            return pedido, None, False  # "segunda" sozinho pode ser outra coisa
        dias = sorted({numero_do_dia(nome) for nome in nomes})
        uma_vez = len(nomes) == 1 and not achado["cada"] and not plural
    if dias is None:
        return pedido, None, False
    parte = achado.groupdict().get("parte") or ""
    periodo = {"man": " da manhã", "noi": " da noite", "tar": " da tarde"}.get(parte[:3], "")
    resto = " ".join((pedido[:achado.start()] + " " + pedido[achado.end():]).split())
    if periodo and not re.search(r"\bda (?:manhã|tarde|noite|madrugada)", resto):
        resto += periodo
    return resto, dias, uma_vez


def proximo_dia(hora, minuto, dias, agora):
    for i in range(8):
        quando = (agora + datetime.timedelta(days=i)).replace(hour=hora, minute=minuto, second=0, microsecond=0)
        if quando > agora and quando.weekday() in dias:
            return quando


def dizer_dias(dias):
    if len(dias) == 7:
        return "todos os dias"
    if dias == [5, 6]:
        return "nos fins de semana"
    if len(dias) > 2 and dias == list(range(dias[0], dias[-1] + 1)):
        return f"de {SEMANA[dias[0]]} a {SEMANA[dias[-1]]}"
    nomes = [("todo " if dia > 4 else "toda ") + SEMANA[dia] for dia in dias]
    return " e ".join(filter(None, (", ".join(nomes[:-1]), nomes[-1])))


MAIS_TEMPO = re.compile(r"\b(?:mais|daqui(?: a)?|me dá|dá|espera|adia\w*|soneca|dormir)\b")


def minutos_de_soneca(comando):
    """"Mais 5 minutos", com o alarme tocando. None se não for isso."""
    if not MAIS_TEMPO.search(comando) or len(comando.split()) > 10:
        return None
    if achado := re.search(QUANTIDADE + r" ?(?:min\w*|hora)", comando):
        minutos = quantidade(achado[1]) * (60 if "hora" in achado[0] else 1)
    elif "meia hora" in comando:
        minutos = 30
    elif re.search(r"\b(?:soneca|adia\w*|pouco|pouquinho|tempo|dormir)\b", comando):
        minutos = 5
    elif achado := re.search(r"\bmais " + QUANTIDADE + r"$", comando):
        minutos = quantidade(achado[1])
    else:
        return None
    return minutos if 0 < minutos <= 120 else None


def adiar_alarme(item, minutos):
    salvar_lembretes(ler_lembretes() + [{"quando": time.time() + minutos * 60, "texto": item["texto"], "tipo": item.get("tipo", "alarme")}])
    falar(f"Certo, mais {minutos} minuto{'s' if minutos > 1 else ''}.")


# ---------- Bom dia ----------
ARQUIVO_AJUSTES = os.path.join(PASTA, "ajustes.json")
BOM_DIA = re.compile(r"(?:(?:me )?(?:dá|da|faz|fala|diz|conta|quero) )?(?:(?:o|um|meu) )*(?:bom dia|resumo do (?:meu )?dia)(?: (?:jarvis|completo|senhor|por favor))*")
LIGAR_BOM_DIA = re.compile(r"(?:(?:por favor|você|pode|quero|que|não quero(?: mais)?|para de|agora|jarvis) )*(?P<acao>\w+)? ?(?:(?:o|falar|dar) )*(?:bom dia|resumo) (?:do|no|depois do|quando o) (?:alarme|despertador)(?: tocar)?")
acordou = False         # a pessoa acabou de desligar o despertador da manhã
ultimo_bom_dia = None   # só uma vez por dia


def ler_ajustes():
    try:
        with TRAVA:
            dados = ler_gravado(ARQUIVO_AJUSTES, json.loads)
            return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def salvar_ajuste(nome, valor):
    ajustes = {**ler_ajustes(), nome: valor}
    with TRAVA:
        gravar(ARQUIVO_AJUSTES, json.dumps(ajustes, ensure_ascii=False, indent=1))


def dar_bom_dia():
    """Hora, clima, tarefas, lembretes de hoje e notícias. Para no meio se a pessoa interromper."""
    global ultimo_bom_dia
    agora = datetime.datetime.now()
    ultimo_bom_dia = agora.date()

    def lembretes_de_hoje():
        hoje = sorted((item for item in ler_lembretes() if item.get("tipo", "lembrete") == "lembrete"
                       and datetime.datetime.fromtimestamp(item["quando"]).date() == agora.date()),
                      key=lambda item: item["quando"])
        if hoje:
            falar("Hoje você tem: " + "; ".join(f"às {datetime.datetime.fromtimestamp(item['quando']):%H:%M}, {item['texto']}" for item in hoje[:3]) + ".", pessoal=True)

    feira = "-feira" if agora.weekday() < 5 else ""
    partes = [lambda: falar(com_tratamento(f"{'Fala, senhor! ' if jeito_de_amigo() else ''}{'Bom dia' if agora.hour < 12 else 'Boa tarde' if agora.hour < 18 else 'Boa noite'}{'!' if jeito_de_amigo() else ', senhor.'} São {agora:%H:%M} de {SEMANA[agora.weekday()]}{feira}."))]
    if minha_cidade():
        partes.append(lambda: falar_clima("clima"))
    if ler_tarefas():
        partes.append(falar_tarefas)
    partes += [lembretes_de_hoje, lambda: falar_noticias("notícias")]
    for parte in partes:
        if (locutor and locutor.calado) or (pesquisador and not pesquisador.janela.fila_comandos.empty()):
            break  # apertou parar, ou já pediu outra coisa
        parte()


def comando_de_bom_dia(comando):
    comando = " ".join(comando.split()).strip(" .,!?")
    if achado := LIGAR_BOM_DIA.fullmatch(comando):
        nao = re.search(r"\b(?:não|para|tir\w+|desativ\w+|deslig\w+|cancel\w+|parar?)\b", comando)
        salvar_ajuste("bom_dia", not nao)
        falar("Certo. Não falo mais o resumo depois do despertador." if nao else "Certo. Depois do despertador da manhã, falo o resumo do dia.")
        return True
    if BOM_DIA.fullmatch(comando):
        dar_bom_dia()
        return True
    return False


esperando_horario = None  # o pedido que ficou sem horário: (tipo, texto, lembrete que vai mudar ou None)


def horario_do_pedido(pedido, agora, tipo):
    """Como entender_horario, mas em alarmes "para 7 horas" é a hora do relógio, e não daqui a 7 horas."""
    if tipo != "alarme":
        return entender_horario(pedido, agora)
    for tentativa in (re.sub(r"\b(?:(?:para|pra|pras|de|das|nas|umas) )+(?:as |às |a |à )?(?=" + HORA_SOLTA + ")", " às ", pedido),
                      re.sub(r"(?<![\w:])(?=" + HORA_SOLTA + ")", "às ", pedido, count=1)):
        quando, texto = entender_horario(tentativa, agora, True)
        if quando and (re.search(r"\bàs\b", tentativa) or texto != pedido):
            texto = " ".join(re.sub(ENCHIMENTO, " ", texto).split())
            return quando, re.sub(r"^(?:(?:de|do|da|que|para|pra|o|a|e)\b\s*)+", "", texto).strip(" ,.")
    return None, pedido


def mesma_hora(item, texto, agora):
    """O lembrete é o do horário citado no texto? "Duas e meia" vale para 2:30 e 14:30."""
    citado = horario_do_pedido(texto, agora, "alarme")[0]
    dele = datetime.datetime.fromtimestamp(item["quando"])
    return bool(citado) and (citado.hour % 12, citado.minute) == (dele.hour % 12, dele.minute)


_HORA_DITA = {nome: numero for numero, nomes in enumerate(("zero", "uma", "duas", "três", "quatro", "cinco", "seis", "sete", "oito", "nove", "dez", "onze", "doze", "treze", "quatorze|catorze", "quinze", "dezesseis", "dezessete",
              "dezoito", "dezenove", "vinte", "vinte e uma", "vinte e duas", "vinte e três")) for nome in nomes.split("|")}
_MINUTO_DITO = {**{nome: numero for nome, numero in _HORA_DITA.items() if 5 <= numero <= 20}, "vinte e cinco": 25, "trinta": 30, "trinta e cinco": 35, "quarenta": 40, "quarenta e cinco": 45, "cinquenta": 50, "cinquenta e cinco": 55}
_opcoes = lambda nomes: "|".join(sorted(nomes, key=len, reverse=True))
HORA_E_MINUTO = re.compile(rf"\b(?P<antes>às|as|pras|para as|pra as|das|até as|dá) (?P<h>\d{{1,2}}|{_opcoes(_HORA_DITA)})(?: horas?)? e (?P<m>[0-5]?\d|{_opcoes(_MINUTO_DITO)})(?: minutos?)?\b(?! (?:horas?|dias?|vezes))")
TANTO_PRAS = re.compile(rf"(?<!de )(?<!das )(?<!às )(?:\b(?:às|pras|para as|pra as) )?\b(?P<m>5|10|15|20|25|cinco|dez|quinze|vinte|vinte e cinco)(?: minutos?)? (?:pras|para as|pra as|para|pra) (?P<h>\d{{1,2}}|{_opcoes(_HORA_DITA)})\b(?! ?(?:minutos|dias|pessoas))")


def horas_ditas(comando):
    """"Pras dez e quinze" vira "às 10:15", e "quinze pras oito" vira "às 7:45"."""
    valor = lambda texto, tabela: int(texto) if texto.isdigit() else tabela[texto]

    def juntas(achado):
        hora, minuto = valor(achado["h"], _HORA_DITA), valor(achado["m"], _MINUTO_DITO)
        return f"{'das' if achado['antes'] == 'das' else 'às'} {hora}:{minuto:02d}" if hora < 24 else achado[0]

    def faltando(achado):
        hora, minuto = valor(achado["h"], _HORA_DITA), valor(achado["m"], _MINUTO_DITO)
        return f"às {(hora - 1) % 24 or 12}:{60 - minuto:02d}" if 0 < hora < 24 else achado[0]
    comando = HORA_E_MINUTO.sub(juntas, comando)
    if re.search(r"\b(?:alarme|despert\w+|acord\w+|lembr\w+|avis\w+)\b", comando) and not re.search(r"\b(?:mud|troc|pass|alter|adiant|atras)\w*", comando):
        comando = TANTO_PRAS.sub(faltando, comando)
    if re.search(r"\b(?:acord\w+|alarme|despert\w+)\b", comando) and not re.search(r"\d|\b(?:às|horas?|minutos?)\b", comando):
        comando = re.sub(r"\b(?:bem )?(?:cedo|cedinho)\b", "às 7 da manhã", comando)
    return comando


def comando_de_alarme(comando):
    """Cria, troca ou mostra alarmes, timers e lembretes. Devolve False se não for com ele."""
    global esperando_horario
    esperava, esperando_horario = esperando_horario, None
    comando = horas_ditas(" ".join(re.sub(r"\b(?:por favor|(?:para|pra) mim)\b", " ", comando).split()))
    agora = datetime.datetime.now()
    if re.search(ANOTAR, comando) or (re.search(PERGUNTA, comando) and not re.search(DO_JARVIS, comando)):
        return False
    if re.search(CONSULTAR, comando):
        falar_lembretes()
        return True
    comando, dias, uma_vez = tirar_dias(comando)
    troca, guardados = TROCAR.search(comando), ler_lembretes()
    if troca and not re.match(LEMBRAR, comando):
        citado = re.search(r"\b" + TIPOS + r"\b", comando)
        da_hora = [item for item in guardados if mesma_hora(item, troca["antes"], agora)]
        if citado or da_hora:
            tipo = tipo_lembrete(citado[0]) if citado else da_hora[-1].get("tipo", "lembrete")
            do_tipo = [item for item in guardados if item.get("tipo", "lembrete") == tipo]
            velho = (da_hora or do_tipo or [None])[-1]
            quando = horario_do_pedido("para " + troca["depois"].strip(), agora, "alarme")[0]
            marcar(tipo, "", quando, agora, velho, trocando=True, dias=dias, uma_vez=uma_vez, exato=re.search(r"\bamanhã|\bhoje|\bda (?:manhã|tarde|noite|madrugada)", troca["depois"]))
            return True
    achado = re.match(LEMBRAR, comando)
    if achado:
        tipo, pedido = tipo_lembrete(achado["timer"] or achado["alarme"] or ""), achado["pedido"]
    else:
        achado = ME_ACORDA.search(comando) or CRIAR.search(comando)
        if achado and re.search(TIRAR + r"|\b(?:músicas?|play ?lists?|youtube|spotify)\b", comando[:achado.start("pedido")]):
            achado = None
        if achado:
            tipo, pedido = tipo_lembrete(achado["tipo"]), achado["pedido"]
    if achado:
        quando, texto = horario_do_pedido(pedido, agora, tipo)
        if not quando:  # "às 7 horas coloca um alarme"
            quando = horario_do_pedido(comando[:achado.start("pedido")], agora, tipo)[0]
        if quando and dias:  # "às 7 todo dia" é da manhã, mesmo pedindo à tarde
            certo = horario_do_pedido(pedido, agora.replace(hour=0, minute=0, second=0, microsecond=0) - datetime.timedelta(seconds=1), tipo)[0]
            quando = certo or quando
            if tipo == "lembrete" and quando.hour in range(1, 6) and not re.search(r"\bda (?:manhã|madrugada)", comando):
                quando += datetime.timedelta(hours=12)
        marcar(tipo, texto if quando else pedido, quando, agora, dias=dias, uma_vez=uma_vez)
        return True
    if re.search(CONSULTAR_TALVEZ, comando):
        falar_lembretes()
        return True
    if esperava:  # a resposta para "que horas?"
        inicio = agora.replace(hour=0, minute=0, second=0, microsecond=0) - datetime.timedelta(seconds=1) if dias or esperava[3] else agora
        quando = horario_do_pedido(comando, inicio, "alarme" if esperava[0] == "alarme" or esperava[2] else esperava[0])[0]
        if quando:
            marcar(esperava[0], esperava[1], quando, agora, esperava[2], trocando=bool(esperava[2]), dias=dias or esperava[3], uma_vez=uma_vez if dias else esperava[4])
            return True
        if re.fullmatch(r"(?:cancela|cancelar|nada|deixa|deixa pra lá|esquece)", comando):
            falar("Certo.")
            return True
    return False


def marcar(tipo, texto, quando, agora, velho=None, trocando=False, exato=False, dias=None, uma_vez=False):
    """Guarda o lembrete; com "velho", troca o horário dele."""
    global esperando_horario
    if not quando:
        esperando_horario = tipo, texto, velho, dias, uma_vez
        falar("Para que horas?")
        return
    if velho:
        texto, antigo = velho["texto"], datetime.datetime.fromtimestamp(velho["quando"])
        if not exato:  # sem dizer manhã ou noite, vale o mais perto do horário que já estava marcado
            quando = min((c for c in (quando + datetime.timedelta(hours=h) for h in (-12, 0, 12, 24)) if c > agora),
                         key=lambda c: abs(c - antigo))
    texto = re.sub(r"^(?:(?:para|pra|de|que)\b\s*)+$", "", texto) or {"timer": "Tempo esgotado", "alarme": "Hora do alarme"}.get(tipo, "Lembrete")
    texto = texto[0].upper() + texto[1:]
    if velho and not dias:
        dias, uma_vez = velho.get("dias"), False
    if velho and dias and not exato:  # "muda para as 8": a mais perto da hora que já era
        minutos = lambda hora: abs(hora * 60 + quando.minute - antigo.hour * 60 - antigo.minute)
        quando = quando.replace(hour=min((quando.hour % 12, quando.hour % 12 + 12), key=minutos))
    if tipo == "timer":
        dias = None
    if dias:
        quando = proximo_dia(quando.hour, quando.minute, dias, agora)
    novo = {"quando": quando.timestamp(), "texto": texto, "tipo": tipo, **({"dias": dias} if dias and not uma_vez else {})}
    salvar_lembretes([item for item in ler_lembretes() if item != velho and item != novo] + [novo])
    falta = (quando - agora).total_seconds()
    if "dias" in novo:
        falar(f"Certo. {'Mudei para as' if velho else 'Alarme marcado às' if tipo == 'alarme' else 'Aviso às'} {quando:%H:%M}, {dizer_dias(dias)}"
              f"{'' if texto == 'Hora do alarme' else ': ' + texto}.", pessoal=True)
    elif trocando:
        falar(("Certo. " if velho else f"Não havia nenhum {tipo} marcado, então criei um. ") +
              f"{'Mudei' if velho else 'Ficou'} para {dizer_quando(quando, agora).removeprefix('às ') if quando.date() != agora.date() else f'as {quando:%H:%M}'}.", pessoal=True)
    elif tipo == "alarme" and falta >= 60:
        falar(f"Certo. Alarme marcado {dizer_quando(quando, agora)}{'' if texto == 'Hora do alarme' else ': ' + texto}.", pessoal=True)
    elif falta < 60:
        falar(f"Certo. Aviso em {round(falta)} segundos: {texto}.", pessoal=True)
    else:
        falar(f"Certo. Aviso {dizer_quando(quando, agora)}: {texto}.", pessoal=True)


def falar_lembretes():
    lembretes = sorted(ler_lembretes(), key=lambda lembrete: lembrete["quando"])
    if not lembretes:
        falar("Você não tem lembretes.")
        return
    agora = datetime.datetime.now()
    falar("Seus lembretes: " + "; ".join(
        (f"{dizer_dias(item['dias'])} às {datetime.datetime.fromtimestamp(item['quando']):%H:%M}" if item.get("dias")
         else dizer_quando(datetime.datetime.fromtimestamp(item["quando"]), agora)) + f", {item['texto']}"
        for item in lembretes[:3]) + ".", pessoal=True)


def cancelar_lembretes(todos, palavra, comando=""):
    """Cancela o do horário citado ou o último criado daquele tipo; ou todos os daquele tipo."""
    tipo, lembretes = tipo_lembrete(palavra), ler_lembretes()
    achados = [item for item in lembretes if item.get("tipo", "lembrete") == tipo]
    if not achados:
        falar(f"Você não tem nenhum {tipo}.")
        return
    agora = datetime.datetime.now()
    hora = re.search(r"\b(?:das?|às|as) (.+)", comando)
    if not todos and hora and horario_do_pedido("às " + hora[1], agora, "alarme")[0]:
        achados = [item for item in achados if mesma_hora(item, "às " + hora[1], agora)]
        if not achados:
            falar(f"Não há nenhum {tipo} nesse horário.")
            return
    sai = achados if todos else achados[-1:]
    salvar_lembretes([item for item in lembretes if item not in sai])
    falar(f"Cancelado: {', '.join(item['texto'] for item in sai[:3])}.", pessoal=True)


TOQUE = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Media", "Alarm01.wav")
DURACAO_ALARME = {"alarme": 180, "timer": 30}  # segundos tocando, se ninguém desligar
PARAR_ALARME = re.compile(r"\b(?:par[ae]r?|parou|chega|deslig\w+|acordei|levantei|já vou|cala|silêncio|ok|tá bom|obrigad[oa]|valeu|quieto|cancel\w+)\b")
alarme_tocando = None   # {"item", "ate"} enquanto o despertador toca
alarme_soando = False   # o som está saindo agora: o microfone não deve ouvir


def parar_alarme(desligou=True):
    """desligou: foi a pessoa, e não o tempo que acabou. De manhã, depois disso vem o resumo do dia."""
    global alarme_tocando, acordou
    tocava, alarme_tocando = alarme_tocando, None
    if tocava and desligou and tocava["item"].get("tipo") == "alarme" and 4 <= datetime.datetime.now().hour < 12:
        acordou = True
    return tocava is not None


def quer_parar_alarme(comando):
    return bool(PARAR_ALARME.search(comando)) and len(comando.split()) <= 6 and not CRIAR.search(comando)


def tocar_alarme():
    """Um toque de 3 segundos. Entre um e outro o Jarvis escuta se é para parar."""
    global alarme_soando
    atual = alarme_tocando
    if not atual:
        return False
    if time.time() > atual["ate"]:
        parar_alarme(desligou=False)
        mostrar_barra("fim")
        return False
    if time.time() < atual.get("proximo", 0):
        return False
    mostrar_barra("lembrete", {**atual["item"], "tocando": True})
    alarme_soando = True
    try:
        if os.path.exists(TOQUE):
            winsound.PlaySound(TOQUE, winsound.SND_FILENAME | winsound.SND_ASYNC)
        else:
            winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
        fim = time.time() + 3
        while time.time() < fim and alarme_tocando and not (pesquisador and not pesquisador.janela.fila_comandos.empty()):
            time.sleep(0.05)
        winsound.PlaySound(None, 0)
    except RuntimeError:
        pass  # sem saída de som, o aviso ainda aparece na barra
    finally:
        alarme_soando = False
    atual["proximo"] = time.time() + 4
    return True


# ---------- Avisos que se repetem de tempos em tempos ----------
_TEMPO = r"(?:(?P<n>\d+|uma?|duas|dois|três|quatro|cinco|dez|quinze|vinte|trinta|quarenta|meia)[ -]?)?(?P<u>horas?|minutos?|min|h)(?P<meia> e meia)?"
A_CADA = re.compile(r"\b(?:a |em )?cada " + _TEMPO.replace("(?P<", "(?P<a") + r"\b|\bde hora em hora\b|\bde meia em meia hora\b")
PEDIDO_DE_AVISO = re.compile(r"(?:(?:por favor|você|pode|quero|eu|que|jarvis) )*(?:me |mim )?(?:lembr|avis|mand|fal)\w*(?: me)?(?: (?:de|pra|para|que|a|eu)\b)*\s*(?P<texto>.*)")
PARAR_AVISO = re.compile(r"(?:(?:por favor|pode|jarvis) )*(?:(?:par|deix)\w* de (?:me )?(?:lembrar|avisar|mandar)(?: eu)?|(?:cancel|tir|desativ|apag|par)\w* (?:com )?(?:o|a|os|as)? ?(?:avisos?|lembretes?) (?:repetidos?|que se repetem?|de tempo em tempo|a cada .+?))(?: (?:de|da|do|pra|para|que|a|eu)\b)*\s*(?P<texto>.*)")
_QUANTOS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "três": 3, "quatro": 4, "cinco": 5, "dez": 10, "quinze": 15, "vinte": 20, "trinta": 30, "quarenta": 40, "meia": 0.5}


def comando_de_intervalo(comando):
    """"Me lembra de beber água a cada hora". Devolve False se não for com ele."""
    comando = " ".join(comando.split()).strip(" .,!?")
    avisos = ler_ajustes().get("a_cada", [])
    if avisos and (achado := PARAR_AVISO.fullmatch(comando)):
        palavras = set(re.findall(r"\w{4,}", achado["texto"]))
        ficam = [item for item in avisos if palavras and not palavras & set(re.findall(r"\w{4,}", item["texto"].lower()))]
        if len(ficam) == len(avisos):
            return False
        salvar_ajuste("a_cada", ficam)
        falar("Pronto, não aviso mais.", pessoal=True)
        return True
    tempo = A_CADA.search(comando)
    texto = " ".join((comando[:tempo.start()] + " " + comando[tempo.end():]).split()).strip(" ,") if tempo else ""
    if comeco := re.search(r"\bme (?:lembr|avis)", texto):
        texto = texto[comeco.start():]  # "tô com sede, me avisa de..."
    pedido = PEDIDO_DE_AVISO.match(texto)
    if not pedido:
        return False
    if "de hora em hora" in tempo[0]:
        minutos = 60
    elif "meia em meia" in tempo[0]:
        minutos = 30
    else:
        valor = _QUANTOS.get(tempo["an"]) or float(tempo["an"] or 1)
        minutos = (valor + (0.5 if tempo["ameia"] else 0)) * (60 if tempo["au"].startswith("h") else 1)
    texto = pedido["texto"].strip(" .,") or "hora de dar uma pausa"
    if not 5 <= minutos <= 1440:
        falar("Esse aviso pode ser de 5 minutos até 24 horas.")
        return True
    minutos = round(minutos)
    salvar_ajuste("a_cada", [item for item in avisos if item["texto"] != texto][-9:] + [{"texto": texto, "minutos": minutos, "quando": time.time() + minutos * 60}])
    falar(f"Certo. Aviso a cada {dizer_duracao(minutos * 60)}: {texto}. Para tirar, diga: para de me lembrar de {texto}." if pedido["texto"].strip(" .,") else f"Certo. Aviso a cada {dizer_duracao(minutos * 60)} para dar uma pausa. Para tirar, diga: para de me avisar da pausa.", pessoal=True)
    return True


def avisar_a_cada():
    """Só fala com o Jarvis aberto; o que venceu com ele fechado recomeça a contar, sem avisar atrasado."""
    avisos = ler_ajustes().get("a_cada", [])
    agora = time.time()
    vencidos = [item for item in avisos if item["quando"] <= agora]
    if not vencidos:
        return
    salvar_ajuste("a_cada", [{**item, "quando": agora + item["minutos"] * 60} if item in vencidos else item for item in avisos])
    for item in vencidos:
        if agora - item["quando"] < 120:
            mostrar_barra("lembrete", {"texto": item["texto"][:1].upper() + item["texto"][1:], "quando": agora})
            falar(f"{com_tratamento('Senhor')}, {item['texto']}", na_barra=False, tom="alerta", pessoal=True)
            mostrar_barra("fim")


proximo_olhar = 0


def avisar_lembretes():
    """Chamada o tempo todo: avisa o que já passou da hora, até o que venceu com o Jarvis fechado."""
    global alarme_tocando, proximo_olhar
    if time.time() >= proximo_olhar and not alarme_tocando:
        proximo_olhar = time.time() + 5
        avisar_a_cada()
    lembretes = ler_lembretes()
    vencidos = [item for item in lembretes if item["quando"] <= time.time()]
    if not vencidos:
        return
    agora, voltam = datetime.datetime.now(), []
    for item in vencidos:
        if item.get("dias"):  # o que se repete já fica marcado para o próximo dia
            hora = datetime.datetime.fromtimestamp(item["quando"])
            voltam.append({**item, "quando": proximo_dia(hora.hour, hora.minute, item["dias"], agora).timestamp()})
    salvar_lembretes([item for item in lembretes if item not in vencidos] + voltam)
    for item in vencidos:
        atraso = time.time() - item["quando"] > 120
        if item.get("tipo") in DURACAO_ALARME and not atraso:
            alarme_tocando = {"item": item, "ate": time.time() + DURACAO_ALARME[item["tipo"]]}
            tocar_alarme()
        else:
            mostrar_barra("lembrete", item)
            try:
                winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS)
            except RuntimeError:
                pass  # sem saída de som, o aviso ainda aparece na barra
        hora = f"{datetime.datetime.fromtimestamp(item['quando']):%H:%M}"
        falar(f"Lembrete das {hora}: {item['texto']}" if atraso else f"{com_tratamento('Senhor')}, {item['texto']}", na_barra=False, tom="alerta", pessoal=True)
    if not alarme_tocando:
        mostrar_barra("fim")


def apertar(tecla, vezes=1):
    """Aperta uma tecla de mídia do teclado, como volume e próxima música."""
    for _ in range(vezes):
        win32api.keybd_event(tecla, 0, 0, 0)
        win32api.keybd_event(tecla, 0, win32con.KEYEVENTF_KEYUP, 0)


def mudar_volume(comando):
    nivel = re.search(r"\b(\d{1,3})\b", comando)
    if re.search(r"\b(?:aument\w*|sob[ea]|subir|mais)\b", comando) and not nivel:
        apertar(win32con.VK_VOLUME_UP, 5)
    elif re.search(r"\b(?:abaix\w*|baix\w*|diminu\w*|menos)\b", comando) and not nivel:
        apertar(win32con.VK_VOLUME_DOWN, 5)
    elif nivel and int(nivel[1]) <= 100:
        apertar(win32con.VK_VOLUME_DOWN, 50)  # cada toque muda 2%
        apertar(win32con.VK_VOLUME_UP, int(nivel[1]) // 2)
    elif re.search(r"\bmudo\b", comando):
        apertar(win32con.VK_VOLUME_MUTE)
        return
    else:
        falar("Diga aumentar, abaixar ou um número de zero a cem.")
        return
    falar("Volume ajustado.")


# A ajuda, por assunto. No menu, o que tem "(...)" vai para o campo de texto, para a pessoa completar; o resto já executa
ASSUNTOS = (
    ("Conversa", ("qualquer pergunta", "nova conversa", "encerrar conversa", "repete", "parar a pesquisa", "histórico de pesquisas", "histórico de mensagens", "me chama de (nome)", "meus apelidos", "fala mais formal", "seja mais resenha")),
    ("Música", ("toca (música)", "dá play", "dá play em (música)", "coloca uma música do seu gosto", "coloca a playlist (nome)", "toca músicas do (artista)", "toca o álbum (nome)", "coloca (música) na fila", "que música é essa", "curte essa música",
                "toca minhas curtidas", "pausa", "volta a tocar", "próxima música", "música anterior")),
    ("Programas e janelas", ("abre (programa, jogo ou site)", "fecha (programa)", "força o fechamento do (programa)", "maximiza o (programa)", "troca de janela", "mostra a área de trabalho", "abre meus downloads", "entra na call do (nome)", "sai da call",
                             "nova aba", "fecha a aba", "tela cheia", "fica em tela cheia", "sai da tela cheia", "vai para o outro monitor", "digita (texto)", "abre o bloco de notas e digita (texto)", "procura (assunto) no YouTube", "entra no Instagram do (nome)")),
    ("Modos", ("modo jogo", "cria o modo (nome) com (programas)", "coloca (programa) no modo (nome)", "meus modos")),
    ("Alarmes e lembretes", ("me acorda às (hora)", "me acorda às (hora) de segunda a sexta", "muda o alarme para as (hora)", "quanto falta pro alarme", "timer de (número) minutos", "me lembra de (algo) às (hora)",
                             "me lembra de (algo) a cada hora", "meus lembretes")),
    ("Tarefas e listas", ("anota (tarefa)", "minhas tarefas", "remove a tarefa (nome ou número)", "volta a tarefa", "coloca (item) na lista de compras", "minha lista de compras", "bom dia")),
    ("E-mail", ("meus e-mails", "lê o último e-mail", "lê o e-mail do (nome)", "marca todos os e-mails como lidos")),
    ("Jogos e sorteios", ("ganhei", "perdi", "como está o placar", "inicia o cronômetro", "cara ou coroa", "joga um dado", "escolhe entre (isso) e (aquilo)")),
    ("Contas, datas e notícias", ("quanto é (conta)", "quantos dias faltam para (data)", "que horas são", "previsão do tempo", "notícias", "cotação do dólar")),
    ("Computador", ("volume (número)", "brilho em (número)", "grava a tela", "abaixa o (programa)", "como está o PC", "testa a internet", "olha a minha tela e diagnostica o erro", "por que o (jogo) fechou", "tira um print", "bloqueia o PC",
                    "desliga o computador", "desliga o computador quando o jogo fechar", "esvazia a lixeira", "confere o relógio", "inicia junto com o Windows", "configurar telegram")),
    ("Voz", ("coloca a voz do Animado", "coloca a voz do Grave", "coloca a voz do coroa", "menos eco", "mais eco", "tira o eco", "fala mais devagar", "fala mais rápido", "configurar voz")),
    ("Memória e dados", ("lembra que (algo sobre você)", "o que você sabe sobre mim", "esquece que (algo)", "aprende que (palavra) quer dizer (sentido)", "esquece a palavra (palavra)", "meu dicionário", "faz uma cópia dos meus dados")))
DICAS = ("Com som alto, aperte Ctrl + Alt + J em vez de dizer meu nome.", "Depois da resposta, continue falando sem dizer meu nome.", "Dá para pedir duas coisas juntas: abre a Steam e toca um rock.")
AJUDA = tuple(linha for assunto, comandos in ASSUNTOS for linha in (assunto.upper(), "  " + "  ·  ".join(comandos))) + ("DICAS", *("  " + dica for dica in DICAS))
AJUDA_DE = re.compile(r"(?:(?:me|jarvis) )*(?:(?:ajuda|comandos|mostra os comandos|lista de comandos|o que (?:eu )?(?:posso|dá pra|dá para) (?:falar|pedir|fazer)|o que você (?:sabe fazer|faz|pode fazer)) )(?:com |de |do |da |dos |das |sobre |no |na |em |para |a |o |as |os |meus? |minhas? )*(?P<a>[\w -]+)")
_PALAVRAS_DO_ASSUNTO = {"Conversa": "conversa papo", "Música": "música spotify som playlist", "Programas e janelas": "programa aplicativo janela navegador aba app", "Modos": "modo", "Alarmes e lembretes": "alarme lembrete despertador timer",
                        "Tarefas e listas": "tarefa lista compra", "E-mail": "email mail gmail", "Jogos e sorteios": "jogo placar sorteio cronômetro partida", "Contas, datas e notícias": "conta data notícia clima tempo matemática",
                        "Computador": "computador pc tela internet volume", "Voz": "voz eco fala", "Memória e dados": "memória dado"}


def assunto_da_ajuda(texto):
    palavras = {re.sub(r"s$", "", palavra) for palavra in sem_enfeite(texto.replace("-", "")).split()}
    return next(((assunto, comandos) for assunto, comandos in ASSUNTOS
                 if palavras & {re.sub(r"s$", "", palavra) for palavra in sem_enfeite(_PALAVRAS_DO_ASSUNTO[assunto]).split()}), None)


# ---------- Opções do próprio Jarvis: iniciar com o Windows, cópia dos dados e relógio ----------
INICIAR_JUNTO = re.compile(r"(?:(?:por favor|você|eu|quero|que|pode|jarvis|para de|parar de|não|se) )*(?P<verbo>(?:inici|abr|lig|comec|deslig|tir|desativ)\w*) (?:(?:você|sozinho|automaticamente|o|a|jarvis|de|mais|sempre|para|início|inicialização) )*(?:(?:junto )?(?:com|quando (?:eu )?(?:ligar|abrir|iniciar)) )(?:o )?(?:meu )?(?:windows|pc|computador)(?: (?:ligar|iniciar|por favor|jarvis|sozinho))*")
COPIAR_DADOS = re.compile(r"(?:(?:por favor|você|eu|quero|que|pode|jarvis) )*(?:(?:faz|faça|fazer|cria|criar|salva|salvar|guarda|guardar) )(?:(?:uma?|o) )?(?:cópia|backup)(?: de segurança)?(?: (?:dos|de|do|das))?(?: (?:meus|minhas|seus|teus))?(?: (?:dados|coisas|jarvis|tudo|memórias))?(?: (?:do jarvis|por favor|agora))*")
CONFERIR_RELOGIO = re.compile(r"(?:(?:por favor|você|pode|jarvis) )*(?:(?:confer|verific|olh|test)\w* (?:se )?)?(?:o |a )?(?:relógio|hora|horário)(?: (?:do|da|no|deste|desse) (?:meu )?(?:pc|computador|windows|relógio))?(?: (?:está|tá) (?:cert[oa]|errad[oa]|atrasad[oa]|adiantad[oa]))?")
FALTA_PRO_ALARME = re.compile(r"(?:(?:jarvis|e|me|diz|fala) )*(?:quanto (?:tempo )?(?:falta|resta)|falta (?:muito|quanto))(?: (?:tempo|para|pra|pro|o|a|no|do|tocar|acabar|terminar|próximo))* (?P<tipo>alarme|despertador|timer|temporizador|lembrete)(?: (?:tocar|acabar|terminar|despertar))?")
DADOS_PESSOAIS = ("tarefas.txt", "lembretes.json", "listas.json", "partidas.json", "memorias.json", "dicionario.json", "modos.json", "ajustes.json", "voz.json", "tratamento.txt", "cidade.txt", "pesquisas.json")
relogio_errado = None  # segundos de diferença para a hora da internet, quando for muito


def atalho_de_inicio():
    return os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup", "Jarvis.lnk")


def inicia_junto():
    return os.path.exists(atalho_de_inicio())


def iniciar_junto(ligar):
    """Cria ou tira o atalho do Jarvis na pasta de inicialização deste usuário. Não precisa de administrador."""
    if not ligar:
        if inicia_junto():
            os.remove(atalho_de_inicio())
        return True
    programa = os.path.join(PASTA, "Jarvis.exe")
    if not os.path.exists(programa):
        return False
    import win32com.client
    atalho = win32com.client.Dispatch("WScript.Shell").CreateShortCut(atalho_de_inicio())
    atalho.TargetPath, atalho.WorkingDirectory = programa, PASTA
    atalho.Save()
    return True


def copiar_dados():
    """Um zip com os dados do Jarvis, só neste computador. Senhas e acessos do Spotify e do e-mail ficam de fora."""
    pasta = os.path.join(PASTA, "copias")
    os.makedirs(pasta, exist_ok=True)
    caminho = os.path.join(pasta, f"Jarvis {datetime.datetime.now():%Y-%m-%d %H-%M-%S}.zip")
    with TRAVA, zipfile.ZipFile(caminho + ".novo", "w", zipfile.ZIP_DEFLATED) as pacote:
        for nome in DADOS_PESSOAIS:
            if os.path.exists(os.path.join(PASTA, nome)):
                pacote.write(os.path.join(PASTA, nome), nome)
    os.replace(caminho + ".novo", caminho)
    return caminho


def diferenca_do_relogio():
    """Segundos que o relógio do PC está adiantado (ou atrasado, se negativo). None sem internet."""
    try:
        with urllib.request.urlopen(urllib.request.Request("https://www.google.com", method="HEAD", headers={"Cache-Control": "no-cache"}), timeout=8) as resposta:
            return time.time() - parsedate_to_datetime(resposta.headers["Date"]).timestamp()
    except (OSError, TypeError, ValueError):
        return None


def conferir_relogio():
    """Roda ao abrir, em segundo plano: com a hora errada, alarmes e lembretes tocam na hora errada."""
    global relogio_errado
    diferenca = diferenca_do_relogio()
    if diferenca is not None and abs(diferenca) > 120:
        relogio_errado = diferenca


def falar_do_relogio(diferenca):
    quanto = dizer_duracao(round(abs(diferenca) / 60) * 60)
    falar(f"Atenção: o relógio do PC está {quanto} {'adiantado' if diferenca > 0 else 'atrasado'}, e os alarmes vão tocar na hora errada. "
          "Clique com o botão direito no relógio, abra Ajustar data e hora e aperte Sincronizar agora.")


def comando_de_organizacao(comando):
    if desligar_quando_fechar(" ".join(comando.split()).strip(" .,!?")):
        return True
    """Ajuda por assunto e opções do próprio Jarvis. Devolve False se não for nada disso."""
    comando = " ".join(comando.split()).strip(" .,!?")
    if (achado := AJUDA_DE.fullmatch(comando)) and (certo := assunto_da_ajuda(achado["a"])):
        print(certo[0].upper() + "\n  " + "\n  ".join(certo[1]))
        falar(f"Estes são os comandos de {certo[0][:1].lower() + certo[0][1:]}. Por exemplo: {next((item for item in certo[1][1:] if '(' not in item), certo[1][0])}.")
        return True
    if achado := FALTA_PRO_ALARME.fullmatch(comando):
        tipos = {"alarme": ("alarme",), "despertador": ("alarme",), "lembrete": ("lembrete", None)}.get(achado["tipo"], ("timer",))
        proximo = min((item["quando"] for item in ler_lembretes() if item.get("tipo") in tipos and item["quando"] > time.time()), default=None)
        if not proximo:
            falar(f"Não tem nenhum {achado['tipo']} marcado.")
        else:
            falta = proximo - time.time()
            falar(f"{'Falta' if falta < 120 or 3600 <= falta < 7200 else 'Faltam'} {dizer_duracao(falta if falta < 120 else falta // 60 * 60)}. Toca às {datetime.datetime.fromtimestamp(proximo):%H:%M}.")
        return True
    if achado := INICIAR_JUNTO.fullmatch(comando):
        ligar = not re.match(r"deslig|tir|desativ", achado["verbo"]) and not re.search(r"\b(?:não|para de|parar de)\b", comando)
        try:
            if iniciar_junto(ligar):
                falar("Certo. Vou abrir sozinho quando o PC ligar." if ligar else "Certo. Não abro mais sozinho com o PC.")
            else:
                falar("Não encontrei o Jarvis.exe na minha pasta.")
        except Exception as erro:
            print(f"Erro: {erro}")
            falar("O Windows não deixou mudar isso.")
        return True
    if COPIAR_DADOS.fullmatch(comando):
        try:
            caminho = copiar_dados()
            print(f"Cópia: {caminho}")
            falar("Pronto. Guardei uma cópia dos seus dados na pasta copias, dentro da minha pasta.")
        except OSError as erro:
            print(f"Erro: {erro}")
            falar("Não consegui guardar a cópia.")
        return True
    if CONFERIR_RELOGIO.fullmatch(comando) and re.search(r"\b(?:confer|verific|test|cert|errad|atrasad|adiantad)", comando):
        diferenca = diferenca_do_relogio()
        if diferenca is None:
            falar("Não consegui ver a hora da internet.")
        elif abs(diferenca) > 120:
            falar_do_relogio(diferenca)
        else:
            falar("O relógio do PC está certo.")
        return True
    return False


# O cartão no topo da tela: cabe só o principal; a lista inteira vai para a janela
AJUDA_CURTA = ("qualquer pergunta, ou só bater papo", "toca (música)  ·  toca uma do seu gosto  ·  pausa", "que música é essa  ·  coloca (música) na fila", "abre (programa, jogo ou site)  ·  fecha (programa)",
               "me acorda às 7  ·  me lembra de (algo) às 15 horas", "anota (tarefa)  ·  coloca leite na lista de compras", "ganhei  ·  perdi  ·  como está o placar", "quanto é 15% de 230  ·  quantos dias faltam pro Natal",
               "previsão do tempo  ·  notícias  ·  meus e-mails", "modo jogo  ·  como está o PC  ·  olha a minha tela", "lembra que (algo)  ·  o que você sabe sobre mim", "coloca a voz do Animado  ·  menos eco  ·  volume 40", "som alto? aperte Ctrl + Alt + J e fale")


def buscar_noticias(assunto=""):
    """As três primeiras manchetes do Google Notícias."""
    endereco = "https://news.google.com/rss" + ("/search" if assunto else "")
    campos = {"hl": "pt-BR", "gl": "BR", "ceid": "BR:pt-419", **({"q": assunto} if assunto else {})}
    with urllib.request.urlopen(endereco + "?" + urllib.parse.urlencode(campos), timeout=10) as resposta:
        itens = xml.etree.ElementTree.fromstring(resposta.read()).iter("item")
    noticias = []
    for item in itens:
        fonte = item.findtext("source") or ""
        titulo = (item.findtext("title") or "").strip().removesuffix(" - " + fonte)
        if titulo:
            noticias.append({"titulo": titulo, "fonte": fonte, "link": item.findtext("link") or ""})
        if len(noticias) == 3:
            break
    return noticias


def falar_noticias(comando):
    assunto = re.search(r"\bsobre (.+)", comando)
    try:
        noticias = buscar_noticias(assunto.group(1).strip() if assunto else "")
    except Exception as erro:
        print(f"Erro nas notícias: {erro}")
        falar("Não consegui buscar as notícias.")
        return
    if not noticias:
        falar("Não encontrei notícias.")
        return
    for i, noticia in enumerate(noticias):
        mostrar_barra("noticias", {"lista": noticias, "atual": i})
        falar(noticia["titulo"], na_barra=False, de_fora=True)
    if pesquisador:  # para dar para perguntar "fala mais sobre a segunda"
        lista = "\n".join(f"{i}. {noticia['titulo']}" for i, noticia in enumerate(noticias, 1))
        pesquisador.sessao = (pesquisador.sessao + [{"quando": time.time(), "pergunta": comando, "texto": lista}])[-4:]


# ---------- Pesquisa na internet ----------
ARQUIVO_PESQUISA = os.path.join(PASTA, "pesquisa.py")      # o serviço, em outro processo
ARQUIVO_HISTORICO = os.path.join(PASTA, "pesquisas.json")  # só neste computador
CREDENCIAIS = ("Jarvis/Gemini", "Jarvis/Tavily")           # no Gerenciador de Credenciais do Windows
pesquisador = None  # criado ao abrir a janela
PERGUNTA = (r"^(?:e |mas |então )?(?:quem|qual|quais|quant[oa]s?|quando|onde|aonde|por ?qu[eê]|como|(?:d?[oe] |com |em |para |pra )?"
            r"qu[eê]|(?:me )?(?:explica|explique|diga|diz|fala|conta)|compar[ae]|resum[ae]|é verdade|existe|"
            r"você sabe (?:quem|qual|quais|quando|onde|como|se|por)|descubra|descobre|verifi(?:ca|que))\b")
# Perguntas que o próprio Jarvis responde, sem internet
DO_JARVIS = (r"\bque horas (?:são|é)?(?: agora| aí| por favor)*$|\bque dia\b.*\bhoje\b|\bhoje é que dia\b|\bdata de hoje\b|"
             r"\bmeus?\b|\bminhas?\b|\blembretes?\b|\btarefas?\b|\bnotícias?\b|\bmanchetes?\b|\be-?mails?$|"
             r"^(?!como\b|por ?qu).*\b(?:alarmes?|despertador)\b|\bo que você (?:sabe|pode|consegue)\b|\bo (?:volume|som)$|\bhistórico\b|" + PEDIDO_CLIMA)
MUDA_RAPIDO = (r"\b(?:hoje|agora|atual|atualmente|últim[oa]s?|preço|custa|cotação|dólar|euro|bitcoin|placar|jogos?|resultado|"
               r"notícias?|aconteceu|acontecendo|ontem|amanhã|semana)\b")
DEPENDE = r"\b(?:ele|ela|eles|elas|dele|dela|deles|delas|isso|isto|esse|essa|esses|essas|nele|nela|lá)\b|^(?:e|mas|então) "


def tem_chave():
    try:
        win32cred.CredRead(CREDENCIAIS[0], win32cred.CRED_TYPE_GENERIC)
        return True
    except pywintypes.error:
        return False


def ler_historico():
    try:
        dados = ler_gravado(ARQUIVO_HISTORICO, json.loads)
        return [item for item in dados if isinstance(item, dict) and {"quando", "pergunta", "texto", "resumo"} <= set(item)]
    except (OSError, ValueError, TypeError):
        return []


def salvar_historico(lista):
    gravar(ARQUIVO_HISTORICO, json.dumps(lista[-200:], ensure_ascii=False, indent=1))


# (o que a ordem faz, o que a pessoa precisa ter dito)
SO_TEXTO = re.compile(r"(?:digita|anota|me lembra de|coloca .+ na lista) ")  # "me lembra de desligar o fogão" não desliga nada
DELICADO = ((r"^digita ", r"\b(?:digit|escrev)\w*"),
            (r"\b(?:fech|forç|encerr)\w*", r"\b(?:fech|forç|encerr|sai|mata|matar|derrub|some|sum|tir|desl)\w*"),
            (r"\b(?:deslig|reinici|suspend|dormir|bloque)\w*", r"\b(?:deslig|reinici|suspend|dormir|bloque|trav|desativ|apag|tir)\w*"),
            (r"\b(?:apag|limp|esquec|esqueç|zer|exclu|delet|cancel|remov|tir)\w*", r"\b(?:apag|limp|esquec|esqueç|zer|exclu|delet|cancel|remov|tir|desmarc|sem|para|pare|desist|comprei|não)\w*"),
            (r"\b(?:marc\w+ .*lid[oa]s?|curt\w+|descurt\w+)", r"\b(?:lid[oa]s?|curt|descurt|salv|gost|amei|favorit|like)\w*"))
# Sair do Jarvis, e-mail em massa sem a palavra, e endereço de site dito pela IA
NUNCA_PELA_IA = re.compile(r"^(?:jarvis )?(?:sair|desligar|encerrar|tchau)$|\bponto (?:com|net|org|br)\b|\w\.\w{2,}|https?:|\btudo sobre mim\b", re.I)


def para_falar(texto, limite=900):
    """O que é lido em voz alta. Se for comprido, para no fim de uma frase, e não no meio."""
    if len(texto) <= limite:
        return texto
    corte = max(texto.rfind(fim, 0, limite) for fim in (". ", "! ", "? "))
    return texto[:corte + 1] if corte > limite // 3 else texto[:limite].rsplit(" ", 1)[0]


# Os últimos pedidos que o Jarvis executou, só na memória: "agora fecha ela", "faz de novo"
feitos = collections.deque(maxlen=8)
PARTICULAR = re.compile(r"\b(?:e-?mails?|lembr\w+|anot\w+|tarefas?|listas?|digit\w+|senha|escrev\w+|esque[cç]\w+|acord\w+|memórias?)\b")
USA_ESTADO = re.compile(r"\b(?:abert[oa]s?|abr\w+|fech\w+|encerr\w+|minimi\w+|maximi\w+|jogos?|programas?|aplicativos?|pc|computador|el[ea]s?|isso|tudo|resto|outr[oa]s?|de novo|outra vez|volume|abaix\w+|aument\w+|alto|baixo|som|trav\w+|lent[oa])\b", re.I)
SOBRE_ELE = re.compile(r"(?P<acao>(?:fech|minimiz|maximiz|abr|encerr)\w*) (?P<quem>el[ea]|o mesmo)(?P<fim>(?: (?:de novo|agora|aí|já|por favor|também|pra mim|outra vez))*)")


def programas_na_tela():
    """Só os nomes dos programas abertos; títulos de janela podem ter coisa particular."""
    nomes = {}
    for opcoes, grupo, _ in janelas_abertas():
        nomes.setdefault(grupo, re.sub(r"[™®©]", "", "Explorador de Arquivos" if "pasta" in opcoes else opcoes[-1]).strip())
    return list(dict.fromkeys(nomes.values()))[:15]


def estado_para_ia(pergunta):
    """O que a IA precisa saber do computador, só quando o pedido parece ser sobre ele."""
    if not USA_ESTADO.search(pergunta):
        return ""
    linhas = []
    try:
        if abertos := programas_na_tela():
            linhas.append("Programas abertos: " + ", ".join(abertos))
    except Exception:
        pass  # sem isso ele só entende um pouco menos
    recentes = [comando for quando, comando in list(feitos) if time.time() - quando < 900]
    if recentes:
        linhas.append("Últimos pedidos já executados, do mais antigo ao mais novo: " + "; ".join(recentes))
    return "\n".join(linhas)


LEMBRA_ANTES = re.compile(r"\b(?:convers(?:amos|ou|ando|a)|fal(?:amos|ou|ei|ando)|pergunt(?:ei|amos)|diss(?:e|emos)|respond(?:eu|ido))\b.*\b(?:ontem|anteontem|hoje|antes|aquele dia|outro dia|última|últimas|semana|noite|mais cedo|manhã|tarde)\b"
                          r"|\b(?:ontem|anteontem|outro dia|última vez|mais cedo|hoje)\b.*\b(?:convers|fal(?:amos|ou|ei)|pergunt(?:ei|amos)|diss(?:e|emos))\w*|(?<!me )\b(?:lembra|recorda) (?:d[eao]|d?aquel[ea]|quando|o que|que (?:eu|a gente))\b|\bo que (?:eu|a gente) (?:te |já |andou |andei )*(?:pergunt|convers|fal)\w+", re.I)


def conversas_antigas(pergunta):
    """Resumo das últimas conversas, só quando a pergunta é sobre elas. O que era pessoal não vai."""
    if not LEMBRA_ANTES.search(pergunta):
        return []
    return [f"{datetime.datetime.fromtimestamp(item['quando']):%d/%m %H:%M} ele: {(item.get('entendido') or item['pergunta'])[:140]} / você: {item['resumo'][:160]}"
            for item in ler_historico()[-40:] if not item.get("pessoal")]


def trocar_ele(comando):
    """"Fecha ela", logo depois de "abre a Steam", é "fecha a Steam"."""
    achado = SOBRE_ELE.fullmatch(comando.strip(" .,!?"))
    if not achado:
        return comando
    for quando, feito in reversed(list(feitos)):
        if time.time() - quando < 900 and (alvo := re.match(r"(?:.* )?(?:abr|fech|minimiz|maximiz|encerr)\w* (?P<nome>(?:[oa] )?\w.*)$", feito)) and not SOBRE_ELE.fullmatch(feito):
            return f"{achado['acao']} {alvo['nome']}"
    return comando


class Pesquisador:
    """Cuida do processo de pesquisa: um por vez, que pode ser interrompido e não deixa nada na memória."""
    LIMITE = 130  # segundos; o serviço para sozinho antes disso

    def __init__(self, janela):
        self.janela = janela
        self.trava = threading.Lock()
        self.numero = 0         # cada pesquisa tem um número; resposta de número antigo é ignorada
        self.etapa = None       # o que está fazendo agora, ou None se parado
        self.trabalho = None
        self.reserva = None     # serviço já aberto, esperando a próxima pergunta
        self.falado = False     # o pedido atual veio da voz, e não do teclado
        self.continuando = False  # veio na continuação da conversa, sem o nome
        self.ignorou = False    # a IA achou que a última frase não era com o Jarvis
        self.mb = 0             # memória usada pela última pesquisa, para diagnóstico
        self.prontas = queue.Queue()  # respostas esperando para serem faladas
        # Perguntas e respostas desta conversa, para dar contexto. Se o Jarvis acabou de ser reaberto, continua de onde parou
        self.sessao = [item for item in ler_historico()[-10:] if 0 <= time.time() - item["quando"] < 900 and not item.get("pessoal")]
        self.seguindo = False   # ouvindo a continuação da conversa, sem precisar do nome
        self.obedecendo = False  # executando uma ordem que a IA entendeu: se ninguém atender, não volta para ela

    def em_conversa(self):
        sessao = self.sessao
        return bool(self.seguindo or self.etapa or (sessao and time.time() - sessao[-1]["quando"] < 1800))

    def esquecer(self):
        self.parar()
        self.sessao = []
        while True:
            try:
                self.prontas.get_nowait()
            except queue.Empty:
                return

    def configurada(self):
        return os.path.exists(ARQUIVO_PESQUISA) and tem_chave()

    def perguntar(self, pergunta, de_novo=False, diagnostico=None):
        if self.obedecendo and not diagnostico:
            falar("Não peguei esse pedido. Diga de outro jeito.")
            return
        if pergunta == sem_xingo[0]:
            pergunta = sem_xingo[1]
        self.parar()
        guardada = None if de_novo or diagnostico or self.continuando or memorias_para(pergunta) else self.no_cache(pergunta)
        if guardada:
            self.entregar({**guardada, "cache": True}, pelo_celular())
            return
        contexto = [{"pergunta": item.get("entendido") or item["pergunta"],
                     "resposta": item["texto"] + (f"\n(Segredo que você escolheu e não contou: {item['segredo']})" if item.get("segredo") else "")} for item in self.sessao
                    if time.time() - item["quando"] < 1800][-10:]
        with self.trava:
            self.numero += 1
            numero, self.etapa = self.numero, "Analisando o erro..." if diagnostico else "Pensando..."
        threading.Thread(target=self.rodar, args=(numero, pergunta, contexto, diagnostico, pelo_celular()), daemon=True).start()

    @staticmethod
    def normal(pergunta):
        return " ".join(re.findall(r"\w+", pergunta.lower()))

    def no_cache(self, pergunta):
        """Reaproveita uma resposta recente, se a pergunta se entende sozinha."""
        if re.search(DEPENDE, pergunta) or len(pergunta.split()) < 3:
            return None
        validade = 600 if re.search(MUDA_RAPIDO, pergunta) else 86400
        for item in reversed(ler_historico()):
            if self.normal(item["pergunta"]) == self.normal(pergunta):
                return item if 0 <= time.time() - item["quando"] < validade else None
        return None

    def parar(self):
        """Interrompe na hora: fecha o processo e o navegador que ele tiver aberto."""
        with self.trava:
            ativa, trabalho = self.etapa is not None, self.trabalho
            self.numero += 1
            self.etapa = self.trabalho = None
            if trabalho:
                try:
                    win32job.TerminateJobObject(trabalho, 1)
                except pywintypes.error:
                    pass
        return ativa

    @staticmethod
    def abrir():
        """Abre o serviço, que fica esperando a pergunta. O Windows encerra tudo junto se o Jarvis fechar."""
        trabalho = win32job.CreateJobObject(None, "")
        limites = win32job.QueryInformationJobObject(trabalho, win32job.JobObjectExtendedLimitInformation)
        limites["BasicLimitInformation"]["LimitFlags"] = win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        win32job.SetInformationJobObject(trabalho, win32job.JobObjectExtendedLimitInformation, limites)
        pasta = tempfile.mkdtemp(prefix="jarvis_pesquisa_")  # tudo que for temporário fica aqui e some no fim
        processo = subprocess.Popen([sys.executable, ARQUIVO_PESQUISA], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, encoding="utf-8", cwd=PASTA,
                                    creationflags=subprocess.CREATE_NO_WINDOW,
                                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "TEMP": pasta, "TMP": pasta})
        # Entra no grupo antes de receber a pergunta, ou seja, antes de abrir qualquer navegador
        win32job.AssignProcessToJobObject(trabalho, int(processo._handle))
        return processo, trabalho, pasta

    @staticmethod
    def fechar(processo, trabalho, pasta):
        processo.kill()
        processo.wait()
        processo.stdout.close()
        try:
            win32job.TerminateJobObject(trabalho, 1)  # nada sobrevive à pesquisa
        except pywintypes.error:
            pass
        for _ in range(15):  # o Windows demora um pouco para soltar os arquivos do navegador
            shutil.rmtree(pasta, ignore_errors=True)
            if not os.path.exists(pasta):
                break
            time.sleep(0.2)

    def aquecer(self):
        """Deixa um serviço aberto esperando; se não for usado em 1 minuto, fecha."""
        if self.reserva or not self.configurada():
            return
        self.reserva = "abrindo"

        def abrir():
            try:
                nova = self.abrir()
            except (OSError, pywintypes.error):
                self.reserva = None
                return
            self.reserva = nova
            time.sleep(60)
            if self.pegar_reserva(nova):
                self.fechar(*nova)
        threading.Thread(target=abrir, daemon=True).start()

    def pegar_reserva(self, esta=None):
        with self.trava:
            reserva = self.reserva
            if not isinstance(reserva, tuple) or (esta and reserva is not esta):
                return None
            self.reserva = None
            return reserva

    def conversar(self, pedido, numero=None):
        """Roda o serviço e devolve cada recado dele."""
        processo, trabalho, pasta = self.pegar_reserva() or self.abrir()
        fim = threading.Timer(self.LIMITE, processo.kill)
        fim.daemon = True
        fim.start()
        try:
            with self.trava:
                if numero is not None:
                    if numero != self.numero:
                        return
                    self.trabalho = trabalho
            processo.stdin.write(json.dumps(pedido) + "\n")
            processo.stdin.close()
            for linha in processo.stdout:
                try:
                    yield json.loads(linha)
                except ValueError:
                    continue
            usado = win32job.QueryInformationJobObject(trabalho, win32job.JobObjectExtendedLimitInformation)
            yield {"tipo": "medida", "mb": round(usado["PeakJobMemoryUsed"] / 2 ** 20)}
        finally:
            fim.cancel()
            self.fechar(processo, trabalho, pasta)

    @staticmethod
    def cidade_se_preciso(pergunta, contexto):
        """A cidade só sai do computador quando a conversa é sobre o lugar onde o usuário está."""
        conversa = " ".join([pergunta] + [item["pergunta"] for item in contexto[-2:]]).lower()
        return minha_cidade() if re.search(PERTO, conversa) else ""

    def rodar(self, numero, pergunta, contexto, diagnostico=None, remoto=False):
        comeco, entregue, erro = time.time(), False, None
        # Resposta que usa as memórias ou a tela do usuário é pessoal: a voz não passa pela Fish Audio
        lembradas = memorias_para(pergunta, contexto)
        pessoal = bool(lembradas or diagnostico)
        try:
            for recado in self.conversar({"pergunta": pergunta, "historico": contexto, "diagnostico": diagnostico, "falado": self.falado, "continuando": self.continuando,
                                          "outras": ouvidas["outras"] if self.falado and ouvidas["frase"] and ouvidas["frase"] in pergunta.lower() else [],
                                          "tratamento": tratamento, "jeito": ajuste_do_jeito, "memorias": lembradas,
                                          "dicionario": dicionario.sentidos_para(pergunta) if dicionario else [],
                                          "estado": estado_para_ia(pergunta), "passado": conversas_antigas(pergunta), "cidade": self.cidade_se_preciso(pergunta, contexto)}, numero):
                if numero != self.numero:
                    return
                if recado["tipo"] == "etapa":
                    self.etapa = recado["texto"]
                    mostrar_barra("pensando", recado["texto"])
                elif recado["tipo"] == "comeco":
                    if locutor and not remoto:
                        locutor.preparar(para_falar(recado["resumo"]), pessoal=pessoal)
                elif recado["tipo"] == "aviso":
                    print(recado["texto"])
                elif recado["tipo"] == "erro":
                    erro = recado["texto"]
                elif recado["tipo"] == "medida":
                    self.mb = recado["mb"]
                elif recado["tipo"] == "resposta" and recado.get("ignorar"):
                    with self.trava:
                        if numero != self.numero:
                            return
                        self.etapa = self.trabalho = None
                    self.ignorou = True
                    print("(Não pareceu ser comigo. Para continuar, diga \"Jarvis\".)")
                    mostrar_barra("fim")
                    return
                elif recado["tipo"] == "resposta" and recado.get("fazer"):
                    with self.trava:
                        if numero != self.numero:
                            return
                        self.etapa = self.trabalho = None
                    if recado.get("entendido"):
                        self.janela.fila_tela.put({"corrigir": (arrumar(pergunta), recado["entendido"])})
                    self.prontas.put({"fazer": recado["fazer"], "pergunta": pergunta, "resposta": recado.get("texto"), "remoto": remoto})
                    return
                elif recado["tipo"] == "resposta":
                    # Entrega já: fechar o navegador e limpar os arquivos pode levar uns segundos
                    with self.trava:
                        if numero != self.numero:
                            return
                        self.etapa = None
                    entregue = True
                    item = {"quando": time.time(), "pergunta": pergunta, "pessoal": pessoal, "segundos": round(time.time() - comeco),
                            **{campo: recado.get(campo) for campo in ("texto", "resumo", "fontes", "indisponiveis",
                                                                      "pesquisou", "segredo")}}
                    entendido = recado.get("entendido")
                    if entendido:
                        self.janela.fila_tela.put({"corrigir": (arrumar(pergunta), entendido)})
                        item["entendido"] = entendido
                    self.entregar(item, remoto)
                    with TRAVA:
                        try:
                            salvar_historico(ler_historico() + [item])
                        except OSError:
                            print("(Não consegui guardar esta pesquisa no histórico.)")
        except (OSError, pywintypes.error) as falha:
            erro = f"Não consegui iniciar a pesquisa ({type(falha).__name__})."
        with self.trava:
            if numero != self.numero:
                return
            self.etapa = self.trabalho = None
        if not entregue:
            self.prontas.put({"erro": erro or "A pesquisa foi encerrada sem resposta. Tente de novo.", "remoto": remoto})

    def entregar(self, item, remoto=False):
        self.sessao = (self.sessao + [{**item, "quando": time.time()}])[-10:]
        if locutor and not remoto:
            if not locutor.ja_preparada(para_falar(item["resumo"])):
                locutor.preparar(para_falar(item["resumo"]), pessoal=bool(item.get("pessoal")))  # a voz já vai sendo gerada enquanto o microfone termina de escutar
        self.prontas.put({**item, "remoto": remoto})

    def falar_prontas(self):
        """Chamada pelo ciclo de voz, para duas falas nunca se misturarem. Devolve se falou alguma coisa."""
        falou = False
        while not self.prontas.empty():
            item, falou = self.prontas.get(), True
            origem.celular = item.get("remoto", False)
            celular.quieto, antes = True, perguntas_abertas()
            if "erro" in item:
                falar(item["erro"], tom="alerta")
            elif "fazer" in item:
                self.obedecer(item["fazer"], item["pergunta"])
                if item.get("resposta") and not esperando_sim and not aguardando_musica:
                    falar(para_falar(item["resposta"]))
            else:
                self.mostrar_falando(item)
            if pelo_celular():
                terminar_pedido(antes)
                origem.celular = False
            mostrar_barra("fim")
        return falou

    def obedecer(self, ordens, pergunta):
        """Executa as ordens que a IA entendeu. O que apaga, fecha ou desliga só vale se a pessoa tiver dito isso."""
        ordens = [ordem.strip() if ordem.lower().startswith("digita ") else ordem.lower().strip() for ordem in ([ordens] if isinstance(ordens, str) else ordens)]
        certas = [ordem for ordem in ordens if not NUNCA_PELA_IA.search(ordem) and all(
            re.search(jeitos, pergunta, re.I) for delicado, jeitos in (DELICADO[:1] if SO_TEXTO.match(ordem) else DELICADO) if re.search(delicado, ordem))]
        if not certas:
            falar("Não entendi direito esse pedido. Diga de outro jeito.")
            return
        fechar = [ordem for ordem in certas if re.match(r"(?:fech|encerr)\w+ ", ordem)]
        if fechar and re.search(r"\b(?:tudo|tod[oa]s|resto|outr[oa]s|menos|exceto|não (?:for|seja|é))\b", pergunta, re.I):
            # Aqui quem escolheu os programas foi a IA: a pessoa confere antes
            global esperando_sim
            falar(f"Posso fechar {juntar([re.sub(r'^.*? (?:[oa]s? )?', '', ordem, count=1) for ordem in fechar])}?")
            esperando_sim = "fechar", fechar, time.time() + 30
            return
        print(f"(Entendi como: {' / '.join(certas)})")
        self.obedecendo = True
        try:
            for i, ordem in enumerate(certas):
                antes, janela = (esperando_sim, esperando_tela), win32gui.GetForegroundWindow()
                executar(ordem)
                if re.match(r"abr\w+ ", ordem) and i + 1 < len(certas) and certas[i + 1].startswith("digita "):
                    if not esperar_programa(janela):
                        falar("O programa demorou para abrir, então não digitei nada.")
                        break
                if aguardando_musica or montando_modo or (esperando_sim and esperando_sim is not antes[0]) or (esperando_tela and esperando_tela is not antes[1]):
                    if certas[i + 1:]:
                        print(f"(Ficou faltando: {' / '.join(certas[i + 1:])})")
                    break  # ele fez uma pergunta: a resposta vem antes do resto
        finally:
            self.obedecendo = False

    ESPERAR_VOZ = 2.5  # segundos; passou disso, o texto aparece mesmo sem som

    def mostrar_falando(self, item):
        """Mostra a resposta no instante em que a voz começa."""
        uma_vez = threading.Lock()

        def mostrar():
            if uma_vez.acquire(blocking=False):
                self.janela.fila_tela.put({"pesquisa": item})
                mostrar_barra("pesquisa", item)
        if pelo_celular():
            mostrar()
            fontes = [f"[{i}] {fonte['titulo'][:90]}\n{fonte['link']}" for i, fonte in enumerate(item.get("fontes") or [], 1)]
            celular.mandar(item["texto"], "\n\nFontes:\n" + "\n".join(fontes) if fontes else "")
            return
        if not (locutor and locutor.ligada):
            mostrar()
            return
        limite = threading.Timer(self.ESPERAR_VOZ, mostrar)
        limite.daemon = True
        limite.start()
        try:
            falar_neural(para_falar(item["resumo"]), pessoal=bool(item.get("pessoal")), ao_comecar=mostrar)
        finally:
            limite.cancel()
            mostrar()


# Como o microfone costuma escrever os nomes das vozes
NOMES_DAS_VOZES = {"animado": r"animad[oa]", "dash": r"d[aeé]s?h|d[aeé]sh?i?", "expressivo": r"expressiv[oa]", "locutor": r"locutor(?: de propaganda)?|propaganda",
                   "grave": r"(?:mais )?grave", "fernando will": r"fernando(?: (?:will?|uil|vil|o?uill?))?", "alex": r"[aá]le(?:x|ks|cs)", "veterano": r"veteran[oa]",
                   "otávio": r"ot[áa]vio|coroa(?: da sinuca)?|velho"}
VOZ_PEDIDA = re.compile(r"(?:(?:por favor|jarvis|agora|você|pode|quero|queria|que|eu|então|cara) )*(?:(?:troc|mud|coloc|coloqu|bot|põe|us|volt|deix|fal)\w* )?(?:(?:a|de|sua|tua|pra|para|com|na|o) )*"
                        r"voz (?:(?:do|de|da|para|pra|pro|a|o) )*(.+?)(?: (?:por favor|agora|de novo|aí|jarvis))*")


def voz_pedida(comando):
    """"Coloca a voz do Animado": devolve o código da voz, ou None se não for isso."""
    achado = VOZ_PEDIDA.fullmatch(" ".join(comando.split()).strip(" .,!?"))
    if not achado:
        return None
    for codigo, nome in servico_de_voz.VOZES_FISH.items():
        nome = nome.split(",")[0].lower()
        if re.fullmatch(NOMES_DAS_VOZES.get(nome, re.escape(nome)), achado[1]):
            return codigo
    return None


_ECO_ANTES = (r"(?:(?:por favor|você|tu|pode|podia|consegue|quero|queria|agora|que|eu|então|cara|mano|fala|fale|jarvis|está|tá|ficou|ainda|é|a (?:sua |tua )?voz|com|aí|só|dá (?:uma|para|pra)) )*"
              r"(?:(?:tir|remov|deslig|desativ|lig|ativ|coloc|coloqu|bot|põe|deix|aument|diminu|abaix|baix|reduz|volt|diminuíd)\w* )?(?:(?:o|a|de|do|da|com|um|uma|esse|essa|mais|menos|muito|muita|demais|sem|na|pouco|pouquinho|bocado|tanto) )*")
_ECO_DEPOIS = r"(?: (?:da|na|de|do|sua|tua|voz|garagem|aí|agora|demais|um|pouco|pouquinho|mais|menos|cara|mano|por favor|jarvis|pra mim|para mim))*"
ECO = re.compile(_ECO_ANTES + r"(?:ecos?|ecozinho|echo|efeito (?:da |de )?(?:garagem|voz|eco|filme)|voz de (?:garagem|filme))" + _ECO_DEPOIS)
# O microfone costuma escrever outra palavra no lugar de "eco": só vale se for para mudar a quantidade
ECO_TROCADO = re.compile(r"(?=.*\b(?:mais|menos|muit[oa]|diminu\w*|abaix\w*|reduz\w*|aument\w*|tir\w*)\b)" + _ECO_ANTES + r"(?:água|ego|eca|é co|egos|éco|seco|oco|beco|equo)" + _ECO_DEPOIS)
# Logo depois de mexer no eco, dá para dizer só "mais um pouco" ou "diminui mais"
ECO_DE_NOVO = re.compile(r"(?:(?:ainda|está|tá|agora|só|não|pode|jarvis|um|mais|menos|pouco|pouquinho|muito|demais|bem|outra vez|de novo|diminu\w*|abaix\w*|reduz\w*|aument\w*|tir\w*|aí|isso|cara|por favor) ?)+")
mexeu_no_eco = (0, 0)   # (quando, sentido: -1 menos, 1 mais)


def mudar_eco(comando):
    global mexeu_no_eco
    eco, antes = locutor.config["eco"], mexeu_no_eco[1] if time.time() - mexeu_no_eco[0] < 60 else 0
    diminuir = re.search(r"\b(?:menos|diminu\w*|abaix\w*|baix\w*|reduz\w*|muit[oa]|demais|tanto)\b", comando)
    aumentar = re.search(r"\b(?:aument\w*|mais)\b", comando) and not diminuir
    if not (diminuir or aumentar) and antes:
        diminuir, aumentar = antes < 0, antes > 0
    elif aumentar and antes < 0 and not re.search(r"\b(?:aument\w*|ecos?)\b", comando):
        diminuir, aumentar = True, False  # "mais um pouco", depois de diminuir, é diminuir mais
    tirar, pouco = (re.search(jeito, comando) for jeito in (r"\b(?:tir|remov|deslig|desativ)\w*\b|\bsem\b", r"\b(?:pouco|pouquinho|bocado)\b"))
    if tirar and pouco:
        diminuir, aumentar = True, False
    elif tirar:
        locutor.mudar(eco=0)
        falar("Tirei o eco da voz.")
        return
    mexeu_no_eco = time.time(), -1 if diminuir else 1
    locutor.mudar(eco=max(0.05, eco - 0.1) if diminuir else eco + 0.1 if aumentar and eco else eco or 0.25)
    falar("Assim está melhor?")


def comando_de_voz(comando):
    """Trata os pedidos sobre a própria fala. Devolve False se não for com ela."""
    if not locutor:
        return False
    if re.fullmatch(r"(?:par[ae]r?|chega|silêncio|quieto|cal[ae](?: a boca)?|par[ae] de falar)", comando):
        # A fala já foi interrompida quando o pedido chegou; aqui só evita uma resposta inútil
        return time.time() - locutor.parou_em < 3 and not (pesquisador and pesquisador.etapa)
    if comando == "repete a voz nova":  # enviado pela tela de ajustes ao salvar
        falar("Voz definida. Estou à sua disposição.")
    elif codigo := voz_pedida(comando):
        if not servico_de_voz.chave_fish():
            falar("Essa voz precisa da Fish Audio, que não está configurada.")
        else:
            locutor.mudar(provedor="fish", voz_fish=codigo)
            falar(f"Pronto, agora é a voz do {servico_de_voz.VOZES_FISH[codigo].split(',')[0]}. O que achou?")
    elif re.search(r"\bconfigur\w+ (?:a |sua )?voz\b|\b(?:troc|mud)\w+ (?:a |de |sua )?voz\b", comando):
        pesquisador.janela.fila_tela.put({"abrir": "voz"})
        falar("Abri as configurações de voz.")
    elif re.search(r"\bde[sz]\w*(?:lig|ativ)\w+ (?:a |sua )?voz\b", comando):
        falar("Ficarei em silêncio, apenas por escrito.")
        locutor.ligada = False
    elif re.search(r"\b(?:lig|ativ)\w+ (?:a |sua )?voz\b", comando):
        locutor.ligada = True
        falar("Voz ativada. É bom poder falar novamente.")
    elif re.search(r"^(?:repet\w+|repita|(?:fal[ae]|diga|diz) (?:de novo|outra vez|novamente))(?: por favor| isso| a resposta)*$",
                   comando):
        if locutor.ultima:
            mostrar_barra("fala", locutor.ultima[0])
            locutor.repetir()
        else:
            falar("Ainda não disse nada para repetir.")
    elif ECO.fullmatch(comando) or ECO_TROCADO.fullmatch(comando) or (
            time.time() - mexeu_no_eco[0] < 60 and ECO_DE_NOVO.fullmatch(comando) and re.search(r"\b(?:mais|menos|muito|demais|diminu|abaix|reduz|aument|tir)", comando)):
        mudar_eco(comando)
    elif achado := re.search(r"^fal[ae]r? (?:um pouco )?mais (devagar|lento|rápido|depressa|alto|baixo)$", comando):
        campo, passo = {"devagar": ("velocidade", -0.08), "lento": ("velocidade", -0.08), "rápido": ("velocidade", 0.08),
                        "depressa": ("velocidade", 0.08), "alto": ("volume", 0.15), "baixo": ("volume", -0.15)}[achado[1]]
        locutor.mudar(**{campo: locutor.config[campo] + passo})
        falar("Assim está melhor?")
    else:
        return False
    return True


# Nestes pedidos, "me chama de" e "esquece" fazem parte do nome da música, da tarefa ou da pesquisa
OUTRO_PEDIDO = (r"\b(?:to(?:c|qu)\w*|coloc\w+|coloque|bot(?:a|ar|e)|músicas?|play ?lists?|spotify|youtube|pesquis\w+|procur\w+|busc\w+|"
                r"anot\w+|tarefas?|lembr\w+|alarmes?|timer|temporizador)\b")
CHAMAR = r"\bme (?:cham(?:e|a|ar)|trat(?:e|a|ar)) (?:só |apenas )?(?:de|por|como) (?!volta\b|novo\b)(.+)"
NAO_CHAMAR = r"\b(?:não (?:\w+ ){0,3}?|par[ae]r? de )me (?:cham|trat)\w+ (?:mais )?(?:de|por|como|assim)\b"
_JEITO_ANTES = (r"(?:(?:jarvis|cara|mano|pô|então|olha|por favor)[, ]+)*(?:(?:eu )?(?:quero|queria|gostaria|prefiro)(?: que)? )?(?:você |vc )?(?:pode |podia |poderia |tem que |precisa )?"
                r"(?:fal[ae]r?|sej[ae]|ser|fosse|falasse|fi[cq]\w+|aj[ae]|agir|convers[ae]r?|volt[ae]r?(?: a (?:ser|falar|conversar))?) (?:comigo )?(?:(?:mais|bem|um pouco|como|igual|tipo|de|do|no|na|um|uma|o|a|meu|minha|jeito|modo|forma|maneira) )*")
_JEITO_DEPOIS = r"(?:(?: e|,)? (?:mais |bem )?(?:comigo|agora|por favor|jarvis|tá|viu|beleza|de novo|normal|{0}))*"
_AMIGAVEL = r"(?:amigo|amigável|amigão|parceiro|resenha|zoeira|descontraíd[oa]|de boa|maneir[oa]|informal|gente (?:fina|boa)|relaxad[oa]|divertid[oa]|menos (?:formal|sec[oa]|séri[oa]|mordomo))"
_FORMAL = r"(?:formal|mordomo|séri[oa]|educad[oa]|menos (?:gírias?|resenha|informal|zoeira))"
JEITO_AMIGO = re.compile(_JEITO_ANTES + _AMIGAVEL + _JEITO_DEPOIS.format(_AMIGAVEL) +
                         r"|(?:par[ae]r? de|não) (?:ser|seja|fal\w+) (?:tão |muito |como |igual |um )*(?:formal|sec[oa]|séri[oa]|mordomo)(?: comigo)?"
                         r"|você (?:é|está|tá|anda) (?:muito|tão) (?:formal|sec[oa]|séri[oa]|senhor|mordomo)(?: comigo)?")
JEITO_FORMAL = re.compile(_JEITO_ANTES + _FORMAL + _JEITO_DEPOIS.format(_FORMAL) + r"|(?:par[ae]r? de|não) (?:fal\w+|us\w+) (?:com |em )?(?:tantas? )?gírias?")
SOBRA = (r"(?:[, ]+(?:agora|a partir de (?:agora|hoje)|de agora em diante|daqui (?:pra|para) (?:frente|a frente)|(?:é )?só isso|"
         r"por favor|jarvis|tá(?: bom)?|ok|viu|beleza|sempre|hoje|entendeu|certo))+$")
NOVA_CONVERSA = (r"\b(?:nov[oa]|outr[oa]) (?:ciclo(?: de conversas?)?|conversa|assunto)\b|"
                 r"\b(?:mud\w+|troc\w+) de (?:assunto|conversa)\b|"
                 r"\b(?:limp\w+|apag\w+|esque[cç]\w+) (?:d?(?:a|o|essa|esse|nossa|nosso)) (?:conversa|assunto)\b")
ESQUECER = r"^(?:não |ah |tá |então |agora )*esque[cç](?:e|a) (?!de\b)"


ENCERRAR_CONVERSA = re.compile(
    r"\b(?:encerr\w+|termin\w+|finaliz\w+|acab\w+|fech\w+|par[ae]r?|sa(?:i|ir|ia)|chega|fim|desligar?) (?:com )?"
    r"(?:(?:d?(?:a|o|e|essa|esse|esta|este)|nossa|nosso) )*(?:conversa|papo|bate[- ]papo|assunto)\b|"
    r"\b(?:conversa|papo|assunto) (?:encerrad[oa]|terminad[oa]|finalizad[oa])\b|\b(?:se retir(?:e|a|ar)|pode (?:ir embora|se retirar))\b")


def quer_encerrar(comando):
    """É para encerrar a conversa? O Jarvis continua aberto, só volta a esperar pelo nome."""
    if re.fullmatch(r"(?:(?:pode|por favor|agora|então|já|jarvis) )*(?:encerr|finaliz|termin)(?:a|ar|e|ou)(?: (?:por favor|agora|aí|já|isso|tudo|jarvis|chefe))*",
                    comando.strip(" .,!?")):
        return True  # "encerra", sem dizer o quê
    return bool(ENCERRAR_CONVERSA.search(comando)) and len(comando.split()) <= 10 and not (
        re.search(OUTRO_PEDIDO, comando) or re.search(PERGUNTA, comando) or re.search(r"\bnão (?:\w+ )?(?:encerr|termin|finaliz|acab|fech|par|sai)", comando))


# Fechar o Jarvis só com a ordem sozinha: "se eu quiser sair amanhã" é uma pergunta
_ANTES_DE_SAIR = r"(?:(?:jarvis|pode|podia|por favor|agora|então|já|ok|tá|está|bom|beleza|valeu|obrigad[oa]|aí|você|quero que você|se) )*"
_DEPOIS_DE_SAIR = r"(?: (?:por favor|agora|aí|já|jarvis|d?o jarvis|do programa|obrigad[oa]|valeu|tchau|até (?:logo|mais|amanhã)|então|tá|viu|cara|mano|meu amigo|amigo))*"
FECHAR_JARVIS = re.compile(_ANTES_DE_SAIR + r"(?:sair|sai|saia|deslig(?:ar|a|ue))" + _DEPOIS_DE_SAIR)


def quer_fechar_jarvis(comando):
    """É para fechar o programa? Na dúvida, não: a frase segue como pergunta ou conversa."""
    comando = " ".join(re.sub(r"[.,!?]", " ", comando.lower()).split())
    if FECHAR_JARVIS.fullmatch(comando):
        return True
    return (bool(re.search(r"^(?:jarvis )?tchau\b|\btchau(?: (?:jarvis|tchau|cara|mano|amigo|meu amigo))*$", comando)) and len(comando.split()) <= 8
            and not re.search(PERGUNTA, comando) and not re.search(r"\bnão\b|\btchau (?:em|no|na|para|pra|é)\b|\b(?:d[áa]r?|fal\w+|diz\w*|mand\w+|signific\w+) (?:um )?tchau\b", comando))


def encerrar_conversa():
    """Para a pesquisa, joga fora a resposta que ia ser falada e esquece o assunto."""
    global aguardando_musica
    aguardando_musica = False
    esquecer_confirmacao()
    pesquisador.esquecer()
    falar("Conversa encerrada. Quando precisar, é só me chamar.")


VER_NOMES = re.compile(r"(?:(?:jarvis|e|me|fala|diz|mostra|lista) )*(?:(?:quais|que) (?:são |é )?)?(?:(?:os|as|meus|outros|nomes?|apelidos?|guardados|registrados|salvos) ?){2,}(?:(?:que )?(?:você )?(?:tem|guardou|registrou|sabe|conhece)(?: (?:guardados?|registrados?|salvos?|pra mim|para mim))*)?"
                       r"|(?:de )?(?:quais|que) (?:outros )?(?:nomes|apelidos) (?:você )?(?:pode|sabe|consegue|tem) .*(?:me chamar|guardad\w+|registrad\w+|salv\w+|pra mim|para mim)")


def nomes_guardados():
    """Os outros jeitos de chamar a pessoa, do mais recente para o mais antigo. Só são usados quando ela pede."""
    nomes = ler_ajustes().get("nomes", [])
    return [nome for nome in nomes if isinstance(nome, str) and sem_enfeite(nome) != sem_enfeite(tratamento)] if isinstance(nomes, list) else []


def comando_de_conversa(comando):
    """Como chamar o usuário e quando largar o assunto. Fica aqui, e não na IA, que esquece e volta ao tema anterior."""
    global tratamento
    amigavel = JEITO_AMIGO.fullmatch(comando.strip(" .,!?"))
    if amigavel or JEITO_FORMAL.fullmatch(comando.strip(" .,!?")):
        global ajuste_do_jeito
        ajuste_do_jeito = "amigo" if amigavel else "formal"
        salvar_ajuste("jeito", ajuste_do_jeito)
        falar(f"Demorou, {tratamento}! Agora é só na resenha." if amigavel else "Certo. Passo a falar de modo mais formal.")
        return True
    if VER_NOMES.fullmatch(comando.strip(" .,!?")):
        nomes = nomes_guardados()
        falar(f"Agora uso só {tratamento}. " + (f"Também tenho guardado: {juntar(nomes)}. Para trocar, diga: me chama de {nomes[0]}." if nomes else "Não tenho outro nome guardado."), pessoal=True)
        return True
    if re.search(OUTRO_PEDIDO, comando) or re.search(PERGUNTA, comando):
        return False
    esquecer = re.search(ESQUECER, comando) and not comando.startswith("não ")
    if pesquisador and (esquecer or re.search(NOVA_CONVERSA, comando)):
        pesquisador.esquecer()
    achado = re.search(CHAMAR, comando)
    if re.search(NAO_CHAMAR, comando) and not (achado and not comando[:achado.start()].strip().endswith(("não", "mais", "você", "que", "de", "precisa", "quero"))):
        recusado = re.search(r"\bme (?:cham|trat)\w+ (?:mais )?(?:de|por|como) (.+)", comando)
        recusado = re.sub(SOBRA, "", recusado[1]).strip(" .,!?") if recusado else tratamento
        # "não me chama de senhor" não pode virar "senhor"
        novo = tratamento if sem_enfeite(recusado) != sem_enfeite(tratamento) else next(iter(nomes_guardados()), "parceiro" if sem_enfeite(recusado) != "parceiro" else "chefe")
    elif achado:
        novo = re.sub(SOBRA, "", re.split(r",? (?:e )?não (?:de|mais|me)\b", achado[1])[0]).strip(" .,!?")
        if not novo or len(novo.split()) > 4 or len(novo) > 40:
            return False
    elif re.search(NOVA_CONVERSA, comando) or (esquecer and len(comando.split()) <= 6):
        falar("Assunto encerrado. Podemos começar de novo.")
        return True
    else:
        return False
    if sem_enfeite(novo) != sem_enfeite(tratamento):  # o de antes fica guardado, para poder voltar
        salvar_ajuste("nomes", [tratamento] + [nome for nome in nomes_guardados() if sem_enfeite(nome) != sem_enfeite(novo)][:9])
    tratamento = novo
    try:
        with open(ARQUIVO_TRATAMENTO, "w", encoding="utf-8") as arquivo:  # se estragar, ele volta a "senhor"
            arquivo.write(novo)
    except OSError:
        print("(Não consegui guardar isso; vale só até fechar o Jarvis.)")
    falar(f"Como quiser, {novo}.")
    return True


def falar_historico():
    lista = ler_historico()
    if not lista:
        falar("Você ainda não fez pesquisas.")
        return
    pesquisador.janela.fila_tela.put({"historico": lista[-12:][::-1]})
    falar("Estas são as últimas pesquisas. Clique em uma para rever.")


def comando_de_pesquisa(comando):
    """Trata os pedidos ligados à pesquisa. Devolve False se não for com ela."""
    if not pesquisador:
        return False
    if re.search(r"\bconfigur\w+ (?:a )?(?:pesquisa|ia|inteligência)\b", comando):
        pesquisador.janela.fila_tela.put({"abrir": "configurar"})
        falar("Abri a configuração da pesquisa.")
    elif re.search(r"\b(?:configur|conect|lig)\w* (?:o |no |com o )?(?:jarvis (?:no|ao|com o) )?(?:telegram|celular)$", comando):
        pesquisador.janela.fila_tela.put({"abrir": "celular"})
        falar("Abri a configuração do celular.")
    elif (re.search(r"\b(?:par[ae]r?|cancel\w+|interromp\w+) (?:a |essa |esta )?pesquisa\b", comando)
          or (pesquisador.etapa and re.fullmatch(r"par[ae]r?|cancel(?:a|ar|e)|interromp\w+|deixa(?: pra lá)?", comando))):
        falar("Pesquisa interrompida." if pesquisador.parar() else "Nenhuma pesquisa em andamento.")
    elif re.search(r"\b(?:apag|limp)\w+ (?:o )?histórico\b", comando):
        with TRAVA:
            salvar_historico([])
        pesquisador.sessao = []
        if os.path.exists(ARQUIVO_MENSAGENS):
            os.remove(ARQUIVO_MENSAGENS)
        falar("Histórico de pesquisas e de mensagens apagado.")
    elif re.search(r"\bhistórico d[ea]s? (?:mensage(?:ns|m)|conversas?|pedidos)\b|\b(?:minhas|últimas) mensagens\b", comando):
        if os.path.exists(ARQUIVO_MENSAGENS):
            os.startfile(ARQUIVO_MENSAGENS)
            falar("Abri as últimas mensagens.")
        else:
            falar("Ainda não há mensagens guardadas.")
    elif re.search(r"\bhistórico(?: de pesquisas?)?$|\b(?:minhas|últimas) pesquisas\b", comando):
        falar_historico()
    elif not pesquisador.configurada():
        return False
    elif re.search(r"^(?:pesquis[ae]r?|busca|procur[ae]) (?:de novo|novamente|outra vez)$", comando):
        if pesquisador.sessao:
            pesquisador.perguntar(pesquisador.sessao[-1]["pergunta"], de_novo=True)
        else:
            falar("Ainda não pesquisei nada nesta conversa.")
    elif re.search(PERGUNTA, comando) and not re.search(DO_JARVIS, comando):
        pesquisador.perguntar(comando)
    else:
        return False
    return True


# ---------- Abrir programas ----------
ABRIR = re.compile(r"^(?:(?:por favor|você|pode|poderia|consegue|eu|quero|queria|que|me|agora|vai|então|aí|e|jarvis) )*"
                   r"(abr(?:a|e|i|ir)|inici(?:a|ar|e)|execut(?:a|ar|e)|rod(?:a|ar|e)|jogar) (.+)")
# "No momento eu estou pedindo para você abrir o app Steam, que é uma plataforma": só vale se achar o programa
ABRIR_NO_MEIO = re.compile(r"^(?!.*\bnão\b).*\b(?:ped\w+|quero|queria|preciso|falei|mandei|favor|consegue|pode)\b.*?\b(abr(?:a|e|i|ir)) (.+?)(?: (?:que|porque|pois|mas|e você)\b.*)?$")
ENTRAR = re.compile(r"^(?:(?:por favor|você|pode|eu|quero|agora|então|jarvis) )*(lig(?:a|ar|ue)(?: [oa])?|(?:entr(?:a|ar|e)|vai) n[oa]) (.+)")
LOJAS = ("steam", "epic games", "ubisoft", "ea")  # estas abrem só de dizer o nome
# Estes têm comando próprio no Jarvis
TEM_COMANDO = (r"(?:(?:lista de |minhas )?tarefas|(?:meus )?lembretes|noticias|clima|tempo|previsao.*|historico.*|(?:meus? )?e ?mails?|gmail|"
               r"spotify|youtube|google|whats ?app|zap|.*\b(?:play ?lists?|musicas?)\b.*|(?:.* )?no (?:youtube|google|spotify))")
# Como a pessoa fala -> como está escrito no atalho
APELIDOS = ((r"\bgta\b", "grand theft auto"), (r"\b(?:cs go|csgo|cs)\b", "counter strike"), (r"\bcs2\b", "counter strike 2"),
            (r"\b(?:fifa|ea fc)\b", "ea sports fc"), (r"\b(?:v|cinco)\b", "5"), (r"\bdois\b", "2"), (r"\bjogo da epic\b", "epic games"),
            # O microfone costuma entender errado
            (r"^(?:(?:o|a) )?(?:cla?u?o?de?|cloud[ei]?|claud(?:e|i|io|ia|inho|inha)|clau|clo[dt]e?|clouds|klaud[ei]?|glaude|cl[oa]ud(?:e)? (?:ai|ia|code|desktop|da anthropic))$", "claude"),
            (r"\b(?:e?stim|istim|estime|stime|i?steem|ste?en|istem|is tim|es tim)\b", "steam"),
            (r"\b(?:e pic|epi[ck]?|epic[oa]?s?|ipic)(?: (?:games?|gueimes?|geims?))?\b", "epic games"),
            (r"\b(?:ubi|iubi|yubi|u bi|obi|ob|ub) ?(?:soft|softe|sofit)\b|\b(?:u ?play|ubi)\b", "ubisoft"),
            (r"^(?:e a|i a|iei|ie ei|i ei|ei ei|origin|ea (?:app|play|games?|desktop|launcher))$", "ea"),
            (r"\b(?:racing|rocket|rock|roket|roquete?|hocket|foguete) ?(?:league|lig|liga|ligue|legue)\b", "rocket league"))
# Atalhos que não são o programa em si
NAO_PROGRAMA = re.compile(r"\b(?:uninstall|desinstalar|website|documentation|manuals?|release notes|faqs?|ajuda do|support center|novidades|"
                          r"o que ha de novo)\b")
SECUNDARIO = {"studio", "engine", "error", "reporter", "report", "bug", "atualizador", "updater", "x86", "32"}
programas_vistos = 0, []


def nome_falado(texto):
    texto = sem_enfeite(re.sub(r"[™®©]", " ", texto))
    for padrao, certo in APELIDOS:
        texto = re.sub(padrao, certo, texto)
    return texto


def programas(renovar=False):
    """(nome, o que abrir) de tudo que está na área de trabalho e no menu Iniciar."""
    global programas_vistos
    quando, lista = programas_vistos
    if lista and not renovar and time.time() - quando < 600:
        return lista
    import win32com.client
    windows, lista = win32com.client.Dispatch("Shell.Application"), []
    for pasta in (0x10, 0x19):  # a área de trabalho do usuário e a de todos
        try:
            caminho = windows.NameSpace(pasta).Self.Path
            for arquivo in os.listdir(caminho):
                nome, tipo = os.path.splitext(arquivo)
                if tipo.lower() in (".lnk", ".url"):
                    nome = re.sub(r"(?: - (?:copia|cópia|atalho|copy|shortcut)(?: \(\d+\))?)+$", "", nome, flags=re.I)
                    lista.append((nome, os.path.join(caminho, arquivo)))
        except (AttributeError, OSError, pywintypes.com_error):
            continue
    try:
        for item in windows.NameSpace("shell:AppsFolder").Items():
            if not re.search(r"^https?:|\.(?:txt|html?|chm|url|pdf)$", item.Path, re.I):
                lista.append((item.Name, "shell:AppsFolder\\" + item.Path))
    except (AttributeError, pywintypes.com_error):
        pass
    lista = [item for item in lista if not NAO_PROGRAMA.search(sem_enfeite(item[0]))]
    programas_vistos = time.time(), lista
    return lista


def achar_programa(nome, lista):
    """O programa com o nome mais parecido, ou None."""
    pedido, melhor, nota = nome_falado(nome), None, (0,)
    palavras = set(pedido.split())
    if not palavras:
        return None
    for item in lista:
        titulo = nome_falado(item[0])
        partes = set(titulo.split())
        if titulo == pedido or titulo.replace(" ", "") == pedido.replace(" ", ""):
            esta = (3,)
        elif palavras <= partes:  # "opera" serve para "Navegador Opera GX"; entre vários, o de nome mais curto
            esta = (2, -len(partes & SECUNDARIO), -len(partes))
        else:
            parecido = difflib.SequenceMatcher(None, pedido, titulo).ratio()
            esta = (1, parecido) if parecido >= 0.76 and len(pedido) > 3 else (0,)
        if esta > nota:
            melhor, nota = item, esta
    return melhor


CHAMAR_CLAUDE = re.compile(r"\b(?:cham(?:a|ar|e)) (?:(?:o|a|meu|minha) )*(?P<nome>clau\w+|clou\w+|cláu\w+)(?P<fim>(?: (?:ai|ia|aí|pra mim|para mim|por favor|agora))*)$")


def comando_de_abrir(comando):
    """"Abre o Rocket League". Só abre o que tem atalho no computador. Devolve False se não for com ele."""
    if not re.search(r"\bnão\b|\bme cham", comando):
        comando = CHAMAR_CLAUDE.sub("abre o claude", comando)
    achado, certeza = ABRIR.match(comando), False
    if not achado and not re.search(PERGUNTA, comando):
        achado, certeza = ABRIR_NO_MEIO.match(comando) or ENTRAR.match(comando), True
        so_nome = re.sub(r"^(?:(?:eu|falei|disse|é|o|a|não|jarvis) )+(?=\w)", "", comando.strip(" .,!?"))
        if not achado and nome_falado(so_nome) in LOJAS:
            achado = re.match(r"()(.+)", so_nome)
    if not achado:
        return False
    nome = re.sub(r"(?:[, ]+(?:pra mim|para mim|por favor|agora|aí|no (?:computador|pc)|jarvis))+$", "", achado[2]).strip(" .,!?")
    nome = re.sub(r"^(?:(?:o|a|os|as|um|uma|meu|minha|aplicativo|app|programa|jogo|loja|plataforma|do|da|de|aí|agora|logo|pra mim|para mim|por favor) )+(?=\w)", "", nome)
    if certeza and re.search(NAO_E_PROGRAMA, nome):
        return False
    if re.fullmatch(TEM_COMANDO, sem_enfeite(nome)):
        return False
    try:
        for renovar in (False, True):  # não achou: pode ter sido instalado agora há pouco
            lista = programas(renovar)
            inteiro = achar_programa(nome, lista)
            abrir = [inteiro] if inteiro else [achar_programa(re.sub(r"^(?:abr\w+ )?(?:(?:o|a|meu|minha) )?", "", parte), lista)
                                               for parte in nome.split(" e ")]
            if all(abrir):
                break
    except Exception as erro:
        print(f"Erro ao procurar programas: {erro}")
        return False
    if not all(abrir) and (endereco := site_pedido(nome)):
        falar(f"Abrindo {re.sub(r'^(?:o )?site (?:d[oa] )?', '', nome)}")
        webbrowser.open(endereco)
        return True
    if not all(abrir):
        if certeza or not achado[1].startswith("abr") or re.search(r"\b(?:navegador|youtube|google|whats ?app|zap|spotify)\b", nome):
            return False
        falar(f"Não encontrei {nome} neste computador.")
        return True
    falar("Abrindo " + " e ".join(re.sub(r"[™®©]", "", item[0]).strip() for item in abrir))
    for titulo, caminho in abrir:
        try:
            os.startfile(caminho)
        except OSError as erro:
            print(f"Erro ao abrir {titulo}: {erro}")
            falar(f"Não consegui abrir {titulo}.")
    return True


# ---------- Controlar o computador ----------
CORTESIA = (r"^(?:(?:por favor|você|pode|poderia|consegue|eu|quero|queria|que|me|agora|vai|então|aí|e|já|jarvis|é|pra|para|ped\w+|falei|mandei|"
            r"disse|(?:es)?tou|tô|ei|hey|cara|mano|preciso|precisava|gostaria|tem como|dá|ô) )*")
LER_EMAIL = re.compile(CORTESIA + r"(?:l[êe]r?|leia|abr\w+|mostr\w+|fal(?:a|ar|e)|(?:me )?(?:diz|diga|conta)|o que (?:diz|fala|tem|está escrito|tá escrito)|(?=(?:o|a) (?:do|da|de|primeir|segund|terceir)))\b"
                       r"(?: (?:pra|para) mim)? ?(?:(?:no|na|n?ess[ae]) )?(?P<qual>.+)")
MARCAR_LIDO = re.compile(CORTESIA + r"(?:marc|marqu|coloc|coloqu|bot|deix|põe)\w* ?(?P<qual>.*?) ?(?:como|de) (?:já )?lid[oa]s?(?P<resto>(?: (?:por favor|agora|aí|jarvis|(?:pra|para) mim|(?:(?:n?[oa]s?|do|meus?) )*(?:e-?mails?|gmail)))*)")
FECHAR = re.compile(CORTESIA + r"(?P<acao>fech(?:a|ar|e|ou)|minimiz(?:a|ar|e)) (?P<nome>.+)")
# Estes verbos servem para outras coisas: só valem com o nome de um programa
ENCERRAR_PROGRAMA = re.compile(CORTESIA + r"(?:encerr\w+|finaliz\w+|termin\w+|mat(?:a|ar|e)|tir(?:a|ar|e)|deslig\w+|sa(?:i|ir|ia)(?= d[oae]\b)) (?P<nome>.+)")
NAO_E_PROGRAMA = r"\b(?:lembretes?|alarmes?|despertador|timer|tarefas?|conversa|papo|assunto|pesquisa|aba|abas|jarvis|músicas?|som|volume|voz|microfone|pausa|print)\b"
PRINT = re.compile(CORTESIA + r"(?:(?:tir\w+|faz\w*|faça|bat\w+|salv\w+|captur\w+|d[áa]r?) )?(?:(?:um|uma|o|a) )?"
                   r"(?:prints?(?: ?screen)?|captura|foto|screenshot|tela)(?: (?:d?[aeo]|dessa|desta|minha))?(?: (?:tela|computador|pc))?(?: (?:por favor|agora|aí|pra mim))*")
BLOQUEAR = re.compile(CORTESIA + r"(?:bloque\w+|tranc\w+|trav\w+) (?:(?:o|a|meu|minha|aí) )*(?:computador|pc|tela|máquina|windows|notebook)\b.*")
ENERGIA = re.compile(CORTESIA + r"(?P<acao>deslig\w+|reinici\w+|suspend\w+|hibern\w+|(?:coloc\w+|bot\w+|põe) (?=.*\b(?:dormir|suspender|suspensão)\b)) ?"
                     r"(?:(?:o|a|meu|minha|esse|este|essa|aí|aqui|do|de|no|todo|inteiro|sistema) )*(?:computador|pc|p c|máquina|windows|notebook|note|sistema)\b(?P<resto>.*)")
# Outros jeitos de pedir a mesma coisa viram a frase acima. "Reinicia", sozinho, também é o computador
REINICIAR = ((re.compile(r"\b(?:restart(?:a|ar|e)|reset(?:a|ar|e)|reboot(?:a|ar)|reinicializ(?:a|ar|e)|reenici(?:a|ar|e)|re inicia)\b"), "reinicia"),
             (re.compile(r"\b(?:dá|dar|dê|faz|faça|fazer) (?:um|uma|o|a) (?:restart|reset|reboot|reiniciada|reinicialização|resetada) (?:n[oa]|d[oa]|em) "), "reinicia "),
             (re.compile(r"\b(?:faz|faça|fazer|manda|mandar) ((?:(?:o|meu|esse) )+(?:pc|computador|notebook)) (?:reiniciar|desligar)\b"), None),
             (re.compile(r"\b(?:desliga(?:r)?|desligue) e (?:liga(?:r)?|ligue)(?: de novo)?(?= (?:o|a|meu|esse) )"), "reinicia"),
             (re.compile(r"^((?:(?:por favor|você|pode|eu|quero|que|jarvis) )*)reinici(?:a|ar|e)(?: (?:aí|agora|tudo|por favor))*$"), r"\1reinicia o computador"))
NAO_DESLIGAR = re.compile(r"\b(?:cancel\w+|par[ae]r?|não|desist\w+|esque[cç]\w+)\b.*\b(?:deslig\w+|reinici\w+|suspen\w+)\b")
XINGO = r"(?:porra|caralho|krl|cacete|merda|desgraça|pô|poxa|arrombado|filho da puta|fdp|viado|vacilão|animal|mano|cara|bicho|véi|velho|irmão|parceiro|chefe)"
CONFIRMAR = re.compile(r"(?:(?:sim|pode|claro|isso|isso aí|confirmo|confirmado|com certeza|certeza|positivo|ok|okay|tá|tá bom|beleza|é|uhum|aham|manda(?: ver| bala)?|bora|vai|vai lá|vai fundo|demorou|fechou|faz|faça|fazer|pode crer|quero|eu quero|"
                       r"desligar?|reiniciar?|suspender?|marcar?|apagar?|esvaziar?|ser|ir|logo|já|agora|por favor|jarvis|senhor|" + XINGO + r")[, ]*)+")
SO_EDUCACAO = re.compile(r"(?:(?:por favor|jarvis|senhor|agora|já|logo|é|ser|ir|tá|" + XINGO + r")[, ]*)+")
NEGAR = re.compile(r"(?:(?:agora|hoje|pode|ainda|melhor|claro que|é claro que|acho que|é|ah) )*(?:não|nao|nem|cancel\w+|deixa|nada|negativo|esque[cç]\w+|desist\w+|para|espera)\b")
NAVEGADORES = {"opera", "chrome", "msedge", "firefox", "brave", "vivaldi"}
esperando_sim = None  # (ação, quando, até que horas vale o "sim")
desligamento = None   # {"acao", "quando", "avisou"}: marcado para depois


def esquecer_confirmacao():
    global esperando_sim, montando_modo, esperando_tela, esperando_tarefa
    esperando_sim = montando_modo = esperando_tela = esperando_tarefa = None


def caminho_do_processo(janela):
    dono = ctypes.c_ulong()
    ctypes.windll.user32.GetWindowThreadProcessId(ctypes.c_void_p(janela), ctypes.byref(dono))
    abrir = ctypes.windll.kernel32.OpenProcess
    abrir.restype = ctypes.c_void_p
    processo = abrir(0x1000, False, dono.value)  # só consulta
    if not processo:
        return "", dono.value
    texto, tamanho = ctypes.create_unicode_buffer(1024), ctypes.c_ulong(1024)
    ctypes.windll.kernel32.QueryFullProcessImageNameW(ctypes.c_void_p(processo), 0, texto, ctypes.byref(tamanho))
    ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(processo))
    return texto.value, dono.value


def descricao_do_programa(caminho):
    try:
        lingua, pagina = win32api.GetFileVersionInfo(caminho, "\\VarFileInfo\\Translation")[0]
        return win32api.GetFileVersionInfo(caminho, f"\\StringFileInfo\\{lingua:04x}{pagina:04x}\\FileDescription") or ""
    except Exception:
        return ""


def janelas_abertas():
    """[(nomes possíveis, grupo, janela)] do que está aberto na tela, menos o Windows e o próprio Jarvis."""
    achadas = []

    def ver(janela, _):
        titulo, classe = win32gui.GetWindowText(janela), win32gui.GetClassName(janela)
        if not titulo or not win32gui.IsWindowVisible(janela) or classe in ("Progman", "WorkerW", "Shell_TrayWnd", "Windows.UI.Core.CoreWindow"):
            return True
        oculta = ctypes.c_int()  # aplicativos da Loja suspensos contam como visíveis, mas não estão na tela
        ctypes.windll.dwmapi.DwmGetWindowAttribute(ctypes.c_void_p(janela), 14, ctypes.byref(oculta), 4)
        caminho, processo = caminho_do_processo(janela)
        if oculta.value or processo == os.getpid():
            return True
        programa = os.path.splitext(os.path.basename(caminho))[0]
        # Do título só vale o fim: "como fechar o Discord - Opera" é o Opera
        nomes = [re.split(r" [-–—|] ", titulo)[-1]]
        if programa.lower() == "applicationframehost":
            grupo = janela
        elif classe == "CabinetWClass":
            nomes, grupo = [titulo, "Explorador de Arquivos", "pasta"], janela
        else:
            nomes, grupo = nomes + [programa, descricao_do_programa(caminho)], caminho or janela
        achadas.append(([nome for nome in nomes if nome], grupo, janela))
        return True
    win32gui.EnumWindows(ver, None)
    return achadas


def achar_janelas(nome):
    """(nome para falar, janelas) do programa pedido."""
    abertas = janelas_abertas()
    if re.fullmatch(r"(?:ess[ae]|est[ae]|a|o)? ?(?:janela|programa|aplicativo|jogo|app|aqui|isso|isto)(?: aqui| atual)?", nome):
        frente = win32gui.GetForegroundWindow()
        return next(((nomes[0], [janela]) for nomes, _, janela in abertas if janela == frente), (None, []))
    pedido = re.sub(r"^navegador (?:(?:o|da|do) )?(?=\w)", "", nome)
    if pedido in ("navegador", "internet"):
        grupos = {grupo for nomes, grupo, _ in abertas if NAVEGADORES & {nome.lower() for nome in nomes}}
        return "o navegador", [janela for _, grupo, janela in abertas if grupo in grupos]
    achado = achar_programa(pedido, [(nome, grupo) for nomes, grupo, _ in abertas for nome in nomes])
    return (achado[0], [janela for _, grupo, janela in abertas if grupo == achado[1]]) if achado else (None, [])


def nome_do_programa(nome):
    """Tira o que é só jeito de falar: "aí o meu spotify por favor" -> "spotify"."""
    nome = re.sub(r"(?:[, ]+(?:pra mim|para mim|por favor|agora|aí|jarvis|imediatamente|já|logo))+$", "", nome).strip(" .,!?")
    return re.sub(r"^(?:(?:o|a|os|as|meu|minha|aplicativo|app|programa|jogo|do|da|de|aí|logo|já|agora|pra mim|para mim|por favor) )+(?=\w)", "", nome)


def fechar_ou_minimizar(acao, nome):
    nome = nome_do_programa(nome)
    if acao.startswith("minimiz") and re.fullmatch(r"(?:tudo|todas?(?: as)? janelas?|janelas)", nome):
        import win32com.client
        win32com.client.Dispatch("Shell.Application").MinimizeAll()
        falar("Certo.")
        return
    certo, janelas = achar_janelas(nome)
    if not janelas:
        falar(f"Não encontrei {nome} aberto.")
        return
    certo = re.sub(r"[™®©]", "", certo).strip()
    if acao.startswith("minimiz"):
        for janela in janelas:
            win32gui.ShowWindow(janela, win32con.SW_MINIMIZE)
        falar(f"Minimizando {certo}")
        return
    falar(f"Fechando {certo}")
    som.devolver()  # senão o programa fecharia com o volume baixo e abriria assim
    for janela in janelas:  # o mesmo que clicar no X: o programa ainda pode perguntar se quer salvar
        try:
            win32gui.PostMessage(janela, win32con.WM_CLOSE, 0, 0)
        except pywintypes.error as erro:
            print(f"(O Windows não deixou fechar: {erro.strerror})")
    limite = time.time() + 4
    while time.time() < limite and any(win32gui.IsWindow(j) and win32gui.IsWindowVisible(j) for j in janelas):
        time.sleep(0.1)
    if any(win32gui.IsWindow(j) and win32gui.IsWindowVisible(j) for j in janelas):
        falar(f"{certo} ainda está aberto. Veja se ele está perguntando alguma coisa. Se travou, diga: força o fechamento.")


def pasta_dos_prints():
    texto = ctypes.c_wchar_p()
    guid = (ctypes.c_byte * 16).from_buffer_copy(b"\x81\xde\xbe\xb7\x94\xdf\x82\x46\xa7\xd8\x57\xa5\x26\x20\xb8\x6f")
    if ctypes.windll.shell32.SHGetKnownFolderPath(guid, 0, None, ctypes.byref(texto)) == 0:
        return texto.value
    return os.path.join(os.path.expanduser("~"), "Pictures", "Screenshots")


def tirar_print():
    """Aperta Windows + Print Screen: o próprio Windows salva a imagem."""
    pasta = pasta_dos_prints()
    ver = lambda: set(os.listdir(pasta)) if os.path.isdir(pasta) else set()
    antes = ver()
    mostrar_barra("esconder")  # a barra do Jarvis não sai na foto
    time.sleep(0.3)
    for tecla, solta in ((win32con.VK_LWIN, 0), (win32con.VK_SNAPSHOT, 0), (win32con.VK_SNAPSHOT, 2), (win32con.VK_LWIN, 2)):
        win32api.keybd_event(tecla, 0, solta | win32con.KEYEVENTF_EXTENDEDKEY, 0)
    limite = time.time() + 4
    while time.time() < limite and not ver() - antes:
        time.sleep(0.1)
    novos = ver() - antes
    falar("Print salvo na pasta Capturas de Tela, em Imagens." if novos else "Não consegui tirar o print.")
    if novos and pelo_celular():
        time.sleep(0.5)  # o Windows ainda pode estar terminando de gravar
        celular.mandar_foto(os.path.join(pasta, max(novos)))


def desligar_computador(acao):
    """Sem forçar: se houver algo sem salvar, o Windows segura e pergunta."""
    celular.esperar_envio()
    if acao == "suspender":
        ctypes.windll.PowrProf.SetSuspendState(False, False, False)
    else:
        subprocess.run(["shutdown", "/s" if acao == "desligar" else "/r", "/t", "0"], creationflags=subprocess.CREATE_NO_WINDOW)


def conferir_desligamento():
    """Chamada o tempo todo: avisa um minuto antes e desliga na hora marcada."""
    global desligamento
    marcado = desligamento
    if not marcado:
        return
    if marcado.get("programa"):  # esperando um programa fechar
        if time.time() < marcado["olhar"]:
            return
        marcado["olhar"] = time.time() + 10
        if marcado["programa"] in processos_abertos():
            marcado["sumiu"] = 0
            return
        marcado["sumiu"] += 1
        if marcado["sumiu"] > 1:  # duas vezes seguidas: fechou mesmo, e não só reiniciou
            desligamento = {"acao": marcado["acao"], "quando": time.time() + 60, "avisou": False}
        return
    falta = marcado["quando"] - time.time()
    if falta < -120:  # o computador dormiu e passou da hora: não desliga de surpresa
        desligamento = None
    elif falta <= 0:
        desligamento = None
        desligar_computador(marcado["acao"])
    elif falta <= 60 and not marcado["avisou"]:
        marcado["avisou"] = True
        falar(f"Atenção: vou {marcado['acao']} o computador em um minuto. Para impedir, diga: Jarvis, cancela.", tom="alerta")
        mostrar_barra("fim")


QUANDO_FECHAR = re.compile(r"(?P<acao>deslig|reinici|suspend|coloc|bot|põe)\w* .*?\b(?:pc|computador|máquina|notebook|windows)\b(?: (?:pra|para) (?:dormir|suspender))? (?:quando|assim que|depois que|na hora que) (?P<fim>.+)")


def desligar_quando_fechar(comando):
    """"Desliga o PC quando o jogo fechar". Devolve False se não for isso."""
    global esperando_sim
    achado = QUANDO_FECHAR.search(comando)
    if not achado or re.search(ANOTAR, comando) or re.search(r"\b(?:não|me lembr\w+|por ?que|como)\b", comando[:achado.start("fim")]):
        return False
    fim = re.match(r"(?:(?:eu|o|a|essa?|esta|meu|minha|acabar|terminar|fechar|sair|parar|de|do|da|jogar) )*(?P<nome>.+?)?(?: (?:fechar|acabar|terminar|sair|parar|encerrar|for fechado))?$", achado["fim"])
    if not re.search(r"\b(?:fech|acab|termin|sair|par|encerr)\w*", achado["fim"]):
        return False
    nome = (fim["nome"] or "jogo").strip()
    if re.fullmatch(r"(?:jogo|game|jogar|partida|partidas|fechar|acabar|terminar|sair|parar)", nome):
        janelas = [(opcoes[-1], grupo) for opcoes, grupo, _ in janelas_abertas() if isinstance(grupo, str) and PASTA_DE_JOGO.search(grupo)]
        nome = "jogo"
    else:
        certo, achadas = achar_janelas(nome_do_programa(nome))
        janelas = [(certo, grupo) for _, grupo, janela in janelas_abertas() if janela in achadas and isinstance(grupo, str)]
    if not janelas:
        falar("Não achei nenhum jogo aberto agora." if nome == "jogo" else f"Não encontrei {nome} aberto.")
        return True
    certo, caminho = re.sub(r"[™®©]", "", janelas[0][0]).strip(), janelas[0][1]
    acao = {"deslig": "desligar", "reinici": "reiniciar"}.get(achado["acao"], "suspender")
    falar(f"Posso {acao} o computador quando {certo} fechar?{alarme_antes_de()}")
    esperando_sim = acao, {"programa": caminho, "nome": certo}, time.time() + 30
    return True


def alarme_antes_de(quando=0):
    alarmes = [item["quando"] for item in ler_lembretes() if item["quando"] > quando]
    return f" Atenção: o alarme das {datetime.datetime.fromtimestamp(min(alarmes)):%H:%M} não vai tocar." if alarmes else ""


LIXEIRA = re.compile(r"(?:(?:por favor|você|pode|eu|quero|que|jarvis) )*(?:esvazi|limp)\w* (?:a )?(?:minha )?lixeira(?: (?:do (?:pc|computador|windows)|pra mim|para mim|por favor|aí))*")


def itens_na_lixeira():
    class Info(ctypes.Structure):
        _fields_ = [("tamanho", ctypes.c_ulong), ("bytes", ctypes.c_longlong), ("itens", ctypes.c_longlong)]
    info = Info(ctypes.sizeof(Info))
    return info.itens if ctypes.windll.shell32.SHQueryRecycleBinW(None, ctypes.byref(info)) == 0 else None


def esvaziar_lixeira():
    return ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 7) == 0  # a pessoa já confirmou falando


def pede_energia(comando):
    """A frase que manda desligar, reiniciar ou suspender, já no jeito padrão; None se não for uma ordem dessas."""
    for padrao, certo in REINICIAR:
        comando = padrao.sub(certo or (lambda achado: f"{'reinicia' if achado[0].endswith('reiniciar') else 'desliga'} {achado[1]}"), comando)
    return comando if ENERGIA.match(comando) and not re.search(PERGUNTA, comando) and not re.search(r"\b(?:reinici|deslig)(?:ou|ando|ava)\b|\bsozinho\b", comando) else None


def comando_do_computador(comando):
    """Fechar, minimizar, print, bloquear e desligar. Devolve False se não for com ele."""
    global esperando_sim, desligamento
    comando = " ".join(comando.split()).strip(" .,!?")
    esperava, esperando_sim = esperando_sim, None
    if esperava and time.time() < esperava[2]:
        acao, quando, _ = esperava
        if acao == "forçar" and CONFIRMAR.fullmatch(comando) and not SO_EDUCACAO.fullmatch(comando):
            forcar_fechamento(*quando)
            return True
        if acao == "fechar" and CONFIRMAR.fullmatch(comando) and not SO_EDUCACAO.fullmatch(comando):
            for ordem in quando:
                executar_um(ordem)
            return True
        if acao == "entrar na call" and CONFIRMAR.fullmatch(comando) and not SO_EDUCACAO.fullmatch(comando):
            entrar_na_call(quando)
            return True
        if acao == "mexer nisso" and CONFIRMAR.fullmatch(comando) and not SO_EDUCACAO.fullmatch(comando):
            windows_abaixa_em_chamada(parar=True)
            falar("Pronto, o Windows não vai mais abaixar o som nas chamadas. Se alguma estiver aberta, vale a partir da próxima.")
            return True
        if acao == "esvaziar a lixeira" and CONFIRMAR.fullmatch(comando) and not SO_EDUCACAO.fullmatch(comando):
            falar("Pronto, lixeira vazia." if esvaziar_lixeira() else "O Windows não deixou esvaziar a lixeira.")
            return True
        if acao == "marcar os e-mails" and CONFIRMAR.fullmatch(comando) and not SO_EDUCACAO.fullmatch(comando):
            marcar_como_lidos(quando)
            return True
        if CONFIRMAR.fullmatch(comando) and not SO_EDUCACAO.fullmatch(comando):
            if isinstance(quando, dict):
                desligamento = {"acao": acao, **quando, "olhar": 0, "sumiu": 0}
                falar(f"Certo. Quando {quando['nome']} fechar, aviso e depois de um minuto vou {acao}. Para desistir, diga: cancela o desligamento.")
            elif quando:
                desligamento = {"acao": acao, "quando": quando, "avisou": quando - time.time() <= 60}
                falar(f"Certo. Vou {acao} às {datetime.datetime.fromtimestamp(quando):%H:%M}. Para desistir, diga: cancela o desligamento.")
            else:
                falar({"desligar": "Desligando. Até logo.", "reiniciar": "Reiniciando. Até já.", "suspender": "Suspendendo. Até logo."}[acao])
                desligar_computador(acao)
            return True
        if NEGAR.match(comando):
            falar("Certo, deixei aberto." if acao in ("forçar", "fechar") else f"Certo, não vou {acao}.")
            return True
    if desligamento and (NAO_DESLIGAR.search(comando) or re.fullmatch(r"cancel\w+(?: isso)?|não", comando)):
        acao, desligamento = desligamento["acao"], None
        falar(f"Cancelado. Não vou {acao} o computador.")
        return True
    if re.search(PERGUNTA, comando) or re.search(ANOTAR, comando):
        return False
    if LIXEIRA.fullmatch(comando):
        itens = itens_na_lixeira()
        if not itens:
            falar("A lixeira já está vazia." if itens == 0 else "Não consegui ver a lixeira.")
            return True
        falar(f"Posso apagar de vez {'o item' if itens == 1 else f'os {itens} itens'} da lixeira? Não dá para recuperar depois.")
        esperando_sim = "esvaziar a lixeira", None, time.time() + 30
        return True
    if forcar := FORCAR.fullmatch(comando):
        nome = nome_do_programa(forcar["a"] or forcar["b"] or forcar["c"] or forcar["d"])
        certo, caminho = achar_para_forcar(nome)
        if not caminho:
            falar(f"{re.sub(r'[™®©]', '', certo).strip()} é um programa de que o Windows ou eu precisamos. Esse eu não encerro à força." if certo else f"Não encontrei {nome} aberto.")
            return True
        certo = re.sub(r"[™®©]", "", certo).strip()
        falar(f"Posso encerrar {certo} à força? O que não estiver salvo se perde.")
        esperando_sim = "forçar", (certo, caminho), time.time() + 30
        return True
    if energia := ENERGIA.match(pede_energia(comando) or ""):
        if re.search(r"\bnão\b", comando):
            return False
        acao = "desligar" if energia["acao"].startswith("deslig") else "reiniciar" if energia["acao"].startswith("reinici") else "suspender"
        resto, agora, quando = re.sub(r"\b(?:por favor|agora|aí|logo|de novo|(?:pra|para) mim|(?:pra|para) dormir|em suspensão|jarvis)\b", " ", energia["resto"]).strip(), datetime.datetime.now(), None
        if resto:
            duracao = re.search(r"\b(?:em|daqui|dentro|depois|após)\b|\bminutos?\b|\bsegundos?\b|\bmeia hora\b", resto)
            quando = horario_do_pedido(resto, agora, "timer" if duracao else "alarme")[0]
            if not quando:
                falar(f"Não entendi quando. Diga, por exemplo: {acao} o computador em trinta minutos.")
                return True
        quando = quando.timestamp() if quando else 0
        esperando_sim = acao, quando, time.time() + 30
        falar(f"Posso {acao} o computador " + (f"{dizer_quando(datetime.datetime.fromtimestamp(quando), agora)}?" if quando else "agora?")
              + alarme_antes_de(quando))
        esperando_sim = acao, quando, time.time() + 30  # conta a partir do fim da fala
        return True
    if BLOQUEAR.fullmatch(comando):
        falar("Bloqueando a tela.")
        ctypes.windll.user32.LockWorkStation()
        return True
    if PRINT.fullmatch(comando) and re.search(r"\b(?:print|captur|screenshot|tir\w+ (?:uma )?foto d)", comando):
        tirar_print()
        return True
    if achado := FECHAR.match(comando):
        if re.search(NAO_E_PROGRAMA, achado["nome"]):
            return False
        fechar_ou_minimizar(achado["acao"], achado["nome"])
        return True
    achado = ENCERRAR_PROGRAMA.match(comando)
    if achado and not re.search(NAO_E_PROGRAMA, achado["nome"]):
        nome = nome_do_programa(achado["nome"])
        if achar_janelas(nome)[1] or achar_programa(nome, programas()):
            fechar_ou_minimizar("fecha", nome)
            return True
    return False


# ---------- Forçar o fechamento ----------
_A_FORCA = r"(?:à|a|na|por|de|com) for[çc]a"
FORCAR = re.compile(CORTESIA + r"(?:for[çc]\w* (?:(?:o|a) )?(?:fechamento|encerramento|fech\w+|encerr\w+|parada) (?:(?:do|da|de|o|a) )?(?P<a>.+)"
                    r"|(?:fech\w+|encerr\w+|finaliz\w+|mat(?:a|ar|e)) (?P<b>.+?) " + _A_FORCA +
                    r"|(?:fech\w+|encerr\w+|finaliz\w+|mat(?:a|ar|e)) " + _A_FORCA + r" (?P<c>.+)"
                    r"|(?:mat(?:a|ar|e)|finaliz\w+|encerr\w+) (?:o )?processo (?:do|da|de) (?P<d>.+))")
# Sem estes o Windows, ou o próprio Jarvis, para de funcionar
INTOCAVEIS = {"explorer", "dwm", "csrss", "winlogon", "services", "lsass", "svchost", "smss", "wininit", "sihost", "ctfmon", "fontdrvhost",
              "runtimebroker", "applicationframehost", "shellexperiencehost", "startmenuexperiencehost", "searchapp", "searchui", "textinputhost",
              "taskhostw", "audiodg", "conhost", "dllhost", "spoolsv", "msmpeng", "securityhealthservice", "system", "registry", "python", "pythonw", "py", "jarvis"}


def processos_abertos():
    """{caminho do programa: [números dos processos]}"""
    abertos = {}
    for numero in win32process.EnumProcesses():
        caminho = caminho_do_numero(numero)
        if caminho and numero != os.getpid():
            abertos.setdefault(caminho, []).append(numero)
    return abertos


def caminho_do_numero(numero):
    abrir = ctypes.windll.kernel32.OpenProcess
    abrir.restype = ctypes.c_void_p
    processo = abrir(0x1000, False, numero)  # só consulta
    if not processo:
        return ""
    texto, tamanho = ctypes.create_unicode_buffer(1024), ctypes.c_ulong(1024)
    ctypes.windll.kernel32.QueryFullProcessImageNameW(ctypes.c_void_p(processo), 0, texto, ctypes.byref(tamanho))
    ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(processo))
    return texto.value


def nome_do_arquivo(caminho):
    return os.path.splitext(os.path.basename(caminho))[0]


def pode_forcar(caminho, tem_janela):
    windows = os.environ.get("WINDIR", r"C:\Windows").lower()
    return nome_do_arquivo(caminho).lower() not in INTOCAVEIS and (tem_janela or not caminho.lower().startswith(windows))


def achar_para_forcar(nome):
    """(nome para falar, caminho do programa), com janela ou só perto do relógio."""
    certo, janelas = achar_janelas(nome)
    if janelas:
        caminho = caminho_do_processo(janelas[0])[0]
        return (certo, caminho) if caminho and pode_forcar(caminho, True) else (certo, None)
    candidatos = []
    for caminho in processos_abertos():
        if pode_forcar(caminho, False):
            candidatos += [(titulo, caminho) for titulo in (nome_do_arquivo(caminho), descricao_do_programa(caminho)) if titulo]
    achado = achar_programa(nome, candidatos)
    return achado if achado else (None, None)


def forcar_fechamento(certo, caminho):
    som.devolver()
    falhou, numeros = False, processos_abertos().get(caminho, [])
    for numero in numeros:
        try:
            processo = win32api.OpenProcess(win32con.PROCESS_TERMINATE, False, numero)
            win32process.TerminateProcess(processo, 1)
        except pywintypes.error as erro:
            falhou = falhou or erro.winerror != 87  # 87: já tinha fechado junto com o principal
    time.sleep(0.5)
    sobrou = processos_abertos().get(caminho)
    if not numeros:
        falar(f"{certo} já estava fechado.")
    elif sobrou and falhou:
        falar(f"O Windows não deixou encerrar {certo}.")
    else:
        falar(f"Pronto. Encerrei {certo}.")


# ---------- Consertar o som sozinho ----------
_COISA_COM_SOM = r"(?:som|áudio|volume|música|músicas|spotify|discord|jogo|youtube|navegador|opera|fone|headset|caixas? de som|rocket league|steam)"
SOM_RUIM = re.compile(r"(?=.*\b" + _COISA_COM_SOM + r"\b).*(?:\b(?:baix[oa]|baixinh[oa]|sem (?:som|áudio|volume)|sumiu|no mudo)\b|\bnão (?:(?:está|tá|estou|tô|dá (?:pra|para)|consigo|to) )*(?:sa[ií]\w*|ouv\w*|escut\w*|tem(?= (?:o |nenhum )?(?:som|áudio|volume)\b)) ?(?:o |a |nenhum |nada )*).*")
CONSERTAR_SOM = re.compile(r".*\b(?:consert|arrum|resolv|ajeit|normaliz|corrig|corrij|verific|checa|regul)\w*\b.*\b(?:som|áudio|volume|mixer)\b.*")
NAO_E_SOM_RUIM = re.compile(r"\b(?:a?baix(?:a|ar|e|ou|ando)(?= (?:o|a|um|mais|esse|essa|pro|pra)\b)|abaix\w+|deix\w+|coloc\w+|bot[ae]\w*|põe|diminu\w+|fal[ae]r?|preço|valor|custo|nota|ping|fps|sua voz|voz|jarvis|você|eco|lembr\w+|anot\w+|toca|toque|(?:qual|quais|que|nome d[ae]) música|baixar|download|baixei)\b")


def som_geral(nivel=None, mudo=None):
    """(nível, está no mudo) do volume do Windows, mudando antes se for pedido."""
    ctypes.windll.ole32.CoInitializeEx(None, 0)
    saida = ctypes.c_void_p()
    if ctypes.windll.ole32.CoCreateInstance(guid("BCDE0395-E52F-467C-8E3D-C4579291692E"), None, 1,
                                            guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), ctypes.byref(saida)) != 0:
        raise OSError("som indisponível")
    with Com(saida) as lista, lista.pegar(4, ctypes.c_int(0), ctypes.c_int(1)) as aparelho, \
            aparelho.pegar(3, guid("5CDF2C82-841E-4546-9722-0CF74078229A"), ctypes.c_uint(1), None) as controle:
        if nivel is not None:
            controle.chamar(7, ctypes.c_float(nivel), None, tipos=[ctypes.c_float, ctypes.c_void_p])
        if mudo is not None:
            controle.chamar(14, ctypes.c_int(mudo), None, tipos=[ctypes.c_int, ctypes.c_void_p])
        valor, calado = ctypes.c_float(), ctypes.c_int()
        controle.chamar(9, ctypes.byref(valor))
        controle.chamar(15, ctypes.byref(calado))
        return valor.value, bool(calado.value)


def windows_abaixa_em_chamada(parar=False):
    """O Windows abaixa 80% dos outros sons quando um programa abre uma chamada. Com parar=True, desliga isso."""
    chave = r"Software\Microsoft\Multimedia\Audio"
    if parar:
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, chave) as aberta:
            winreg.SetValueEx(aberta, "UserDuckingPreference", 0, winreg.REG_DWORD, 3)
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, chave) as aberta:
            return winreg.QueryValueEx(aberta, "UserDuckingPreference")[0] != 3
    except OSError:
        return True


som_pendente = None  # (pedido, programas, até quando): arrumar assim que o programa voltar a ter som


def conferir_som_pendente():
    global som_pendente
    if not som_pendente:
        return
    pedido, nome, ate, olhado = som_pendente
    if time.time() > ate:
        som_pendente = None
    elif time.time() - olhado > 3:
        som_pendente = pedido, nome, ate, time.time()
        abertos = []
        sessoes_de_som(lambda identificacao, *_: abertos.append(programa_do_som(identificacao)))
        if nome in abertos:
            som_pendente = None
            consertar_som(pedido)


def consertar_som(comando):
    """"Por que o Spotify está tão baixo?": procura o motivo no Windows e no Spotify e já arruma. Devolve False se não for com ele."""
    global esperando_sim, som_pendente
    pediu = CONSERTAR_SOM.fullmatch(comando) and not re.match(r"como\b", comando)
    if NAO_E_SOM_RUIM.search(comando) or not (pediu or SOM_RUIM.fullmatch(comando)):
        return False
    sessoes, feito = [], []

    def ver(identificacao, tocando, controle):
        calado = ctypes.c_int()
        controle.chamar(6, ctypes.byref(calado))
        nivel = volume_de(controle)
        baixo = som.baixos.get(identificacao)
        if baixo and abs(nivel - baixo[1]) < 0.02:
            nivel = baixo[0]  # o Jarvis abaixou só para escutar
        sessoes.append((programa_do_som(identificacao), identificacao, tocando, nivel, bool(calado.value)))
    sessoes_de_som(ver)
    nomes = {programa for programa, *_ in sessoes}
    if re.search(r"\b(?:spotify|músicas?)\b", comando):
        alvo = {"Spotify"} & nomes
        pedido = "Spotify"
    elif re.search(r"\bjogo\b", comando):
        alvo, pedido = {programa for programa, identificacao, *_ in sessoes if PASTA_DE_JOGO.search(identificacao)}, "o jogo"
    elif re.search(r"\b(?:youtube|navegador)\b", comando):
        alvo, pedido = {programa for programa in nomes if programa.lower() in NAVEGADORES}, "o navegador"
    else:
        alvo = {programa for programa in nomes if sem_enfeite(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", programa)) in sem_enfeite(comando)}
        pedido = next(iter(alvo), None)
        alvo = alvo or {programa for programa, _, tocando, _, _ in sessoes if tocando}
    bonito = lambda programa: re.sub(r"(?<=[a-z])(?=[A-Z])", " ", programa[:1].upper() + programa[1:])
    try:
        geral, mudo = som_geral()
        if mudo:
            som_geral(mudo=0)
            feito.append("o Windows estava no mudo e eu tirei")
        if geral < 0.3:
            som_geral(0.5)
            feito.append(f"o volume geral estava em {round(geral * 100)} por cento e foi para 50")
    except OSError:
        geral = 1.0
    for programa in sorted(alvo):
        dele = [sessao for sessao in sessoes if sessao[0] == programa]
        nivel, calado = min(sessao[3] for sessao in dele), any(sessao[4] for sessao in dele)
        if calado:
            feito.append(f"{bonito(programa)} estava no mudo e eu tirei")
        if nivel < 0.9:
            feito.append(f"{bonito(programa)} estava em {round(nivel * 100)} por cento no Windows e foi para 100")
        if nivel < 0.9 or calado:
            def mudar(identificacao, _, controle, passo=1.0):
                if programa_do_som(identificacao) == programa:
                    controle.chamar(5, ctypes.c_int(0), None, tipos=[ctypes.c_int, ctypes.c_void_p])
                    som.ajustar(identificacao, controle, lambda atual: max(atual, passo))
            for passo in (0.3, 0.5, 0.75, 1.0):  # aos poucos, para não estourar no ouvido
                sessoes_de_som(lambda identificacao, tocando, controle: mudar(identificacao, tocando, controle, passo))
                time.sleep(0.4)
    if "Spotify" in alvo:
        try:
            aparelho = (api_spotify("GET", "/me/player") or {}).get("device") or {}
            if aparelho.get("supports_volume") and aparelho.get("volume_percent", 100) < 60:
                api_spotify("PUT", "/me/player/volume?volume_percent=90")
                feito.append(f"o volume dentro do Spotify estava em {aparelho['volume_percent']} e foi para 90")
        except Exception as erro:
            print(f"(Não consegui ver o volume dentro do Spotify: {erro})")
    if feito:
        falar("Achei e já arrumei: " + "; ".join(feito) + ". Se ficar alto, diga: abaixa.")
    elif pedido == "Spotify" and not alvo:
        som_pendente = comando, "Spotify", time.time() + 1800, 0
        falar("O Spotify está pausado, e aí o Windows não me mostra o volume dele. Pode dar play que eu já arrumo.")
    elif pedido and not alvo:
        falar(f"{pedido[:1].upper() + pedido[1:]} não está com som aberto agora. Coloque algo para tocar e me peça de novo.")
    elif windows_abaixa_em_chamada():
        falar("No Windows está tudo alto. Mas ele abaixa os outros sons sozinho quando tem chamada, tipo no Discord. Posso desligar isso?")
        esperando_sim = "mexer nisso", None, time.time() + 30
    else:
        falar(f"Olhei tudo: o volume geral está em {round(geral * 100)} e os programas estão no máximo. Pode ser o botão do fone ou da caixa de som.")
    return True


CONSERTAR_INTERNET = re.compile(CORTESIA + r"(?:consert|arrum|resolv|ajeit|corrig|corrij)\w* (?:(?:a|minha|essa|aí|o|meu) )*(?:internet|rede|conexão|wi-?fi)\b.*")


def consertar_internet():
    """Limpa os endereços guardados pelo Windows, que é o que dá para arrumar sem derrubar a conexão, e mede de novo."""
    subprocess.run(["ipconfig", "/flushdns"], creationflags=subprocess.CREATE_NO_WINDOW, capture_output=True, timeout=10)
    falar("Limpei a memória de endereços da rede. Vou medir como ficou.")
    executar_um("testa a internet")


# ---------- Volume de um programa só ----------
VOLUME_DE = re.compile(CORTESIA + r"(?P<acao>aument\w*|abaix\w*|baix\w*|diminu\w*|sob[ea]|subir|deix\w*|coloc\w*|coloque|bot(?:a|ar|e)|põe|ajust\w*|mud(?:a|ar|e)|"
                       r"mut(?:a|ar|e)|silenci\w*|desmut\w*|tir\w+ do mudo|volume|som)"
                       r"(?: (?:um (?:pouco|pouquinho)|mais|só))*(?: (?P<som>(?:o |a )?(?:volume|som|áudio|barulho)(?: só)?)(?: (?:do|da|de|dos))?)?(?: (?:do|da|de|o|a|no|na|meu))*"
                       r" (?P<nome>(?!(?:em|para|pra|pro|no|na|a|mais|menos|um|uns)\b)[^\W\d].*?)(?: (?:um (?:pouco|pouquinho)|mais|no mudo|mudo))*(?: (?:em|para|pra|a|no|na|pela) ?(?:o |a )?)?(?: ?(?P<nivel>\d{1,3}|máximo|mínimo|metade)(?: ?%| por cento)?)?"
                       r"(?:[, ]+(?:por favor|aí|agora|(?:pra|para) mim|jarvis))*")
NAO_TEM_VOLUME = re.compile(r"(?:(?:o|a|do|da|meu|geral) ?)*(?:computador|pc|windows|geral|tudo|volume|som|áudio|sistema|jarvis|voz.*|sua voz|alarme|despertador|microfone)?")
PASTA_DE_JOGO = re.compile(r"\\(?:steamapps|epic games|riot games|ubisoft game launcher\\games|ea games|rockstar games\\(?!launcher)|xboxgames|games|jogos)\\", re.I)


def volume_do_programa(comando):
    """"Abaixa o Spotify" ou "deixa o Discord em 50". Devolve False se não for com ele."""
    comando = " ".join(comando.split()).strip(" .,!?")
    achado = VOLUME_DE.fullmatch(comando)
    if not achado or re.search(PERGUNTA, comando) or re.search(PLAYLIST, comando):
        return False
    acao, nivel = achado["acao"], achado["nivel"]
    nome = re.sub(r"^(?:(?:o|a|do|da|de|meu|minha|aplicativo|app|programa) )+(?=\w)", "", achado["nome"])
    if NAO_TEM_VOLUME.fullmatch(nome):
        return False
    mudo = bool(re.match(r"mut|silenci", acao)) or bool(re.search(r"\bno mudo\b", comando))
    desmutar = bool(re.match(r"desmut|tir", acao))
    sinal = 1 if re.match(r"aument|sob|sub", acao) else -1 if re.match(r"a?baix|diminu", acao) else 0
    if not (nivel or mudo or desmutar or sinal):
        return False
    if nivel and nivel.isdigit() and int(nivel) > 100:
        return False
    pedido = {"música": "spotify", "músicas": "spotify"}.get(nome, nome)
    alvo = None if not nivel else {"máximo": 1.0, "mínimo": 0.05, "metade": 0.5}.get(nivel) or (int(nivel) / 100 if nivel.isdigit() else None)
    if nivel == "0":
        alvo = 0.0
    passo = sinal * (0.1 if re.search(r"\bpou(?:co|quinho)\b", comando) else 0.2)
    sessoes = []
    sessoes_de_som(lambda identificacao, tocando, _: sessoes.append((programa_do_som(identificacao), identificacao, tocando)))
    if pedido in ("jogo", "game"):
        donos = {programa for programa, identificacao, _ in sessoes if PASTA_DE_JOGO.search(identificacao)}
        certo = "o jogo"
    elif pedido in ("navegador", "internet"):
        donos = {programa for programa, _, _ in sessoes if programa.lower() in NAVEGADORES}
        certo = "o navegador"
    else:
        item = achar_programa(pedido, [(titulo, programa) for programa, _, _ in sessoes
                                       for titulo in (programa, re.sub(r"(?<=[a-z])(?=[A-Z])", " ", programa))])
        donos, certo = ({item[1]}, re.sub(r"(?<=[a-z])(?=[A-Z])", " ", item[1])) if item else (set(), pedido)
    if not donos:
        if achado["som"] or acao in ("volume", "som") or (pedido in ("jogo", "game") and nivel) or achar_programa(pedido, programas()):
            falar(f"{certo[:1].upper() + certo[1:]} não está com som agora.")
            return True
        return False
    ficou = []

    def mudar(identificacao, _, controle):
        if programa_do_som(identificacao) not in donos:
            return
        if mudo or desmutar:
            controle.chamar(5, ctypes.c_int(1 if mudo else 0), None, tipos=[ctypes.c_int, ctypes.c_void_p])
            return
        novo = som.ajustar(identificacao, controle, lambda atual: alvo if alvo is not None else min(1.0, max(0.05, atual + passo)))
        if novo > 0:
            controle.chamar(5, ctypes.c_int(0), None, tipos=[ctypes.c_int, ctypes.c_void_p])
        ficou.append(novo)
    sessoes_de_som(mudar)
    certo = certo[:1].upper() + certo[1:]
    falar(f"{certo} no mudo." if mudo else f"{certo} com som de novo." if desmutar else f"{certo} em {round(max(ficou, default=0) * 100)} por cento.")
    return True


def programa_do_som(identificacao):
    achado = re.search(r"([^\\|]+?)\.exe", identificacao, re.I)
    return achado[1] if achado else ""


# ---------- Curtir a música ----------
CURTIR = re.compile(CORTESIA + r"(?P<acao>curt(?:e|a|ir)(?= )|descurt\w+|favorit\w+(?= )|(?:salv|guard)\w*(?=.*\b(?:curtidas|favorit\w+|biblioteca|música|faixa|som)\b)|(?:adicion|coloc|bot)\w*(?=.*\b(?:curtidas|favorit\w+|biblioteca)\b)|tir\w+(?=.*\b(?:curtidas|favorit\w+)\b))"
                    r"(?: (?:a|o|essa|esta|esse|dessa|nessa|na|ness[ae]))*(?: (?:música|faixa|som|canção))?(?: (?:aí|aqui|que (?:tá|está) tocando))?"
                    r"(?: (?:n[ao]s?|d[ao]s?|em|aos|às) (?:minhas? |meus? )?(?:músicas )?(?:curtidas|favorit[ao]s|biblioteca|spotify))*(?: (?:por favor|jarvis|(?:pra|para) mim))*")


def permissao_spotify(escopo, motivo):
    """Confere a permissão; se faltar, pede no navegador uma vez por abertura."""
    global pediu_curtir
    token_spotify()
    if escopo in ler_gravado(ARQUIVO_TOKEN, json.loads).get("scope", "").split():
        return True
    if pediu_curtir:
        return False
    pediu_curtir = True
    falar(f"Para {motivo}, preciso da sua permissão. Aceite na página que abri no navegador.")
    with open(ARQUIVO_ID, encoding="utf-8-sig") as arquivo:
        autorizar(arquivo.read().strip())
    return True


pediu_curtir = False


def curtir_musica(comando):
    achado = CURTIR.fullmatch(" ".join(comando.split()).strip(" .,!?"))
    if not achado:
        return False
    tirar = bool(re.match(r"descurt|tir", achado["acao"]))
    if not os.path.exists(ARQUIVO_ID):
        falar("Falta configurar o Spotify.")
        return True
    faixa = estado_spotify().get("item") or {}
    if not faixa.get("uri", "").startswith("spotify:track:"):
        falar("Não vi nenhuma música tocando no Spotify.")
        return True
    try:
        if not permissao_spotify("user-library-modify", "salvar nas suas curtidas"):
            falar("Ainda não tenho permissão para mexer nas suas curtidas.")
            return True
        api_spotify("DELETE" if tirar else "PUT", "/me/library?uris=" + urllib.parse.quote(faixa["uri"]))
        falar(f"{'Tirei das' if tirar else 'Salvei nas'} suas curtidas: {faixa['name']}.")
    except Exception as erro:
        print(f"Erro no Spotify: {erro}")
        falar("Não consegui mexer nas suas curtidas.")
    return True


# ---------- Como está o computador ----------
_PC = r"(?:(?:o|a|meu|do|no|esse|este) )*(?:computador|pc|máquina|notebook)"
ESTADO_DO_PC = re.compile(r"(?:(?:me|jarvis|fala|diz|mostra|e|ver|vê|verifica|por que|porque|será que) )*(?:"
                          rf"como (?:é que )?(?:está|tá|anda|vai) {_PC}|{_PC} (?:está|tá|anda) (?:muito |meio )?(?:pesad[oa]|lent[oa]|travando|travad[oa]|bem|ruim|cheio)|"
                          rf"(?:estado|situação|desempenho|status) {_PC}|(?:o )?uso (?:de |da |do )?(?:memória|ram|processador|cpu)(?: {_PC})?|quanto (?:de )?(?:memória|ram) (?:{_PC} )?(?:está|tá|estou|tô|tem) (?:usando|livre|sobrando|{_PC}).*|"
                          rf"(?:o )?(?:que|qual programa) (?:é que )?(?:está|tá) (?:pesando|gastando|usando|deixando|travando).*|quanto (?:de )?espaço (?:.* )?(?:livre|no disco|no hd|{_PC}))(?: (?:agora|hoje|aí|por favor))*")


class _Memoria(ctypes.Structure):
    _fields_ = [("tamanho", ctypes.c_ulong), ("uso", ctypes.c_ulong)] + [(nome, ctypes.c_ulonglong) for nome in ("total", "livre", "a", "b", "c", "d", "e")]


def uso_do_processador():
    def tempos():
        valores = [ctypes.c_ulonglong() for _ in range(3)]  # parado, Windows (com o parado) e programas
        ctypes.windll.kernel32.GetSystemTimes(*map(ctypes.byref, valores))
        return [valor.value for valor in valores]
    antes = tempos()
    time.sleep(1)
    parado, windows, programas_ = (depois - a for depois, a in zip(tempos(), antes))
    return round(100 * (1 - parado / max(1, windows + programas_)))


def memoria_por_programa():
    """[(gigas, caminho)] do que mais gasta para o que menos gasta."""
    lista = []
    for caminho, numeros in processos_abertos().items():
        total = 0
        for numero in numeros:
            try:
                total += win32process.GetProcessMemoryInfo(win32api.OpenProcess(0x1000, False, numero))["PagefileUsage"]
            except pywintypes.error:
                continue
        lista.append((total / 2**30, caminho))
    return sorted(lista, reverse=True)


def estado_do_pc(comando):
    if not ESTADO_DO_PC.fullmatch(" ".join(comando.split()).strip(" .,!?")):
        return False
    memoria = _Memoria()
    memoria.tamanho = ctypes.sizeof(memoria)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memoria))
    processador = uso_do_processador()
    numero = lambda valor: f"{valor:.1f}".replace(".", ",").removesuffix(",0")
    frase = f"Processador em {processador} por cento e memória em {memoria.uso} por cento."
    windows = os.environ.get("WINDIR", r"C:\Windows").lower()
    pesados = [(gigas, descricao_do_programa(caminho) or nome_do_arquivo(caminho)) for gigas, caminho in memoria_por_programa()
               if not caminho.lower().startswith(windows)][:3]
    if pesados:
        print("\n".join(f"{re.sub(r'[™®©]', '', nome).strip()}: {numero(gigas)} GB de memória" for gigas, nome in pesados))
        frase += f" O que mais usa memória é {re.sub(r'[™®©]', '', pesados[0][1]).strip()}, com {numero(pesados[0][0])} gigas."
    livre = shutil.disk_usage(os.environ.get("SYSTEMDRIVE", "C:") + "\\").free / 2**30
    frase += f" O disco tem {round(livre)} gigas livres."
    if memoria.uso >= 85 or processador >= 85:
        frase += " Está pesado: fechar algum programa ajuda."
    falar(frase)
    return True


# ---------- Modos: abrir várias coisas com uma frase ----------
ARQUIVO_MODOS = os.path.join(PASTA, "modos.json")  # só neste computador
SITES = {"youtube": "https://www.youtube.com", "whatsapp": "https://web.whatsapp.com", "google": "https://www.google.com"}
_MODO = r"mo[dt]o (?:de |do |da )?(?P<nome>[^\W\d_]+(?: [^\W\d_]+)?)"
_MODO_CURTO = r"mo[dt]o (?:de |do |da )?(?P<nome>[^\W\d_]+?)"
_FIM = r"(?:[, ]+(?:por favor|agora|aí|já|jarvis|pra mim|para mim))*"
_ITENS = r"[,:]? (?P<itens>(?:com|que|para|pra|abr\w+|toc\w+|toqu\w+|ele|vai|deve|tem) .+)"
LIGAR_MODO = re.compile(CORTESIA + r"(?:(?:ativ|lig|inici|comec|começ|entr|abr|coloc|coloq|bot|execut|us|rod)\w* )?(?:(?:em|no|o|um|meu) )*" + _MODO[:-1] + "?)" + _FIM)
CRIAR_MODO = re.compile(CORTESIA + r"(?:cri|mont|faz|faç|configur|defin|program|salv|guard|mud|troc|edit|alter)\w* (?:(?:o|um|meu|novo) )*" + _MODO_CURTO
                        + "(?:" + _ITENS + ")?" + _FIM)
DEFINIR_MODO = re.compile(r"(?:lembr\w+ )?" + CORTESIA[1:] + r"(?:(?:quando|se|sempre que) (?:eu |você )*(?:fal|diss|diz|ped|ouv)\w* )?(?:(?:no|o|para o|pro|um|meu) )*"
                          + _MODO_CURTO + _ITENS)
POR_NO_MODO = re.compile(CORTESIA + r"(?:adicion|acrescent|inclu|coloc|coloq|bot|põe|junt)\w* (?P<itens>.+?) (?:também )?(?:no|ao|em|para o|pro) (?:meu )?" + _MODO_CURTO + _FIM)
TIRAR_DO_MODO = re.compile(CORTESIA + r"(?:tir|remov|apag|exclu)\w* (?P<itens>.+?) (?:do|no) (?:meu )?" + _MODO_CURTO + _FIM)
APAGAR_MODO = re.compile(CORTESIA + r"(?:apag|exclu|delet|remov|tir|esquec)\w* (?:(?:o|meu) )*" + _MODO_CURTO + _FIM)
SAIR_DO_MODO = re.compile(CORTESIA + r"(?:fech|deslig|encerr|sa[ií]|par|desativ)\w* (?:(?:o|do|de|com) )*" + _MODO_CURTO + _FIM)
VER_MODO = re.compile(r"(?:me )?(?:(?:diz|diga|fala|mostra) )?(?:o que|quais).*\b" + _MODO_CURTO + r"(?: (?:abre|faz|tem|toca))?")
VER_MODOS = re.compile(r"(?:(?:quais|me|mostra\w*|lista|ver|são|os|de|que|eu|tenho|meus|diz|fala) )*modos(?: (?:que )?(?:eu )?(?:tenho|existem))?")
INICIO_DO_ITEM = (r"^(?:(?:com|que|para|pra|ele|ela|vai|deve|tem|abr\w+|e|também|eu|quero|queria|você|me|aí|o|a|os|as|um|uma|meu|minha|"
              r"aplicativo|app|programa|jogo|loja|do|da|de) )+(?=\w)")
montando_modo = None   # (nome, até quando espera a resposta)
modo_ligado = False    # acabou de ligar um: o som agora é da música ou do jogo


def ler_modos():
    try:
        with TRAVA:
            return {chave: modo for chave, modo in ler_gravado(ARQUIVO_MODOS, json.loads).items() if isinstance(modo.get("abre"), list)}
    except (OSError, ValueError, AttributeError):
        return {}


def salvar_modos(modos):
    with TRAVA:
        gravar(ARQUIVO_MODOS, json.dumps(modos, ensure_ascii=False, indent=1))


def chave_do_modo(nome):
    """"jogo", "jogos" e "jogar" são o mesmo modo."""
    return " ".join(re.sub(r"(?<=\w{3})(?:ando|ar|os|as|o|a|s)$", "", palavra) for palavra in sem_enfeite(nome).split())


def juntar(nomes):
    return " e ".join(filter(None, (", ".join(nomes[:-1]), nomes[-1]))) if nomes else ""


def descrever_modo(modo):
    partes = [f"abre {juntar(modo['abre'])}"] if modo["abre"] else []
    if modo.get("som"):
        partes.append(f"toca {'a playlist ' if modo['som'][0] == 'playlist' else ''}{modo['som'][1]}")
    return " e ".join(partes)


def achar_varios(texto, lista):
    """"discord rocket league" -> os dois programas: na fala não vem vírgula. Vazio se sobrar palavra."""
    def certo(nome):
        item = achar_programa(nome, lista)
        pedido = nome_falado(nome)
        titulo = nome_falado(item[0]) if item else ""
        if item and (set(pedido.split()) <= set(titulo.split()) or pedido.replace(" ", "") == titulo.replace(" ", "")):
            return re.sub(r"[™®©]", "", item[0]).strip()
        return next((site for site in ("YouTube", "WhatsApp", "Google") if site.lower() == pedido.replace(" ", "")), None)

    if inteiro := certo(texto):
        return [inteiro]
    palavras, achados = texto.split(), []
    while palavras:
        for tamanho in range(len(palavras), 0, -1):
            item = certo(" ".join(palavras[:tamanho]))
            if item:
                achados.append(item)
                palavras = palavras[tamanho:]
                while palavras and palavras[0] in ("o", "a", "e", "os", "as", "meu", "minha"):
                    palavras.pop(0)
                break
        else:
            parecido = achar_programa(texto, lista)
            return [re.sub(r"[™®©]", "", parecido[0]).strip()] if parecido else []
    return achados


def ler_itens(texto):
    """"o Discord, a Steam e a playlist treino" -> (programas, som, o que não achou)."""
    texto = re.sub(r"(?:[, ]+(?:por favor|pra mim|para mim|jarvis|também|só isso|tá|ok))+$", "", texto).strip(" .,!?")
    lista, abre, som_dele, faltou, veio_som = programas(), [], None, [], False
    for parte in re.split(r"\s*[,;]\s*|\s+(?:(?:e|mais|também|depois)\s+)+", texto):
        if not parte:
            continue
        musica = None
        if re.search(PLAYLIST, parte):
            antes = re.split(PLAYLIST, parte, maxsplit=1)[0]
            nome, minha = nome_da_playlist(parte)
            if nome:
                som_dele, veio_som = ["playlist", nome, minha], True
            else:
                faltou.append("a playlist, porque não ouvi o nome")
            parte = re.sub(r"\b(?:to(?:c|qu)\w*|coloc\w+|bot\w+|põe)\b.*$", "", antes).strip()
            parte = "" if re.fullmatch(r"(?:\w{1,5} ?)*", parte) and not achar_varios(re.sub(INICIO_DO_ITEM, "", parte + " ").strip() or "-", lista) else parte
        elif musica := re.search(r"^(.*?)\b(?:to(?:c|qu)\w*|(?:coloc\w+|bot\w+|põe) (?:a |uma )?música)\s+(?:(?:a |uma )?música )?(.+)$", parte):
            nome = re.sub(r" (?:no|do) spotify$", "", musica[2]).strip()
            som_dele, veio_som, parte = ["musica", nome, False], True, musica[1].strip()
        nome = re.sub(INICIO_DO_ITEM, "", parte).strip()
        if not nome or re.fullmatch(INICIO_DO_ITEM[1:].replace(r"(?=\w)", ""), nome + " "):
            continue
        achados = achar_varios(nome, lista)
        if achados:
            abre += [item for item in achados if item not in abre]
            veio_som = False
        elif veio_som and not musica:
            som_dele[1] += " e " + parte  # "playlist samba e pagode"
        else:
            faltou.append(nome)
    return abre, som_dele, faltou


def ligar_modo(modo):
    global modo_ligado
    modo_ligado = True
    falar(f"Ligando o modo {modo['nome']}.")
    lista, falhou = programas(), []
    for titulo in modo["abre"]:
        achado = achar_programa(titulo, lista)
        caminho = achado[1] if achado else SITES.get(titulo.lower())
        try:
            if not caminho:
                raise OSError("sem atalho")
            os.startfile(caminho)
        except OSError as erro:
            print(f"Erro ao abrir {titulo}: {erro}")
            falhou.append(titulo)
    if falhou:
        falar(f"Não consegui abrir {juntar(falhou)}.")
    if modo.get("som"):
        tipo, nome, minha = modo["som"]
        tocar_playlist(nome, minha) if tipo == "playlist" else tocar_spotify(nome)


def perguntar_do_modo(nome):
    global montando_modo
    falar(f"Bora montar! O que o modo {nome} abre?" if jeito_de_amigo() else com_tratamento(f"O que o modo {nome} deve abrir, senhor?"))
    montando_modo = nome, time.time() + 60  # conta a partir do fim da fala


def comando_de_modo(comando):
    """"Modo jogo" abre tudo que a pessoa escolheu. Devolve False se não for com ele."""
    global montando_modo
    comando = " ".join(comando.split()).strip(" .,!?")
    esperava, montando_modo = montando_modo, None
    if esperava and time.time() > esperava[1]:
        esperava = None
    if not esperava and not re.search(r"\bmo[dt]os?\b", comando):
        return False
    modos = ler_modos()

    def conhecido(nome):
        return modos.get(chave_do_modo(nome))

    def guardar(nome, itens, somar=None):
        abre, som_dele, faltou = ler_itens(itens)
        aviso = f" Não encontrei {juntar(faltou)}." if faltou else ""
        if not abre and not som_dele:
            falar(f"{aviso.strip() or 'Não entendi.'} O modo {nome} não mudou." if somar else f"{aviso.strip() or 'Não entendi.'} Peça de novo com outro nome.")
            return
        if somar:
            abre = somar["abre"] + [item for item in abre if item not in somar["abre"]]
            som_dele = som_dele or somar.get("som")
        novo = {"nome": somar["nome"] if somar else nome, "abre": abre, "som": som_dele}
        modos[chave_do_modo(nome)] = novo
        salvar_modos(modos)
        falar(f"Pronto. O modo {novo['nome']} {descrever_modo(novo)}.{aviso}")

    if VER_MODOS.fullmatch(comando):
        if modos:
            print("\n".join(f"Modo {modo['nome']}: {descrever_modo(modo)}" for modo in modos.values()))
            falar(f"Você tem {len(modos)} modo{'s' if len(modos) > 1 else ''}: {juntar([modo['nome'] for modo in modos.values()])}. Os detalhes estão na janela.")
        else:
            falar("Você ainda não montou nenhum. Diga: cria o modo jogo.")
        return True
    achado = VER_MODO.fullmatch(comando)
    if achado and conhecido(achado["nome"]):
        modo = conhecido(achado["nome"])
        falar(f"O modo {modo['nome']} {descrever_modo(modo)}.")
        return True
    if re.match(PERGUNTA, comando) and not re.match(r"quando (?:eu |você )*(?:fal|diss|diz|ped)", comando):
        return False
    if achado := APAGAR_MODO.fullmatch(comando):
        modo = modos.pop(chave_do_modo(achado["nome"]), None)
        if modo:
            salvar_modos(modos)
        falar(f"Apaguei o modo {modo['nome']}." if modo else f"Não existe o modo {achado['nome']}.")
        return True
    if (achado := SAIR_DO_MODO.fullmatch(comando)) and conhecido(achado["nome"]):
        falar("Os modos só abrem as coisas. Para fechar, diga o nome do programa.")
        return True
    if (achado := CRIAR_MODO.fullmatch(comando)) or (achado := DEFINIR_MODO.fullmatch(comando)):
        if achado["itens"]:
            guardar(achado["nome"], achado["itens"])
        else:
            perguntar_do_modo(achado["nome"])
        return True
    if (achado := TIRAR_DO_MODO.fullmatch(comando)) and conhecido(achado["nome"]):
        modo = conhecido(achado["nome"])
        if re.search(PLAYLIST + r"|\bmúsica\b", achado["itens"]):
            tirou, modo["som"] = bool(modo.get("som")), None
        else:
            fora = ler_itens(achado["itens"])[0]
            tirou = any(item in modo["abre"] for item in fora)
            modo["abre"] = [item for item in modo["abre"] if item not in fora]
        if not tirou:
            falar(f"Isso não está no modo {modo['nome']}.")
        elif modo["abre"] or modo.get("som"):
            salvar_modos(modos)
            falar(f"Tirei. Agora o modo {modo['nome']} {descrever_modo(modo)}.")
        else:
            del modos[chave_do_modo(achado["nome"])]
            salvar_modos(modos)
            falar(f"Era a única coisa, então apaguei o modo {modo['nome']}.")
        return True
    if achado := POR_NO_MODO.fullmatch(comando):
        guardar(achado["nome"], achado["itens"], conhecido(achado["nome"]))
        return True
    if achado := LIGAR_MODO.fullmatch(comando):
        if modo := conhecido(achado["nome"]):
            ligar_modo(modo)
        elif comando.startswith("moto"):
            return False
        else:
            perguntar_do_modo(achado["nome"])
        return True
    if esperava:
        if re.match(r"(?:não|deixa|cancel\w+|nada|esquece)\b", comando):
            falar("Certo, deixei como estava.")
            return True
        abre, som_dele, _ = ler_itens(comando)
        if abre or som_dele:
            guardar(esperava[0], comando)
            return True
        if not re.search(OUTRO_PEDIDO, comando) and len(comando.split()) <= 4:
            falar(f"Não encontrei {comando}. Diga de novo, ou diga cancela.")
            montando_modo = esperava[0], time.time() + 60
            return True
    return False


# ---------- Diagnóstico de erros ----------
# A tela só é fotografada aqui, e só quando a pessoa pede. A foto não fica salva no computador.
_ERRO = r"(?:erros?|bugs?|mensagem de erro|problema|aviso|travamento)"
OLHAR_TELA = re.compile(r"\b(?:olh\w+|v[êe]|veja|ver|analis\w+|diagn[oó]stic\w+|examin\w+|confer\w+|confir\w+|inspecion\w+|l[êe]|leia|ler|enxerg\w+|verific\w+|identific\w+|descobr\w+)\b.*\b(?:tela|monitor)\b"
                        r"|\b(?:que|qual)\b.*\b(?:erro|bug|problema|acontecendo|errado)\b.*\b(?:na|da) (?:minha )?tela\b")
ERRO_AQUI = re.compile(CORTESIA + r"(?:(?:que|qual) (?:é )?(?:erro|bug|mensagem de erro) (?:é )?(?:ess[ae]|est[ae]|aqui|isso)|o que é (?:ess[ae]|est[ae]) (?:erro|bug|mensagem de erro)|"
                       r"(?:por ?que|como) .{0,30}\b(?:ess[ae]|est[ae]) (?:erro|bug|mensagem de erro)|"
                       r"(?:diagn[oó]stic\w+|identific\w+|resolv\w+|analis\w+|explic\w+|olh\w+|v[êe]|veja) (?:(?:o|a|ess[ae]|est[ae]|um|qual é o|qual o) )*" + _ERRO +
                       r"|(?:faz\w*|faça|abr\w+|roda|inicia)? ?(?:(?:um|o) )?diagn[oó]stico)(?: (?:aqui|aí|agora|por favor|jarvis|(?:pra|para) mim|do jogo|no jogo|nesse jogo|que (?:deu|apareceu|está dando|tá dando)))*")
COM_PROBLEMA = re.compile(CORTESIA + r"(?:(?:por ?que|descobr\w+ por ?que|v[êe] por ?que|diagn[oó]stic\w+ (?:por ?que )?|o que (?:houve|aconteceu|deu|tem de errado|há de errado) (?:com|n[oa])) ?(?:é que )?)?"
                          r"(?:(?:o|a|meu|minha|esse|essa|com|n[oa]) )*(?P<nome>.+?)"
                          r"(?P<mal> (?:(?:não|está|tá|fica|ficou|vive|sempre|só|foi|deu|dá|dando|se|anda|já|me) )*(?:fech\w+|trav\w+|cra[sx]h\w*|cai\w*|caindo|não (?:abr\w+|inici\w+|rod\w+|funcion\w+|carreg\w+)|(?:abr|inici|rod|funcion|carreg)(?:e|a|indo|ando)|"
                          r"erro|bug\w*|tela (?:azul|preta)|congel\w+|reinici\w+|deslig\w+)(?: .*)?)?")
NAO_OLHAR = re.compile(r"(?:por favor )?(?:não|para de|pare de|parar de|nunca)(?: (?:quero|é para|pra|para|que|você|mais))* (?:olh\w+|v[êe]r?|veja|analis\w+)(?: mais)? (?:a |para a |pra )?(?:minha )?tela(?: mais)?")
esperando_tela = None   # (pedido, até quando vale o "sim")


def foto_da_tela():
    """A tela onde está o programa da frente, em JPEG, sem as janelas do Jarvis. None se vier toda preta."""
    user, gdi, plus = ctypes.windll.user32, ctypes.windll.gdi32, ctypes.windll.gdiplus
    ponteiro = ctypes.c_void_p
    for funcao, tipos in ((user.GetDC, [ponteiro]), (gdi.CreateCompatibleDC, [ponteiro]), (gdi.CreateCompatibleBitmap, [ponteiro, ctypes.c_int, ctypes.c_int]),
                          (gdi.SelectObject, [ponteiro, ponteiro])):
        funcao.restype, funcao.argtypes = ponteiro, tipos
    gdi.DeleteObject.argtypes = gdi.DeleteDC.argtypes = [ponteiro]
    user.ReleaseDC.argtypes = [ponteiro, ponteiro]
    minhas = []

    def ver(janela, _):
        if win32gui.IsWindowVisible(janela) and caminho_do_processo(janela)[1] == os.getpid():
            if user.SetWindowDisplayAffinity(ponteiro(janela), 0x11):  # some só na foto, não na tela
                minhas.append(janela)
        return True
    win32gui.EnumWindows(ver, None)
    time.sleep(0.15)
    tela = memoria = mapa = None
    pasta = tempfile.mkdtemp(prefix="jarvis_tela_")
    try:
        frente = janela_da_frente()
        monitor = win32api.MonitorFromWindow(frente[1], win32con.MONITOR_DEFAULTTOPRIMARY) if frente else win32api.MonitorFromPoint((0, 0), win32con.MONITOR_DEFAULTTOPRIMARY)
        x, y, direita, baixo = win32api.GetMonitorInfo(monitor)["Monitor"]
        largura, altura = direita - x, baixo - y
        escala = min(1, 1920 / largura)
        nova_largura, nova_altura = round(largura * escala), round(altura * escala)
        tela = user.GetDC(None)
        memoria = gdi.CreateCompatibleDC(tela)
        mapa = gdi.CreateCompatibleBitmap(tela, nova_largura, nova_altura)
        antigo = gdi.SelectObject(memoria, mapa)
        gdi.SetStretchBltMode(ponteiro(memoria), 4)
        copiou = gdi.StretchBlt(ponteiro(memoria), 0, 0, nova_largura, nova_altura, ponteiro(tela), x, y, largura, altura, 0x40CC0020)
        pontos = [gdi.GetPixel(ponteiro(memoria), nova_largura * i // 24, nova_altura * k // 16) for i in range(1, 24) for k in range(1, 16)]
        gdi.SelectObject(memoria, antigo)
        if not copiou or not any(pontos):
            return None
        sinal, imagem, arquivo = ctypes.c_size_t(), ponteiro(), os.path.join(pasta, "tela.jpg")
        inicio = (ctypes.c_uint64 * 3)(1, 0, 0)  # GdiplusStartupInput, versão 1
        if plus.GdiplusStartup(ctypes.byref(sinal), inicio, None):
            return None
        try:
            if plus.GdipCreateBitmapFromHBITMAP(ponteiro(mapa), None, ctypes.byref(imagem)):
                return None
            erro = plus.GdipSaveImageToFile(imagem, ctypes.c_wchar_p(arquivo), guid("557CF401-1A04-11D3-9A73-0000F81EF32E"), None)
            plus.GdipDisposeImage(imagem)
        finally:
            plus.GdiplusShutdown(sinal)
        if erro:
            return None
        with open(arquivo, "rb") as aberto:
            return aberto.read()
    finally:
        if mapa:
            gdi.DeleteObject(mapa)
        if memoria:
            gdi.DeleteDC(memoria)
        if tela:
            user.ReleaseDC(None, tela)
        for janela in minhas:
            user.SetWindowDisplayAffinity(ponteiro(janela), 0)
        shutil.rmtree(pasta, ignore_errors=True)


def janela_da_frente():
    """(nome do programa, janela) do que está na frente, fora o Jarvis."""
    for nomes, _, janela in janelas_abertas():  # vem na ordem da tela
        if not win32gui.IsIconic(janela):
            return re.sub(r"[™®©]", "", nomes[-1]).strip(), janela
    return None


def erros_do_windows(horas=48):
    """O que o Windows anotou de falhas: [(quando, programa, descrição)], do mais novo para o mais antigo."""
    import win32evtlog
    prazo = f"TimeCreated[timediff(@SystemTime) <= {horas * 3600000}]"
    buscas = (("Application", f"*[System[Provider[@Name='Application Error' or @Name='Application Hang' or @Name='.NET Runtime'] and (EventID=1000 or EventID=1002 or EventID=1026) and {prazo}]]"),
              ("System", f"*[System[(Provider[@Name='Display'] or Provider[@Name='Microsoft-Windows-WHEA-Logger'] or Provider[@Name='disk'] or "
                         f"Provider[@Name='Microsoft-Windows-Kernel-Power'] or Provider[@Name='Microsoft-Windows-WER-SystemErrorReporting'] or Provider[@Name='BugCheck']) "
                         f"and (Level=1 or Level=2 or Level=3) and {prazo}]]"))
    achados, espaco = [], "{http://schemas.microsoft.com/win/2004/08/events/event}"
    for registro, filtro in buscas:
        try:
            consulta = win32evtlog.EvtQuery(registro, win32evtlog.EvtQueryChannelPath | win32evtlog.EvtQueryReverseDirection, filtro)
            eventos = win32evtlog.EvtNext(consulta, 25)
        except pywintypes.error as erro:
            print(f"(Não consegui ler os registros do Windows: {erro.strerror})")
            continue
        for evento in eventos:
            raiz = xml.etree.ElementTree.fromstring(win32evtlog.EvtRender(evento, win32evtlog.EvtRenderEventXml))
            fonte, numero = raiz.find(f".//{espaco}Provider").get("Name"), raiz.findtext(f".//{espaco}EventID")
            hora = datetime.datetime.fromisoformat(raiz.find(f".//{espaco}TimeCreated").get("SystemTime")[:19] + "+00:00").astimezone().replace(tzinfo=None)
            dados = [(item.text or "").strip() for item in raiz.iter(f"{espaco}Data")]
            if fonte == "Application Error" and len(dados) > 6:
                achados.append((hora, dados[0], f"{dados[0]} versão {dados[1]} fechou com erro 0x{dados[6].removeprefix('0x')} no módulo {dados[3]}"))
            elif fonte == "Application Hang" and dados:
                achados.append((hora, dados[0], f"{dados[0]} parou de responder"))
            elif fonte == ".NET Runtime" and dados:
                programa = re.search(r"([\w .-]+\.exe)", dados[0])
                tipo = re.search(r"\b([\w.]+Exception)\b", dados[0])
                achados.append((hora, programa[1].strip() if programa else "", f"{programa[1].strip() if programa else 'Um programa'} parou por falha do .NET{': ' + tipo[1] if tipo else ''}"))
            elif registro == "System":
                explicacao = {"Display": "o driver de vídeo parou de responder e voltou", "Microsoft-Windows-WHEA-Logger": "erro de peça do computador (hardware)" if raiz.findtext(f".//{espaco}Level") in ("1", "2") else "pequena falha de peça que o próprio computador corrigiu",
                              "disk": "erro de leitura ou gravação no disco", "Microsoft-Windows-Kernel-Power": "o computador desligou ou reiniciou sem encerrar direito"}.get(fonte, "tela azul")
                if fonte != "Microsoft-Windows-Kernel-Power" or numero == "41":
                    codigo = next((dado for dado in dados if re.match(r"0x[0-9a-f]{8}\b", dado, re.I)), "")[:60]
                    achados.append((hora, "Windows", f"{explicacao} (evento {numero}{', código ' + codigo if codigo and explicacao == 'tela azul' else ''})"))
    return sorted(achados, key=lambda item: item[0], reverse=True)


def placa_de_video():
    import winreg
    raiz, placas = r"SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}", []
    for i in range(6):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, f"{raiz}\\{i:04d}") as chave:
                placas.append(f"{winreg.QueryValueEx(chave, 'DriverDesc')[0]}, driver {winreg.QueryValueEx(chave, 'DriverVersion')[0]} de {winreg.QueryValueEx(chave, 'DriverDate')[0]}")
        except OSError:
            continue
    return "; ".join(placas)


def dados_do_diagnostico(nome=""):
    """Só o que ajuda no diagnóstico: nada de pastas, arquivos ou nome do usuário."""
    memoria = _Memoria()
    memoria.tamanho = ctypes.sizeof(memoria)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memoria))
    versao, frente, erros = sys.getwindowsversion(), janela_da_frente(), []
    try:
        erros = erros_do_windows()
    except Exception as erro:
        print(f"(Não consegui ler os registros do Windows: {erro})")
    if nome:
        partes = {palavra for palavra in nome_falado(nome).split() if len(palavra) > 2} or {nome_falado(nome)}
        junto = lambda texto: nome_falado(re.sub(r"(?<=[a-z])(?=[A-Z])", " ", texto))
        dele = [item for item in erros if any(parte in junto(item[1]) for parte in partes)]
        erros = dele + [item for item in erros if item not in dele]
    linhas = [f"Windows {versao.major}, compilação {versao.build}", f"Placa de vídeo: {placa_de_video() or 'não identificada'}",
              f"Memória: {memoria.total / 2**30:.0f} GB, {memoria.uso} por cento em uso", f"Processador em {uso_do_processador()} por cento",
              f"Espaço livre no disco do Windows: {shutil.disk_usage(os.environ.get('SYSTEMDRIVE', 'C:') + chr(92)).free / 2**30:.0f} GB"]
    if nome:
        linhas.append(f"Programa com problema: {nome}")
    if frente:
        linhas.append(f"Programa na frente agora: {frente[0]}")
    linhas.append("Falhas anotadas pelo Windows nas últimas 48 horas:" if erros else "O Windows não anotou nenhuma falha nas últimas 48 horas.")
    repetidas = collections.Counter(item[2] for item in erros)
    for descricao in list(dict.fromkeys(item[2] for item in erros))[:10]:
        hora = max(item[0] for item in erros if item[2] == descricao)
        linhas.append(f"- {hora:%d/%m %H:%M}: {descricao}" + (f" ({repetidas[descricao]} vezes)" if repetidas[descricao] > 1 else ""))
    return "\n".join(linhas)


def diagnosticar(pedido, nome="", olhar=False):
    imagem = None
    if olhar:
        falar("Olhando a sua tela.", na_barra=False)
        imagem = foto_da_tela()
        if not imagem:
            falar("Não consegui ver a tela, ela veio preta. Se for um jogo em tela cheia, coloque em modo janela sem bordas.")
            return
        print("(Tirei uma foto da tela para esta análise. Ela não fica salva no computador.)")
    pesquisador.perguntar(pedido, diagnostico={"dados": dados_do_diagnostico(nome), "imagem": base64.b64encode(imagem).decode() if imagem else None})


def comando_de_diagnostico(comando):
    """"Olha a minha tela" ou "por que o Rocket League fechou". Devolve False se não for com ele."""
    global esperando_tela
    comando = " ".join(comando.split()).strip(" .,!?")
    if pede_energia(comando):
        return False  # "reinicia meu PC" é ordem, não queixa
    if re.search(r"\b(?:bolsa|ações|ação|preço|dólar|valor|mercado|avião|rua|chuva)\b", comando):
        return False  # "por que o Google caiu na bolsa" é notícia, e não programa com defeito
    esperava, esperando_tela = esperando_tela, None
    if esperava and time.time() < esperava[1]:
        if CONFIRMAR.fullmatch(comando) and not SO_EDUCACAO.fullmatch(comando):
            salvar_ajuste("olhar_tela", True)
            diagnosticar(esperava[0], olhar=True)
            return True
        if NEGAR.match(comando):
            falar("Certo, não vou olhar.")
            return True
    if NAO_OLHAR.fullmatch(comando):
        salvar_ajuste("olhar_tela", False)
        falar("Certo. Só olho se você pedir, e vou perguntar antes.")
        return True
    if re.search(ANOTAR, comando) or re.search(r"\b(?:me lembr\w+|não (?:olh|ve|vê|analis)\w*)\b", comando) or len(comando.split()) > 30:
        return False
    olhar, nome = bool(OLHAR_TELA.search(comando) or ERRO_AQUI.fullmatch(comando)), ""
    if not olhar:
        achado = COM_PROBLEMA.fullmatch(comando)
        if not achado or not (achado["mal"] or re.search(r"\bdiagn[oó]stic|de errado\b", comando)):
            return False
        nome = re.sub(INICIO_DO_ITEM, "", achado["nome"] + " ").strip()
        if re.fullmatch(r"(?:jogo|game|computador|pc|windows|máquina|notebook)", nome):
            pass
        else:
            certos = [item for item in achar_varios(nome, programas()) if item.lower() not in SITES]
            if len(certos) != 1 or len(nome.split()) > 5:
                return False  # não é programa daqui: a pergunta é para a IA
            nome = certos[0]
    if not (pesquisador and pesquisador.configurada()):
        falar("Para diagnosticar, falta configurar a pesquisa. Diga: configurar pesquisa.")
        return True
    if not olhar:
        diagnosticar(comando, nome)
        return True
    if not ler_ajustes().get("olhar_tela") or pesquisador.continuando:  # primeira vez, ou dito sem chamar pelo nome
        falar("Posso olhar a sua tela? A foto vai para a IA do Google. Feche antes o que for particular."
              if not ler_ajustes().get("olhar_tela") else "Posso olhar a sua tela?")
        esperando_tela = comando, time.time() + 60
        return True
    diagnosticar(comando, olhar=True)
    return True


# ---------- Memória ----------
ARQUIVO_MEMORIAS = os.path.join(PASTA, "memorias.json")  # só neste computador
MAX_MEMORIAS = 60
GUARDAR = re.compile(
    r"(?:(?:por favor|você|pode|poderia|consegue|eu|quero|queria|que|agora|então|aí|e|ei|jarvis) )*(?:"
    r"(?:se )?lembr(?:a|e|ar)(?:[- ]se)?(?: sempre)? (?:de )?que|"
    r"(?:guard|grav|salv|aprend|registr|memoriz|decor)\w* (?:(?:isso|aí|essa informação|(?:na|em) (?:sua )?memória)[:,]? )*que|"
    r"(?:guard|grav|salv|registr|coloc|bot|põe)\w* (?:isso )?(?:na|em) (?:sua )?memória[:,]?(?: que)?|"
    r"(?:guard|grav|memoriz|decor)\w* isso[:,]?|memoriz(?:a|e|ar)|"
    r"não (?:se )?esque[cç]\w+ (?:de )?que|(?:saiba|fi(?:ca|que) sabendo) que) (?P<fato>.+)")
VER_MEMORIAS = re.compile(
    r".*\b(?:o que (?:é que )?(?:você|cê) (?:já |ainda )*(?:sabe|lembra|guardou|aprendeu) (?:sobre|de|a respeito de) mim|"
    r"o que (?:você|cê) (?:já |ainda )*(?:lembra|guardou|memorizou|tem na memória)|(?:suas?|minhas?|sobre as|lista de|quais as|ver as|mostra as) memórias?)\b(?: .{0,15})?")
APAGAR_MEMORIA = re.compile(
    r"(?:(?:por favor|você|pode|eu|quero|que|agora|jarvis) )*(?:"
    r"esque[cç]\w+ (?:que|o que (?:eu )?(?:te )?(?:falei|disse|contei|pedi)(?: para (?:lembrar|guardar))?(?: (?:sobre|de|do|da))?)|"
    r"(?:apag|esque[cç]|remov|delet|tir|limp)\w* (?:(?:a|as|da|o|sua|minha|de|todas|toda) )*memórias?(?: (?:sobre|de|do|da|número|que))*)(?: (?P<qual>.+))?")
APAGAR_TUDO = re.compile(r".*\b(?:esque[cç]\w+ tudo (?:sobre|de) mim|(?:apag|limp|esque[cç]|delet)\w* (?:(?:todas|toda|tudo|a|as|sua|minhas?|da) )*(?:memórias|memória toda|memória inteira))")
SEGREDO = re.compile(r"\b(?:senhas?|cart(?:ão|ões) de (?:crédito|débito)|número do cartão|cvv|cpf|rg|pin|token|chave pix|conta do banco|agência)\b")
SEM_PESO = {"que", "meu", "minha", "meus", "minhas", "sobre", "para", "pra", "com", "uma", "dos", "das", "ele", "ela", "sou", "tem", "tenho",
            "qual", "quais", "quem", "onde", "como", "quando", "sao", "esta", "foi", "ser", "por", "mais", "muito", "voce", "isso", "nao"}
PESSOAL = (r"\b(?:eu|me|mim|comigo|meus?|minhas?|nós|nossa?s?|nossos?|gente|sugere|sugira|sugestão|recomend\w+|indica|presente|"
           r"(?:você|cê) (?:sabe|lembra))\b")
apagar_tudo_ate = 0  # até quando vale o "sim" para apagar todas


def ler_memorias():
    try:
        with TRAVA:
            return [item for item in ler_gravado(ARQUIVO_MEMORIAS, json.loads) if isinstance(item, dict) and item.get("texto")]
    except (OSError, ValueError):
        return []


def salvar_memorias(lista):
    with TRAVA:
        gravar(ARQUIVO_MEMORIAS, json.dumps(lista, ensure_ascii=False, indent=1))


def palavras_fortes(texto):
    """As palavras que dizem do que se trata, sem o "s" do plural."""
    return {p.rstrip("s") for p in sem_enfeite(texto).split() if len(p) > 2 and p not in SEM_PESO}


def assunto_da_memoria(texto):
    """"meu time é o flamengo" -> "meu time": guardar outro time troca o antigo. None se não der para saber."""
    achado = re.match(r"((?:o |a |os |as )?(?:meus?|minhas?) .{2,40}?) (?:é|são|se chama|chama|fica|faz|agora é)\b", texto)
    return sem_enfeite(achado[1]) if achado else None


def memorias_para(pergunta, contexto=()):
    """O que vai junto com a pergunta para a IA: tudo se ela é sobre o usuário; senão, só o que tem a ver com ela."""
    lista = [item["texto"] for item in ler_memorias()]
    conversa = " ".join([pergunta] + [item["pergunta"] for item in list(contexto)[-1:]]).lower()
    if re.search(PESSOAL, pergunta.lower()):
        return lista
    fortes = palavras_fortes(conversa)
    return [texto for texto in lista if fortes & palavras_fortes(texto)]


def mostrar_memorias(lista):
    print("\n".join(f"{i}. {item['texto']}" for i, item in enumerate(lista, 1)))


def comando_de_memoria(comando):
    """"Lembra que meu time é o Flamengo". Devolve False se não for com ela."""
    global apagar_tudo_ate
    comando = " ".join(comando.split()).strip(" .,!?")
    confirmando, apagar_tudo_ate = time.time() < apagar_tudo_ate, 0
    if confirmando and CONFIRMAR.fullmatch(comando) and not SO_EDUCACAO.fullmatch(comando):
        salvar_memorias([])
        pesquisador.esquecer()
        falar("Pronto. Apaguei tudo que eu guardava sobre você.")
        return True
    if confirmando and re.match(r"(?:não|deixa|cancel\w+|nada)\b", comando):
        falar("Certo, não apaguei nada.")
        return True
    if re.search(ANOTAR, comando) or re.search(r"\bme lembr|\blembr\w+[- ]me\b", comando):
        return False  # tarefa ou lembrete com hora
    lista = ler_memorias()
    if APAGAR_TUDO.fullmatch(comando):
        if not lista:
            falar("Não tenho nada guardado sobre você.")
            return True
        falar(f"Posso apagar {'a única memória' if len(lista) == 1 else f'as {len(lista)} memórias'} que tenho sobre você?")
        apagar_tudo_ate = time.time() + 30
        return True
    if apagar := APAGAR_MEMORIA.fullmatch(comando):
        qual = (apagar["qual"] or "").strip()
        numero = int(qual) if qual.isdigit() else NUMEROS.get(qual, 0)
        fortes = palavras_fortes(qual)
        if numero:
            achadas = lista[numero - 1:numero]
        else:
            achadas = [item for item in lista if fortes and fortes <= palavras_fortes(item["texto"])]
        if len(achadas) == 1:
            salvar_memorias([item for item in lista if item is not achadas[0]])
            pesquisador.esquecer()  # a conversa atual ainda podia citar
            falar(f"Esqueci: {achadas[0]['texto']}.", pessoal=True)
        elif achadas or (lista and not qual):
            mostrar_memorias(lista)
            falar("Qual delas? Diga, por exemplo: apaga a memória 1. A lista está na janela.")
        else:
            falar("Não tenho isso guardado.")
        return True
    if VER_MEMORIAS.fullmatch(comando):
        if not lista:
            falar("Ainda não guardei nada sobre você. Diga, por exemplo: lembra que meu time é o Flamengo.")
            return True
        mostrar_memorias(lista)
        resto = f" E mais {len(lista) - 5}, que estão na janela." if len(lista) > 5 else ""
        falar("Você me pediu para lembrar: " + "; ".join(item["texto"] for item in lista[:5]) + "." + resto, pessoal=True)
        return True
    if re.fullmatch(r"(?:(?:você|pode|jarvis|se) )*(?:lembr\w+|guard\w+|memoriz\w+)(?:[- ]se)? (?:disso|isso)", comando):
        falar("Diga junto o que é. Por exemplo: lembra que meu time é o Flamengo.")
        return True
    guardar = GUARDAR.fullmatch(comando)
    if not guardar or re.match(r"(?:você|cê) (?:ainda |se )*lembra\b", comando) or re.match(r"(?:dia|horas?|time|música|filme|jogo)\b(?! .*\bé\b)", guardar["fato"]):
        return False
    fato = re.sub(r"(?:[, ]+(?:por favor|tá(?: bom)?|ok|viu|beleza|jarvis))+$", "", guardar["fato"]).strip(" .,:")
    if len(fato) < 4 or len(fato) > 250:
        falar("Não entendi o que guardar. Diga em uma frase curta.")
        return True
    if SEGREDO.search(fato):
        falar("Isso eu prefiro não guardar. Senhas, documentos e dados de banco não devem ficar comigo.")
        return True
    assunto = assunto_da_memoria(fato)
    velhas = [item for item in lista if sem_enfeite(item["texto"]) == sem_enfeite(fato) or (assunto and assunto_da_memoria(item["texto"]) == assunto)]
    if not velhas and len(lista) >= MAX_MEMORIAS:
        falar("Minha memória está cheia. Peça para eu esquecer alguma coisa antes.")
        return True
    salvar_memorias([item for item in lista if item not in velhas] + [{"texto": fato, "quando": time.time()}])
    trocou = any(sem_enfeite(item["texto"]) != sem_enfeite(fato) for item in velhas)
    aviso = " Se quiser que eu avise na hora, diga: me lembra." if horario_do_pedido(fato, datetime.datetime.now(), "lembrete")[0] else ""
    falar(f"{'Atualizei' if trocou else 'Vou lembrar'}: {fato}.{aviso}", pessoal=True)
    return True


# ---------- Placar, listas, cronômetro, contas, sorteios e contagem de dias ----------
ARQUIVO_PARTIDAS = os.path.join(PASTA, "partidas.json")  # vitórias e derrotas; só neste computador
ARQUIVO_LISTAS = os.path.join(PASTA, "listas.json")      # só neste computador
_ATE_VINTE = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "três": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7, "oito": 8, "nove": 9, "dez": 10}
_POLIDO = r"(?:(?:jarvis|aí|cara|mano|então|por favor|você|pode|me|eu|quero|queria|que|agora|e|ó|olha) )*"
_JOGUEI = r"(?:partidas?|partidinhas?|jogos?|ranqueadas?|rankeadas?|rankeds?|x1|quedas?)"
PARTIDA = re.compile(_POLIDO + r"(?:(?:marc|anot|registr|coloc|bot)\w* (?:aí )?(?:mais )?(?P<n1>um|uma|\d+|dois|duas|três|quatro|cinco|seis|sete|oito|nove|dez)? ?(?P<tipo>vitórias?|derrotas?)(?: (?:no|do) placar)?|"
                     r"(?:(?:a gente|nós) )?(?P<fez>ganhei|ganhamos|ganhou|venci|vencemos|perdi|perdemos|perdeu)(?: (?:mais|outra|de novo|agora|aqui))*"
                     rf"(?: (?P<n2>uma|essa|a|outra|mais uma|\d+|duas|três|quatro|cinco|seis|sete|oito|nove|dez))?(?: {_JOGUEI})?(?: (?:seguidas?|de novo|agora|aqui|hoje))*)"
                     r"(?: (?:no|na|de|do) (?P<jogo>[\w' ]{2,25}?))?(?: (?:agora|aqui|cara|mano|porra|caralho|de novo|jarvis))*")
PLACAR = re.compile(_POLIDO + r"(?:(?:como|quanto|qual|mostr\w+|fal\w+|diz|ver|vê) (?:é |está |tá |que )*)?(?:(?:o|a|meu|nosso) )*(?:placar|saldo (?:de )?(?:partidas|vitórias))(?: (?:das )?(?:minhas )?partidas)?(?: (?P<quando>.+?))?|"
                    + _POLIDO + rf"quantas (?:{_JOGUEI} |vezes |vitórias |derrotas )?(?:eu |a gente )?(?:já )?(?:ganhei|perdi|joguei|venci|tenho|ganhamos|perdemos)(?: (?P<quando2>.+?))?")
PERIODO = re.compile(r"(?:(?:de|da|do|essa|esse|nessa|nesse|desta|dessa|desse|no|na|em|hoje|semana|mês|total|geral|tudo|até|agora|sempre|partidas?|jogos?) ?)*")
ZERAR_PLACAR = re.compile(_POLIDO + r"(?:zer|reinici|recomeç|limp)\w* (?:o |meu |esse )*placar")
DESFAZER_PARTIDA = re.compile(_POLIDO + r"(?:desfaz\w*|apag\w*|tir\w*|remov\w*|cancel\w*) (?:a |o |essa |esse )*(?:últim[ao] )?(?:partida|resultado|vitória|derrota)(?: do placar)?")


def ler_partidas():
    try:
        with TRAVA:
            return [item for item in ler_gravado(ARQUIVO_PARTIDAS, json.loads) if isinstance(item, dict) and "quando" in item]
    except (OSError, ValueError, TypeError):
        return []


def salvar_partidas(lista):
    with TRAVA:
        gravar(ARQUIVO_PARTIDAS, json.dumps(lista[-5000:], ensure_ascii=False))


def quantas(numero, um, varios):
    return f"{'uma' if numero == 1 and um.endswith('a') else 'um' if numero == 1 else 'nenhuma' if not numero and um.endswith('a') else numero} {um if numero < 2 else varios}"


def contar_partidas(lista, desde):
    valem = [item for item in lista if item["quando"] >= desde and "venceu" in item]
    vitorias = sum(bool(item["venceu"]) for item in valem)
    return vitorias, len(valem) - vitorias


def comeco_do_dia(agora):
    """O dia de jogo vira às 6 da manhã, e não no meio da madrugada."""
    return ((agora - datetime.timedelta(hours=6)).replace(hour=0, minute=0, second=0, microsecond=0) + datetime.timedelta(hours=6)).timestamp()


def comando_de_placar(comando):
    lista, agora = ler_partidas(), datetime.datetime.now()
    if DESFAZER_PARTIDA.fullmatch(comando):
        ultima = next((i for i in range(len(lista) - 1, -1, -1) if "venceu" in lista[i]), None)
        if ultima is None:
            falar("Não tem nenhuma partida anotada.")
            return True
        tirada = lista.pop(ultima)
        salvar_partidas(lista)
        falar(f"Certo, tirei a última {'vitória' if tirada['venceu'] else 'derrota'} do placar.")
        return True
    if ZERAR_PLACAR.fullmatch(comando):  # só marca onde recomeça: o total continua guardado
        salvar_partidas(lista + [{"quando": agora.timestamp(), "zerou": True}])
        falar("Pronto, placar zerado. O total geral continua guardado.")
        return True
    hoje = max([comeco_do_dia(agora)] + [item["quando"] for item in lista if item.get("zerou")])
    if (achado := PLACAR.fullmatch(comando)) and PERIODO.fullmatch(quando := achado["quando"] or achado["quando2"] or ""):
        if re.search(r"total|geral|tudo|sempre", quando):
            desde, nome = 0, "No total, você"
        elif "semana" in quando:
            desde, nome = (agora - datetime.timedelta(days=7)).timestamp(), "Nos últimos 7 dias, você"
        elif "mês" in quando:
            desde, nome = (agora - datetime.timedelta(days=30)).timestamp(), "Nos últimos 30 dias, você"
        else:
            desde, nome = hoje, "Hoje você"
        vitorias, derrotas = contar_partidas(lista, desde)
        if not vitorias + derrotas:
            falar("Nenhuma partida anotada nesse tempo. Quando terminar uma, diga: ganhei, ou perdi.")
        else:
            falar(f"{nome} tem {quantas(vitorias, 'vitória', 'vitórias')} e {quantas(derrotas, 'derrota', 'derrotas')}. "
                  f"Aproveitamento de {round(100 * vitorias / (vitorias + derrotas))} por cento.")
        return True
    achado = PARTIDA.fullmatch(comando)
    if not achado or (achado["fez"] and not re.search(rf"\b(?:{_JOGUEI}|mais|outra|de novo|seguidas?|uma|essa)\b|^(?:ganhei|ganhamos|perdi|perdemos|venci|vencemos)$|rocket", comando)):
        return False
    if achado["jogo"] and re.search(r"\b(?:loteria|bingo|sorteio|rifa|justiça|aposta|bicho|flamengo|vasco|hora|ônibus|mega)\b", achado["jogo"]):
        return False
    venceu = (achado["tipo"] or achado["fez"]).startswith(("vit", "ganh", "venc"))
    numero = (achado["n1"] or achado["n2"] or "1").removeprefix("mais ")
    numero = min(20, int(numero) if numero.isdigit() else _ATE_VINTE.get(numero, 1))
    jogo = {"jogo": achado["jogo"]} if achado["jogo"] else {}
    lista += [{"quando": agora.timestamp(), "venceu": venceu, **jogo} for _ in range(max(1, numero))]
    salvar_partidas(lista)
    vitorias, derrotas = contar_partidas(lista, hoje)
    seguidas = 0
    for item in reversed(lista):
        if item.get("venceu") is not venceu:
            break
        seguidas += 1
    placar = f"Hoje tá {vitorias} a {derrotas}{' pra você' if vitorias > derrotas else '' if vitorias == derrotas else ' contra'}."
    if not jeito_de_amigo():
        falar(f"Anotado. {quantas(vitorias, 'vitória', 'vitórias')} e {quantas(derrotas, 'derrota', 'derrotas')} hoje.".replace(". uma", ". Uma").replace(". nenhuma", ". Nenhuma"))
    elif venceu:
        falar(random.choice(("Aí sim, mestre do volante! ", f"Boa, {tratamento}! ", "Tá jogando muito! ", "É disso que eu tô falando! ") if seguidas < 3 else
                            (f"{seguidas} seguidas! Ninguém segura! ", f"Caralho, {seguidas} seguidas! Tá voando! ")).replace("mestre do volante", tratamento) + placar)
    else:
        falar(random.choice((f"Faz parte, {tratamento}. ", "Acontece, a próxima é nossa. ", "Putz, essa doeu. ", "Relaxa, bora buscar. ") if seguidas < 3 else
                            (f"{seguidas} derrotas seguidas, {tratamento}. Bebe uma água e respira antes da próxima. ", f"{seguidas} seguidas é foda. Dá uma pausa de cinco minutos. ")) + placar)
    return True


_LISTA = r"(?:a |à |minha |nossa |essa )*lista(?: (?:de|do|da|dos|das|pra|para o|para a) (?P<{0}>(?!reprodução|espera|tarefas?|lembretes?|alarmes?|comandos?|e-?mails?)[\w ]{{2,25}}?))?"
NA_LISTA = re.compile(_POLIDO + r"(?:coloc|coloqu|bot|põe|adicion|anot|acrescent|inclu|pôr)\w* (?:aí )?(?:(?P<itens>.+?) (?:na|em|pra|para) (?:a )?" + _LISTA.format("nome") + r"|na " + _LISTA.format("nome2") + r"[:,]? (?P<itens2>.+?))(?: (?:por favor|aí|agora))*")
VER_LISTA = re.compile(_POLIDO + r"(?:(?:o que|qual|quais|mostr\w+|l[êe]|ler|fal\w+|diz|ver|vê|abr\w+) (?:é |tem |está |tá |são |falta )*)?(?:na |n?a )?" + _LISTA.format("nome"))
TIRAR_DA_LISTA = re.compile(_POLIDO + r"(?:tir|remov|apag|risc|já comprei|comprei|já peguei|peguei)\w* (?:o |a |os |as )?(?P<itens>.+?) d" + _LISTA.format("nome"))
LIMPAR_LISTA = re.compile(_POLIDO + r"(?:limp|apag|esvazi|zer|exclu|delet)\w* (?:toda |tudo d)?" + _LISTA.format("nome") + r"(?: (?:toda|inteira))?")
VOLTAR_LISTA = re.compile(_POLIDO + r"(?:volt|recuper|desfaz|restaur|traz)\w* (?:de volta )?" + _LISTA.format("nome"))


def comando_de_lista(comando):
    achados = [(acao, achado) for acao, padrao in (("volta", VOLTAR_LISTA), ("limpa", LIMPAR_LISTA), ("tira", TIRAR_DA_LISTA), ("poe", NA_LISTA), ("ve", VER_LISTA)) if (achado := padrao.fullmatch(comando))]
    if not achados or re.search(r"\blista de (?:tarefas?|lembretes?|comandos?|reprodução)\b", comando):
        return False
    acao, achado = achados[0]
    grupos = achado.groupdict()
    nome = (grupos.get("nome") or grupos.get("nome2") or "compras").strip()
    nome = "compras" if nome in ("mercado", "supermercado", "compra", "feira") else nome
    try:
        with TRAVA:
            listas = ler_gravado(ARQUIVO_LISTAS, json.loads)
        listas = listas if isinstance(listas, dict) else {}
    except (OSError, ValueError):
        listas = {}
    itens = [item for item in listas.get(nome, []) if isinstance(item, str)]
    partes = [re.sub(r"^(?:e|o|a|os|as|mais) (?=\w)", "", parte.strip(" .,")) for parte in re.split(r",| e ", grupos.get("itens") or grupos.get("itens2") or "") if parte.strip(" .,")]

    def salvar():
        with TRAVA:
            gravar(ARQUIVO_LISTAS, json.dumps(listas, ensure_ascii=False, indent=1))

    if acao == "poe":
        novos = [parte for parte in partes if sem_enfeite(parte) not in {sem_enfeite(item) for item in itens}]
        listas[nome] = itens + novos
        salvar()
        falar(f"Pronto. Coloquei {juntar(novos)} na lista de {nome}." if novos else f"Isso já está na lista de {nome}.", pessoal=True)
    elif acao == "ve":
        if itens:
            print("\n".join(f"- {item}" for item in itens))
        falar(f"Na lista de {nome} tem: {juntar(itens)}." if itens else f"A lista de {nome} está vazia. Diga, por exemplo: coloca leite na lista de {nome}.", pessoal=True)
    elif acao == "tira":
        saem = [item for item in itens if any(parecidos(parte, item) >= 0.8 or sem_enfeite(parte) in sem_enfeite(item).split() for parte in partes)]
        if not saem:
            falar(f"Não achei isso na lista de {nome}.")
            return True
        listas[nome] = [item for item in itens if item not in saem]
        salvar()
        falar(f"Pronto. Tirei {juntar(saem)}." + (f" Ainda {'falta' if len(listas[nome]) == 1 else 'faltam'} {len(listas[nome])}." if listas[nome] else " Acabou a lista."), pessoal=True)
    elif acao == "limpa":
        if not itens:
            falar(f"A lista de {nome} já está vazia.")
            return True
        listas[nome], listas["apagada " + nome] = [], itens
        salvar()
        falar(f"Pronto, limpei a lista de {nome}. Se foi sem querer, diga: volta a lista de {nome}.")
    else:
        antiga = listas.pop("apagada " + nome, None)
        if not antiga:
            return False
        listas[nome] = antiga + [item for item in itens if item not in antiga]
        salvar()
        falar(f"Pronto, a lista de {nome} voltou.")
    return True


CRONOMETRO = re.compile(_POLIDO + r"(?:(?P<liga>(?:inici|começ|comec|lig|dispar|zer|reinici|abr|coloc|bot|solt)\w*)|(?P<para>(?:par|pause?|encerr|termin|deslig|fech|trav)\w*)|(?:(?:quanto|como|ver|vê|mostr\w+|fal\w+)(?: (?:tempo|que|tem|é|deu|está|tá|marca\w*|marcou|no|na))*))? ?(?:(?:o|um|no|do) )?cronômetro(?: (?:aí|agora|por favor|está|tá|marca\w*|marcando))*")
cronometro = None


def dizer_duracao(segundos):
    horas, resto = divmod(int(segundos), 3600)
    minutos, segundos = divmod(resto, 60)
    partes = [(horas, "hora"), (minutos, "minuto"), (segundos, "segundo")]
    return juntar([f"{'uma' if valor == 1 and nome == 'hora' else 'um' if valor == 1 else valor} {nome}{'s' if valor > 1 else ''}" for valor, nome in partes if valor]) or "menos de um segundo"


# Só números e contas: nada do que a pessoa fala é executado como programa
CONTA = re.compile(_POLIDO + r"(?:quanto (?:é|dá|que é|que dá|fica|são)|calcul\w+|faz a conta(?: de)?|(?:qual|quais) (?:é )?(?:o )?resultado (?:de|da conta)?) (?P<conta>.+?)(?: (?:aí|por favor|jarvis))*")
_TROCAS = ((r"(?<=\d)\.(?=\d{3}\b)", ""), (r"(?<=\d),(?=\d)", "."), (r"raiz (?:quadrada )?de (\d+(?:\.\d+)?)", r"(\1)**0.5"), (r"(\d+(?:\.\d+)?) ?(?:%|por cento) (?:de|do|da) ", r"(\1/100)*"), (r"(\d+(?:\.\d+)?) ?(?:%|por cento)", r"(\1/100)"),
           (r"metade de ", "0.5*"), (r"o dobro de ", "2*"), (r"o triplo de ", "3*"), (r"\b(?:ao|elevado ao) quadrado\b", "**2"), (r"\b(?:ao|elevado ao) cubo\b", "**3"), (r"\belevad[oa] (?:a|à)\b", "**"), (r"\bdividido (?:por|para|pra)\b|÷|(?<=\d) por (?=\d)", "/"),
           (r"\b(?:multiplicado por|vezes)\b|×|(?<=\d) ?x ?(?=\d)", "*"), (r"\bmais\b", "+"), (r"\bmenos\b", "-"))


def calcular(conta):
    """O resultado da conta falada, ou None se não for só uma conta."""
    for nome, valor in _ATE_VINTE.items():
        conta = re.sub(rf"\b{nome}\b", str(valor), conta)
    for padrao, troca in _TROCAS:
        conta = re.sub(padrao, troca, conta)
    if not re.fullmatch(r"[\d.+\-*/() ]{3,80}", conta) or not re.search(r"\d ?\)?[+\-*/]", conta):
        return None

    def valor(no):
        if isinstance(no, ast.Constant) and type(no.value) in (int, float):
            return no.value
        if isinstance(no, ast.UnaryOp) and isinstance(no.op, ast.USub):
            return -valor(no.operand)
        if isinstance(no, ast.BinOp):
            a, b = valor(no.left), valor(no.right)
            if isinstance(no.op, ast.Pow):
                if abs(b) > 60 or abs(a) > 1e6:
                    raise ValueError
                return a ** b
            return {ast.Add: a.__add__, ast.Sub: a.__sub__, ast.Mult: a.__mul__, ast.Div: lambda c: a / c}[type(no.op)](b) if type(a) is type(b) else \
                {ast.Add: lambda: a + b, ast.Sub: lambda: a - b, ast.Mult: lambda: a * b, ast.Div: lambda: a / b}[type(no.op)]()
        raise ValueError
    try:
        return valor(ast.parse(conta.strip(), mode="eval").body)
    except ZeroDivisionError:
        return "zero"
    except (ValueError, KeyError, SyntaxError, TypeError, OverflowError, RecursionError):
        return None


def dizer_numero(valor):
    if isinstance(valor, complex) or abs(valor) >= 1e15:
        return None
    casas = f"{round(valor, 2):,.2f}".rstrip("0").rstrip(".")
    return ("" if abs(round(valor, 2) - valor) < 1e-9 else "cerca de ") + casas.replace(",", "_").replace(".", ",").replace("_", ".")


SORTEAR_NUMERO = re.compile(_POLIDO + r"(?:sorte\w+|escolh\w+|fal\w+|diz|d[áê]|gera?) (?:um |aí )*número(?: (?:aleatório|qualquer))?(?: (?:de|entre) (\d+|um) (?:a|e|até) (\d+|dez|cem|mil))?")
MOEDA = re.compile(_POLIDO + r"(?:(?:jog|lanç|tir|faz)\w* )?(?:(?:a|uma|um) )?(?:cara ou coroa|moeda(?: (?:pra|para) (?:o alto|cima))?)")
DADO = re.compile(_POLIDO + r"(?:jog|rol|lanç)\w* (?P<n>um|dois|duas|três|o|os|\d)? ?dados?(?: de (?P<lados>\d+|dez|doze|vinte)(?: lados)?)?")
ESCOLHER_ENTRE = re.compile(_POLIDO + r"(?:sorte\w+|escolh\w+|decid\w+)(?: (?:um|uma|aí|pra mim|para mim))* entre (?P<opcoes>.+)")

_MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")
_SEMANA = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")
DATAS = {"natal": (25, 12), "véspera de natal": (24, 12), "ano novo": (1, 1), "réveillon": (31, 12), "virada": (31, 12), "dia dos namorados": (12, 6), "dia das crianças": (12, 10), "tiradentes": (21, 4), "dia do trabalho": (1, 5),
         "dia do trabalhador": (1, 5), "independência": (7, 9), "halloween": (31, 10), "finados": (2, 11), "proclamação da república": (15, 11), "são joão": (24, 6), "dia da consciência negra": (20, 11)}
FALTAM = re.compile(_POLIDO + r"(?:quant[oa]s? (?:dias?|tempo|semanas?) (?:é que )?(?:falta\w*|tem|até)|falta\w* quant[oa]s? (?:dias?|tempo|semanas?)|quanto falta) ?(?:(?:pra|para|pro|até) ?)?(?:(?:o|a|chegar|as|os) )*(?P<data>.+)")
QUE_DIA_CAI = re.compile(_POLIDO + r"(?:(?:em )?que dia (?:da semana )?|quando )(?:é que )?(?:cai|é|vai ser|vai cair|será)(?: (?:o|a))* (?P<data>.+)")


def pascoa(ano):
    a, b, c = ano % 19, ano // 100, ano % 100
    d = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - c % 4) % 7
    f = d + e - 7 * ((a + 11 * d + 22 * e) // 451) + 114
    return datetime.date(ano, f // 31, f % 31 + 1)


def data_falada(texto, hoje):
    """A próxima vez que a data acontece, ou None. "Meu aniversário" vem do que a pessoa pediu para lembrar."""
    texto = re.sub(r"[ ?.!]+$", "", texto).removeprefix("dia ") if not re.match(r"dia d[aeo]s? ", texto) else re.sub(r"[ ?.!]+$", "", texto)
    if re.fullmatch(r"(?:o )?meu aniversário|(?:eu )?fazer aniversário", texto):
        texto = next((achado[1] for item in ler_memorias() if (achado := re.search(r"\b(?:meu aniversário|nasci|faço aniversário)\b.*?(\d{1,2}º? de [a-zç]+)", item["texto"].lower()))), "")
    if texto in ("páscoa", "carnaval", "sexta-feira santa", "sexta feira santa", "corpus christi", "dia das mães", "dia dos pais", "black friday"):
        for ano in (hoje.year, hoje.year + 1):
            if texto in ("dia das mães", "dia dos pais"):
                primeiro = datetime.date(ano, 5 if "mães" in texto else 8, 1)
                dia = primeiro + datetime.timedelta(days=(6 - primeiro.weekday()) % 7 + 7)
            elif texto == "black friday":
                primeiro = datetime.date(ano, 11, 1)
                dia = primeiro + datetime.timedelta(days=(3 - primeiro.weekday()) % 7 + 22)
            else:
                dia = pascoa(ano) + datetime.timedelta(days={"páscoa": 0, "carnaval": -47, "corpus christi": 60}.get(texto, -2))
            if dia >= hoje:
                return dia
    semana = re.sub(r"[- ]feira$", "", texto)
    if semana in _SEMANA:
        return hoje + datetime.timedelta(days=(_SEMANA.index(semana) - hoje.weekday()) % 7 or 7)
    if achado := re.fullmatch(r"(\d{1,2}|primeiro)º? de (\w+)(?: de (\d{4}))?|(\d{1,2})/(\d{1,2})", texto):
        dia = 1 if achado[1] == "primeiro" else int(achado[1] or achado[4])
        mes = _MESES.index(achado[2]) + 1 if achado[2] in _MESES else int(achado[5] or 0)
        fixo = int(achado[3]) if achado[3] else None
    elif texto in DATAS:
        (dia, mes), fixo = DATAS[texto], None
    else:
        return None
    for ano in ([fixo] if fixo else range(hoje.year, hoje.year + 9)):
        try:
            if (data := datetime.date(ano, mes, dia)) >= hoje or fixo:
                return data
        except ValueError:  # 29 de fevereiro
            continue
    return None


def comandos_rapidos(comando):
    """Respostas na hora, sem internet. Devolve False se não for nenhuma delas."""
    global cronometro
    comando = " ".join(comando.split()).strip(" .,!?")
    if re.search(r"\bme lembr", comando):
        return False
    if comando_de_lista(comando) or comando_de_placar(comando):
        return True
    if achado := CRONOMETRO.fullmatch(comando):
        if achado["para"] and cronometro:
            falar(f"Parei o cronômetro em {dizer_duracao(time.time() - cronometro)}.")
            cronometro = None
        elif achado["liga"]:
            cronometro = time.time()
            falar("Cronômetro rodando.")
        elif cronometro:
            falar(f"O cronômetro está em {dizer_duracao(time.time() - cronometro)}.")
        else:
            falar("O cronômetro está parado. Diga: inicia o cronômetro.")
        return True
    if achado := CONTA.fullmatch(comando):
        valor = calcular(achado["conta"])
        if valor == "zero":
            falar("Dividir por zero não dá.")
            return True
        dito = dizer_numero(valor) if valor is not None else None
        if dito is None:
            return False
        falar(f"Dá {dito}.")
        return True
    if MOEDA.fullmatch(comando):
        falar(f"Deu {random.choice(('cara', 'coroa'))}!")
        return True
    if achado := DADO.fullmatch(comando):
        lados = {"dez": 10, "doze": 12, "vinte": 20}.get(achado["lados"]) or min(1000, max(2, int(achado["lados"] or 6)))
        numero = {"dois": 2, "duas": 2, "os": 2, "três": 3}.get(achado["n"]) or (int(achado["n"]) if (achado["n"] or "").isdigit() else 1)
        caiu = [random.randint(1, lados) for _ in range(max(1, numero))]
        falar(f"Deu {juntar([str(valor) for valor in caiu])}{f', total {sum(caiu)}' if len(caiu) > 1 else ''}.")
        return True
    if achado := SORTEAR_NUMERO.fullmatch(comando):
        menor, maior = ({"um": 1, "dez": 10, "cem": 100, "mil": 1000}.get(valor) or int(valor) for valor in (achado[1] or "1", achado[2] or "100"))
        falar(f"Deu {random.randint(min(menor, maior), max(menor, maior))}.")
        return True
    if achado := ESCOLHER_ENTRE.fullmatch(comando):
        opcoes = [parte.strip(" .,") for parte in re.split(r",| e | ou ", achado["opcoes"]) if parte.strip(" .,")]
        if len(opcoes) < 2:
            return False
        falar(f"Escolho {random.choice(opcoes)}.")
        return True
    achado = FALTAM.fullmatch(comando) or QUE_DIA_CAI.fullmatch(comando)
    if achado:
        hoje = datetime.date.today()
        data = data_falada(achado["data"], hoje)
        if not data:
            if "meu aniversário" in achado["data"]:
                falar("Ainda não sei quando é. Diga, por exemplo: lembra que meu aniversário é 10 de maio.")
                return True
            return False
        dias, semana = (data - hoje).days, _SEMANA[data.weekday()] + ("-feira" if data.weekday() < 5 else "")
        quando = f"{data.day if data.day > 1 else 'primeiro'} de {_MESES[data.month - 1]}"
        if "dia de hoje" in comando or achado["data"].strip() in ("hoje", "amanhã"):
            return False
        falar("É hoje!" if not dias else f"É amanhã, {semana}." if dias == 1 else
              f"{'Faltam' if dias > 0 else 'Já passaram'} {abs(dias)} dias. Cai {'numa' if data.weekday() < 5 else 'num'} {semana}, {quando}." if dias > 0 else f"Já passaram {-dias} dias.")
        return True
    return False


# ---------- Janelas, teclas, pastas e internet ----------
_VAI = r"(?:(?:por favor|você|pode|eu|quero|que|agora|aí|jarvis|me|então|cara) )*"
_JA = r"(?: (?:por favor|agora|aí|jarvis|pra mim|para mim))*"
MAXIMIZAR = re.compile(_VAI + r"(?P<acao>maximiz\w+|restaur\w+|(?:traz|mostr|volt)\w*) (?:(?:de volta|pra frente|o|a|d[oa]) )*(?P<nome>.+?)(?: (?:(?:de volta|(?:pra|para) (?:a |minha )?(?:tela|frente))))?" + _JA)
AREA_DE_TRABALHO = re.compile(_VAI + r"(?:mostr|v[aá]i?|abr|ir|volt)\w* (?:(?:pra|para|a|na) )*(?:área de trabalho|desktop)" + _JA)
TROCAR_JANELA = re.compile(_VAI + r"(?:troc|mud|altern)\w* (?:de |a )?janela" + _JA + r"|" + _VAI + r"(?:volta (?:pra|para) )?(?:a )?(?:outra janela|janela anterior)" + _JA)
DIGITAR = re.compile(r"(?:(?:por favor|você|pode|jarvis) )*digit(?:a|e|ar) (?:aí |isso |assim )?[:,]?\s*(?P<texto>.+?)(?P<enter> e (?:aperta|dá|da|tecla|manda) (?:o )?enter)?")
_ELE = r"(?:você|vc|tu|o jarvis|(?:a |o )?(?:sua |seu |tua |teu )(?:janela|tela|app|aplicativo|programa)|a (?:janela|tela) do jarvis|o (?:app|aplicativo|programa) do jarvis)"
# A janela do próprio Jarvis. Sem dizer de quem é, "tela cheia" vale para o navegador se ele estiver na frente
TELA_DELE = re.compile(r"(?:(?:por favor|pode|eu|quero|queria|que|agora|aí|jarvis|então|cara) )*(?:"
                       r"(?P<dele>(?:(?:coloc|bot|põe|deix|abr)\w* )?" + _ELE + r" (?:fi\w+ |vá |vai |entr\w+ )?(?:sempre )?(?:em |na |pra |para )?(?:a )?tela (?:cheia|inteira|toda)|(?:fi(?:ca|car|que)|se coloca|vai|vá|entra|entre|abre)(?: sempre)? (?:em |na |pra |para )(?:a )?tela (?:cheia|inteira)|maximiz\w+ (?:o jarvis|a sua janela|sua janela|você))"
                       r"|(?P<sem>(?:(?:coloc|bot|põe|deix)\w* (?:em |na )?)?tela (?:cheia|inteira))"
                       r"|(?P<sai>(?:sai\w*|tir\w*)(?: " + _ELE + r")? (?:da |a |de )?tela (?:cheia|inteira)))" + _JA)
OUTRO_MONITOR = re.compile(r"(?:(?:por favor|pode|eu|quero|queria|que|agora|aí|jarvis|então|cara) )*(?:" + _ELE + r" )?(?:(?:se )?(?:vai|vá|ir|mud\w+|pass\w+|troc\w+|fi(?:ca|car|que)|aparec\w+|abr\w+|coloc\w+|bot\w+|põe|jog\w+|lev\w+) )"
                           r"(?:se )?(?:" + _ELE + r" )?(?:de monitor|(?:em tela cheia )?(?:no|na|pro|pra|para o|para a|pra o) (?:meu |minha )?(?:(?:outr[oa]|segund[oa]) (?:monitor|tela)|monitor (?:2|dois|do lado)))(?P<cheia> em tela cheia)?" + _JA)
# (pedido, teclas, só vale no navegador)
ATALHOS_FALADOS = tuple((re.compile(_VAI + padrao + _JA), teclas, navegador) for padrao, teclas, navegador in (
    (r"(?:abr\w+ (?:uma )?)?(?:nova aba|aba nova)", "ctrl t", True),
    (r"fech\w+ (?:a |essa |esta )?(?:aba|guia)", "ctrl w", True),
    (r"(?:reabr\w+|volt\w+|abr\w+ de novo) (?:a )?(?:última )?aba(?: (?:fechada|que (?:eu )?fechei))?", "ctrl shift t", True),
    (r"(?:(?:troc|mud)\w+ de aba|próxima aba)", "ctrl tab", True),
    (r"aba anterior", "ctrl shift tab", True),
    (r"(?:atualiz|recarreg)\w+ (?:a |essa |esta )?(?:página|aba|tela|site)", "f5", True),
    (r"volt\w+ (?:a |uma )?página(?: anterior)?|página anterior", "alt left", True),
    (r"(?:próximo|pul\w+ (?:o |esse )?) ?vídeo", "shift n", True),
    (r"(?:(?:coloc|bot|põe|deix)\w* (?:em |na )?)?(?:tela cheia|sai\w* da tela cheia)", "f11", True),
    (r"copi\w+(?: isso| o texto| tudo que selecionei)?", "ctrl c", False),
    (r"col(?:a|e|ar)(?: isso| aí| o texto)?", "ctrl v", False),
    (r"desfaz\w*(?: isso)?|dá (?:um )?(?:control|ctrl) z", "ctrl z", False),
    (r"selecion\w+ tudo", "ctrl a", False),
    (r"salv\w+ (?:o arquivo|o documento|isso aí)", "ctrl s", False)))
TECLAS = {"win": win32con.VK_LWIN, "ctrl": win32con.VK_CONTROL, "shift": win32con.VK_SHIFT, "alt": win32con.VK_MENU, "tab": win32con.VK_TAB, "f5": win32con.VK_F5, "f11": win32con.VK_F11, "left": win32con.VK_LEFT, "enter": win32con.VK_RETURN}
PASTAS = {"downloads": "374DE290-123F-4565-9164-39C4925E467B", "documentos": "FDD39AD0-238F-46AF-ADB4-6C85480369C7", "imagens": "33E28130-4E1E-4676-835A-98395C3BC3BB", "fotos": "33E28130-4E1E-4676-835A-98395C3BC3BB",
          "vídeos": "18989B1D-99B5-455B-841C-AB7C74E4DDFC", "músicas": "4BD8D571-6D19-48D3-BE97-422220080E43", "área de trabalho": "B4BFCC3A-DB2C-424C-B029-7FE99A87C641"}
ABRIR_PASTA = re.compile(_VAI + r"(?:abr|mostr|entr)\w* (?:(?:a|o|as|os|na|no|minha|meu|minhas|meus|pasta|de|do|da|dos|das) )*(?P<nome>downloads?|documentos|imagens|fotos|vídeos|músicas|prints?|capturas de tela|área de trabalho)" + _JA)
TESTAR_INTERNET = re.compile(_VAI + r"(?:(?:test|med|verific|confer|olh)\w* (?:a |minha |como está a )*(?:velocidade (?:da |de )?)?(?:internet|conexão|net|wi-?fi|ping)|como (?:está|tá|anda) (?:a |minha |o |meu )*(?:internet|conexão|net|wi-?fi|ping)|(?:qual|quanto) (?:é |está |tá )?(?:o )?(?:meu )?ping|(?:a )?(?:internet|net) (?:está|tá) (?:lenta|ruim|boa|caindo|funcionando))" + _JA)
APAGAR_TELA = re.compile(_VAI + r"(?:deslig|apag)\w* (?:só )?(?:a |o )?(?:tela|monitor)" + _JA)


def caminho_da_pasta(codigo):
    texto = ctypes.c_wchar_p()
    guid_ = (ctypes.c_byte * 16).from_buffer_copy(uuid.UUID(codigo).bytes_le)
    return texto.value if ctypes.windll.shell32.SHGetKnownFolderPath(guid_, 0, None, ctypes.byref(texto)) == 0 else None


def preparar_janela():
    """Devolve a janela que vai receber as teclas. Se a da frente for o próprio Jarvis, passa para a de trás."""
    frente = win32gui.GetForegroundWindow()
    if frente and caminho_do_processo(frente)[1] != os.getpid():
        return frente
    achada = janela_da_frente()
    if not achada:
        return None
    try:
        win32gui.SetForegroundWindow(achada[1])
        time.sleep(0.15)
    except pywintypes.error:
        return None
    return achada[1]


def combinar(teclas):
    """Aperta juntas, como "ctrl t", e solta na ordem contrária."""
    codigos = [TECLAS.get(tecla) or ord(tecla.upper()) for tecla in teclas.split()]
    for codigo in codigos:
        win32api.keybd_event(codigo, 0, 0, 0)
    for codigo in reversed(codigos):
        win32api.keybd_event(codigo, 0, win32con.KEYEVENTF_KEYUP, 0)


class _Tecla(ctypes.Structure):
    _fields_ = [("tipo", ctypes.c_ulong), ("_alinha", ctypes.c_ulong), ("codigo", ctypes.c_ushort), ("letra", ctypes.c_ushort), ("sinais", ctypes.c_ulong), ("hora", ctypes.c_ulong), ("extra", ctypes.c_size_t), ("_sobra", ctypes.c_ulonglong)]


def digitar(texto):
    """Escreve na janela da frente, com acentos, sem mexer na área de transferência."""
    partes = texto.encode("utf-16-le")
    for i in range(0, len(partes), 2):
        letra = int.from_bytes(partes[i:i + 2], "little")
        par = (_Tecla * 2)(_Tecla(tipo=1, letra=letra, sinais=4), _Tecla(tipo=1, letra=letra, sinais=6))
        ctypes.windll.user32.SendInput(2, par, ctypes.sizeof(_Tecla))
        time.sleep(0.004)


def medir_internet():
    """(resposta em milissegundos, oscilação, falhas de 20). Resposta None se nada responder."""
    tempos = []
    for _ in range(20):
        try:
            comeco = time.perf_counter()
            socket.create_connection(("1.1.1.1", 443), timeout=1).close()
            tempos.append((time.perf_counter() - comeco) * 1000)
        except OSError:
            if not tempos and _ >= 4:
                return None, 0, 20
        time.sleep(0.05)
    tempos.sort()
    return tempos[len(tempos) // 2], tempos[int(len(tempos) * 0.9)] - tempos[0], 20 - len(tempos)


def comando_da_janela(comando):
    """Maximizar, trocar de janela, abas, digitar, pastas e teste da internet. Devolve False se não for nada disso."""
    comando = " ".join(comando.split()).strip(" .,!?")
    if re.search(ANOTAR, comando) or re.search(r"\bme lembr", comando):
        return False
    if TESTAR_INTERNET.fullmatch(comando):
        falar("Medindo a internet, leva uns segundos.")
        resposta, oscila, falhas = medir_internet()
        if resposta is None:
            falar("Nada respondeu. Parece que a internet caiu.")
            return True
        if falhas:
            nota = f"Mas {falhas} de 20 tentativas falharam, então o jogo pode travar."
        elif oscila > 40:
            nota = "Mas está oscilando bastante, e isso dá aquele atraso no jogo."
        else:
            nota = "Está ótima para jogar." if resposta < 40 else "Dá para jogar bem." if resposta < 80 else "Pode dar atraso no jogo."
        falar(f"Resposta de {round(resposta)} milissegundos. {nota}")
        return True
    if APAGAR_TELA.fullmatch(comando):
        falar("Apagando a tela. Mexa no mouse para ela voltar.")
        time.sleep(1)
        win32gui.PostMessage(win32con.HWND_BROADCAST, win32con.WM_SYSCOMMAND, 0xF170, 2)
        return True
    if (achado := ABRIR_PASTA.fullmatch(comando)) and ("pasta" in comando or not AREA_DE_TRABALHO.fullmatch(comando)):
        nome = achado["nome"]
        if nome in ("vídeos", "músicas", "fotos", "imagens") and "pasta" not in comando and not re.search(r"\b(?:minhas|meus)\b", comando):
            return False
        caminho = pasta_dos_prints() if nome.startswith(("print", "captura")) else caminho_da_pasta(PASTAS["downloads" if nome == "download" else nome])
        if caminho and os.path.isdir(caminho):
            falar(f"Abrindo a pasta {nome}")
            os.startfile(caminho)
        else:
            falar("Não encontrei essa pasta.")
        return True
    if AREA_DE_TRABALHO.fullmatch(comando):
        import win32com.client
        win32com.client.Dispatch("Shell.Application").MinimizeAll()
        falar("Certo.")
        return True
    if achado := OUTRO_MONITOR.fullmatch(comando):
        if len(monitores()) < 2:
            falar("Só encontrei um monitor ligado.")
            return True
        pesquisador.janela.fila_tela.put({"monitor": True})
        if "tela cheia" in comando:
            pesquisador.janela.fila_tela.put({"janela": "cheia"})
        falar("Certo, fui para o outro monitor.")
        return True
    if (achado := TELA_DELE.fullmatch(comando)) and (achado["dele"] or not navegador_na_frente()):
        pesquisador.janela.fila_tela.put({"janela": "" if achado["sai"] else "cheia"})
        falar("Certo, saí da tela cheia." if achado["sai"] else "Certo, tela cheia. Para sair, aperte F11.")
        return True
    if TROCAR_JANELA.fullmatch(comando):
        abertas = [(nomes, janela) for nomes, _, janela in janelas_abertas() if not win32gui.IsIconic(janela)]
        if len(abertas) < 2:
            falar("Só tem uma janela aberta.")
        else:
            trazer_para_frente(abertas[1][1])
        return True
    if achado := MAXIMIZAR.fullmatch(comando):
        nome, maximizar = achado["nome"], achado["acao"].startswith("maximiz")
        if not maximizar and re.search(r"\b(?:música|som|lista|faixa|playlist|tocar|eco|voz|aba|página|tarefas?|lembretes?|conversa|assunto|placar|memórias?|modos?|e-?mails?|notícias?|clima)\b", nome):
            return False
        certo, janelas = achar_janelas(nome_do_programa(nome))
        if not janelas:
            if not maximizar and not achado["acao"].startswith("restaur"):
                return False  # "mostra o resultado do jogo" não é janela
            falar(f"Não encontrei {nome} aberto.")
            return True
        if maximizar:
            win32gui.ShowWindow(janelas[0], win32con.SW_MAXIMIZE)
        trazer_para_frente(janelas[0])
        falar(f"{'Maximizando' if maximizar else 'Trazendo'} {re.sub(r'[™®©]', '', certo).strip()}")
        return True
    for padrao, teclas, navegador in ATALHOS_FALADOS:
        if not padrao.fullmatch(comando):
            continue
        janela = preparar_janela()
        if navegador and (not janela or not any(janela == item and NAVEGADORES & {nome.lower() for nome in nomes} for nomes, _, item in janelas_abertas())):
            falar("Para isso, deixe o navegador na frente.")  # ctrl w em outro programa fecharia outra coisa
            return True
        if janela:
            combinar(teclas)
        return True
    if (achado := DIGITAR.fullmatch(comando)) and not re.match(r"(?:um |uma )?(?:texto|redação|mensagem|e-?mail|carta)\b", achado["texto"]):
        if not preparar_janela():
            falar("Deixe aberta a janela em que eu devo digitar.")
            return True
        digitar(achado["texto"])
        if achado["enter"]:
            combinar("enter")
        return True
    return False


def trazer_para_frente(janela):
    if win32gui.IsIconic(janela):
        win32gui.ShowWindow(janela, win32con.SW_RESTORE)
    try:
        win32api.keybd_event(win32con.VK_MENU, 0, 0, 0)  # o Windows só deixa trocar a janela da frente depois de uma tecla
        win32gui.SetForegroundWindow(janela)
    except pywintypes.error as erro:
        print(f"(O Windows não deixou trocar de janela: {erro.strerror})")
    finally:
        win32api.keybd_event(win32con.VK_MENU, 0, win32con.KEYEVENTF_KEYUP, 0)


# ---------- WhatsApp que já está aberto ----------
TITULO_WHATSAPP = r"^(?:\(\d+\+?\) )?WhatsApp(?: Web| Business)?$"
# Só olha o nome das abas. Na primeira consulta o navegador ainda não mostra as abas, por isso a repetição
ESCOLHER_ABA = r"""
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$A = [Windows.Automation.AutomationElement]
$so_abas = New-Object Windows.Automation.PropertyCondition($A::ControlTypeProperty, [Windows.Automation.ControlType]::TabItem)
$so_pagina = New-Object Windows.Automation.PropertyCondition($A::ControlTypeProperty, [Windows.Automation.ControlType]::Document)
function Escolher($aba) { $aba.GetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern).Select() }
function Preta($tela) {
  $paginas = @($tela.FindAll('Descendants', $so_pagina))
  $paginas.Count -gt 0 -and @($paginas | Where-Object { -not $_.Current.BoundingRectangle.IsEmpty -and $_.Current.BoundingRectangle.Width -gt 50 }).Count -eq 0
}
foreach ($vez in 1..5) {
  foreach ($janela in @(JANELAS)) {
    try {
      $tela = $A::FromHandle([IntPtr]$janela)
      $abas = @($tela.FindAll('Descendants', $so_abas))
      $aba = $abas | Where-Object { $_.Current.Name -match 'TITULO' } | Select-Object -First 1
      if ($aba) {
        [Console]::Out.WriteLine("$janela"); [Console]::Out.Flush()
        [void][Console]::In.ReadLine()  # espera a janela aparecer: trocar de aba com ela minimizada deixa a página preta
        Escolher $aba
        Start-Sleep -Milliseconds 500
        if (Preta $tela) {  # ir para outra aba e voltar faz o navegador desenhar a página de novo
          $outra = $abas | Where-Object { $_.Current.Name -ne $aba.Current.Name } | Select-Object -First 1
          if ($outra) { Escolher $outra; Start-Sleep -Milliseconds 500; Escolher $aba }
        }
        exit
      }
    } catch {}
  }
  Start-Sleep -Milliseconds 300
}
"""


def navegador_na_frente():
    return win32gui.GetForegroundWindow() in janelas_do_navegador()


def janelas_do_navegador():
    achadas = []

    def ver(janela, _):
        if win32gui.IsWindowVisible(janela) and win32gui.GetWindowText(janela) and win32gui.GetClassName(janela).startswith(("Chrome_WidgetWin", "MozillaWindow")):
            programa = os.path.splitext(os.path.basename(caminho_do_processo(janela)[0]))[0].lower()
            if programa in NAVEGADORES:
                achadas.append(janela)
        return True
    win32gui.EnumWindows(ver, None)
    return achadas


def escolher_aba(janelas, titulo):
    """Traz para a frente a janela que tem essa aba e passa para ela. Devolve a janela, ou None."""
    if not janelas:
        return None
    roteiro = ESCOLHER_ABA.replace("JANELAS", ",".join(map(str, janelas))).replace("TITULO", titulo)
    try:
        processo = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", roteiro], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                    stderr=subprocess.DEVNULL, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        limite = threading.Timer(12, processo.kill)
        limite.start()
        try:
            saida = processo.stdout.readline().strip()
            if saida.isdigit():
                trazer_para_frente(int(saida))
                time.sleep(0.5)
            processo.communicate("\n")
        finally:
            limite.cancel()
    except (OSError, subprocess.SubprocessError) as erro:
        print(f"Erro ao procurar a aba: {erro}")
        return None
    return int(saida) if saida.isdigit() else None


def mostrar_whatsapp():
    """Traz para a tela o WhatsApp que já está aberto no navegador; se não houver, abre um."""
    janela = escolher_aba(janelas_do_navegador(), TITULO_WHATSAPP)
    if not janela:
        webbrowser.open("https://web.whatsapp.com")
    return bool(janela)


# ---------- Calls do Discord ----------
# Clica nos botões do próprio Discord, como a pessoa faria: não usa a senha nem o código da conta
MEXER_NO_DISCORD = r"""
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
[Console]::OutputEncoding = New-Object Text.UTF8Encoding $false
$A = [Windows.Automation.AutomationElement]
$T = [Windows.Automation.ControlType]
function Tipo($tipo) { New-Object Windows.Automation.PropertyCondition($A::ControlTypeProperty, $tipo) }
$tela = $A::FromHandle([IntPtr]JANELA)
$achados = @()
while ($ordem = [Console]::In.ReadLine()) {
  try {
    if ($ordem -match '^clica (\d+)$') {
      $alvo = $achados[[int]$Matches[1]]
      $alvo.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
      [Console]::Out.WriteLine("0`tok")
    } else {
      $tipo, $padrao = switch ($ordem) {
        'canais' { $T::Button, '\((canal de voz|voice channel)' }
        'sair' { $T::Button, '^(Desconectar|Disconnect)$' }
        'confirmar' { $T::Button, '^(Confirmar|Confirm)$' }
        'botoes' { $T::Button, '.' }
        'campo' { $T::ComboBox, '^Quick Switcher$' }
        'busca' { $T::ListItem, ', (canal de voz|voice channel)' }
      }
      $achados = @($tela.FindAll('Descendants', (Tipo $tipo)) | Where-Object { $_.Current.Name -match $padrao -and ($ordem -ne 'busca' -or $_.Current.AutomationId -like 'quick-switcher*') })
      for ($i = 0; $i -lt $achados.Count; $i++) { [Console]::Out.WriteLine("$i`t" + ($achados[$i].Current.Name -replace '\s+', ' ')) }
    }
  } catch {}
  [Console]::Out.WriteLine('.')
}
"""
_CALL = r"(?:call(?! of\b)|cal|caul|col|kol|cou|chamada|canal de voz|sala de voz)"
_FIM_DA_CALL = r"(?: (?:com (?:os |as )?(?:meus |minhas )?(?:amigos|amigas|parceiros|manos|caras|galera|pessoal)|com a (?:galera|rapaziada)|(?:n|d)o (?:meu )?discord|por favor|agora|aí|aqui|lá|(?:pra|para) mim))*"
ENTRAR_NA_CALL = re.compile(_POLIDO + r"(?:abr\w+ (?:o )?(?:meu )?discord e (?:me )?)?(?:(?:entr|conect)\w*|coloc\w+|bot\w+|põe|abr\w+|vai|ir) (?:me )?(?:(?:no|pelo) (?:meu )?discord (?:e (?:entr\w+ )?)?)?(?:(?:n?[oa]|em|n?uma?|pra|para|com) )?(?:minha )?"
                            + _CALL + r"(?: (?:de voz|(?:n|d)o discord))?(?: (?:d[aeo]s? |chamad[ao] )?(?P<nome>.+?))??" + _FIM_DA_CALL)
SAIR_DA_CALL = re.compile(_POLIDO + r"(?:(?:sai|sair|saia|sa[ií]a|desconect\w+|me tir\w+|tir\w+) (?:me )?(?:d?[ao] |de )?(?:minha )?|(?:deslig|encerr|fech|termin)\w* (?:a )?)" + _CALL + r"(?: d[aeo]s? .+?)?" + _FIM_DA_CALL)


def janela_do_discord():
    """A janela do Discord, mesmo minimizada. A de atualização, que é pequena, não serve."""
    achadas = []

    def ver(janela, _):
        if win32gui.IsWindowVisible(janela) and win32gui.GetWindowText(janela) and os.path.basename(caminho_do_processo(janela)[0]).lower() == "discord.exe":
            x, y, fim_x, fim_y = win32gui.GetWindowRect(janela)
            if win32gui.IsIconic(janela) or (fim_x - x > 500 and fim_y - y > 400):
                achadas.append(janela)
        return True
    win32gui.EnumWindows(ver, None)
    return achadas[0] if achadas else None


class BotoesDoDiscord:
    """Vê e aperta os botões da janela do Discord."""

    def __init__(self, janela):
        self.janela = janela
        self.processo = subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", MEXER_NO_DISCORD.replace("JANELA", str(janela))], stdin=subprocess.PIPE,
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
        self.limite = threading.Timer(60, self.processo.kill)
        self.limite.start()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.limite.cancel()
        self.processo.kill()

    def pedir(self, ordem):
        """Os nomes achados, na ordem em que "clica" conta."""
        self.processo.stdin.write(ordem + "\n")
        self.processo.stdin.flush()
        nomes = []
        while (linha := self.processo.stdout.readline()) and linha.strip() != ".":
            nomes.append(linha.rstrip("\r\n").partition("\t")[2])
        if not linha:
            raise OSError("o Discord não respondeu")
        return nomes

    def esperar(self, ordem, segundos, quantos=1):
        fim = time.time() + segundos
        while True:
            nomes = self.pedir(ordem)
            if len(nomes) >= quantos or time.time() > fim:
                return nomes
            time.sleep(0.3)

    def na_frente(self):
        return win32gui.GetForegroundWindow() == self.janela


def escolher_call(nome, canais):
    """Posição do canal pedido em [(canal, servidor)]. Vale também o nome do servidor, se ele só tiver um canal de voz."""
    if achado := achar_programa(nome, [(canal, i) for i, (canal, _) in enumerate(canais)]):
        return achado[1]
    if achado := achar_programa(nome, [(servidor, servidor) for _, servidor in canais if servidor]):
        do_servidor = [i for i, (_, servidor) in enumerate(canais) if servidor == achado[1]]
        return do_servidor[0] if len(do_servidor) == 1 else None
    return None


def procurar_call(discord, nome):
    """Acha o canal e deixa pronto para clicar. Devolve (posição, nome do canal, outros canais vistos)."""
    vistos = []
    canais = [(re.split(r" \((?:canal de voz|voice channel)", texto, flags=re.I)[0], "") for texto in discord.pedir("canais")]
    if (i := escolher_call(nome, canais)) is not None:
        return i, canais[i][0], vistos
    vistos += [canal for canal, _ in canais]
    if not discord.na_frente():
        return None, None, vistos
    if not discord.pedir("campo"):  # com a busca já aberta, o atalho fecharia
        combinar("ctrl k")  # a busca do Discord: com "!" na frente, só mostra canais de voz de todos os servidores
    if not discord.esperar("campo", 3):
        return None, None, vistos
    tentativas = list(dict.fromkeys([nome, nome.split()[0], nome.split()[0][:4]]))
    for tentativa in tentativas:
        if not discord.na_frente():  # a pessoa trocou de janela: o texto cairia no lugar errado
            return None, None, vistos
        combinar("ctrl a")
        digitar("!" + tentativa)
        time.sleep(0.7)
        canais = []
        for texto in discord.pedir("busca"):
            canal, _, servidor = re.split(r", (canal de voz|voice channel)(?:, )?", texto, maxsplit=1, flags=re.I)
            canais.append((canal, servidor))
        if (i := escolher_call(nome, canais)) is not None:
            return i, canais[i][0], vistos
        vistos += [canal for canal, _ in canais]
    if discord.na_frente():
        apertar(win32con.VK_ESCAPE)
    return None, None, vistos


def entrar_na_call(nome):
    nome = nome or ler_ajustes().get("ultima_call")
    if not nome:
        falar("Qual call? Diga, por exemplo: entra na call do, e o nome do canal.")
        return
    janela = janela_do_discord()
    falar("Indo pro Discord." if janela else "Abrindo o Discord.")
    try:
        if not janela:
            os.startfile("discord://")
            fim = time.time() + 45
            while not janela and time.time() < fim:
                time.sleep(0.5)
                janela = janela_do_discord()
            if not janela:
                falar("O Discord não abriu. Abra ele e peça de novo.")
                return
        trazer_para_frente(janela)
        with BotoesDoDiscord(janela) as discord:
            if len(discord.esperar("botoes", 25, quantos=15)) < 15:  # acabou de abrir: espera carregar
                falar("O Discord não carregou. Veja se ele está pedindo para entrar na conta.")
                return
            ja_estava = bool(discord.pedir("sair"))
            i, canal, vistos = procurar_call(discord, nome)
            if canal is None:
                outros = list(dict.fromkeys(vistos))[:4]
                falar(f"Não achei a call {nome}." + (f" Achei estas: {', '.join(outros)}." if outros else " Confira o nome do canal no Discord."))
                return
            discord.pedir(f"clica {i}")
            if ja_estava and discord.esperar("confirmar", 1):  # ele pergunta se quer mesmo trocar de canal
                discord.pedir("clica 0")
            if not discord.esperar("sair", 4):  # a busca pode só ter mostrado o servidor: clica no canal da lista
                canais = [(re.split(r" \((?:canal de voz|voice channel)", texto, flags=re.I)[0], "") for texto in discord.pedir("canais")]
                if (i := next((i for i, (nome_dele, _) in enumerate(canais) if nome_dele == canal), None)) is not None:
                    discord.pedir(f"clica {i}")
            if not discord.esperar("sair", 6):
                falar(f"Cliquei na call {canal}, mas não vi se entrou. Dá uma olhada no Discord.")
                return
    except (OSError, ValueError) as erro:
        print(f"(Erro ao entrar na call: {erro})")
        falar("Não consegui mexer no Discord agora. Tente de novo.")
        return
    salvar_ajuste("ultima_call", canal)
    falar(f"Pronto, você está na call {canal}.")


def sair_da_call():
    janela = janela_do_discord()
    try:
        if janela:
            with BotoesDoDiscord(janela) as discord:
                if not discord.esperar("sair", 2):  # minimizado, ele pode não mostrar os botões
                    trazer_para_frente(janela)
                    discord.esperar("sair", 2)
                if discord.pedir("sair"):
                    discord.pedir("clica 0")
                    falar("Saí da call.")
                    return
    except OSError as erro:
        print(f"(Erro ao sair da call: {erro})")
    falar("Não vi nenhuma call aberta no Discord.")


# ---------- Sites ----------
PAGINAS = {"instagram": "https://www.instagram.com", "insta": "https://www.instagram.com", "netflix": "https://www.netflix.com", "twitch": "https://www.twitch.tv", "tiktok": "https://www.tiktok.com", "tik tok": "https://www.tiktok.com", "facebook": "https://www.facebook.com",
         "twitter": "https://x.com", "x": "https://x.com", "gmail": "https://mail.google.com", "chatgpt": "https://chatgpt.com", "chat gpt": "https://chatgpt.com", "chat gbt": "https://chatgpt.com", "claude": "https://claude.ai", "gemini": "https://gemini.google.com",
         "prime video": "https://www.primevideo.com", "disney plus": "https://www.disneyplus.com", "globoplay": "https://globoplay.globo.com", "globo": "https://www.globo.com", "ge": "https://ge.globo.com", "globo esporte": "https://ge.globo.com", "github": "https://github.com",
         "mercado livre": "https://www.mercadolivre.com.br", "amazon": "https://www.amazon.com.br", "shopee": "https://shopee.com.br", "reddit": "https://www.reddit.com", "google maps": "https://www.google.com/maps", "maps": "https://www.google.com/maps", "mapa": "https://www.google.com/maps",
         "google drive": "https://drive.google.com", "drive": "https://drive.google.com", "tradutor": "https://translate.google.com", "google tradutor": "https://translate.google.com", "ifood": "https://www.ifood.com.br", "crunchyroll": "https://www.crunchyroll.com", "youtube music": "https://music.youtube.com",
         "rocket league tracker": "https://rocketleague.tracker.network", "tracker": "https://rocketleague.tracker.network", "pinterest": "https://www.pinterest.com", "wikipedia": "https://pt.wikipedia.org", "max": "https://www.max.com", "hbo": "https://www.max.com"}


def site_pedido(nome):
    """Endereço do site, pelos nomes conhecidos ou dito por extenso ("globo ponto com"). None se não for site."""
    nome = re.sub(r"^(?:(?:o|a) )?(?:site|página) (?:(?:do|da|de|o|a) )?", "", nome.lower().strip())
    if endereco := PAGINAS.get(nome) or PAGINAS.get(sem_enfeite(nome)):
        return endereco
    endereco = re.sub(r" ?\bponto\b ?", ".", nome).replace(" ", "")
    return "https://" + endereco if re.fullmatch(r"(?:[a-z0-9-]{2,40}\.){1,3}(?:com|net|org|gg|tv|io|br|dev|app)", endereco) else None


# ---------- Dois pedidos na mesma frase ----------
_ORDEM = (r"(?:(?:me )?(?:abr(?:a|e|ir)|fech(?:a|e|ar)|to(?:ca|que|car)|coloc(?:a|ar)|coloque|bot(?:a|ar|e)|põe|aument(?:a|ar|e)|abaix(?:a|ar|e)|diminu(?:i|a|ir)|minimiz(?:a|ar|e)|maximiz(?:a|ar|e)|paus(?:a|ar|e)|"
          r"tir(?:a|ar|e)|lig(?:a|ar|ue)|desliga|reinici(?:a|ar|e)|bloque(?:ia|ar|ie)|despert(?:a|e|ar)|inici(?:a|ar|e)|test(?:a|ar|e)|mostr(?:a|ar|e)|acord(?:a|e)|fal(?:a|e)|diz|d[áa]r? (?:um |o )?play|play)\b)")
SEPARAR_PEDIDOS = re.compile(rf"(?:,? e(?: (?:depois|também|aí|já|aproveita e))?|,? depois|,)\s+(?={_ORDEM} \w)")
# Aqui o "e" faz parte do texto: tarefa, lembrete, lista, memória, digitação, pesquisa e modos
UM_SO = re.compile(r"\b(?:anot\w+|adicion\w+|lembr\w+|lista|digit\w+|escrev\w+|pesquis\w+|procur\w+|modo|tarefa|guard\w+|não|se|quando|traduz\w*|cont\w+|expli\w+)\b")


_FIM_DITO = r"(?:,? (?:por favor|aí|agora|jarvis|(?:pra|para) mim|um pouco|um pouquinho|mais|bem|só|já))*"
_SOM = ((re.compile(_POLIDO + r"(?:deix|coloc|bot|põe)\w* (?:o |a )?(?:som|volume)(?: do pc)? (?:bem |um pouco |um pouquinho )?mais baix[oa]" + _FIM_DITO), "abaixa o volume"),
        (re.compile(_POLIDO + r"(?:deix|coloc|bot|põe)\w* (?:o |a )?(?:som|volume)(?: do pc)? (?:bem |um pouco |um pouquinho )?mais alt[oa]" + _FIM_DITO), "aumenta o volume"),
        (re.compile(_POLIDO + r"(?:deix|coloc|bot|põe)\w* (?:o |a )?(?:spotify|música) (?:bem |mais |um pouco mais |um pouquinho mais )?baix[oa]" + _FIM_DITO), "abaixa o spotify"),
        (re.compile(_POLIDO + r"(?:deix|coloc|bot|põe)\w* (?:o |a )?(?:som|áudio|volume|pc) no mudo" + _FIM_DITO), "tira o som"),
        (re.compile(_POLIDO + r"(?:(?:bem |um pouco |um pouquinho )?mais alto|aument(?:a|ar|e)|(?:tá|está) (?:muito )?baixo)" + _FIM_DITO), "aumenta o volume"),
        (re.compile(_POLIDO + r"(?:(?:bem |um pouco |um pouquinho )?mais baixo|abaix(?:a|ar|e)|diminu(?:i|ir|a)|(?:tá|está) (?:muito )?alto)" + _FIM_DITO), "abaixa o volume"),
        (re.compile(_POLIDO + r"(?:toc\w+ (?:a próxima|outra)(?: música)?|(?:pul|pass)(?:a|ar|e) (?:essa|esta)(?: música)?|(?:troc|mud)(?:a|ar|e) (?:de |a |essa |esta )?música|outra música)" + _FIM_DITO), "próxima música"),
        (re.compile(_POLIDO + r"(?:volt(?:a|ar|e) (?:essa|a anterior|a de antes|a última)|toc\w+ a anterior)" + _FIM_DITO), "música anterior"),
        (re.compile(_POLIDO + r"(?:par(?:a|ar|e)|tir(?:a|ar|e)|deslig(?:a|ar|ue)) (?:o |esse |meu )?(?P<o>timer|temporizador)" + _FIM_DITO), "cancela o timer"))
TIRAR_SOM = re.compile(_POLIDO + r"(?:(?:tir(?:a|ar|e)|cort(?:a|ar|e)|deslig(?:a|ar|ue)|mut(?:a|ar|e)) (?:todo )?(?:o )?(?:som|áudio|pc|computador)(?: do (?:pc|computador))?|deix\w+ (?:o pc |tudo )?(?:no )?mudo|mute|muta)" + _FIM_DITO)
VOLTAR_SOM = re.compile(_POLIDO + r"(?:volt(?:a|ar|e) (?:com )?|lig(?:a|ar|ue) |ativ(?:a|ar|e) |tir(?:a|ar|e) (?=do mudo))(?:o )?(?:som|áudio|do mudo)(?: do (?:pc|computador))?(?: de novo)?" + _FIM_DITO)
NO_YOUTUBE = re.compile(_POLIDO + r"(?:abr\w+ (?:o )?youtube e (?:procur|pesquis|busc|coloc|bot)\w* (?:por |sobre )?(?P<a>.+)|(?:procur|pesquis|busc)\w* (?:por )?(?P<b>.+?) no youtube|(?:procur|pesquis|busc)\w* no youtube (?:por |sobre )?(?P<c>.+))")
ENTRAR_EM = re.compile(_POLIDO + r"(?:abr\w+|entr\w+|vai|mostr\w+) (?:n?[oa] )?(?P<onde>site|página|instagram|insta|twitter|x|tiktok|canal|perfil|twitch|facebook)(?: oficial)? (?:d[aeo]s? )(?P<quem>.+?)(?: (?:por favor|aí|agora))*")
BRILHO = re.compile(_POLIDO + r"(?:(?P<acao>aument|sob|sub|abaix|baix|diminu|coloc|deix|bot|põe|mud)\w* )?(?:o |a )?(?:brilho|luz)(?: d[ao] (?:tela|monitor|pc|minha tela))?(?: (?:no|em|pra|para|a|pro))?(?: ?(?P<nivel>\d{1,3}|máximo|mínimo|metade)(?: ?%| por cento)?)?" + _FIM_DITO)
CURTIDAS = re.compile(_POLIDO + r"(?:toc\w+|coloc\w+|bot\w+|põe|quero ouvir) (?:as |a )?(?:minhas? )?(?:músicas? |playlist (?:de |das )?)?(?:que eu )?(?:curtidas?|curti|salvas|favoritas)(?: (?:no|do) spotify)?" + _FIM_DITO)
GRAVAR_TELA = re.compile(_POLIDO + r"(?:(?P<para>par\w+ (?:de gravar|a gravação)|termin\w+ (?:de gravar|a gravação))|(?:grav\w+|film\w+|comec\w+ a gravar|inici\w+ a gravação)(?: d?(?:a |o )?(?:minha |meu |essa |esse )?(?:tela|jogo|partida|gameplay|vídeo|isso))?(?: da tela| do jogo)?)" + _FIM_DITO)
NOTA_ESCRITA = re.compile(_POLIDO + r"abr\w+ (?:o |um )?bloco de notas e (?:digit|escrev|coloc)\w* (?P<texto>.+)")
MENSAGEM = re.compile(_POLIDO + r"(?:mand|envi|escrev)\w* (?:uma )?(?:mensagem|msg|zap|áudio|whats ?app)\b.*")
TELAS_DO_WINDOWS = ((r"bluetooth", "bluetooth", "ms-settings:bluetooth"), (r"wi-?fi|rede sem fio", "Wi-Fi", "ms-settings:network-wifi"), (r"(?:windows update|atualiz\w+ (?:o |do )?windows)", "atualizações do Windows", "ms-settings:windowsupdate"),
                    (r"configurações d[eo] som", "som", "ms-settings:sound"), (r"configurações d[ea] (?:tela|vídeo)", "tela", "ms-settings:display"), (r"papel de parede", "papel de parede", "ms-settings:personalization-background"))
MEXER_NO_WINDOWS = re.compile(_POLIDO + r"(?:abr|lig|deslig|ativ|desativ|conect|desconect|atualiz|mostr|troc|mud)\w* .+")


def mudar_brilho(escolher):
    """Muda o brilho dos monitores que aceitam ordem do computador. "escolher" recebe o atual e devolve o novo, de 0 a 100. None se nenhum aceitar."""
    class Monitor(ctypes.Structure):
        _fields_ = [("numero", ctypes.c_void_p), ("nome", ctypes.c_wchar * 128)]
    telas, ficou, dll = [], None, ctypes.windll.dxva2
    juntar_tela = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(lambda tela, *_: telas.append(tela) or 1)
    ctypes.windll.user32.EnumDisplayMonitors(None, None, juntar_tela, 0)
    for tela in telas:
        quantos = ctypes.c_ulong()
        if not dll.GetNumberOfPhysicalMonitorsFromHMONITOR(ctypes.c_void_p(tela), ctypes.byref(quantos)) or not quantos.value:
            continue
        monitores = (Monitor * quantos.value)()
        if not dll.GetPhysicalMonitorsFromHMONITOR(ctypes.c_void_p(tela), quantos, monitores):
            continue
        for monitor in monitores:
            menor, atual, maior = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_ulong()
            numero = ctypes.c_void_p(monitor.numero)
            if dll.GetMonitorBrightness(numero, ctypes.byref(menor), ctypes.byref(atual), ctypes.byref(maior)) and maior.value > menor.value:
                faixa = maior.value - menor.value
                novo = max(5, min(100, escolher(round((atual.value - menor.value) * 100 / faixa))))  # nunca apaga a tela de vez
                if dll.SetMonitorBrightness(numero, ctypes.c_ulong(menor.value + round(novo * faixa / 100))):
                    ficou = novo
            dll.DestroyPhysicalMonitor(numero)
    return ficou


def tocar_curtidas():
    try:
        aparelho = dispositivo_spotify()
        if not aparelho:
            falar("Abra o Spotify neste computador e peça de novo.")
            return
        falar("Tocando as suas curtidas")
        dar_play(aparelho, {"context_uri": f"spotify:user:{api_spotify('GET', '/me')['id']}:collection"})
    except Exception as erro:
        print(f"(Spotify: {erro})")
        falar("O Spotify não deixou tocar direto. Abri as suas curtidas, é só dar play.")
        abrir_app("spotify:collection", "https://open.spotify.com/collection/tracks")


def esperar_programa(antes, limite=6):
    """Espera a janela nova chegar na frente, para o texto não cair no programa errado."""
    fim = time.time() + limite
    while time.time() < fim:
        janela = win32gui.GetForegroundWindow()
        if janela and janela != antes and win32gui.GetWindowText(janela):
            time.sleep(0.5)
            return True
        time.sleep(0.1)
    return False


_ZAP = r"(?:whats? ?app?s?|whats|uats|zap(?: ?zap)?|[uw]h?[aá]t[sie]* ?z?[aá]pp?[ei]?|uat ?s?[aá]pp?)"
MOSTRAR_ZAP = re.compile(_POLIDO + r"(?:(?:abr|mostr|coloc|bot|põe|tra[zg]|pux|troc|mud|volt|entr|cham|aparec|vai|ir|ver|quero ver)\w* )?(?:(?:para|pra|pro|n?[oa]|a[oí]|aqui|meu|aba|d[oe]|tela|com) )*" + _ZAP
                         + r"(?: (?:web|aberto|que (?:já )?(?:está|tá) aberto|a[ií]|aqui|agora|por favor|(?:no|do) navegador|no opera|(?:pra|para) (?:mim|frente|tela|minha tela)|(?:aqui )?na (?:minha )?(?:tela|frente)))*(?: e (?P<resto>(?:o|a|meu|minha) .+))?")
NA_PLAYLIST = re.compile(_POLIDO + r"(?:adicion|coloc|bot|põe|salv|guard)\w* (?:essa|esta|a|essa aí) ?(?:música )?(?:n[ao]|em|pra|para) (?:a |minha |uma )*playlist\b.*")


def comando_do_dia_a_dia(comando):
    """Jeitos curtos de pedir e coisas do dia a dia. Devolve False se não for com ele."""
    global esperando_sim
    comando = " ".join(comando.split()).strip(" .,!?")
    for padrao, certo in _SOM:
        if padrao.fullmatch(comando):
            executar_um(certo)
            return True
    if consertar_som(comando):
        return True
    if CONSERTAR_INTERNET.fullmatch(comando):
        consertar_internet()
    elif zap := MOSTRAR_ZAP.fullmatch(comando):
        falar("Abrindo o WhatsApp")
        mostrar_whatsapp()
        if zap["resto"]:
            comando_de_abrir("abre " + zap["resto"])
    elif SAIR_DA_CALL.fullmatch(comando):
        sair_da_call()
    elif achado := ENTRAR_NA_CALL.fullmatch(comando):
        if pelo_celular():  # de longe, o microfone do PC abriria sem ninguém perceber
            falar(f"Isso abre o microfone do PC para quem estiver na call. Posso entrar{' na ' + achado['nome'] if achado['nome'] else ''}?")
            esperando_sim = "entrar na call", achado["nome"], time.time() + 30
        else:
            nome, *resto = re.split(rf",? e (?:depois |também )?(?={_ORDEM} \w)", achado["nome"] or "", maxsplit=1)
            entrar_na_call(nome)
            if resto:
                executar_um(resto[0])
    elif NA_PLAYLIST.fullmatch(comando):
        falar("Colocar em playlist eu ainda não faço. Posso salvar nas suas curtidas: diga, curte essa música.")
    elif re.fullmatch(_POLIDO + r"quanto tempo (?:ainda )?falta", comando):
        executar_um("quanto falta pro " + ("timer" if any(item.get("tipo") == "timer" for item in ler_lembretes()) else "alarme"))
    elif TIRAR_SOM.fullmatch(comando) and not pede_energia(comando):
        apertar(win32con.VK_VOLUME_UP)  # aumentar sempre tira do mudo; assim o toque seguinte sempre põe no mudo
        apertar(win32con.VK_VOLUME_MUTE)
    elif VOLTAR_SOM.fullmatch(comando):
        apertar(win32con.VK_VOLUME_UP)
        falar("Som de volta.")
    elif achado := NO_YOUTUBE.fullmatch(comando):
        busca = achado["a"] or achado["b"] or achado["c"]
        falar(f"Procurando {busca} no YouTube")
        webbrowser.open("https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(busca))
    elif achado := ENTRAR_EM.fullmatch(comando):
        onde = {"insta": "instagram", "x": "twitter", "site": "site oficial", "página": "página oficial", "canal": "canal youtube", "perfil": "perfil"}.get(achado["onde"], achado["onde"])
        falar(f"Procurando {achado['onde']} de {achado['quem']}. É só clicar no primeiro.")
        webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote_plus(f"{onde} {achado['quem']}"))
    elif (achado := BRILHO.fullmatch(comando)) and (achado["acao"] or achado["nivel"]) and "luz" not in comando.split(" da tela")[0].split()[-1:]:
        nivel = {"máximo": 100, "mínimo": 5, "metade": 50}.get(achado["nivel"]) or (int(achado["nivel"]) if achado["nivel"] else None)
        sobe = bool(re.match(r"aument|sob|sub", achado["acao"] or ""))
        if nivel is None and not re.match(r"aument|sob|sub|abaix|baix|diminu", achado["acao"] or ""):
            falar("Quanto de brilho? Diga, por exemplo: brilho em cinquenta.")
            return True
        ficou = mudar_brilho(lambda atual: nivel if nivel is not None else atual + (20 if sobe else -20))
        falar(f"Brilho em {ficou} por cento." if ficou else "Este monitor não aceita mudar o brilho pelo computador. Use os botões dele.")
    elif CURTIDAS.fullmatch(comando) and os.path.exists(ARQUIVO_ID):
        tocar_curtidas()
    elif achado := GRAVAR_TELA.fullmatch(comando):
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\GameDVR") as chave:
                ligada = winreg.QueryValueEx(chave, "AppCaptureEnabled")[0]
        except OSError:
            ligada = 0
        if not ligada:
            falar("A gravação do Windows está desligada. Abri as configurações: ligue a captura e peça de novo.")
            os.startfile("ms-settings:gaming-gamedvr")
            return True
        combinar("win alt r")
        falar("Parei. O vídeo fica na pasta Capturas, em Vídeos." if achado["para"] else "Gravando o programa que está na frente. Para terminar, diga: para de gravar.")
    elif achado := NOTA_ESCRITA.fullmatch(comando):
        if re.match(r"(?:uma?|algo|alguma|qualquer)\b", achado["texto"]) and pesquisador and pesquisador.configurada() and not pesquisador.obedecendo:
            pesquisador.perguntar(comando)  # "escreve um poema": quem cria é a IA
            return True
        antes = win32gui.GetForegroundWindow()
        falar("Abrindo o bloco de notas")
        os.startfile("notepad.exe")
        if esperar_programa(antes):
            digitar(achado["texto"][:1].upper() + achado["texto"][1:])
        else:
            falar("O bloco de notas demorou para abrir. Peça de novo só para digitar.")
    elif MENSAGEM.fullmatch(comando) and re.search(r"\b(?:whats ?app|zap)\b", comando):
        falar("Abri o WhatsApp, mas mandar mensagem sozinho eu não faço. Abra a conversa e diga: digita, e o texto.")
        mostrar_whatsapp()
    elif MEXER_NO_WINDOWS.fullmatch(comando) and (tela := next(((nome, endereco) for padrao, nome, endereco in TELAS_DO_WINDOWS if re.search(rf"\b(?:{padrao})\b", comando)), None)):
        falar(f"Abri a tela de {tela[0]}. " + ("Ligar e desligar é com um clique." if tela[0] in ("bluetooth", "Wi-Fi") else "O resto é por ali."))
        os.startfile(tela[1])
    else:
        return False
    return True


def separar_pedidos(comando):
    """"Abre a Steam e toca um rock" vira dois pedidos. Na dúvida, devolve um só."""
    if UM_SO.search(comando) or re.search(PERGUNTA, comando):
        return [comando]
    if pede_energia(comando) and re.search(r"\bdeslig\w+ e lig", comando):
        return [comando]  # é reiniciar
    if re.search(r"\babr\w+ (?:o )?spotify,? (?:e|depois)\b", comando):
        return [comando]  # "abre o Spotify e toca X" já é um pedido só de música
    inicio = re.match(_POLIDO + _ORDEM + r" \w", comando)
    if re.match(_POLIDO + r"(?:par(?:a|ar|e)|paus(?:a|ar|e)|pul(?:a|ar|e)) (?:a |o |essa |de )?\w+", comando):
        inicio = True
    partes = [parte.strip(" ,") for parte in SEPARAR_PEDIDOS.split(comando)] if inicio else [comando]
    return partes if 1 < len(partes) <= 4 else [comando]


NO_FIM = re.compile(r"(?<! ess[ae])(?<! est[ae])(?<! dess[ae])(?<! ness[ae])(?<! um)(?<! uma)(?<! que)(?<! d[aeo])(?<! [aeoé])(?:,? " + XINGO + r")+$")
NO_COMECO = re.compile(r"^(?:" + XINGO + r",? (?!(?:ou|a|de|do|da|que|é|mais|com|no|na)\b))+(?=\w+)")
sem_xingo = "", ""  # (como foi executado, como foi dito): a conversa com a IA recebe a frase inteira


def tirar_xingo(comando):
    """"Abre a Steam, porra" é "abre a Steam". O que é para guardar ou digitar fica como foi dito."""
    global sem_xingo
    sem_xingo = "", ""
    if re.search(r"\b(?:anot\w+|digit\w+|lembr\w+|escrev\w+|lista|me cham\w+)\b", comando):
        return comando
    limpo = NO_FIM.sub("", NO_COMECO.sub("", comando)).strip(" ,")
    if not limpo or limpo == comando:
        return comando
    sem_xingo = limpo, comando
    return limpo


def e_programa(nome):
    """Há um programa com esse nome neste computador? "Derruba o Discord" é fechar; "derruba o rei" não é."""
    try:
        return bool(nome and achar_programa(nome, programas()))
    except Exception:
        return False


def pelo_dicionario(comando):
    """O pedido com as gírias e os sinônimos trocados pelo que o Jarvis atende."""
    if not dicionario or aguardando_musica or montando_modo or esperando_tarefa or esperando_horario:
        return comando  # é a resposta de uma pergunta
    return dicionario.traduzir(comando, e_programa)


def comando_do_dicionario(comando):
    """"Aprende que bagulho quer dizer Discord", "esquece a palavra bagulho", "meu dicionário". Devolve False se não for com ele."""
    resposta = dicionario.comando(comando, SEGREDO) if dicionario else None
    if not resposta:
        return False
    if resposta[1]:
        print("\n".join(resposta[1]))
    falar(resposta[0], pessoal=True)
    return True


def executar(comando):
    """Executa o comando, ou os comandos ditos juntos. Devolve False quando for para encerrar."""
    comando = tirar_xingo(comando)
    registrar("Você", "(pedido particular)" if esperando_tarefa or PARTICULAR.search(comando) else comando)
    global sem_xingo
    traduzido = pelo_dicionario(comando)
    if traduzido != comando:  # se for parar na IA, ela recebe a frase como foi dita
        print(f"(Pelo dicionário: {traduzido})")
        sem_xingo = traduzido, sem_xingo[1] or comando
        comando = traduzido
    partes = [comando] if aguardando_musica or montando_modo or esperando_tarefa else separar_pedidos(comando)
    for i, parte in enumerate(partes):
        antes = esperando_sim, esperando_tela
        parte, numero = trocar_ele(parte), getattr(pesquisador, "numero", 0)
        if executar_um(parte) is False:
            return False
        if getattr(pesquisador, "numero", 0) == numero and not PARTICULAR.search(parte) and len(parte) < 80 and not antes[0] and not antes[1]:
            feitos.append((time.time(), parte))
        if i < len(partes) - 1 and (aguardando_musica or montando_modo or (esperando_sim and esperando_sim is not antes[0]) or (esperando_tela and esperando_tela is not antes[1])):
            break  # ele fez uma pergunta: o resto espera um novo pedido, para a resposta não se misturar
    return True


def executar_um(comando):
    """Executa um comando. Devolve False quando for para encerrar."""
    if re.fullmatch(_POLIDO + r"(?:(?:fech|deslig|encerr)\w* (?:você|tu|o jarvis)|se (?:fech|deslig|encerr)\w*)(?: (?:por favor|aí|agora|jarvis))*", comando):
        comando = "desligar"
    if re.fullmatch(_POLIDO + r"(?:apag|esque[cç])\w* (?:tudo )?(?:o )?que (?:você )?sabe (?:de|sobre) mim", comando):
        comando = "esquece tudo sobre mim"
    comando = entender_play(comando)
    comando = re.sub(r"\bme despert(?:a|e|ar)\b", "me acorda", re.sub(r"\bda matina\b", "da manhã", comando))
    comando = re.sub(r"\b(?:bota|botar|bote|coloca|colocar|coloque|põe) ((?:o |a )?.+?) (?:pra|para) (?:rodar|abrir)\b", r"abre \1", comando)
    comando = re.sub(r"^((?:.* )?(?:bota|botar|bote|coloca|colocar|coloque|põe) .+?) (?:pra|para) tocar$", r"\1", comando)
    pesquisa = re.search(r"\b(?:pesquisar?|pesquise|procurar?|procure)\b(?: por| sobre)? (.+)", comando)
    midia = re.search(r"\b(?:tocar?|toque|pesquisar?|pesquise|procurar?|procure)\b (.+?) no (spotify|youtube)", comando)

    global aguardando_musica
    respondendo, aguardando_musica = aguardando_musica, False
    musica = re.search(r"\b(?:tocar?|toque|coloc(?:a|ar)|coloque|bot(?:a|ar)|bote)\b\s*(.*)", comando)

    anotar = None if respondendo else re.search(ANOTAR, comando)
    concluir = None if respondendo else re.search(CONCLUIR, comando)

    cancelar = re.search(TIRAR + r".*\b(lembretes?|timer|temporizador|alarmes?|despertador(?:es)?)\b", comando)

    # Ele perguntou "qual música?", mas veio outra ordem: vale a ordem
    if respondendo and (mais_do_spotify(comando) or musica_do_gosto(comando, True) or comando_de_modo(comando) or comando_de_email(comando) or comando_de_diagnostico(comando) or curtir_musica(comando) or volume_do_programa(comando) or comando_de_alarme(comando) or comando_do_computador(comando) or comando_de_musica(comando)
                        or comando_de_abrir(comando)):
        pass
    elif not respondendo and (comando_do_dicionario(comando) or comando_de_tarefa(comando) or comando_do_dia_a_dia(comando) or mais_do_spotify(comando) or comando_de_organizacao(comando) or comando_de_intervalo(comando) or comandos_rapidos(comando) or comando_da_janela(comando) or comando_de_modo(comando) or comando_de_email(comando) or musica_do_gosto(comando) or curtir_musica(comando) or volume_do_programa(comando) or estado_do_pc(comando) or comando_de_diagnostico(comando)
                             or comando_de_bom_dia(comando) or comando_de_memoria(comando) or comando_de_alarme(comando) or comando_do_computador(comando) or comando_de_voz(comando) or comando_de_musica(comando) or comando_de_conversa(comando) or comando_de_pesquisa(comando)
                             or comando_de_abrir(comando)):
        pass
    elif cancelar:
        cancelar_lembretes("todos" in comando or cancelar[1].endswith("s"), cancelar[1], comando)
    elif re.search(r"^lembretes$|\bmeus lembretes\b|\b(?:quais|ver|lista\w*|mostr\w+)\b.*\blembretes\b", comando):
        falar_lembretes()
    elif re.search(r"\bvolume\b|\bmudo\b|\b(?:aument\w*|abaix\w*|diminu\w*) o som\b", comando) and not re.search(r"\bto(?:c|qu)", comando):
        mudar_volume(comando)
    elif re.search(r"\b(?:próxima|pul(?:a|ar|e)) (?:a |essa |esta )?(?:música|faixa)\b|^(?:próxima|pula|pular)$", comando):
        apertar(win32con.VK_MEDIA_NEXT_TRACK)
    elif re.search(r"\b(?:música|faixa) anterior\b|\bvolt(?:a|ar|e) uma (?:música|faixa)\b", comando):
        apertar(win32con.VK_MEDIA_PREV_TRACK, 2)  # o primeiro toque só volta ao começo
    elif re.search(r"\bo que você (?:sabe|pode|consegue)\b|^ajuda$|\b(?:seus|lista de) comandos\b", comando):
        mostrar_barra("ajuda")
        print("\n".join(AJUDA))
        falar("Estes são alguns comandos, senhor.", na_barra=False)
    elif anotar:  # antes das pesquisas: "anota pesquisar preço" é tarefa, não pesquisa
        anotar_tarefa(re.sub(r"^e ", "", anotar.group(1).strip()))
    elif concluir:
        concluir_tarefa(concluir.group(1).strip(" .,"))
    elif respondendo and re.fullmatch(r"(?:cancela|cancelar|nada|deixa|deixa pra lá)", comando):
        falar("Certo.")
    elif re.search(r"\b(?:pausa|pausar|pause)\b", comando) and not re.match(r"to(?:c|qu)", comando):
        controlar_spotify("pause")
    elif re.search(r"\b(?:continua|continuar|continue)\b", comando):
        controlar_spotify("play")
    elif "youtube" not in comando and not quer_fechar_jarvis(comando) and (
            respondendo == "playlist" or (re.search(PLAYLIST, comando) and (musica or re.search(
                r"\b(?:mud\w+|troc\w+|quero|ouvir|escutar|abr\w+|inici\w+|comec\w+|começ\w+|reproduz\w*|spotify)\b|^(?:a |minha )?" + PLAYLIST, comando)))):
        nome, minha = nome_da_playlist(comando if re.search(PLAYLIST, comando) else re.sub(
            r"^(?:(?:to(?:ca|que|car)|coloc(?:a|ar)|coloque|bot(?:a|ar|e)|pode ser|quero|é) )+(?:(?:a|o|um|uma) )?", "", comando))
        if nome:
            tocar_playlist(nome, minha)
        else:
            falar("Qual playlist, senhor?")
            aguardando_musica = "playlist"
    elif musica or (respondendo and not quer_fechar_jarvis(comando)):
        nome = musica.group(1) if musica else comando
        no_youtube = "youtube" in comando
        nome = re.sub(r"\b(?:no|do) (?:youtube|spotify)\b|\bpra mim\b", "", nome)
        nome = re.sub(r"^\s*(?:(?:uma?|a|o) )?(?:música|musica|som)\b(?: (?:do|da|de))?", "", nome).strip()
        estado = {} if nome or "uma" in comando.split() else estado_spotify()
        if estado.get("item") and not estado.get("is_playing"):  # "toca a música", com uma pausada: é essa
            controlar_spotify("play")
        elif not nome:
            falar("Qual música, senhor?")
            aguardando_musica = True
        elif no_youtube:
            falar(f"Tocando {nome} no YouTube")
            tocar_musica(nome)
        else:
            tocar_spotify(nome)
    elif midia:
        termo = urllib.parse.quote(midia.group(1))
        falar(f"Procurando {midia.group(1)}")
        if midia.group(2) == "spotify":
            abrir_app(f"spotify:search:{termo}", f"https://open.spotify.com/search/{termo}")
        else:
            webbrowser.open(f"https://www.youtube.com/results?search_query={termo}")
    elif pesquisa:
        termo = pesquisa.group(1)
        if pesquisador and pesquisador.configurada() and not re.search(r"\bno (?:google|navegador)$", termo):
            pesquisador.perguntar(comando)
            return True
        termo = re.sub(r" no (?:google|navegador)$", "", termo)
        falar(f"Pesquisando {termo}")
        webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote_plus(termo))
    elif re.search(r"\btarefas?\b|\bmeu dia\b", comando):
        falar_tarefas()
    elif re.search(r"\b(?:notícias?|manchetes?)\b", comando):
        falar_noticias(comando)
    elif re.search(PEDIDO_CLIMA, comando) and not re.search(r"\b(?:pc|computador|notebook|placa|processador|cpu|gpu|celular|jogo)\b", comando):
        falar_clima(comando)
    elif "spotify" in comando:
        abrir_app("spotify:", "https://open.spotify.com")
        falar("Qual música, senhor?")
        aguardando_musica = True
    elif re.search(r"whats ?app|zap", comando):
        falar("Abrindo o WhatsApp")
        mostrar_whatsapp()
    elif re.search(r"e-?mail", comando):
        ler_emails()
    elif "navegador" in comando:
        falar("Abrindo o navegador")
        webbrowser.open("https://www.google.com")
    elif "youtube" in comando:
        falar("Abrindo o YouTube")
        webbrowser.open("https://www.youtube.com")
    elif "google" in comando:
        falar("Abrindo o Google")
        webbrowser.open("https://www.google.com")
    elif "bloco de notas" in comando:
        falar("Abrindo o bloco de notas")
        os.startfile("notepad.exe")
    elif "calculadora" in comando:
        falar("Abrindo a calculadora")
        os.startfile("calc.exe")
    elif re.search(r"\bhoras?\b", comando):
        mostrar_barra("hora")
        falar(datetime.datetime.now().strftime("Agora são %H:%M"), na_barra=False)
    elif re.search(r"\bdata\b|\bque dia\b", comando):
        mostrar_barra("hora")
        falar(datetime.date.today().strftime("Hoje é %d/%m/%Y"), na_barra=False)
    elif quer_fechar_jarvis(comando):
        if pelo_celular():  # fechado, ele não teria como ser aberto de longe
            falar("Se eu fechar, você perde o acesso pelo celular, então continuo aberto. Para desligar o PC, mande: desliga o computador.")
            return True
        falar("Até logo, senhor.")
        return False
    elif pesquisador and pesquisador.configurada():
        pesquisador.perguntar(comando)
    else:
        falar("Ainda não sei fazer isso.")
        if pesquisador and re.search(PERGUNTA, comando):
            print('(Para eu pesquisar e responder perguntas, diga "configurar pesquisa".)')
    return True


# ---------- Conversar pelo celular (bot do Telegram) ----------
CREDENCIAL_CELULAR = "Jarvis/Telegram"  # no Gerenciador de Credenciais: o código do bot e, como usuário, o número da conta do dono
CODIGO_DO_BOT = re.compile(r"\d{5,}:[\w-]{30,}", re.ASCII)
AJUDA_CELULAR = ("Mande o pedido como se estivesse falando comigo. Por exemplo:\n\nabre a Steam\ntoca Queen\nvolume 30\ntira um print\ncomo está o PC\n"
                 "desliga o computador\n\nPara falar em vez de escrever, use o microfone do teclado do celular. Para ver tudo, mande: ajuda")
origem = threading.local()  # de onde veio o pedido que esta parte do programa está atendendo


class DoCelular(str):
    """Um pedido que chegou pelo Telegram: a resposta volta para lá, e o PC fica calado."""


def pelo_celular():
    return getattr(origem, "celular", False)


def perguntas_abertas():
    return esperando_sim, esperando_tela, esperando_tarefa, montando_modo


def terminar_pedido(antes):
    """Fecha um pedido do celular: manda o que faltou e dá 3 minutos para responder o que ele acabou de perguntar.
    O que já estava em aberto antes não ganha tempo: um "sim" atrasado não pode valer para uma pergunta esquecida."""
    global esperando_sim, esperando_tela, esperando_tarefa, montando_modo
    ate = time.time() + 180
    esperando_sim, esperando_tela, esperando_tarefa, montando_modo = (
        (*agora[:-1], ate) if agora and agora is not velha else agora for agora, velha in zip(perguntas_abertas(), antes))
    celular.responder()
    if celular.quieto and not pesquisador.etapa and pesquisador.prontas.empty():
        celular.mandar("Feito.")  # volume, pausa...: no PC o resultado já se ouve


class Celular:
    """Recebe os pedidos e manda as respostas. Só obedece a uma conta do Telegram: a que mandou o código mostrado na janela."""
    ATRASO = 120    # segundos; pedido mais velho que isso chegou com o PC desligado e não é executado
    VALIDADE = 900  # segundos para mandar o código
    TENTATIVAS = 10

    def __init__(self):
        self.janela, self.token, self.dono = None, "", 0
        self.codigo, self.codigo_ate, self.erradas = "", 0, 0
        self.problema = ""
        self.vez = 0               # ao ligar de novo ou desligar, quem escutava antes para
        self.notas = []            # o que foi escrito desde a última mensagem
        self.quieto = True         # o pedido atual ainda não teve resposta
        self.saida = queue.Queue()
        self.mandando = None

    # ----- Ligar e desligar -----
    def carregar(self):
        """Ao abrir o Jarvis: só liga se já houver um bot e um dono."""
        try:
            guardado = win32cred.CredRead(CREDENCIAL_CELULAR, win32cred.CRED_TYPE_GENERIC)
            token, dono = guardado["CredentialBlob"].decode("utf-16-le").strip(), guardado["UserName"] or ""
        except (pywintypes.error, UnicodeDecodeError):
            return
        if CODIGO_DO_BOT.fullmatch(token) and re.fullmatch(r"[0-9]+", dono):
            self.token, self.dono = token, int(dono)
            self.ligar()

    def guardar(self):
        win32cred.CredWrite({"Type": win32cred.CRED_TYPE_GENERIC, "TargetName": CREDENCIAL_CELULAR, "UserName": str(self.dono),
                             "CredentialBlob": self.token, "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE})

    def ligar(self):
        self.vez += 1
        self.problema = ""
        if not self.mandando:
            self.mandando = threading.Thread(target=self.mandar_tudo, daemon=True)
            self.mandando.start()
        threading.Thread(target=self.escutar, args=(self.vez,), daemon=True).start()

    def conectar(self, token):
        """Troca de bot: confere o código do bot e passa a esperar o dono. Devolve o @ do bot."""
        if not CODIGO_DO_BOT.fullmatch(token):
            raise ValueError("Esse código não parece o do BotFather. Copie a linha inteira, com os números e os dois-pontos.")
        bot, _ = self.chamar("getMe", token=token)
        self.vez += 1
        self.token, self.dono = token, 0
        self.codigo, self.codigo_ate, self.erradas = f"{secrets.randbelow(10 ** 8):08d}", time.time() + self.VALIDADE, 0
        self.ligar()
        return bot["username"]

    def desligar(self):
        self.vez += 1
        self.token, self.dono, self.codigo, self.problema = "", 0, "", ""
        try:
            win32cred.CredDelete(CREDENCIAL_CELULAR, win32cred.CRED_TYPE_GENERIC)
        except pywintypes.error:
            pass

    # ----- Conversa com o Telegram -----
    def chamar(self, metodo, dados=None, foto=None, espera=20, token=None):
        """Devolve a resposta e a hora do servidor, que vale mesmo com o relógio do PC errado."""
        dados = dados or {}
        if foto:
            divisa = uuid.uuid4().hex
            with open(foto, "rb") as arquivo:
                imagem = arquivo.read()
            campo = "photo" if metodo == "sendPhoto" else "document"
            corpo = "".join(f'--{divisa}\r\nContent-Disposition: form-data; name="{nome}"\r\n\r\n{valor}\r\n' for nome, valor in dados.items()).encode()
            corpo += f'--{divisa}\r\nContent-Disposition: form-data; name="{campo}"; filename="print.png"\r\nContent-Type: image/png\r\n\r\n'.encode()
            corpo, tipo = corpo + imagem + f"\r\n--{divisa}--\r\n".encode(), f"multipart/form-data; boundary={divisa}"
        else:
            corpo, tipo = json.dumps(dados).encode(), "application/json"
        pedido = urllib.request.Request(f"https://api.telegram.org/bot{token or self.token}/{metodo}", data=corpo, headers={"Content-Type": tipo})
        try:
            resposta = urllib.request.urlopen(pedido, timeout=espera)
        except urllib.error.URLError as erro:
            if not isinstance(erro.reason, ssl.SSLCertVerificationError):
                raise
            # O Windows só baixa um certificado raiz quando um programa dele precisa; o Python não pede. O curl do Windows pede.
            subprocess.run([os.path.join(os.environ["SystemRoot"], "System32", "curl.exe"), "-s", "-m", "15", "-o", "NUL", "https://api.telegram.org/"],
                           creationflags=subprocess.CREATE_NO_WINDOW)
            resposta = urllib.request.urlopen(pedido, timeout=espera)  # a conferência continua valendo: se não bater, falha de novo
        with resposta:
            try:
                agora = parsedate_to_datetime(resposta.headers["Date"]).timestamp()
            except (TypeError, ValueError):
                agora = time.time()
            return json.load(resposta)["result"], agora

    def escutar(self, vez):
        proxima, pausa = 0, 2
        while vez == self.vez:
            try:
                novas, agora = self.chamar("getUpdates", {"offset": proxima, "timeout": 50, "allowed_updates": ["message"]}, espera=65)
                pausa = 2
            except Exception as erro:  # sem internet, o PC acordou agora...: tenta de novo, cada vez com mais calma
                if vez != self.vez:
                    return
                if getattr(erro, "code", 0) in (401, 404):
                    self.problema = "O Telegram não aceita mais o código do bot. Crie outro no BotFather e cole aqui."
                    print("(O Telegram recusou o código do bot. Abra Ajustes, Jarvis no celular.)")
                    return
                time.sleep(pausa)
                pausa = min(pausa * 2, 60)
                continue
            atrasadas = 0
            for nova in novas:
                if vez != self.vez:
                    return
                proxima = nova["update_id"] + 1  # a próxima chamada confirma: o mesmo pedido nunca é executado duas vezes
                try:
                    atrasadas += self.tratar(nova.get("message") or {}, agora) == "atrasada"
                except Exception as erro:
                    print(f"(Não entendi uma mensagem do Telegram: {type(erro).__name__}.)")
            if atrasadas:
                self.mandar("Essa mensagem chegou" if atrasadas == 1 else f"Essas {atrasadas} mensagens chegaram", " enquanto eu estava desligado ou sem internet, e não fiz nada. Se ainda quiser, mande de novo.")

    def tratar(self, mensagem, agora):
        quem, texto = (mensagem.get("from") or {}).get("id"), " ".join(mensagem.get("text", "").split())
        if not quem or mensagem["chat"]["type"] != "private":
            return None
        if not self.dono:
            self.conferir_codigo(quem, texto)
            return None
        if quem != self.dono:
            return None  # nem responde: quem não é o dono não fica sabendo de nada
        if agora - mensagem["date"] > self.ATRASO:
            return "atrasada"
        if not texto:
            self.mandar("Por aqui eu só entendo texto. Para falar, use o microfone do teclado do celular.")
        elif re.fullmatch(r"/(?:start|help|ajuda)\b.*", texto, re.I):
            self.mandar(AJUDA_CELULAR)
        else:
            pedido = re.sub(r"^jarvis\b[, ]*", "", texto.lower().lstrip("/")).strip(" .!?,")  # o teclado do celular põe pontuação que a voz não tem
            if not pedido:
                self.mandar("Pois não?")
                return None
            self.saida.put(("sendChatAction", {"chat_id": self.dono, "action": "typing"}, None))
            print(f"Você: {pedido}")
            self.janela.enviar(DoCelular(pedido))
        return None

    def conferir_codigo(self, quem, texto):
        if not self.codigo or time.time() > self.codigo_ate:
            return
        if not secrets.compare_digest(re.sub(r"^/start ", "", texto).encode(), self.codigo.encode()):
            self.erradas += texto != "/start"
            if self.erradas >= self.TENTATIVAS:
                self.codigo, self.problema = "", "Muitos códigos errados. Clique em Salvar e testar para gerar outro."
            return
        self.dono, self.codigo = quem, ""
        try:
            self.guardar()
        except pywintypes.error:
            self.problema = "Funciona agora, mas o Windows não deixou guardar: ao reabrir o Jarvis, será preciso ligar de novo."
        self.mandar("Pronto, agora só obedeço a esta conta.\n\n" + AJUDA_CELULAR)

    # ----- Respostas -----
    def mandar(self, *partes):
        texto = "".join(partes).strip()
        self.quieto = self.quieto and not texto
        while texto and self.dono:
            corte = len(texto) if len(texto) <= 4000 else max(texto.rfind("\n", 1, 4000), texto.rfind(" ", 1, 4000))
            corte = corte if corte > 0 else 4000
            self.saida.put(("sendMessage", {"chat_id": self.dono, "text": texto[:corte], "link_preview_options": {"is_disabled": True}}, None))
            texto = texto[corte:].strip()

    def mandar_foto(self, caminho):
        self.saida.put(("sendPhoto", {"chat_id": self.dono}, caminho))

    def anotar(self, texto):
        """Recebe o que o pedido escreve na janela, menos os recados técnicos."""
        if texto.strip() and not texto.startswith(("(", "Erro", "Você: ")):
            self.notas.append(texto.removeprefix("JARVIS: ").strip())

    def responder(self):
        notas, self.notas = self.notas, []
        self.mandar("\n\n".join(notas))

    def mandar_tudo(self):
        while True:
            metodo, dados, foto = self.saida.get()
            for tentativa in range(4):
                try:
                    self.chamar(metodo, dados, foto, espera=60 if foto else 20)
                    break
                except Exception as erro:
                    codigo = getattr(erro, "code", 0)
                    if metodo == "sendPhoto" and codigo in (400, 413):
                        metodo = "sendDocument"  # grande demais para foto: vai como arquivo
                    elif metodo == "sendChatAction" or codigo in (400, 401, 403, 404) or isinstance(erro, FileNotFoundError):
                        break
                    else:
                        time.sleep(3 * (tentativa + 1))
            self.saida.task_done()

    def esperar_envio(self, limite=4):
        """Antes de desligar ou suspender: a resposta sai primeiro."""
        fim = time.time() + limite
        while self.saida.unfinished_tasks and time.time() < fim:
            time.sleep(0.05)


celular = Celular()


# ---------- Janela ----------
FUNDO, PAINEL, AZUL, TEXTO, APAGADO = "#050b14", "#0b1828", "#35d6ff", "#d9f6ff", "#7b9bb0"
BOLHA = "#12405a"


def criar_icone():
    """Desenha o ícone do reator (32x32) e devolve o caminho do arquivo .ico."""
    pixels = bytearray()
    for y in range(32):
        for x in range(32):
            raio = ((x - 15.5) ** 2 + (y - 15.5) ** 2) ** 0.5
            if raio < 5.5:
                pixels += bytes((255, 243, 191, 255))  # azul, verde, vermelho, opacidade
            elif 9 < raio < 13.5:
                pixels += bytes((255, 214, 53, 255))
            elif raio < 15.5:
                pixels += bytes((40, 24, 11, 255))
            else:
                pixels += bytes(4)
    imagem = struct.pack("<IiiHHIIiiII", 40, 32, 64, 1, 32, 0, 0, 0, 0, 0, 0) + pixels + bytes(128)
    cabecalho = struct.pack("<HHHBBBBHHII", 0, 1, 1, 32, 32, 0, 0, 1, 32, len(imagem), 22)
    caminho = os.path.join(tempfile.gettempdir(), "jarvis_reator.ico")
    with open(caminho, "wb") as arquivo:
        arquivo.write(cabecalho + imagem)
    return caminho


ID_WINDOWS = "GuilhermeACB.Jarvis"


class Bandeja:
    """Ícone ao lado do relógio. Roda em outra thread e avisa a janela por uma fila."""
    CLASSE = "JarvisBandeja"
    AVISO = win32con.WM_USER + 20
    ABRIR, MICROFONE, SAIR = 1, 2, 3
    TECLA = 1  # Ctrl + Alt + J

    def __init__(self, janela, icone):
        self.janela = janela
        self.icone = icone
        self.hwnd = None
        self.ativa = False
        self.pronta = threading.Event()
        self.thread = threading.Thread(target=self.rodar, daemon=True)
        self.thread.start()
        self.pronta.wait(5)

    def rodar(self):
        try:
            classe = win32gui.WNDCLASS()
            classe.hInstance = win32api.GetModuleHandle(None)
            classe.lpszClassName = self.CLASSE
            classe.lpfnWndProc = {
                self.AVISO: self.clique,
                win32con.WM_COMMAND: self.menu,
                win32con.WM_CLOSE: self.fechar,
                win32con.WM_HOTKEY: self.chamou,
                # O Windows avisa quando a barra de tarefas reinicia e perde os ícones
                win32gui.RegisterWindowMessage("TaskbarCreated"): self.mostrar_icone,
            }
            win32gui.RegisterClass(classe)
            self.hwnd = win32gui.CreateWindow(self.CLASSE, self.CLASSE, 0, 0, 0, 0, 0, 0, 0,
                                              classe.hInstance, None)
            self.imagem = win32gui.LoadImage(0, self.icone, win32con.IMAGE_ICON,
                                             win32api.GetSystemMetrics(win32con.SM_CXSMICON),
                                             win32api.GetSystemMetrics(win32con.SM_CYSMICON), win32con.LR_LOADFROMFILE)
            self.mostrar_icone()
            # 0x4000: segurar a tecla não repete
            if not ctypes.windll.user32.RegisterHotKey(ctypes.c_void_p(self.hwnd), self.TECLA,
                                                       win32con.MOD_CONTROL | win32con.MOD_ALT | 0x4000, ord("J")):
                print("(Ctrl + Alt + J já está em uso por outro programa.)")
        except Exception as erro:
            print(f"(ícone perto do relógio indisponível: {erro})")
            self.pronta.set()
            return
        self.pronta.set()
        win32gui.PumpMessages()

    def mostrar_icone(self, *_):
        dados = (self.hwnd, 0, win32gui.NIF_ICON | win32gui.NIF_MESSAGE | win32gui.NIF_TIP,
                 self.AVISO, self.imagem, "J.A.R.V.I.S.")
        self.ativa = False
        for acao in (win32gui.NIM_ADD, win32gui.NIM_MODIFY):  # se já existir, só atualiza
            try:
                win32gui.Shell_NotifyIcon(acao, dados)
                self.ativa = True
                break
            except win32gui.error:
                pass
        return 0

    def chamou(self, *_):
        """Ctrl + Alt + J: o mesmo que dizer "Jarvis", para quando o som está alto demais."""
        parar_alarme(desligou=False)
        if locutor:
            locutor.parar()
        tecla_chamou.set()
        return 0

    def avisar(self, texto):
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_MODIFY, (
                self.hwnd, 0, win32gui.NIF_INFO, self.AVISO, self.imagem, "J.A.R.V.I.S.",
                texto, 10, "J.A.R.V.I.S."))
        except win32gui.error:
            pass

    def clique(self, hwnd, mensagem, wparam, lparam):
        if lparam == win32con.WM_LBUTTONUP:
            self.janela.fila_bandeja.put("abrir")
        elif lparam == win32con.WM_RBUTTONUP:
            menu = win32gui.CreatePopupMenu()
            marcado = win32con.MF_CHECKED if self.janela.ouvindo else win32con.MF_UNCHECKED
            win32gui.AppendMenu(menu, win32con.MF_STRING, self.ABRIR, "Abrir o Jarvis")
            win32gui.AppendMenu(menu, win32con.MF_STRING | marcado, self.MICROFONE, "Microfone ligado")
            win32gui.AppendMenu(menu, win32con.MF_SEPARATOR, 0, "")
            win32gui.AppendMenu(menu, win32con.MF_STRING, self.SAIR, "Sair")
            x, y = win32gui.GetCursorPos()
            try:
                win32gui.SetForegroundWindow(hwnd)  # sem isso o menu não some ao clicar fora
            except win32gui.error:
                pass
            win32gui.TrackPopupMenu(menu, win32con.TPM_RIGHTBUTTON, x, y, 0, hwnd, None)
            win32gui.PostMessage(hwnd, win32con.WM_NULL, 0, 0)
            win32gui.DestroyMenu(menu)
        return 0

    def menu(self, hwnd, mensagem, wparam, lparam):
        pedido = {self.ABRIR: "abrir", self.MICROFONE: "microfone", self.SAIR: "sair"}.get(wparam & 0xFFFF)
        if pedido:
            self.janela.fila_bandeja.put(pedido)
        return 0

    def fechar(self, hwnd, *_):
        try:
            win32gui.Shell_NotifyIcon(win32gui.NIM_DELETE, (hwnd, 0))
        except win32gui.error:
            pass
        win32gui.DestroyWindow(hwnd)
        win32gui.PostQuitMessage(0)
        return 0

    def encerrar(self):
        if self.ativa:
            win32gui.PostMessage(self.hwnd, win32con.WM_CLOSE, 0, 0)
            self.thread.join(3)


DIAS = ("segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo")


def dominio(endereco):
    return re.sub(r"^www\.", "", urllib.parse.urlsplit(endereco).hostname or "")


def encurtar(tela, texto, fonte, largura, linhas=1):
    """Corta o texto com reticências até caber no número de linhas."""
    medida = tela.create_text(0, 0, text=texto, font=fonte, anchor="nw", width=0 if linhas == 1 else largura)
    limite = tk.font.Font(font=fonte).metrics("linespace") * linhas + 4

    def cabe():
        x1, y1, x2, y2 = tela.bbox(medida)
        return x2 - x1 <= largura + 4 and y2 - y1 <= limite
    curto = texto
    while not cabe() and len(curto) > 1:
        curto = curto[:-1]
        tela.itemconfig(medida, text=curto.rstrip() + "...")
    final = tela.itemcget(medida, "text")
    tela.delete(medida)
    return final


class PontoF(ctypes.Structure):
    _fields_ = [("x", ctypes.c_float), ("y", ctypes.c_float)]


class Suave:
    """Desenha formas com bordas suaves pelo GDI+, que já vem no Windows. O tkinter sozinho deixa tudo serrilhado."""
    gdi = None

    @classmethod
    def iniciar(cls):
        cls.gdi = ctypes.WinDLL("gdiplus")
        entrada = (ctypes.c_uint64 * 3)(1, 0, 0)  # versão 1, sem opções
        cls.gdi.GdiplusStartup(ctypes.byref(ctypes.c_size_t()), entrada, None)

    @staticmethod
    def cor(texto):
        # Vermelho e azul trocados de propósito: assim a memória já sai na ordem que o tkinter lê
        return ctypes.c_uint(0xFF000000 | int(texto[5:7] + texto[3:5] + texto[1:3], 16))

    @staticmethod
    def cor_certa(texto):
        return ctypes.c_uint(0xFF000000 | int(texto[1:], 16))

    @classmethod
    def desenhar(cls, tela, formas, pegar_cor):
        g, real, ref = cls.gdi, ctypes.c_float, ctypes.byref
        for tipo, cor, *n in formas:
            pincel = ctypes.c_void_p()
            if tipo in ("bola", "poligono"):
                g.GdipCreateSolidFill(pegar_cor(cor), ref(pincel))
                if tipo == "bola":
                    x, y, r = n
                    g.GdipFillEllipse(tela, pincel, real(x - r), real(y - r), real(2 * r), real(2 * r))
                else:
                    pontos = (PontoF * len(n))(*n)
                    g.GdipFillPolygon(tela, pincel, pontos, len(n), 0)
                g.GdipDeleteBrush(pincel)
                continue
            g.GdipCreatePen1(pegar_cor(cor), real(n[0]), 2, ref(pincel))
            if tipo == "linha":
                g.GdipSetPenStartCap(pincel, 2)
                g.GdipSetPenEndCap(pincel, 2)
                g.GdipDrawLine(tela, pincel, *map(real, n[1:]))
            elif tipo == "arcos":  # vários iguais: espessura, x, y, raio, abertura, inícios
                _, x, y, r, abertura, inicios = n
                for inicio in inicios:
                    g.GdipDrawArc(tela, pincel, real(x - r), real(y - r), real(2 * r), real(2 * r), real(inicio), real(abertura))
            else:  # arco: espessura, x, y, raio, início, abertura
                _, x, y, r, inicio, abertura = n
                g.GdipDrawArc(tela, pincel, real(x - r), real(y - r), real(2 * r), real(2 * r), real(inicio), real(abertura))
            g.GdipDeletePen(pincel)

    @classmethod
    def pintar(cls, largura, altura, fundo, formas):
        if not cls.gdi:
            cls.iniciar()
        g, real, ref = cls.gdi, ctypes.c_float, ctypes.byref
        passo = (largura * 3 + 3) & ~3
        memoria = ctypes.create_string_buffer(passo * altura)
        figura, tela = ctypes.c_void_p(), ctypes.c_void_p()
        g.GdipCreateBitmapFromScan0(largura, altura, passo, 0x21808, memoria, ref(figura))
        g.GdipGetImageGraphicsContext(figura, ref(tela))
        g.GdipSetSmoothingMode(tela, 4)
        g.GdipSetPixelOffsetMode(tela, 4)
        g.GdipGraphicsClear(tela, cls.cor(fundo))
        cls.desenhar(tela, formas, cls.cor)
        g.GdipDeleteGraphics(tela)
        g.GdipDisposeImage(figura)
        dados = memoria.raw
        if passo != largura * 3:
            dados = b"".join(dados[i * passo:i * passo + largura * 3] for i in range(altura))
        return b"P6 %d %d 255\n" % (largura, altura) + dados


def figura(tela, largura, altura, fundo, *formas, guardar=True):
    """Imagem pronta para o canvas. As que se repetem ficam guardadas."""
    raiz = tela.winfo_toplevel()
    raiz = raiz.master or raiz
    prontas = raiz.__dict__.setdefault("figuras", {})
    chave = largura, altura, fundo, formas
    if chave in prontas:
        return prontas[chave]
    imagem = tk.PhotoImage(master=raiz, data=Suave.pintar(largura, altura, fundo, formas), format="PPM")
    if guardar:
        prontas[chave] = imagem
    return imagem


def circulo(tela, x, y, raio, fundo, cheio="", contorno="", tags=""):
    lado = int(raio * 2 + 3)
    meio = lado / 2
    formas = [("bola", cheio, meio, meio, raio)] if cheio else []
    if contorno:
        formas.append(("arco", contorno, 1.2, meio, meio, raio, 0, 360))
    return tela.create_image(round(x - meio), round(y - meio), image=figura(tela, lado, lado, fundo, *formas), anchor="nw",
                             tags=tags)


def desenhar_clima(tela, tipo, x, y, escala, fundo):
    """Sol, lua, nuvem, chuva ou raio, desenhados em volta de (x, y)."""
    formas = []

    def lugar(dx, dy):
        return (17 + dx) * escala, (17 + dy) * escala

    def bola(dx, dy, raio, cor):
        formas.append(("bola", cor, *lugar(dx, dy), raio * escala))
    if tipo == "sol":
        bola(0, 0, 11, "#ffcf4a")
    elif tipo == "lua":
        bola(0, 0, 11, "#e8eefc")
        bola(5, -4, 9, fundo)
    else:
        if tipo == "parcial":
            bola(7, -7, 8, "#ffcf4a")
        nuvem = "#c9d6e2" if tipo in ("parcial", "nuvem") else "#8fa3b5"
        for dx, dy, raio in ((-8, 2, 7), (0, -2, 9), (9, 2, 7), (0, 4, 6)):
            bola(dx, dy, raio, nuvem)
        if tipo == "chuva":
            for dx in (-7, 0, 7):
                formas.append(("linha", AZUL, 2, *lugar(dx, 13), *lugar(dx - 3, 18)))
        elif tipo == "raio":
            pontos = ((2, 6), (-4, 14), (1, 14), (-2, 21), (6, 11), (1, 11))
            formas.append(("poligono", "#ffcf4a", *(lugar(*ponto) for ponto in pontos)))
    tela.create_image(round(x - 17 * escala), round(y - 17 * escala), anchor="nw", tags="info",
                      image=figura(tela, math.ceil(34 * escala), math.ceil(40 * escala), fundo, *formas))


def caixa_redonda(tela, x1, y1, x2, y2, raio, fill, outline="", tags="", fundo=None):
    """Retângulo de cantos suaves: quatro cantinhos em imagem e o resto liso. Devolve o item de cima."""
    x1, y1, x2, y2 = map(round, (x1, y1, x2, y2))
    r, fundo = int(min(raio, (x2 - x1) / 2, (y2 - y1) / 2)), fundo or tela["bg"]
    for a, b, c, d in ((x1 + r, y1, x2 - r, y2), (x1, y1 + r, x1 + r, y2 - r), (x2 - r, y1 + r, x2, y2 - r)):
        if c > a and d > b:
            item = tela.create_rectangle(a, b, c, d, fill=fill, outline="", tags=tags)
    if outline:
        for a, b, c, d in ((x1 + r, y1, x2 - r, y1 + 1), (x1 + r, y2 - 1, x2 - r, y2), (x1, y1 + r, x1 + 1, y2 - r),
                           (x2 - 1, y1 + r, x2, y2 - r)):
            tela.create_rectangle(a, b, c, d, fill=outline, outline="", tags=tags)
    for x, y, cx, cy in ((x1, y1, r, r), (x2 - r, y1, 0, r), (x1, y2 - r, r, 0), (x2 - r, y2 - r, 0, 0)):
        formas = [("bola", fill, cx, cy, r)]
        if outline:
            formas.append(("arco", outline, 1, cx, cy, r - 0.5, 0, 360))
        item = tela.create_image(x, y, image=figura(tela, r, r, fundo, *formas), anchor="nw", tags=tags)
    return item


def titulo_escuro(janela):
    """Barra de título escura, quando o Windows permite."""
    try:
        janela.update_idletasks()
        ctypes.windll.dwmapi.DwmSetWindowAttribute(int(janela.wm_frame(), 16), 20, ctypes.byref(ctypes.c_int(1)), 4)
    except (AttributeError, OSError, ValueError, tk.TclError):
        pass


def abrir_menu(botao, itens):
    """Menu escuro acima ou abaixo do botão. Cada item é (texto, ação) ou (texto, ação, marcado); None vira uma linha.
    Se a ação for uma lista de itens, abre outro menu ao lado."""
    def montar(pai, itens):
        menu = tk.Menu(pai, tearoff=0, bg=PAINEL, fg=TEXTO, activebackground=BOLHA, activeforeground=TEXTO, bd=0,
                       relief="flat", font=("Segoe UI", 10))
        for item in itens:
            if not item:
                menu.add_separator()
            elif isinstance(item[1], tuple):
                menu.add_cascade(label=f"  {item[0]}  ", menu=montar(menu, item[1]))
            else:
                menu.add_command(label=f"  {item[0]}{'   ✓' if item[2:] and item[2] else ''}  ", command=item[1])
        return menu
    menu = botao.menu = montar(botao, itens)
    menu.tk_popup(botao.winfo_rootx(), botao.winfo_rooty() + botao.winfo_height() + 4)


class Contorno:
    """A pílula com sombra, brilho e a luz que corre na borda."""
    SOBRA = 26  # espaço em volta da pílula para o brilho

    def __init__(self):
        if not Suave.gdi:
            Suave.iniciar()
        self.g = ctypes.WinDLL("gdiplus")
        self.medida, self.paradas = None, {}

    def contorno(self, x, y, largura, altura, raio):
        caminho, lado, real = ctypes.c_void_p(), 2 * raio, ctypes.c_float
        self.g.GdipCreatePath(0, ctypes.byref(caminho))
        for a, b, inicio in ((x, y, 180), (x + largura - lado, y, 270), (x + largura - lado, y + altura - lado, 0), (x, y + altura - lado, 90)):
            self.g.GdipAddPathArc(caminho, real(a), real(b), real(lado), real(lado), real(inicio), real(90))
        self.g.GdipClosePathFigure(caminho)
        return caminho

    def riscar(self, tela, caminho, espessura, cor, forca, luz=None):
        """Contorna a barra. Com "luz" (x, y, alcance), a cor só aparece perto daquele ponto e some aos poucos."""
        ref, real = ctypes.byref, ctypes.c_float
        pena, pincel = ctypes.c_void_p(), ctypes.c_void_p()
        rgb = int(cor[1:], 16)
        cheia = ctypes.c_uint(int(255 * max(0, min(1, forca))) << 24 | rgb)
        if not luz:
            self.g.GdipCreatePen1(cheia, real(espessura), 2, ref(pena))
        else:
            x, y, alcance = luz
            # Um losango: na borda parece igual a um círculo e custa a metade
            pontas = (PontoF * 4)((x - alcance, y), (x, y - alcance), (x + alcance, y), (x, y + alcance))
            self.g.GdipCreatePathGradient(pontas, 4, 4, ref(pincel))
            self.g.GdipSetPathGradientCenterColor(pincel, cheia)
            self.g.GdipSetPathGradientSurroundColorsWithCount(pincel, ref(ctypes.c_uint(rgb)), ref(ctypes.c_int(1)))
            self.g.GdipCreatePen2(pincel, real(espessura), 2, ref(pena))
        self.g.GdipDrawPath(tela, pena, caminho)
        self.g.GdipDeletePen(pena)
        if luz:
            self.g.GdipDeleteBrush(pincel)

    @staticmethod
    def ponto(volta, largura, altura):
        """Lugar da luz no contorno; "volta" vai de 0 a 1, no sentido do relógio."""
        anda = volta % 1 * 2 * (largura + altura)
        for x, y, dx, dy, lado in ((0, 0, 1, 0, largura), (largura, 0, 0, 1, altura), (largura, altura, -1, 0, largura), (0, altura, 0, -1, altura)):
            if anda <= lado:
                return x + dx * anda, y + dy * anda
            anda -= lado
        return 0, 0

    def compor(self, pontos, largura, altura, raio, cor, brilho=0.0, clarao=0.0, atras=None, miolo=FUNDO):
        """Desenha na memória "pontos", com a sobra em volta. "atras": cor do fundo, quando não é para ficar transparente."""
        m, ref, g = self.SOBRA, ctypes.byref, self.g
        total = largura + 2 * m, altura + 2 * m
        figura, tela = ctypes.c_void_p(), ctypes.c_void_p()
        g.GdipCreateBitmapFromScan0(*total, total[0] * 4, 0xE200B, pontos, ref(figura))
        g.GdipGetImageGraphicsContext(figura, ref(tela))
        if atras:
            g.GdipGraphicsClear(tela, ctypes.c_uint(0xFF000000 | int(atras[1:], 16)))
        g.GdipSetSmoothingMode(tela, 4)
        g.GdipSetPixelOffsetMode(tela, 4)
        raio = max(1, min(raio, altura / 2, largura / 2))
        sombra = self.contorno(m, m + 3, largura, altura, raio)
        for espessura in (4, 9, 15, 22):
            self.riscar(tela, sombra, espessura, "#000000", 0.08)
        g.GdipDeletePath(sombra)
        caminho = self.contorno(m, m, largura, altura, raio)
        for espessura, parte in ((5, 1), (11, 0.7), (18, 0.45), (26, 0.28), (35, 0.15)):  # mais fraco longe da borda
            if brilho + clarao > 0.01:
                self.riscar(tela, caminho, espessura, cor, parte * (0.05 * brilho + 0.13 * clarao))
        pincel = ctypes.c_void_p()
        g.GdipCreateSolidFill(ctypes.c_uint(0xFF000000 | int(miolo[1:], 16)), ref(pincel))
        g.GdipFillPath(tela, pincel, caminho)
        g.GdipDeleteBrush(pincel)
        self.riscar(tela, caminho, 1.2, "#ffffff", 0.13)
        if clarao > 0.01:
            self.riscar(tela, caminho, 3, cor, clarao)
        g.GdipDeletePath(caminho)
        g.GdipDeleteGraphics(tela)
        g.GdipDisposeImage(figura)

    def quadro(self, tela, pontos, largura, altura, raio, cor, volta=None, brilho=0.0, clarao=0.0, **cores):
        """Um quadro da animação. A pílula parada é desenhada uma vez e copiada; a cada quadro só muda a luz."""
        m, g = self.SOBRA, self.g
        total = (largura + 2 * m) * (altura + 2 * m) * 4
        brilho, clarao = round(brilho * 6) / 6, round(clarao, 2)
        if self.medida != (largura, altura):
            self.medida, self.paradas = (largura, altura), {}
        if clarao > 0 or brilho not in self.paradas:
            ctypes.memset(pontos, 0, total)
            self.compor(pontos, largura, altura, raio, cor, brilho, clarao, **cores)
            if not clarao:
                self.paradas[brilho] = ctypes.string_at(pontos, total)
        else:
            ctypes.memmove(pontos, self.paradas[brilho], total)
        if volta is None:
            return
        x, y = self.ponto(volta, largura, altura)
        luz = m + x, m + y, max(110, largura * 0.42)
        caminho = self.contorno(m, m, largura, altura, max(1, min(raio, altura / 2, largura / 2)))
        g.GdipSetClipPath(tela, caminho, 4)  # o brilho fica só do lado de fora
        for espessura, parte in ((9, 0.9), (26, 0.45)):
            self.riscar(tela, caminho, espessura, cor, parte * (0.18 + 0.14 * brilho), luz)
        g.GdipResetClip(tela)
        self.riscar(tela, caminho, 2.4, "#f2fdff", 1, luz)
        g.GdipDeletePath(caminho)

    def imagem(self, largura, altura, raio, cor, **resto):
        """A mesma pílula, pronta para um canvas de fundo FUNDO."""
        total = largura + 2 * self.SOBRA, altura + 2 * self.SOBRA
        memoria = ctypes.create_string_buffer(total[0] * total[1] * 4)
        self.compor(ctypes.cast(memoria, ctypes.c_void_p), largura, altura, raio, cor, atras=FUNDO, **resto)
        pontos, dados = memoria.raw, bytearray(total[0] * total[1] * 3)
        for cada in range(3):  # o Windows guarda azul, verde e vermelho; o tkinter lê ao contrário
            dados[cada::3] = pontos[2 - cada::4]
        return b"P6 %d %d 255\n" % total + bytes(dados)


def onda_de_voz(nivel, estado, altura, cor, tempo):
    """Cinco riscos que tremem com a voz de quem está falando; em silêncio viram pontinhos.
    Recebe a força do quadro anterior, feito há "tempo" segundos, e devolve a nova, com o desenho."""
    agora, forca = time.monotonic(), 0.0
    if estado == "fala":
        forca = locutor.nivel if locutor and locutor.estado else 0.0
    elif estado == "ouvindo" and Escuta.atual:
        forca = Escuta.atual.forca()
    nivel += (forca - nivel) * (1 - math.exp(-tempo * (40 if forca > nivel else 11)))  # sobe rápido e desce macio
    formas = []
    for i, peso in enumerate((0.6, 0.85, 1.0, 0.8, 0.55)):
        meia = (altura / 2 - 2) * nivel * peso * (0.62 + 0.38 * math.sin(agora * (23 + 3.7 * i) + i * 1.9))
        if estado == "pensando":  # uma ondinha passando pelos pontos
            meia = 4 * max(0.0, math.sin(agora * 9 - i * 0.8))
        x, meia = 4 + 7 * i, max(0.05, meia)
        formas.append(("linha", cor, 3, x, altura / 2 - meia, x, altura / 2 + meia))
    return nivel, formas


class Superficie:
    """Memória de desenho do Windows, com o GDI+ por cima. Copiar dela para a tela custa quase nada."""
    gdi32 = user32 = None

    @classmethod
    def iniciar(cls):
        # Cópias só desta classe: os tipos declarados aqui não mudam as chamadas do resto do programa
        cls.gdi32, cls.user32 = ctypes.WinDLL("gdi32"), ctypes.WinDLL("user32")
        p, n, u = ctypes.c_void_p, ctypes.c_int, ctypes.c_uint
        for funcao, volta, tipos in (
                (cls.gdi32.CreateCompatibleDC, p, [p]), (cls.gdi32.CreateDIBSection, p, [p, p, u, p, p, u]),
                (cls.gdi32.SelectObject, p, [p, p]), (cls.gdi32.DeleteObject, n, [p]),
                (cls.gdi32.BitBlt, n, [p, n, n, n, n, p, n, n, u]), (cls.user32.GetDC, p, [p]), (cls.user32.ReleaseDC, n, [p, p]),
                (cls.user32.UpdateLayeredWindow, n, [p, p, p, p, p, p, u, p, u])):
            funcao.restype, funcao.argtypes = volta, tipos

    def __init__(self):
        if not self.gdi32:
            self.iniciar()
        if not Suave.gdi:
            Suave.iniciar()
        self.dc = self.gdi32.CreateCompatibleDC(None)
        self.tamanho, self.mapa, self.antigo, self.guardado = None, None, None, None

    def preparar(self, largura, altura):
        """A memória só é refeita quando o tamanho muda."""
        if self.tamanho == (largura, altura):
            return
        g, ref = Suave.gdi, ctypes.byref
        if self.mapa:
            g.GdipDeleteGraphics(self.tela)
            g.GdipDisposeImage(self.figura)
            self.gdi32.SelectObject(self.dc, self.antigo)
            self.gdi32.DeleteObject(self.mapa)
            self.mapa = self.tamanho = None
        cabecalho = struct.pack("<IiiHHIIiiII", 40, largura, -altura, 1, 32, 0, 0, 0, 0, 0, 0)
        self.pontos, self.figura, self.tela = ctypes.c_void_p(), ctypes.c_void_p(), ctypes.c_void_p()
        self.mapa = self.gdi32.CreateDIBSection(self.dc, cabecalho, 0, ref(self.pontos), None, 0)
        if not self.mapa:
            raise OSError("sem memória para a animação")
        self.antigo = self.gdi32.SelectObject(self.dc, self.mapa)
        g.GdipCreateBitmapFromScan0(largura, altura, largura * 4, 0xE200B, self.pontos, ref(self.figura))
        g.GdipGetImageGraphicsContext(self.figura, ref(self.tela))
        g.GdipSetSmoothingMode(self.tela, 4)
        g.GdipSetPixelOffsetMode(self.tela, 4)
        self.tamanho = largura, altura

    def copiar(self, janela, largura, altura, x=0, y=0):
        """Mostra o pedaço que começa em (x, y) dentro de uma janela."""
        destino = self.user32.GetDC(janela)
        if destino:
            self.gdi32.BitBlt(destino, 0, 0, largura, altura, self.dc, x, y, 0x00CC0020)
            self.user32.ReleaseDC(janela, destino)

    def mostrar(self, janela, largura, altura, fundo, formas, paradas=()):
        """"paradas": formas que nunca mudam, desenhadas uma vez só e copiadas a cada quadro."""
        self.preparar(largura, altura)
        if paradas and self.guardado and self.guardado[0] == (largura, altura, paradas):
            ctypes.memmove(self.pontos, self.guardado[1], largura * altura * 4)
        else:
            Suave.gdi.GdipGraphicsClear(self.tela, Suave.cor_certa(fundo))
            Suave.desenhar(self.tela, paradas, Suave.cor_certa)
            if paradas:
                self.guardado = (largura, altura, paradas), ctypes.string_at(self.pontos, largura * altura * 4)
        Suave.desenhar(self.tela, formas, Suave.cor_certa)
        self.copiar(janela, largura, altura)


class Motor:
    """Faz as animações em sincronia com o monitor (60, 144, 165, 240 Hz...), sem esperar pelo resto do programa.
    Cada desenhista é chamado a cada quadro com (relógio, segundos desde o último, número do quadro) e devolve True se está se mexendo."""
    def __init__(self):
        self.desenhistas, self.vivo, self.na_frente = [], True, True
        threading.Thread(target=self.rodar, daemon=True).start()

    def rodar(self):
        try:
            esperar_monitor = ctypes.WinDLL("dwmapi").DwmFlush
        except (OSError, AttributeError):
            esperar_monitor = lambda: 1
        antes, numero, meu = time.perf_counter(), 0, os.getpid()
        while self.vivo:
            if esperar_monitor():
                time.sleep(0.015)
            agora = time.perf_counter()
            if agora - antes < 0.002:  # com a tela desligada o Windows não espera
                time.sleep(0.015)
                agora = time.perf_counter()
            tempo, antes = min(0.1, agora - antes), agora
            numero += 1
            if numero % 30 == 0:
                try:
                    self.na_frente = win32process.GetWindowThreadProcessId(win32gui.GetForegroundWindow())[1] == meu
                except win32gui.error:
                    self.na_frente = False
            mexeu = False
            for desenhista in tuple(self.desenhistas):
                try:
                    mexeu = desenhista(agora, tempo, numero) or mexeu
                except Exception as erro:  # um desenho com problema não pode parar os outros nem o programa
                    self.desenhistas.remove(desenhista)
                    print(f"(Uma animação parou: {type(erro).__name__}.)")
            if not mexeu:
                time.sleep(0.03)  # nada à vista: descansa


class Halo(Contorno):
    """Janela por trás da barra, com transparência de verdade: bordas lisas, sombra, brilho e a luz que corre no contorno.
    O tkinter só sabe deixar um ponto todo visível ou todo invisível, por isso ela é desenhada direto pelo Windows."""
    def __init__(self):
        super().__init__()
        estilo = (win32con.WS_EX_LAYERED | win32con.WS_EX_TRANSPARENT | win32con.WS_EX_TOPMOST | win32con.WS_EX_TOOLWINDOW
                  | 0x08000000)  # o último: nunca rouba o foco
        self.janela = win32gui.CreateWindowEx(estilo, "Static", "", win32con.WS_POPUP, 0, 0, 1, 1, 0, 0, 0, None)
        self.superficie, self.visivel, self.vez = Superficie(), False, threading.Lock()

    def desenhar(self, acima, x, y, largura, altura, raio, cor, volta=None, brilho=0.0, clarao=0.0, mover=True):
        """"volta": onde está a luz (None: sem luz). "brilho": força do brilho em volta. "clarao": contorno todo aceso."""
        m = self.SOBRA
        largura, altura = round(largura), round(altura)
        total = largura + 2 * m, altura + 2 * m
        lugar, medida, origem = (ctypes.c_long * 2)(round(x) - m, round(y) - m), (ctypes.c_long * 2)(*total), (ctypes.c_long * 2)(0, 0)
        mistura = (ctypes.c_ubyte * 4)(0, 0, 255, 1)
        with self.vez:  # a barra desenha enquanto muda de tamanho; parada, quem desenha é o motor
            if not mover and (not self.visivel or self.superficie.tamanho != total):
                return  # a barra mudou ou sumiu neste instante
            self.superficie.preparar(*total)
            self.quadro(self.superficie.tela, self.superficie.pontos, largura, altura, raio, cor, volta, brilho, clarao)
            # Sem mover, o Windows não manda avisos para a janela, e o motor nunca fica esperando por ela
            if not Superficie.user32.UpdateLayeredWindow(self.janela, None, lugar if mover else None, medida if mover else None,
                                                         self.superficie.dc, origem, 0, mistura, 2):
                raise OSError("o Windows não desenhou o brilho da barra")
        if not self.visivel:
            self.visivel = True
            win32gui.ShowWindow(self.janela, win32con.SW_SHOWNOACTIVATE)
            # Logo atrás da barra, sem tirar o foco de ninguém
            win32gui.SetWindowPos(self.janela, acima, 0, 0, 0, 0, win32con.SWP_NOMOVE | win32con.SWP_NOSIZE | win32con.SWP_NOACTIVATE)

    def esconder(self):
        if self.visivel:
            self.visivel = False
            win32gui.ShowWindow(self.janela, win32con.SW_HIDE)


class Barra:
    """Pílula preta flutuando no topo da tela: aparece quando o Jarvis é chamado e some sozinha."""
    LARGURA, ALTURA = 640, 400  # o maior cartão é o da ajuda
    DISTANCIA = 12              # espaço entre a pílula e o topo da tela
    LINHA = 46                  # altura da pílula com uma linha de texto
    RAIO = 23
    LUZES = {"ouvindo": "#ff453a", "pensando": "#ffb340", "fala": "#3ddc97"}  # a bolinha ao lado do reator
    CARTOES = ("hora", "clima", "tarefas", "noticias", "lembrete", "ajuda", "pesquisa")  # os outros estados são uma linha de texto
    TRANSPARENTE = "#010203"
    CAIXA = "#13283c"
    AVISO = 32  # altura da linha "pode continuar"

    def __init__(self, raiz, ao_clicar, ao_encerrar, motor=None, motor_luz=None):
        self.topo = tk.Toplevel(raiz, bg=self.TRANSPARENTE)
        self.topo.withdraw()
        self.topo.overrideredirect(True)
        self.topo.attributes("-topmost", True, "-transparentcolor", self.TRANSPARENTE)
        self.x = (self.topo.winfo_screenwidth() - self.LARGURA) // 2
        self.topo.geometry(f"{self.LARGURA}x{self.ALTURA}+{self.x}+{self.DISTANCIA}")
        self.tela = tk.Canvas(self.topo, bg=self.TRANSPARENTE, highlightthickness=0, cursor="hand2")
        self.tela.pack(fill="both", expand=True)
        self.ao_clicar, self.ao_encerrar = ao_clicar, ao_encerrar
        self.tela.bind("<Button-1>", self.clicou)
        self.tela.bind("<Button-3>", lambda evento: (parar_alarme(), self.esconder()))
        self.estado, self.dados = None, None
        self.tamanho = self.alvo = (120, 8)
        self.some_em = None
        self.visivel = self.seguindo = False
        self.antes = 0.0
        self.desenhado = None  # o que já está na tela, para não redesenhar à toa
        self.pulso = self.onda = None
        self.nivel, self.acendeu, self.volta = 0.0, 0.0, 0.0
        try:
            self.halo = Halo()
        except (OSError, AttributeError, win32gui.error):
            self.halo = None  # sem o brilho, a barra continua funcionando
        # Reator e onda de voz são janelinhas que o motor pinta
        self.quadros, self.pintura = {}, Superficie()
        for nome in ("pulso", "onda"):
            item = self.quadros[nome] = tk.Frame(self.tela, bg=FUNDO, cursor="hand2")
            item.janela = item.winfo_id()
            item.bind("<Button-1>", lambda evento, item=item: self.clicou(types.SimpleNamespace(
                x=evento.x + item.winfo_x(), y=evento.y + item.winfo_y())))
        self.brilhando = None  # o que o motor precisa para o halo, com a barra parada
        motor = motor or Motor()
        motor.desenhistas.append(self.quadro)
        (motor_luz or motor).desenhistas.append(self.quadro_luz)

    def clicou(self, evento):
        """Clique numa manchete abre a notícia; no X, encerra a conversa; no resto da barra, abre o Jarvis."""
        if any("encerrar" in self.tela.gettags(item) for item in self.tela.find_overlapping(evento.x, evento.y, evento.x, evento.y)):
            self.esconder()
            self.ao_encerrar()
            return
        if parar_alarme():
            self.esconder()
            return
        linha = (evento.y - 36) // 54
        noticias = self.dados["lista"] if self.estado == "noticias" else []
        self.esconder()
        if 0 <= linha < len(noticias) and noticias[linha]["link"].startswith("https://"):
            webbrowser.open(noticias[linha]["link"])
        else:
            self.ao_clicar()

    def mostrar(self, estado, dados=None):
        if estado == "esconder":
            self.esconder()
            return
        if estado == "continuar":  # o Jarvis respondeu e segue ouvindo: o cartão da resposta fica até a conversa acabar
            if self.visivel and (self.estado in self.CARTOES or (self.estado, self.dados) == ("ouvindo", "Pode continuar...")):
                self.some_em = None
                if self.estado in self.CARTOES and not self.seguindo:  # o cartão ganha uma linha avisando que ele ouve
                    self.seguindo, self.desenhado = True, None
                    self.alvo = (self.alvo[0], self.alvo[1] + self.AVISO)
                return
            estado, dados = "ouvindo", "Pode continuar..."
        if estado == "fim" and self.seguindo:  # a conversa acabou: tira o aviso
            self.seguindo, self.desenhado = False, None
            self.alvo = (self.alvo[0], self.alvo[1] - self.AVISO)
        if estado == "fim":  # o Jarvis terminou: os cartões ficam mais tempo para dar para ler
            self.some_em = time.time() + ({"lembrete": 30, "ajuda": 15, "pesquisa": 12}.get(self.estado, 6)
                                          if self.estado in self.CARTOES else 1.5)
            return
        if estado == "ouvindo" and (self.estado != "ouvindo" or not self.visivel):
            self.acendeu = time.monotonic()  # o contorno acende inteiro: é a vez da pessoa falar
        self.estado, self.dados, self.some_em = estado, dados, None
        self.desenhado, self.seguindo = None, False
        if estado == "clima":
            self.alvo = (480, 184)
        elif estado == "hora":
            self.alvo = (300, 84)
        elif estado == "lembrete":
            self.alvo = (400, 84)
        elif estado == "pesquisa":
            medida = self.tela.create_text(0, 0, text=self.resumo(), font=("Segoe UI", 11), width=430, anchor="nw")
            self.alvo = (480, self.tela.bbox(medida)[3] + 74)
            self.tela.delete(medida)
        elif estado == "ajuda":
            self.alvo = (440, 46 + 23 * len(AJUDA_CURTA))
        elif estado == "tarefas":
            self.alvo = (400, 50 + 26 * max(1, min(len(dados), 5)) + (18 if len(dados) > 5 else 0))
        elif estado == "noticias":
            self.alvo = (500, 46 + 54 * len(dados["lista"]))
        else:
            texto = self.texto()
            medida = self.tela.create_text(0, 0, text=texto, font=("Segoe UI", 11), width=380)
            esquerda, cima, direita, baixo = self.tela.bbox(medida)
            self.tela.delete(medida)
            # A largura quase não muda enquanto o texto cresce, para a pílula não ficar pulando
            self.alvo = (max(430, direita - esquerda + 206), max(self.LINHA, baixo - cima + 26))
        if not self.visivel:
            self.visivel = True
            self.tamanho, self.nivel = (120, 8), 0.0
            self.topo.deiconify()
            self.topo.attributes("-topmost", True)
            self.animar()

    def texto(self):
        texto = {"ouvindo": self.dados or "Pode falar...", "pensando": self.dados, "fala": self.dados}[self.estado] or ""
        return texto if len(texto) <= 150 else texto[:147] + "..."

    def esconder(self):
        self.visivel = False
        self.estado = None
        self.topo.withdraw()
        if self.halo:
            self.halo.esconder()

    def animar(self):
        if not self.visivel:
            return
        agora = time.monotonic()
        tempo, self.antes = min(0.1, agora - self.antes), agora
        saindo = self.some_em is not None and time.time() > self.some_em
        alvo = (120, 0) if saindo else self.alvo
        parte = 1 - math.exp(-tempo * 15)
        self.tamanho = tuple(a if abs(a - t) < 2 else t + (a - t) * parte for t, a in zip(self.tamanho, alvo))
        if saindo and self.tamanho[1] < 4:
            self.esconder()
            return
        pronto = self.tamanho == self.alvo and not saindo
        cena = (self.tamanho, pronto, time.strftime("%H:%M") if self.estado == "hora" else None)
        mudou = cena != self.desenhado
        if mudou:
            self.desenhar(pronto, saindo)
            self.desenhado = cena
        viva = not saindo and (self.estado not in self.CARTOES or self.seguindo)  # em conversa: a luz corre no contorno
        if mudou:
            self.brilhando = None
            self.iluminar(viva)
        if pronto and viva and self.halo:
            self.brilhando = self.tamanho
        self.topo.after(30 if pronto else 8, self.animar)

    def iluminar(self, viva, tamanho=None):
        """Brilho em volta da barra. Com "tamanho", é o motor quem está chamando."""
        halo = self.halo
        if not halo:
            return
        largura, altura = tamanho or self.tamanho
        falando = self.estado == "fala" and not self.seguindo
        clarao = max(0.0, 1 - (time.monotonic() - self.acendeu) / 0.5) if viva and not falando else 0.0
        try:
            if not tamanho:
                self.tela.update_idletasks()  # a barra e o brilho mudam de tamanho juntos
            halo.desenhar(0 if tamanho else int(self.topo.wm_frame(), 16), self.x + (self.LARGURA - largura) / 2, self.DISTANCIA, largura, altura,
                          self.RAIO, AZUL, self.volta if viva else None, 0.35 + self.nivel if viva else 0.0, clarao, mover=not tamanho)
        except (OSError, win32gui.error, tk.TclError):
            self.halo = self.desenhado = self.brilhando = None
            if not tamanho:
                halo.esconder()

    def quadro(self, agora, tempo, numero):
        """Um quadro da animação, chamado pelo motor."""
        if not self.visivel:
            return False
        estado, pulso, onda, brilhando = self.estado, self.pulso, self.onda, self.brilhando
        if estado is None:
            return False
        self.volta += tempo / (1.3 if estado == "pensando" else 2.6)
        if pulso:
            raio = pulso
            meio, r = raio + 2, raio * (0.42 + 0.14 * math.sin(agora * 9))
            self.pintura.mostrar(self.quadros["pulso"].janela, meio * 2, meio * 2, FUNDO, (("arco", AZUL, 2, meio, meio, raio, 0, 360), ("bola", "#bff3ff", meio, meio, r)))
        if onda:
            altura, cor = onda
            self.nivel, riscos = onda_de_voz(self.nivel, "ouvindo" if self.seguindo else estado, altura, cor, tempo)
            self.pintura.mostrar(self.quadros["onda"].janela, 36, altura, FUNDO, riscos)
        return True

    def quadro_luz(self, agora, tempo, numero):
        """A luz que corre no contorno. Fica em outro motor: é o que mais pesa, e assim não atrasa o resto."""
        brilhando = self.brilhando
        if not self.visivel or not brilhando:
            return False
        if numero % 3 == 1:  # não precisa de tantos quadros
            self.iluminar(True, brilhando)
        return True

    def desenhar(self, pronto, saindo=False):
        c, (largura, altura) = self.tela, self.tamanho
        c.delete("all")
        antes, self.pulso, self.onda = (self.pulso, self.onda), None, None
        x1, x2 = (self.LARGURA - largura) / 2, (self.LARGURA + largura) / 2
        # As bordas lisas são do halo; aqui fica só o miolo, um pouco menor
        borda = 2 if self.halo else 0
        a, b, d, raio = x1 + borda, x2 - borda, altura - borda, max(0, min(self.RAIO, altura / 2) - borda)
        pontos = []
        for cx, cy, inicio in ((b - raio, d - raio, 0), (a + raio, d - raio, 90), (a + raio, borda + raio, 180), (b - raio, borda + raio, 270)):
            for grau in range(inicio, inicio + 91, 10):
                angulo = math.radians(grau)
                pontos += [cx + raio * math.cos(angulo), cy + raio * math.sin(angulo)]
        c.create_polygon(pontos, fill=FUNDO, outline="" if self.halo else "#1b6f8f")
        if self.estado not in self.CARTOES:
            if not saindo and altura > 32 and largura > self.alvo[0] * 0.8:  # o texto não pisca enquanto a pílula cresce
                self.pintar_linha(x1, x2, altura)
        elif pronto:
            getattr(self, "pintar_" + self.estado)(x1, x2, altura - (self.AVISO if self.seguindo else 0))
            if self.seguindo:
                y = altura - 20
                self.ondular(x1 + 38, y, 20, AZUL)
                c.create_text(x1 + 64, y, text="ouvindo... pode falar", anchor="w", fill=AZUL, font=("Segoe UI", 9, "bold"))
                if self.estado != "pesquisa":  # o cartão da pesquisa já tem o botão em cima
                    self.pintar_encerrar(x2 - 16, y)
        for nome, tinha, tem in zip(("pulso", "onda"), antes, (self.pulso, self.onda)):
            if tinha and not tem:
                self.quadros[nome].place_forget()

    def reator(self, x, y, raio):
        lado = raio * 2 + 4
        self.quadros["pulso"].place(x=round(x) - lado // 2, y=round(y) - lado // 2, width=lado, height=lado)
        self.pulso = raio

    def ondular(self, x, y, altura, cor):
        """Onda de voz com o centro em (x, y)."""
        self.quadros["onda"].place(x=round(x) - 18, y=round(y) - altura // 2, width=36, height=altura)
        self.onda = altura, cor

    def pintar_encerrar(self, x, y):
        """Botão de encerrar a conversa, terminando em x."""
        texto = self.tela.create_text(x - 10, y, text="✕  Encerrar", anchor="e", fill="#ffb4a8", font=("Segoe UI", 9), tags="encerrar")
        a, b, c, d = self.tela.bbox(texto)
        caixa_redonda(self.tela, a - 10, y - 11, x, y + 11, 11, self.CAIXA, tags="encerrar", fundo=FUNDO)
        self.tela.tag_raise(texto)

    def pintar_linha(self, x1, x2, altura):
        y = altura / 2
        self.reator(x1 + 28, y, 10)
        circulo(self.tela, x1 + 53, y, 4.5, FUNDO, self.LUZES[self.estado])
        esperando = self.estado == "ouvindo" and self.dados in (None, "", "Pode continuar...")
        self.tela.create_text(x1 + 68, y, text=self.texto(), anchor="w", fill=APAGADO if esperando or self.estado == "pensando" else TEXTO,
                              font=("Segoe UI", 11), width=380)
        self.ondular(x2 - 106, y, 30, "#f2fdff")
        self.botao_redondo(x2 - 62, y, "\ue740", "abrir")
        self.botao_redondo(x2 - 27, y, "\ue711", "encerrar")

    def botao_redondo(self, x, y, icone, tag):
        """Abrir a janela do Jarvis ou encerrar a conversa. Os ícones são os do próprio Windows."""
        circulo(self.tela, x, y, 13.5, FUNDO, self.CAIXA, tags=tag)
        self.tela.create_text(x, y, text=icone, fill="#c4d3de", font=("Segoe MDL2 Assets", 8), tags=tag)

    def pintar_hora(self, x1, x2, altura):
        agora = datetime.datetime.now()
        self.reator(x1 + 44, altura / 2, 20)
        self.tela.create_text(x1 + 84, altura / 2 - 11, text=agora.strftime("%H:%M"), anchor="w", fill=TEXTO,
                              font=("Segoe UI", 24, "bold"))
        self.tela.create_text(x1 + 86, altura / 2 + 21, text=f"{DIAS[agora.weekday()]}, {agora:%d/%m/%Y}",
                              anchor="w", fill=AZUL, font=("Segoe UI", 10))

    def pintar_clima(self, x1, x2, altura):
        c, d = self.tela, self.dados
        hoje = d["dias"][0]
        desenhar_clima(c, d["desenho"], x1 + 46, 42, 1.5, FUNDO)
        c.create_text(x1 + 86, 32, text=f"{d['graus']}°", anchor="w", fill=TEXTO, font=("Segoe UI", 24, "bold"))
        c.create_text(x1 + 88, 64, text=d["texto"].capitalize(), anchor="w", fill=APAGADO, font=("Segoe UI", 9))
        c.create_text(x2 - 20, 24, text=d["cidade"], anchor="e", fill=AZUL, font=("Segoe UI", 12, "bold"))
        c.create_text(x2 - 20, 45, text=f"Máx {hoje['max']}°  ·  Mín {hoje['min']}°", anchor="e", fill=TEXTO,
                      font=("Segoe UI", 9))
        c.create_text(x2 - 20, 64, text=f"Chuva {hoje['chuva']}%  ·  Sensação {d['sensacao']}°", anchor="e",
                      fill=APAGADO, font=("Segoe UI", 9))
        vao = (x2 - x1 - 32) / 5
        for i, hora in enumerate(d["horas"]):
            x = x1 + 16 + vao * (i + 0.5)
            caixa_redonda(c, x - vao / 2 + 4, 82, x + vao / 2 - 4, altura - 12, 8, self.CAIXA, fundo=FUNDO)
            c.create_text(x, 94, text=hora["hora"], fill=APAGADO, font=("Segoe UI", 8))
            desenhar_clima(c, hora["desenho"], x, 117, 0.75, self.CAIXA)
            c.create_text(x, 142, text=f"{hora['graus']}°", fill=TEXTO, font=("Segoe UI", 11, "bold"))
            c.create_text(x, 160, text=f"{hora['chuva']}%", fill=AZUL, font=("Segoe UI", 8))

    def pintar_lembrete(self, x1, x2, altura):
        hora = datetime.datetime.fromtimestamp(self.dados["quando"])
        self.reator(x1 + 44, altura / 2, 20)
        self.tela.create_text(x1 + 84, 28, text=f"{self.dados.get('tipo', 'lembrete').upper()}  ·  {hora:%H:%M}" + ("  ·  clique para parar" if self.dados.get("tocando") else ""), anchor="w", fill=AZUL,
                              font=("Segoe UI", 9, "bold"))
        self.tela.create_text(x1 + 84, 52, text=encurtar(self.tela, self.dados["texto"], ("Segoe UI", 14, "bold"), x2 - x1 - 108),
                              anchor="w", fill=TEXTO, font=("Segoe UI", 14, "bold"))

    def resumo(self):
        texto = self.dados["resumo"]
        return texto if len(texto) <= 330 else texto[:327] + "..."

    def pintar_pesquisa(self, x1, x2, altura):
        fontes = self.dados["fontes"] or []
        self.reator(x1 + 26, 23, 9)
        self.tela.create_text(x1 + 44, 23, text="PESQUISA" if self.dados["pesquisou"] else "RESPOSTA", anchor="w", fill=AZUL,
                              font=("Segoe UI", 9, "bold"))
        self.pintar_encerrar(x2 - 16, 21)
        self.tela.create_text(x1 + 26, 42, text=self.resumo(), anchor="nw", fill=TEXTO, font=("Segoe UI", 11), width=430)
        sites = "  ·  ".join(dict.fromkeys(dominio(item["link"]) for item in fontes)) or "Sem fontes: resposta da própria IA"
        self.tela.create_text(x1 + 26, altura - 18, text=encurtar(self.tela, sites, ("Segoe UI", 9), 420), anchor="w",
                              fill=APAGADO, font=("Segoe UI", 9))

    def pintar_ajuda(self, x1, x2, altura):
        self.reator(x1 + 26, 20, 8)
        self.tela.create_text(x1 + 44, 20, text='DIGA "JARVIS" E...', anchor="w", fill=AZUL, font=("Segoe UI", 10, "bold"))
        for i, linha in enumerate(AJUDA_CURTA):
            self.tela.create_text(x1 + 44, 48 + 23 * i, text=linha, anchor="w", fill=TEXTO, font=("Segoe UI", 10))

    def pintar_tarefas(self, x1, x2, altura):
        c = self.tela
        self.reator(x1 + 26, 22, 8)
        c.create_text(x1 + 44, 22, text="SEU DIA", anchor="w", fill=AZUL, font=("Segoe UI", 10, "bold"))
        if not self.dados:
            c.create_text(x1 + 44, 52, text="Nenhuma tarefa por aqui.", anchor="w", fill=APAGADO, font=("Segoe UI", 11))
        for i, tarefa in enumerate(self.dados[:5]):
            y = 52 + 26 * i
            circulo(c, x1 + 26, y, 8.5, FUNDO, contorno=AZUL)
            c.create_text(x1 + 26, y, text=str(i + 1), fill=AZUL, font=("Segoe UI", 8))
            c.create_text(x1 + 44, y, text=encurtar(self.tela, tarefa, ("Segoe UI", 11), x2 - x1 - 64), anchor="w",
                          fill=TEXTO, font=("Segoe UI", 11))
        if len(self.dados) > 5:
            c.create_text(x1 + 44, altura - 16, text=f"e mais {len(self.dados) - 5}", anchor="w", fill=APAGADO,
                          font=("Segoe UI", 9))

    def pintar_noticias(self, x1, x2, altura):
        c = self.tela
        self.reator(x1 + 26, 20, 8)
        c.create_text(x1 + 44, 20, text="NOTÍCIAS", anchor="w", fill=AZUL, font=("Segoe UI", 10, "bold"))
        c.create_text(x2 - 20, 20, text="clique para abrir", anchor="e", fill=APAGADO, font=("Segoe UI", 8))
        for i, noticia in enumerate(self.dados["lista"]):
            y, lendo = 36 + 54 * i, i == self.dados["atual"]
            if lendo:
                caixa_redonda(c, x1 + 12, y, x2 - 12, y + 52, 8, self.CAIXA, fundo=FUNDO)
            c.create_text(x1 + 24, y + 3, text=encurtar(self.tela, noticia["titulo"], ("Segoe UI", 9), x2 - x1 - 48, 2),
                          anchor="nw", width=x2 - x1 - 46, fill=TEXTO, font=("Segoe UI", 9))
            c.create_text(x1 + 24, y + 43, text=noticia["fonte"], anchor="w", fill=AZUL if lendo else APAGADO,
                          font=("Segoe UI", 7))


class Botao(tk.Canvas):
    """Botão de cantos redondos, com ícone do Windows se quiser."""
    def __init__(self, pai, texto, acao, cor=PAINEL, letra=TEXTO, altura=34, icone="", largura=0):
        super().__init__(pai, height=altura, bg=pai["bg"], highlightthickness=0, cursor="hand2")
        self.cor, self.letra, self.icone, self.fixa = cor, letra, icone, largura
        self.alta, self.escala = altura, 1.0
        self.bind("<Button-1>", lambda evento: acao())
        self.bind("<Enter>", lambda evento: self.pintar(self.realce()))
        self.bind("<Leave>", lambda evento: self.pintar(self.cor))
        self.mudar(texto)

    def realce(self):
        return "#7fe6ff" if self.cor == AZUL else BOLHA

    def mudar(self, texto, letra=None, icone=None):
        self.texto, self.letra, self.icone = texto, letra or self.letra, icone or self.icone
        self.pintar(self.cor)

    def crescer(self, escala):
        self.escala = escala
        self.config(height=round(self.alta * escala))
        self.pintar(self.cor)

    def pintar(self, cor):
        k = self.escala
        fonte = ("Segoe UI", round(9 * k), "bold" if self.cor == AZUL else "normal")
        sobra = round(22 * k) if self.icone else 0
        largura, altura = round(self.fixa * k) or tk.font.Font(font=fonte).measure(self.texto) + round(30 * k) + sobra, int(self["height"])
        if largura != int(self["width"]):
            self.config(width=largura)
        self.delete("all")
        caixa_redonda(self, 0, 0, largura, altura, altura / 2, cor)
        if self.icone:
            self.create_text(23 * k, altura / 2 + 1, text=self.icone, fill=self.letra, font=("Segoe MDL2 Assets", round(10 * k)))
        self.create_text((largura + sobra) / 2, altura / 2, text=self.texto, fill=self.letra, font=fonte)


class Regua(tk.Canvas):
    """Controle deslizante."""
    def __init__(self, pai, de, ate, valor):
        super().__init__(pai, height=26, bg=pai["bg"], highlightthickness=0, cursor="hand2")
        self.de, self.ate, self.valor = de, ate, valor
        for evento in ("<Button-1>", "<B1-Motion>"):
            self.bind(evento, lambda evento: self.mover(evento.x))
        self.bind("<Configure>", lambda evento: self.pintar())

    def get(self):
        return self.valor

    def mover(self, x):
        parte = min(1, max(0, (x - 10) / max(1, self.winfo_width() - 65)))
        self.valor = round(self.de + parte * (self.ate - self.de))
        self.pintar()

    def pintar(self):
        fim = self.winfo_width() - 55
        x = 10 + (fim - 10) * (self.valor - self.de) / (self.ate - self.de)
        self.delete("all")
        if fim < 30:
            return  # ainda sem tamanho
        self.desenho = figura(self, fim + 12, 26, self["bg"], ("linha", BOLHA, 4, 10, 13, fim, 13), ("linha", AZUL, 4, 10, 13, x, 13),
                              ("bola", TEXTO, x, 13, 7), guardar=False)
        self.create_image(0, 0, image=self.desenho, anchor="nw")
        self.create_text(fim + 52, 13, text=f"{self.valor}%", anchor="e", fill=APAGADO, font=("Segoe UI", 9))


def monitores():
    return [win32api.GetMonitorInfo(item[0]) for item in win32api.EnumDisplayMonitors()]


def monitor_guardado():
    """O monitor da última vez, ou o principal se aquele não estiver ligado."""
    todos, nome = monitores(), ler_ajustes().get("monitor")
    return next((item for item in todos if item["Device"] == nome), None) or next(item for item in todos if item["Flags"] & 1)


class Janela:
    LATERAL = 270     # largura do painel da esquerda
    NORMAL = 1120, 690  # até este tamanho nada cresce; em janela maior, tudo cresce junto
    EM_PE = 750, 1150  # o mesmo, em monitor em pé: lá o painel fica em cima, e não na esquerda
    MAXIMO = 1340     # largura do conteúdo, antes de crescer: em telas muito largas ele fica centralizado
    CONVERSA = 860    # largura da caixa de chat, antes de crescer
    ATALHOS = (("Clima", "\ue706", "previsão do tempo"), ("Notícias", "\ue8a1", "notícias"), ("Tarefas", "\ue73a", "minhas tarefas"))
    CAIXA, ENTRELINHA, LINHAS = 74, 22, 5  # caixa de chat: altura sem o texto, de cada linha, e quantas linhas ela cresce
    MUSICA = (("Pausar", "pausa"), ("Continuar", "continua"), ("Próxima", "próxima música"), ("Anterior", "música anterior"))

    def __init__(self):
        self.fila_tela = queue.Queue()      # o que vai aparecer na janela
        self.fila_comandos = queue.Queue()  # comandos digitados ou dos botões
        self.fila_bandeja = queue.Queue()   # cliques no ícone perto do relógio
        self.ouvindo = True
        self.pedido, self.pedido_ate = "", None  # o que a pessoa falou, e até quando fica na tela
        self.vez = "parado"                 # parado, ouvindo, pensando ou fala
        self.ditado = ""                    # o que a voz escreveu na caixa de chat
        self.caixa_vista = self.escrito_visto = None
        self.volta = self.acendeu = self.nivel_onda = 0.0
        self.avisou = False
        self.mensagens = []                 # (quem, texto) da conversa
        self.linha = ""                     # pedaço de print() ainda sem fim de linha
        self.clima = None                   # None: buscando; {}: sem previsão
        self.painel_em = 0
        self.painel_visto = None            # o que o painel mostra agora
        self.conversa_velha = False         # há mensagem nova ainda não desenhada
        self.reator_visto = self.caixa_cena = None  # o que o motor de animação desenha agora
        self.giro = 0.0
        self.nivel = 0.0                    # força da voz, suavizada
        self.fala_vista = ()                # o que a faixa de voz mostra agora
        self.ultimo_status = "Iniciando..."
        self.escala = 1.0                   # quanto tudo cresce em janela grande
        self.em_pe = False
        self.modo = self.modo_antes = "normal"  # tamanho da janela: normal, grande (maximizada) ou cheia
        self.modo_em = 0.0
        self.monitor_visto = None

        self.raiz = tk.Tk()
        self.raiz.withdraw()  # só aparece depois de pronta
        self.raiz.title("Jarvis")
        self.medida_normal = self.no_meio(monitor_guardado())  # abre no monitor em que estava da última vez
        self.raiz.geometry(self.medida_normal)
        self.raiz.minsize(820, 600)  # menos que isso não cabe o painel da esquerda
        self.raiz.configure(bg=FUNDO)
        self.corpo = tk.Frame(self.raiz, bg=FUNDO)
        self.raiz.bind("<Configure>", self.arrumar)

        cabecalho = self.cabecalho = tk.Frame(self.corpo, bg=FUNDO)
        cabecalho.pack(fill="x", padx=20, pady=(16, 10))
        self.nome = tk.Label(cabecalho, text="JARVIS", font=("Segoe UI", 16, "bold"), fg=TEXTO, bg=FUNDO)
        self.nome.pack(side="left")
        self.ponto = tk.Canvas(cabecalho, width=12, height=12, bg=FUNDO, highlightthickness=0)
        self.ponto.pack(side="left", padx=(14, 6), pady=(4, 0))
        self.luz = self.ponto.create_image(0, 0, anchor="nw")
        self.status = tk.Label(cabecalho, text="Iniciando...", anchor="w", font=("Segoe UI", 10), fg=APAGADO, bg=FUNDO)
        # Empacotado por último: em janela estreita quem encolhe é o texto, não os botões
        self.status.pack(side="left", pady=(4, 0))
        ajustes = Botao(cabecalho, "Ajustes", lambda: abrir_menu(ajustes, self.opcoes()), icone="\ue713")
        ajustes.pack(side="right", before=self.status)
        self.botao_tela = Botao(cabecalho, "Tela cheia", self.alternar_tela_cheia, icone="\ue740")
        self.botao_tela.pack(side="right", padx=(0, 8), before=self.status)
        self.botao_voz = Botao(cabecalho, "Voz", self.alternar_voz, icone="\ue767")
        self.botao_voz.pack(side="right", padx=(0, 8), before=self.status)
        self.botao_mic = Botao(cabecalho, "Microfone", self.alternar_microfone, icone="\ue720")
        self.botao_mic.pack(side="right", padx=(0, 8), before=self.status)
        self.links = {}                     # item desenhado na conversa -> o que o clique faz

        self.painel = tk.Canvas(self.corpo, width=self.LATERAL, bg=FUNDO, highlightthickness=0)
        self.painel.pack(side="left", fill="y", padx=(20, 0), pady=(0, 18))
        self.direita = tk.Frame(self.corpo, bg=FUNDO)
        self.direita.pack(side="right", fill="both", expand=True, padx=20, pady=(0, 18))

        # Caixa de chat: o que a pessoa fala vai sendo escrito nela, e é nela também que se digita.
        # Entra antes do resto para nunca sumir da janela
        self.fala = tk.Canvas(self.direita, height=self.CAIXA + self.ENTRELINHA + 2 * Contorno.SOBRA, bg=FUNDO, highlightthickness=0)
        self.fala.pack(side="bottom")
        self.direita.bind("<Configure>", self.medir_caixa)
        self.entrada = tk.Text(self.fala, bg=PAINEL, fg=TEXTO, insertbackground=AZUL, font=("Segoe UI", 12), relief="flat", bd=0,
                               highlightthickness=0, padx=0, pady=0, wrap="word", height=1, undo=True)
        self.campo = self.fala.create_window(0, 0, window=self.entrada, anchor="nw")
        self.entrada.bind("<Return>", lambda evento: (self.digitado(), "break")[1])
        self.entrada.bind("<Shift-Return>", lambda evento: None)  # pula linha, sem enviar
        self.entrada.bind("<Key>", lambda evento: aquecer() if evento.char.strip() else None, add="+")
        # Dica dentro da caixa, enquanto está vazia
        self.dica = tk.Label(self.entrada, bg=PAINEL, fg=APAGADO, font=("Segoe UI", 12), cursor="xterm", bd=0, padx=0, pady=0)
        self.dica.bind("<Button-1>", lambda evento: self.entrada.focus_set())
        self.fala.bind("<Configure>", lambda evento: setattr(self, "caixa_vista", None))
        self.fala.tag_bind("caixa", "<Button-1>", lambda evento: self.entrada.focus_set())
        for nome, acao in (("encerrar", self.encerrar), ("enviar", self.digitado)):
            self.fala.tag_bind(nome, "<Button-1>", lambda evento, acao=acao: acao())
            for evento, cursor in (("<Enter>", "hand2"), ("<Leave>", "")):
                self.fala.tag_bind(nome, evento, lambda evento, cursor=cursor: self.fala.config(cursor=cursor))
        self.contorno = Contorno()
        # A borda da caixa e a onda de voz são janelinhas que o motor de animação pinta
        self.bordas = [tk.Frame(self.fala, bg=FUNDO) for _ in range(4)]
        self.quadro_onda = tk.Frame(self.fala, bg=PAINEL)
        self.janelas_bordas, self.janela_onda = [item.winfo_id() for item in self.bordas], self.quadro_onda.winfo_id()

        # Controles que só aparecem enquanto ele fala ou pesquisa
        acoes = self.acoes = tk.Frame(self.direita, bg=FUNDO, height=34)
        acoes.pack(side="bottom", fill="x")
        acoes.pack_propagate(False)
        self.faixa = tk.Frame(acoes, bg=FUNDO)
        self.botao_parar = Botao(self.faixa, "Parar pesquisa", lambda: self.enviar("parar a pesquisa"), letra="#ffb4a8")
        self.botao_pausar = Botao(self.faixa, "Pausar", lambda: locutor and locutor.pausar())
        self.botao_calar = Botao(self.faixa, "Parar de falar", lambda: locutor and locutor.parar(), letra="#ffb4a8")
        self.rotulo_voz = tk.Label(self.faixa, text="", anchor="w", font=("Segoe UI", 10), fg=AZUL, bg=FUNDO)

        # Atalhos no painel da esquerda, em duas colunas
        metade = (self.LATERAL - 11) // 2
        botao = lambda texto, icone, acao: Botao(self.painel, texto, acao, icone=icone, largura=metade)
        musica = botao("Música", "\ue8d6", lambda: abrir_menu(musica, self.opcoes_musica()))
        ajuda = botao("Ajuda", "\ue897", lambda: abrir_menu(ajuda, self.opcoes_ajuda()))
        self.botao_historico = botao("Histórico", "\ue81c", self.alternar_historico)
        atalhos = [botao(texto, icone, lambda comando=comando: self.pedir(comando)) for texto, icone, comando in self.ATALHOS]
        self.atalhos = [(self.painel.create_window(1 + i % 2 * (metade + 8), 202 + i // 2 * 42, window=item, anchor="nw"),
                         1 + i % 2 * (metade + 8), 202 + i // 2 * 42) for i, item in enumerate(atalhos + [musica, ajuda, self.botao_historico])]
        self.botoes = atalhos + [musica, ajuda, self.botao_historico, ajustes, self.botao_tela, self.botao_voz, self.botao_mic,
                                 self.botao_parar, self.botao_pausar, self.botao_calar]
        self.raiz.bind("<Escape>", self.esc)
        self.raiz.bind("<F11>", lambda evento: self.alternar_tela_cheia())

        self.conversa = tk.Canvas(self.direita, bg=FUNDO, highlightthickness=0, yscrollincrement=20)
        # A conversa escrita fica guardada: só aparece pelo botão Histórico. No lugar dela, o reator
        self.centro = tk.Frame(self.direita, bg=FUNDO)
        self.reator = tk.Frame(self.centro, bg=FUNDO)
        self.janela_reator = self.reator.winfo_id()
        self.centro.bind("<Configure>", self.medir_reator)
        self.centro.pack(fill="both", expand=True)
        self.conversa.bind("<Configure>", lambda evento: self.desenhar_conversa())
        self.conversa.bind("<Button-1>", self.clicou_conversa)
        self.conversa.tag_bind("link", "<Enter>", lambda evento: self.conversa.config(cursor="hand2"))
        self.conversa.tag_bind("link", "<Leave>", lambda evento: self.conversa.config(cursor=""))
        self.raiz.bind("<MouseWheel>", lambda evento: self.conversa.yview_scroll(-evento.delta // 60, "units"))
        self.entrada.focus_set()

        icone = os.path.join(PASTA, "jarvis.ico")
        if not os.path.exists(icone):
            icone = criar_icone()
        self.raiz.iconbitmap(default=icone)
        titulo_escuro(self.raiz)
        self.mostrar_voz_ligada()
        self.raiz.deiconify()
        self.bandeja = Bandeja(self, icone)
        self.pintura, self.janela_raiz = Superficie(), win32gui.GetAncestor(self.raiz.winfo_id(), 2)
        self.motor, self.motor_luz = Motor(), Motor()
        onda, luz = self.desenhar_caixa()
        self.motor.desenhistas += [self.desenhar_reator, onda]
        self.motor_luz.desenhistas.append(luz)
        self.raiz.bind("<Destroy>", lambda evento: [setattr(item, "vivo", False) for item in (self.motor, self.motor_luz)] if evento.widget is self.raiz else None, add="+")
        self.barra = Barra(self.raiz, self.mostrar, self.encerrar, self.motor, self.motor_luz)
        self.raiz.protocol("WM_DELETE_WINDOW", self.esconder)
        self.raiz.bind("<Unmap>", self.minimizou)
        guardado = ler_ajustes().get("janela")  # abre do jeito que estava da última vez
        if guardado in ("grande", "cheia"):
            self.modo = self.modo_antes = "grande"
            self.por_modo(guardado)

    def opcoes(self):
        """O que fica no menu Ajustes, por assunto."""
        fazer = lambda *itens: tuple(item and (item[0], lambda pedido=item[1]: self.pedir(pedido)) for item in itens)
        return (("Voz e jeito de falar", fazer(
                    ("Voz do Animado", "coloca a voz do Animado"), ("Voz do Grave", "coloca a voz do Grave"), ("Voz do coroa da sinuca", "coloca a voz do coroa"), None,
                    ("Mais eco", "mais eco"), ("Menos eco", "menos eco"), ("Sem eco", "tira o eco"), None,
                    ("Falar mais devagar", "fala mais devagar"), ("Falar mais rápido", "fala mais rápido"), None,
                    ("Jeito de amigo", "seja mais resenha"), ("Jeito formal", "fala mais formal"), ("Como ele me chama", "meus apelidos")) + (None, ("Mais opções de voz...", self.configurar_voz))),
                ("Computador", fazer(
                    ("Como está o PC", "como está o PC"), ("Testar a internet", "testa a internet"), ("Conferir o relógio", "confere o relógio"), ("Olhar a tela e achar o erro", "olha a minha tela e diagnostica o erro"), None,
                    ("Tirar um print", "tira um print"), ("Mostrar a área de trabalho", "mostra a área de trabalho"), ("Bloquear o PC", "bloqueia o PC"), ("Esvaziar a lixeira", "esvazia a lixeira"))),
                ("E-mail", fazer(("Ler os novos", "meus e-mails"), ("Ler o último", "lê o último e-mail"), ("Marcar todos como lidos", "marca todos os e-mails como lidos"))),
                ("Minhas coisas", fazer(
                    ("Tarefas", "minhas tarefas"), ("Alarmes e lembretes", "meus lembretes"), ("Lista de compras", "minha lista de compras"), ("Placar das partidas", "como está o placar"), ("Modos", "meus modos"), None,
                    ("O que ele lembra de mim", "minhas memórias"), ("Histórico de pesquisas", "histórico"), ("Guardar uma cópia dos dados", "faz uma cópia dos meus dados"))), None,
                *((("Ir para o outro monitor", self.trocar_monitor),) if len(monitores()) > 1 else ()),
                ("Repetir a última fala", lambda: self.enviar("repete")), ("Pesquisa inteligente...", self.configurar), ("Jarvis no celular...", self.configurar_celular),
                ("Abrir junto com o Windows", lambda: self.pedir("não inicia mais junto com o windows" if inicia_junto() else "inicia junto com o windows"), inicia_junto()))

    def opcoes_ajuda(self):
        """Todos os comandos, por assunto. Clicar executa; o que falta completar vai para o campo de texto."""
        def usar(comando):
            if comando == "qualquer pergunta":
                self.comecar_pedido("")
            elif "(" in comando:
                self.comecar_pedido(comando.split("(")[0])
            else:
                self.pedir(comando)
        return tuple((assunto, tuple((comando, lambda comando=comando: usar(comando)) for comando in comandos)) for assunto, comandos in ASSUNTOS) + (None, ("Ver tudo", lambda: self.pedir("ajuda")))

    def opcoes_musica(self):
        return (("Escolher uma música...", self.escolher_musica), None,
                *((texto, lambda comando=comando: self.pedir(comando)) for texto, comando in self.MUSICA))

    def escolher_musica(self):
        self.comecar_pedido("toca ")

    def comecar_pedido(self, texto):
        self.escrever(texto)
        self.ditado = ""
        self.entrada.focus_set()

    def escrito(self):
        return self.entrada.get("1.0", "end-1c")

    def escrever(self, texto):
        self.entrada.delete("1.0", "end")
        self.entrada.insert("1.0", texto)
        self.entrada.mark_set("insert", "end")
        self.entrada.see("end")

    def arrumar(self, evento):
        """Em janela grande tudo cresce junto; se ela for larga demais, o conteúdo fica no meio."""
        if evento.widget is not self.raiz:
            return
        em_pe = evento.height > evento.width * 1.3
        largura, altura = self.EM_PE if em_pe else self.NORMAL
        cabe = min(evento.width / largura, evento.height / altura)
        escala = max(10, min(25, int(cabe * 10 + 0.001))) / 10  # de décimo em décimo, para não refazer tudo a cada ponto
        if (escala, em_pe) != (self.escala, self.em_pe):
            self.em_pe = em_pe
            self.crescer(escala)
        self.corpo.place(relx=0.5, y=0, anchor="n", width=min(evento.width, round(self.MAXIMO * escala)), relheight=1)
        self.painel_em = 0

    def crescer(self, k):
        """Muda o tamanho de letras, botões e espaços."""
        self.escala = k
        n = lambda medida: round(medida * k)
        self.cabecalho.pack_configure(padx=n(20), pady=(n(16), n(10)))
        self.nome.config(font=("Segoe UI", n(16), "bold"))
        self.status.config(font=("Segoe UI", n(10)))
        self.rotulo_voz.config(font=("Segoe UI", n(10)))
        self.ponto.config(width=n(12), height=n(12))
        self.ponto.pack_configure(padx=(n(14), n(6)), pady=(n(4), 0))
        self.status.pack_configure(pady=(n(4), 0))
        for botao in self.botoes:
            botao.crescer(k)
        for item, x, y in self.atalhos:
            self.painel.coords(item, x * k, y * k)
        self.painel.config(width=n(self.LATERAL), height=n(570))
        if self.em_pe:
            self.painel.pack_configure(side="top", fill="none", padx=0, pady=(n(10), 0))
        else:
            self.painel.pack_configure(side="left", fill="y", padx=(n(20), 0), pady=(0, n(18)))
        self.direita.pack_configure(side="top" if self.em_pe else "right", padx=n(20), pady=(0, n(18)))
        self.acoes.config(height=n(34))
        self.entrada.config(font=("Segoe UI", n(12)))
        self.dica.config(font=("Segoe UI", n(12)))
        self.escrito_visto = self.caixa_vista = self.painel_visto = None
        self.conversa_velha = True
        self.mudar_status(self.ultimo_status)

    def medir_caixa(self, evento):
        """A caixa de chat ocupa a largura toda, até um limite; depois disso fica no meio, debaixo do reator."""
        largura = min(evento.width, round(self.CONVERSA * self.escala) + 2 * Contorno.SOBRA)
        if int(self.fala["width"]) != largura:
            self.fala.config(width=largura)

    def alternar_historico(self):
        """Troca o reator pela conversa escrita, e vice-versa."""
        abrir = not self.conversa.winfo_manager()
        sai, entra = (self.centro, self.conversa) if abrir else (self.conversa, self.centro)
        sai.pack_forget()
        entra.pack(fill="both", expand=True)
        self.botao_historico.mudar("Voltar" if abrir else "Histórico", icone="\ue72b" if abrir else "\ue81c")
        self.conversa_velha = True

    def acompanhar_pedido(self, estado, dados=None):
        """Guarda o que a pessoa está falando, pelos mesmos avisos que a barra do topo recebe."""
        if estado in ("fim", "esconder"):
            self.vez = "parado"
        elif estado in ("ouvindo", "continuar"):
            if self.vez != "ouvindo":
                self.acendeu = time.monotonic()
            self.vez = "ouvindo"
        elif estado == "pensando":
            self.vez = "pensando"
            if not self.pedido:
                return  # foi digitado: a caixa já ficou livre para o próximo
        else:
            self.vez = "fala"
            return
        if estado in ("ouvindo", "pensando"):
            self.pedido_ate, texto = None, dados or ""
            if texto.lower().rstrip("?") != self.pedido.lower().rstrip("?"):  # se só mudam as maiúsculas, fica o texto arrumado
                self.pedido = texto
            return
        self.pedido_ate = self.pedido_ate or time.monotonic() + 5  # dá tempo de ler antes de sumir

    def desenhar_fala(self):
        """A caixa de chat: escreve nela o que a pessoa fala e desenha a onda de voz e a luz do contorno."""
        c, m, k = self.fala, Contorno.SOBRA, self.escala
        n = lambda medida: round(medida * k)
        lateral = n(20)
        if c.winfo_width() < 300:
            return  # ainda sem tamanho
        if self.pedido_ate and time.monotonic() > self.pedido_ate:
            self.pedido, self.pedido_ate = "", None
        dito, escrito = self.pedido[:1].upper() + self.pedido[1:], self.escrito()
        if dito != self.ditado:
            if escrito == self.ditado:  # se a pessoa digitou ou corrigiu alguma coisa, não mexe
                self.escrever(dito)
                escrito = dito
            self.ditado = dito
        vez = "fala" if locutor and locutor.estado == "falando" else self.vez
        largura = c.winfo_width() - 2 * m
        if (escrito, largura) != self.escrito_visto:  # a caixa cresce com o texto
            self.escrito_visto = escrito, largura
            c.itemconfig(self.campo, width=largura - 2 * lateral)
            self.entrada.update_idletasks()
            linhas = (self.entrada.count("1.0", "end-1c", "displaylines") or (0,))
            self.linhas = min(self.LINHAS, 1 + (linhas if isinstance(linhas, int) else linhas[0]))
            self.entrelinha = max(n(self.ENTRELINHA), tk.font.Font(font=self.entrada["font"]).metrics("linespace"))
            c.itemconfig(self.campo, height=self.linhas * self.entrelinha)
            self.entrada.see("insert")
        altura = n(self.CAIXA) + self.linhas * self.entrelinha
        if int(c["height"]) != altura + 2 * m:
            c.config(height=altura + 2 * m)
        dica = "" if escrito else "Pode falar..." if vez == "ouvindo" else "Digite um pedido ou diga \"Jarvis\"" if self.ouvindo else "Digite um pedido"
        if dica != self.dica["text"]:
            self.dica.config(text=dica)
            self.dica.place(x=2, y=0) if dica else self.dica.place_forget()
        conversa = bool(pesquisador and pesquisador.em_conversa())
        visto = largura, altura, vez, bool(escrito.strip()), conversa, self.ouvindo
        if visto != self.caixa_vista:
            if self.caixa_vista is None or self.caixa_vista[:2] != visto[:2]:
                self.imagem_caixa = tk.PhotoImage(master=self.raiz, format="PPM", data=self.contorno.imagem(largura, altura, lateral, AZUL, miolo=PAINEL))
                fora, dentro = (largura + 2 * m, altura + 2 * m), m + n(10)
                for item, (x, y, a, b) in zip(self.bordas, self.pedacos(*fora, dentro)):
                    item.place(x=x, y=y, width=a, height=b)
                self.quadro_onda.place(x=m + largura - n(98), y=m + altura - n(42), width=n(36), height=n(30))
            self.caixa_vista, self.caixa_cena = visto, (largura, altura, vez, k)
            c.delete("desenho")
            direita, y = m + largura - n(14), m + altura - n(27)
            c.coords(self.campo, m + lateral, m + n(16))
            c.create_image(0, 0, anchor="nw", image=self.imagem_caixa, tags=("desenho", "caixa"))
            circulo(c, m + lateral + n(6), y, 4.5 * k, PAINEL, {"parado": "#2b6a86" if self.ouvindo else "#4a5a66"}.get(vez) or Barra.LUZES[vez], tags="desenho")
            c.create_text(m + lateral + n(18), y, anchor="w", fill=APAGADO, font=("Segoe UI", n(9)), tags="desenho", text={
                "ouvindo": "Ouvindo você", "pensando": "Pensando", "fala": "Respondendo"}.get(vez, "Microfone ligado" if self.ouvindo else "Microfone desligado"))
            circulo(c, direita - n(16), y, 16 * k, PAINEL, AZUL if escrito.strip() else BOLHA, tags=("desenho", "enviar"))
            c.create_text(direita - n(16), y, text="\ue74a", fill=FUNDO if escrito.strip() else APAGADO, font=("Segoe MDL2 Assets", n(11)), tags=("desenho", "enviar"))
            if conversa:
                texto = c.create_text(direita - n(112), y, text="✕  Encerrar", anchor="e", fill="#ffb4a8", font=("Segoe UI", n(9)), tags=("desenho", "encerrar"))
                a, _, b, _ = c.bbox(texto)
                caixa_redonda(c, a - n(11), y - n(13), b + n(11), y + n(13), n(13), Barra.CAIXA, tags=("desenho", "encerrar"), fundo=PAINEL)
                c.tag_raise(texto)

    @staticmethod
    def pedacos(largura, altura, dentro):
        """As quatro faixas da borda: cima, baixo, esquerda e direita."""
        meio = altura - 2 * dentro
        return ((0, 0, largura, dentro), (0, altura - dentro, largura, dentro), (0, dentro, dentro, meio), (largura - dentro, dentro, dentro, meio))

    def desenhar_caixa(self):
        """Prepara os desenhistas da caixa de chat: a onda de voz e a luz que corre na borda."""
        contorno, borda, onda, m = Contorno(), Superficie(), Superficie(), Contorno.SOBRA
        pintada_em = {"onda": 0.0, "luz": 0.0}

        def cena(nome, agora):
            """O que desenhar agora, ou None. Parada, basta repintar de vez em quando."""
            atual = self.caixa_cena
            if not atual or not win32gui.IsWindowVisible(self.janela_onda) or win32gui.IsIconic(self.janela_raiz):
                return None
            viva = atual[2] != "parado" or self.nivel_onda > 0.02
            if not viva and agora - pintada_em[nome] < 0.1:
                return None
            pintada_em[nome] = agora
            return (*atual, viva)

        def quadro_onda(agora, tempo, numero):
            atual = cena("onda", agora)
            if not atual:
                return False
            self.nivel_onda, riscos = onda_de_voz(self.nivel_onda, atual[2], 30, "#f2fdff", tempo)
            k = atual[3]
            onda.mostrar(self.janela_onda, round(36 * k), round(30 * k), PAINEL, [(tipo, cor, *(medida * k for medida in medidas)) for tipo, cor, *medidas in riscos])
            return atual[4]

        def quadro_luz(agora, tempo, numero):
            atual = cena("luz", agora)
            if not atual:
                return False
            largura, altura, vez, k, viva = atual
            self.volta += tempo / (1.5 if vez == "pensando" else 3)
            if viva and numero % 3:
                return True  # não precisa de tantos quadros
            total = largura + 2 * m, altura + 2 * m
            borda.preparar(*total)
            clarao = max(0.0, 1 - (time.monotonic() - self.acendeu) / 0.5) if vez == "ouvindo" else 0.0
            ligada = vez != "parado"
            contorno.quadro(borda.tela, borda.pontos, largura, altura, round(20 * k), AZUL, self.volta if ligada else None,
                            0.35 + self.nivel_onda if ligada else 0.0, clarao, atras=FUNDO, miolo=PAINEL)
            for janela, (x, y, a, b) in zip(self.janelas_bordas, self.pedacos(*total, m + round(10 * k))):
                borda.copiar(janela, a, b, x, y)
            return viva
        return quadro_onda, quadro_luz

    def minimizou(self, evento):
        if evento.widget is self.raiz and self.raiz.state() == "iconic" and self.bandeja.ativa:
            self.esconder()

    def esconder(self):
        """Tira a janela da tela; o Jarvis continua no ícone perto do relógio."""
        if not self.bandeja.ativa:
            self.raiz.destroy()  # sem o ícone não haveria como reabrir
            return
        self.raiz.withdraw()
        if not self.avisou:
            self.avisou = True
            self.bandeja.avisar("Continuo funcionando aqui. Clique no ícone para me abrir.")

    @staticmethod
    def no_meio(monitor):
        """Tamanho e lugar da janela normal, no meio de um monitor."""
        a, b, c, d = monitor["Work"]
        largura, altura = min(960, c - a - 20), min(640, d - b - 40)
        return f"{largura}x{altura}+{a + (c - a - largura) // 2}+{max(b, b + (d - b - altura) // 2 - 30)}"

    def monitor(self):
        """O monitor em que a janela está."""
        return win32api.GetMonitorInfo(win32api.MonitorFromWindow(win32gui.GetAncestor(self.raiz.winfo_id(), 2), win32con.MONITOR_DEFAULTTONEAREST))

    def trocar_monitor(self):
        """Passa para o próximo monitor, do mesmo tamanho que estava: normal, grande ou em tela cheia."""
        todos, modo = monitores(), self.modo
        nomes = [item["Device"] for item in todos]
        proximo = todos[(nomes.index(self.monitor()["Device"]) + 1) % len(todos)]
        if modo != "cheia":
            self.raiz.state("normal")
            self.medida_normal = self.no_meio(proximo)
            self.raiz.geometry(self.medida_normal)
            self.raiz.update_idletasks()
        self.por_modo(modo, proximo)

    def por_modo(self, modo, monitor=None):
        """Deixa a janela normal, grande ou em tela cheia."""
        if modo == "cheia" and self.modo != "cheia":
            self.modo_antes = self.modo
        estava_cheia, monitor = bool(self.raiz.attributes("-fullscreen")), monitor or self.monitor()
        self.modo, self.modo_em = modo, time.monotonic()
        if estava_cheia and modo != "cheia":
            self.raiz.attributes("-fullscreen", False)
            self.raiz.state("normal")
            x, y = map(int, re.fullmatch(r"\d+x\d+\+(-?\d+)\+(-?\d+)", self.medida_normal).groups())
            a, b, c, d = monitor["Monitor"]
            if not (a <= x < c and b <= y < d):  # ela mudou de monitor nesse meio tempo
                self.medida_normal = self.no_meio(monitor)
            self.raiz.geometry(self.medida_normal)
            self.raiz.update_idletasks()
        if modo == "cheia":
            self.raiz.attributes("-fullscreen", True)
        else:
            self.raiz.state("zoomed" if modo == "grande" else "normal")
            titulo_escuro(self.raiz)
        self.janela_raiz = win32gui.GetAncestor(self.raiz.winfo_id(), 2)
        if modo == "cheia":  # o tkinter só sabe usar o monitor principal
            a, b, c, d = monitor["Monitor"]
            win32gui.SetWindowPos(self.janela_raiz, 0, a, b, c - a, d - b, win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE)
        self.botao_tela.mudar("Sair da tela cheia" if modo == "cheia" else "Tela cheia", icone="\ue73f" if modo == "cheia" else "\ue740")
        if ler_ajustes().get("janela", "normal") != modo:
            salvar_ajuste("janela", modo)

    def alternar_tela_cheia(self):
        self.por_modo(self.modo_antes if self.modo == "cheia" else "cheia")

    def esc(self, evento):
        """Cala a voz ou o alarme. Se estava tudo quieto, sai da tela cheia."""
        quieto = not alarme_tocando and not (locutor and locutor.estado)
        parar_alarme()
        if locutor:
            locutor.parar()
        if quieto and self.modo == "cheia":
            self.alternar_tela_cheia()

    def acompanhar_modo(self):
        """Percebe quando a pessoa aumenta ou diminui a janela pelos botões do Windows, para lembrar depois."""
        if time.monotonic() - self.modo_em < 1:
            return
        monitor = self.monitor()["Device"]
        if monitor != self.monitor_visto and self.raiz.state() != "iconic":
            self.monitor_visto = monitor
            salvar_ajuste("monitor", monitor)
        if self.modo == "cheia":
            return
        if self.raiz.state() == "normal":
            self.medida_normal = self.raiz.geometry()
        modo = {"zoomed": "grande", "normal": "normal"}.get(self.raiz.state())
        if modo and modo != self.modo:
            self.modo = modo
            salvar_ajuste("janela", modo)

    def mostrar(self):
        self.raiz.deiconify()
        self.por_modo(self.modo)  # escondida, ela esquece que estava grande
        self.raiz.lift()
        self.raiz.focus_force()
        self.entrada.focus_set()

    def alternar_microfone(self):
        self.ouvindo = not self.ouvindo
        self.botao_mic.mudar("Microfone" if self.ouvindo else "Microfone desligado", TEXTO if self.ouvindo else APAGADO)

    def alternar_voz(self):
        if not locutor:
            return
        locutor.ligada = not locutor.ligada
        if not locutor.ligada:
            locutor.parar()
        self.mostrar_voz_ligada()

    def mostrar_voz_ligada(self):
        ligada = bool(locutor and locutor.ligada)
        self.botao_voz.mudar("Voz" if ligada else "Voz desligada", TEXTO if ligada else APAGADO, "\ue767" if ligada else "\ue74f")

    def enviar(self, comando):
        if locutor:
            locutor.parar()  # um pedido novo interrompe a resposta antiga
        self.fila_comandos.put(comando)

    def encerrar(self):
        self.enviar("encerrar conversa")

    def pedir(self, texto):
        print(f"Você: {texto}")
        self.enviar(re.sub(r"^jarvis\b[, ]*", "", texto))

    def digitado(self):
        escrito = self.escrito()
        if escrito and escrito == self.ditado and self.vez in ("pensando", "fala"):
            return  # é o que acabou de ser falado: ele já está atendendo
        texto = " ".join(escrito.split()).lower()
        self.escrever("")
        self.pedido = self.ditado = ""
        if texto:
            self.pedir(texto)

    # write e flush fazem os print() aparecerem na janela
    def write(self, texto):
        if pelo_celular():
            celular.anotar(texto)
        self.fila_tela.put(texto)

    def flush(self):
        pass

    def acompanhar_voz(self):
        """Mostra o que a voz e a pesquisa estão fazendo. Chamada o tempo todo; só redesenha o que mudou."""
        estado, etapa = locutor.estado if locutor else None, (pesquisador.etapa if pesquisador else "") or ""
        visto = estado, etapa, bool(locutor and locutor.ligada)
        if visto != self.fala_vista:
            self.fala_vista = visto
            for item in (self.rotulo_voz, self.botao_pausar, self.botao_calar, self.botao_parar):
                item.pack_forget()
            if estado or etapa:
                self.faixa.pack(expand=True)
                self.botao_pausar.mudar("Continuar" if estado == "pausada" else "Pausar")
                self.rotulo_voz.config(text={"preparando": "Preparando a voz...", "pausada": "Fala pausada", "falando": ""}.get(estado, etapa))
                for item in ((self.rotulo_voz,) if self.rotulo_voz["text"] else ()) + ((self.botao_pausar, self.botao_calar) if estado else ()) + (
                        (self.botao_parar,) if etapa else ()):
                    item.pack(side="left", padx=4)
            else:
                self.faixa.pack_forget()
            self.mostrar_voz_ligada()
            self.mudar_status(self.ultimo_status)

    def mudar_status(self, texto):
        self.ultimo_status = texto
        if locutor and locutor.estado in ("falando", "pausada") and not (pesquisador and pesquisador.etapa):
            texto = "Falando..." if locutor.estado == "falando" else "Fala pausada"
        estreita = self.em_pe
        self.status.config(text=texto.split("...")[0] if estreita else texto)
        cor = "#3ddc97" if texto.startswith("Ouvindo") else APAGADO if "desligado" in texto else AZUL
        self.ponto.itemconfig(self.luz, image=figura(self.ponto, round(12 * self.escala), round(12 * self.escala), FUNDO, ("bola", cor, 6 * self.escala, 6 * self.escala, 4.5 * self.escala)))

    def receber(self, texto):
        """Junta os pedaços de print() em linhas e separa quem falou."""
        *linhas, self.linha = (self.linha + texto).split("\n")
        for linha in filter(str.strip, linhas):
            for inicio, quem in (("JARVIS: ", "jarvis"), ("Você: ", "voce")):
                if linha.startswith(inicio):
                    self.mensagens.append((quem, linha[len(inicio):]))
                    break
            else:
                self.mensagens.append(("sistema", linha.strip()))
        del self.mensagens[:-100]
        return bool(linhas)

    def atualizar(self):
        while not self.fila_bandeja.empty():
            pedido = self.fila_bandeja.get()
            if pedido == "abrir":
                self.mostrar()
            elif pedido == "microfone":
                self.alternar_microfone()
            elif pedido == "sair":
                self.raiz.destroy()
                return
        while not self.fila_tela.empty():
            item = self.fila_tela.get()
            if item is None:
                self.raiz.destroy()
                return
            if isinstance(item, dict):
                if "ditado" in item:
                    if item["ditado"]:  # desenhar_fala escreve na caixa de chat
                        self.pedido, self.pedido_ate = item["ditado"], None
                elif "corrigir" in item:
                    antes, depois = item["corrigir"]
                    if self.pedido.lower().rstrip("?") == antes.lower().rstrip("?"):
                        self.pedido = depois
                    for i in range(len(self.mensagens) - 1, max(len(self.mensagens) - 6, -1), -1):
                        if self.mensagens[i][0] == "voce" and self.mensagens[i][1].lower() == antes.lower():
                            self.mensagens[i] = ("voce", depois)
                            self.conversa_velha = True
                            break
                elif "monitor" in item:
                    self.mostrar()
                    self.trocar_monitor()
                elif "janela" in item:
                    self.mostrar()
                    self.por_modo(item["janela"] or (self.modo_antes if self.modo == "cheia" else self.modo))
                elif "abrir" in item:
                    {"voz": self.configurar_voz, "celular": self.configurar_celular}.get(item["abrir"], self.configurar)()
                else:
                    self.mensagens.append(next(iter(item.items())))
                    self.conversa_velha = True
                    if "historico" in item and not self.conversa.winfo_manager():  # pediu para ver a lista
                        self.alternar_historico()
                continue
            if isinstance(item, tuple):
                if len(item) == 1:
                    self.mudar_status(item[0])
                else:
                    self.barra.mostrar(*item)
                    self.acompanhar_pedido(*item)
                continue
            self.conversa_velha = self.receber(item) or self.conversa_velha
        if self.raiz.state() != "withdrawn":  # escondida, não gasta nada desenhando
            if self.conversa_velha and self.conversa.winfo_ismapped():
                self.conversa_velha = False
                self.desenhar_conversa()
            self.acompanhar_modo()
            self.acompanhar_voz()
            self.desenhar_fala()
            self.desenhar()
        self.raiz.after(25, self.atualizar)

    def desenhar_conversa(self):
        c, y, k = self.conversa, 6, self.escala
        largura, altura = c.winfo_width(), c.winfo_height()
        c.delete("all")
        self.links = {}
        if not self.mensagens:
            c.create_text(largura / 2, altura / 2 - 14, text="Como posso ajudar?", fill=TEXTO, font=("Segoe UI Light", round(20 * k)))
            c.create_text(largura / 2, altura / 2 + 20 * k, text="Diga \"Jarvis, que horas são?\" ou digite abaixo.", fill=APAGADO,
                          font=("Segoe UI", round(10 * k)))
        for quem, texto in self.mensagens:
            if quem in ("pesquisa", "historico"):
                y = self.desenhar_cartao(quem, texto, y, largura)
                continue
            if quem == "sistema":
                aviso = c.create_text(14, y, text=texto, anchor="nw", width=largura - 28, fill=APAGADO, font=("Segoe UI", round(9 * k)))
                y = c.bbox(aviso)[3] + 6
                continue
            minha = quem == "voce"
            fala = c.create_text(0, 0, text=texto, anchor="nw", width=min(largura * 0.72, 520 * k), font=("Segoe UI", round(11 * k)),
                                 fill=TEXTO)
            x1, y1, x2, y2 = c.bbox(fala)
            larga, alta = x2 - x1 + 28, y2 - y1 + 18
            esquerda = largura - larga - 2 if minha else 2
            caixa_redonda(c, esquerda, y, esquerda + larga, y + alta, 14, fill=BOLHA if minha else PAINEL, outline="")
            c.move(fala, esquerda + 14, y + 9)
            c.tag_raise(fala)
            y += alta + 8
        c.config(scrollregion=(0, 0, largura, max(y, altura)))
        c.yview_moveto(1)

    def desenhar_cartao(self, tipo, dados, y, largura):
        """Resposta de pesquisa com as fontes, ou a lista do histórico. Devolve onde termina."""
        c, topo, caber = self.conversa, y, min(largura - 8, 600 * self.escala)
        itens = []

        def escrever(texto, cor=TEXTO, tamanho=11, estilo="normal", acao=None, depois=4):
            nonlocal y
            item = c.create_text(16, y + 9, text=texto, anchor="nw", width=caber - 32, fill=cor,
                                 font=("Segoe UI", round(tamanho * self.escala), estilo), tags="link" if acao else "")
            if acao:
                self.links[item] = acao
            itens.append(item)
            y = c.bbox(item)[3] - 9 + depois

        if tipo == "historico":
            escrever("ÚLTIMAS PESQUISAS", AZUL, 9, "bold", depois=6)
            for item in dados:
                quando = datetime.datetime.fromtimestamp(item["quando"])
                escrever(f"{quando:%d/%m %H:%M}   {item['pergunta'][:110]}", AZUL, 10, acao=lambda item=item: self.rever(item))
        else:
            escrever(dados["texto"], depois=8)
            fontes, fora = dados.get("fontes") or [], dados.get("indisponiveis") or []
            if fontes:
                escrever("FONTES", AZUL, 9, "bold")
            for i, fonte in enumerate(fontes, 1):
                escrever(f"[{i}] {fonte['titulo'][:90]} ({dominio(fonte['link'])})", AZUL, 9,
                         acao=lambda link=fonte["link"]: self.abrir_link(link))
            if not dados.get("pesquisou"):
                escrever("Respondi com o que a IA já sabia, sem consultar a internet.", APAGADO, 9)
            elif not fontes:
                escrever("A IA pesquisou, mas não citou nenhuma fonte. Confira antes de confiar.", "#ffb4a8", 9)
            for item in fora:
                escrever(f"Indisponível: {item['nome']} ({item['motivo']})", APAGADO, 9)
            quando = datetime.datetime.fromtimestamp(dados["quando"])
            escrever(f"Resposta guardada de {quando:%d/%m às %H:%M}. Diga \"pesquisa de novo\" para atualizar."
                     if dados.get("cache") else f"{quando:%H:%M}  ·  {dados.get('segundos', 0)} s", APAGADO, 9)
        caixa = caixa_redonda(c, 2, topo, caber, y + 14, 14, fill=PAINEL, outline="")
        for item in itens:
            c.tag_raise(item, caixa)
        return y + 22

    def clicou_conversa(self, evento):
        x, y = self.conversa.canvasx(evento.x), self.conversa.canvasy(evento.y)
        for item in self.conversa.find_overlapping(x, y, x, y):
            if item in self.links:
                self.links[item]()
                return

    @staticmethod
    def abrir_link(link):
        if link.startswith(("https://", "http://")):
            webbrowser.open(link)

    def rever(self, item):
        self.mensagens.append(("pesquisa", {**item, "cache": True}))
        self.conversa_velha = True

    def configurar(self):
        """Janela para guardar as chaves. Elas vão para o cofre do Windows, nunca para um arquivo."""
        self.mostrar()
        topo = tk.Toplevel(self.raiz, bg=FUNDO, padx=24, pady=20)
        topo.title("Configurar pesquisa")
        titulo_escuro(topo)
        topo.transient(self.raiz)
        topo.resizable(False, False)

        def escrever(texto, cor=TEXTO, tamanho=10, estilo="normal", espaco=(0, 6)):
            rotulo = tk.Label(topo, text=texto, fg=cor, bg=FUNDO, font=("Segoe UI", tamanho, estilo), justify="left",
                              anchor="w", wraplength=430)
            rotulo.pack(fill="x", pady=espaco)
            return rotulo

        def campo(titulo, explicacao, site):
            escrever(titulo, AZUL, 10, "bold", (10, 2))
            escrever(explicacao, APAGADO, 9)
            linha = tk.Frame(topo, bg=FUNDO)
            linha.pack(fill="x")
            entrada = tk.Entry(linha, show="•", width=38, bg=PAINEL, fg=TEXTO, insertbackground=AZUL, relief="flat",
                               font=("Segoe UI", 11))
            entrada.pack(side="left", ipady=6, fill="x", expand=True)
            Botao(linha, "Criar chave", lambda: webbrowser.open(site)).pack(side="right", padx=(8, 0))
            return entrada

        escrever("Pesquisa inteligente", tamanho=14, estilo="bold")
        escrever("Com uma chave gratuita, o Jarvis entende perguntas, pesquisa e responde com as fontes.")
        gemini = campo("1. Google Gemini (necessária)", "Entre com sua conta Google, crie a chave, copie e cole aqui. Não ative o "
                       "faturamento: assim não há cobrança.", "https://aistudio.google.com/apikey")
        tavily = campo("2. Tavily (opcional)", "Acrescenta a busca geral na internet. 1.000 créditos grátis por mês.",
                       "https://app.tavily.com")
        escrever("No plano gratuito, o Google pode usar suas perguntas para melhorar os produtos dele. Não pergunte coisas "
                 "sigilosas.", APAGADO, 9, espaco=(12, 4))
        situacao = escrever("A pesquisa já está configurada." if tem_chave() else "", AZUL)
        resultado = queue.Queue()

        def testar():
            erro = "O serviço de pesquisa não respondeu."
            try:
                for recado in pesquisador.conversar({"testar": True}):
                    if recado["tipo"] == "resposta":
                        erro = ""
                    elif recado["tipo"] == "erro":
                        erro = recado["texto"]
            except (OSError, pywintypes.error):
                pass
            for nome in CREDENCIAIS:  # não guarda chave que o serviço recusou
                if f"{nome.split('/')[1]} não foi aceita" in erro:
                    try:
                        win32cred.CredDelete(nome, win32cred.CRED_TYPE_GENERIC)
                    except pywintypes.error:
                        pass
            resultado.put(erro)

        def esperar():
            if not topo.winfo_exists():
                return
            try:
                erro = resultado.get_nowait()
            except queue.Empty:
                topo.after(150, esperar)
                return
            situacao.config(text=erro or "Tudo certo! Já pode perguntar qualquer coisa.", fg="#ffb4a8" if erro else "#3ddc97")

        def salvar():
            chaves = [entrada.get().strip() for entrada in (gemini, tavily)]
            if not any(chaves):
                situacao.config(text="Cole a chave primeiro.", fg="#ffb4a8")
                return
            for nome, chave in zip(CREDENCIAIS, chaves):
                if chave:
                    win32cred.CredWrite({"Type": win32cred.CRED_TYPE_GENERIC, "TargetName": nome, "UserName": "Jarvis",
                                         "CredentialBlob": chave, "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE})
            gemini.delete(0, "end")
            tavily.delete(0, "end")
            situacao.config(text="Testando a chave...", fg=AZUL)
            threading.Thread(target=testar, daemon=True).start()
            esperar()

        Botao(topo, "Salvar e testar", salvar, cor=AZUL, letra=FUNDO).pack(anchor="e", pady=(8, 0))
        gemini.focus_set()
        return topo

    def configurar_celular(self):
        """Liga o Jarvis a um bot do Telegram. O código do bot vai para o cofre do Windows, nunca para um arquivo."""
        self.mostrar()
        topo = tk.Toplevel(self.raiz, bg=FUNDO, padx=24, pady=20)
        topo.title("Jarvis no celular")
        titulo_escuro(topo)
        topo.transient(self.raiz)
        topo.resizable(False, False)

        def escrever(texto, cor=TEXTO, tamanho=10, estilo="normal", espaco=(0, 6)):
            rotulo = tk.Label(topo, text=texto, fg=cor, bg=FUNDO, font=("Segoe UI", tamanho, estilo), justify="left", anchor="w", wraplength=430)
            rotulo.pack(fill="x", pady=espaco)
            return rotulo

        escrever("Jarvis no celular", tamanho=14, estilo="bold")
        escrever("Mande pedidos pelo Telegram, de qualquer lugar. É grátis. O PC precisa estar ligado, com o Jarvis aberto.")
        escrever("1. Crie o seu bot", AZUL, 10, "bold", (10, 2))
        escrever("No Telegram, abra o BotFather, mande /newbot e escolha um nome e um usuário que termine em bot. Ele responde com um código "
                 "comprido, com números, dois-pontos e letras.", APAGADO, 9)
        Botao(topo, "Abrir o BotFather", lambda: webbrowser.open("https://t.me/BotFather")).pack(anchor="w")
        escrever("2. Cole o código do bot aqui", AZUL, 10, "bold", (12, 2))
        escrever("Ele vale como uma senha: não mostre para ninguém.", APAGADO, 9)
        entrada = tk.Entry(topo, show="•", width=38, bg=PAINEL, fg=TEXTO, insertbackground=AZUL, relief="flat", font=("Segoe UI", 11))
        entrada.pack(fill="x", ipady=6)
        escrever("3. Mostre qual é a sua conta", AZUL, 10, "bold", (12, 2))
        situacao = escrever("Depois de salvar, aparece aqui um número para você mandar ao bot. Só a conta que mandar esse número vai ser obedecida.", APAGADO, 9)
        escrever("As mensagens passam pelos servidores do Telegram. Não mande senhas por lá.", APAGADO, 9, espaco=(8, 4))
        resultado = queue.Queue()

        def dizer(texto, cor=TEXTO, grande=False):
            situacao.config(text=texto, fg=cor, font=("Segoe UI", 12 if grande else 10, "bold" if grande else "normal"))

        def testar(token):
            try:
                resultado.put((celular.conectar(token), ""))
            except ValueError as erro:
                resultado.put(("", str(erro)))
            except Exception as erro:
                resultado.put(("", "O Telegram não aceitou esse código. Copie de novo no BotFather." if getattr(erro, "code", 0) in (401, 404)
                               else "Não consegui falar com o Telegram. Confira a internet."))

        def esperar(nome=""):
            if not topo.winfo_exists():
                return
            if not nome:
                try:
                    nome, erro = resultado.get_nowait()
                except queue.Empty:
                    topo.after(150, esperar)
                    return
                if erro:
                    dizer(erro, "#ffb4a8")
                    return
                entrada.delete(0, "end")
                dizer(f"No celular, abra @{nome} no Telegram, toque em Começar e mande este número:\n{celular.codigo}", AZUL, True)
            if celular.dono:
                dizer(celular.problema or "Tudo certo! Já pode mandar pedidos pelo celular.", "#ffb4a8" if celular.problema else "#3ddc97")
            elif celular.problema or time.time() > celular.codigo_ate:
                dizer(celular.problema or "O número venceu. Cole o código do bot e salve de novo.", "#ffb4a8")
            else:
                topo.after(300, esperar, nome)

        def salvar():
            token = entrada.get().strip()
            if not token:
                dizer("Cole o código do bot primeiro.", "#ffb4a8")
                return
            dizer("Testando...", AZUL)
            threading.Thread(target=testar, args=(token,), daemon=True).start()
            esperar()

        def desligar():
            celular.desligar()
            dizer("Desligado. O Jarvis não recebe mais pedidos pelo celular.")

        if celular.dono:
            dizer(celular.problema or "O celular já está ligado. Para trocar de bot ou de conta, cole um código novo.", "#ffb4a8" if celular.problema else "#3ddc97")
        linha = tk.Frame(topo, bg=FUNDO)
        linha.pack(fill="x", pady=(8, 0))
        Botao(linha, "Salvar e testar", salvar, cor=AZUL, letra=FUNDO).pack(side="right")
        Botao(linha, "Desligar do celular", desligar).pack(side="left")
        entrada.focus_set()
        return topo

    def configurar_voz(self):
        """Escolha da voz, com amostra antes de salvar."""
        if not locutor:
            print("(Falta o arquivo voz.py. Feche e abra o Jarvis para baixar.)")
            return None
        self.mostrar()
        config, resultado, vozes = locutor.config, queue.Queue(), []
        topo = tk.Toplevel(self.raiz, bg=FUNDO, padx=24, pady=18)
        topo.title("Voz do Jarvis")
        titulo_escuro(topo)
        topo.transient(self.raiz)
        topo.resizable(False, False)

        def escrever(texto, cor=APAGADO, tamanho=9, estilo="normal", espaco=(0, 4)):
            rotulo = tk.Label(topo, text=texto, fg=cor, bg=FUNDO, font=("Segoe UI", tamanho, estilo), justify="left", anchor="w",
                              wraplength=430)
            rotulo.pack(fill="x", pady=espaco)
            return rotulo

        escrever("Voz do Jarvis", TEXTO, 14, "bold")
        lista = tk.Listbox(topo, height=7, bg=PAINEL, fg=TEXTO, selectbackground=BOLHA, selectforeground=TEXTO, relief="flat",
                           highlightthickness=0, font=("Segoe UI", 10), activestyle="none", exportselection=False)
        lista.pack(fill="x", pady=(2, 8))

        def controle(titulo, campo, de, ate):
            linha = tk.Frame(topo, bg=FUNDO)
            linha.pack(fill="x", pady=2)
            tk.Label(linha, text=titulo, width=11, anchor="w", fg=TEXTO, bg=FUNDO, font=("Segoe UI", 10)).pack(side="left")
            escala = Regua(linha, de, ate, round(config[campo] * 100))
            escala.pack(side="left", fill="x", expand=True)
            return escala
        velocidade = controle("Velocidade", "velocidade", 70, 120)
        volume = controle("Volume", "volume", 0, 100)
        ligada = tk.BooleanVar(topo, config["iniciar_ligada"])
        tk.Checkbutton(topo, text="Abrir o Jarvis com a voz ligada", variable=ligada, bg=FUNDO, fg=TEXTO, selectcolor=PAINEL,
                       activebackground=FUNDO, activeforeground=TEXTO, font=("Segoe UI", 10), anchor="w", bd=0,
                       highlightthickness=0).pack(fill="x", pady=(4, 8))

        def servico(titulo, explicacao, endereco, ao_conectar):
            escrever(titulo, AZUL, 10, "bold")
            escrever(explicacao)
            linha = tk.Frame(topo, bg=FUNDO)
            linha.pack(fill="x", pady=(0, 10))
            chave = tk.Entry(linha, show="•", bg=PAINEL, fg=TEXTO, insertbackground=AZUL, relief="flat", font=("Segoe UI", 11))
            chave.pack(side="left", ipady=5, fill="x", expand=True)

            def conectar():
                nova = chave.get().strip()
                chave.delete(0, "end")
                ao_conectar(nova)
            Botao(linha, "Conectar", conectar, altura=32).pack(side="right", padx=(8, 0))
            Botao(linha, "Criar chave", lambda: webbrowser.open(endereco), altura=32).pack(side="right", padx=(8, 0))
        servico("Fish Audio (grátis, com limite de uso)", "Não coloque cartão. A velocidade não muda nestas vozes. E-mails, "
                "tarefas e lembretes continuam na voz gratuita.", "https://fish.audio/app/api-keys/",
                lambda nova: conectar_fish(nova))
        servico("ElevenLabs (opcional)", "No plano grátis, só funcionam as vozes criadas por você, com cerca de 20 minutos de "
                "fala por mês.", "https://elevenlabs.io/app/settings/api-keys", lambda nova: conectar(nova))
        situacao = escrever("", AZUL, espaco=(0, 6))

        def preencher(da_conta=()):
            """A voz em uso começa marcada."""
            vozes[:] = [("gratis", codigo, f"{item[0]}  (gratuita)") for codigo, item in servico_de_voz.VOZES_GRATIS.items()]
            vozes.extend(("fish", codigo, f"{nome}  (Fish Audio)") for codigo, nome in servico_de_voz.VOZES_FISH.items())
            vozes.extend(("elevenlabs", codigo, f"{nome}  (ElevenLabs: {detalhes})") for codigo, nome, detalhes in da_conta)
            atual = config["provedor"], config[campo_da_voz[config["provedor"]]]
            if atual not in [item[:2] for item in vozes]:
                vozes.append((*atual, "Voz atual"))
            lista.delete(0, "end")
            for item in vozes:
                lista.insert("end", "  " + item[2])
            indice = [item[:2] for item in vozes].index(atual)
            lista.selection_set(indice)
            lista.see(indice)

        campo_da_voz = {"gratis": "voz_gratis", "fish": "voz_fish", "elevenlabs": "voz_eleven"}

        def escolhas():
            provedor, codigo, _ = vozes[(lista.curselection() or (0,))[0]]
            return {"provedor": provedor, campo_da_voz[provedor]: codigo,
                    "velocidade": velocidade.get() / 100, "volume": volume.get() / 100}

        def em_segundo_plano(aviso, tarefa):
            situacao.config(text=aviso, fg=AZUL)
            threading.Thread(target=lambda: resultado.put(tarefa()), daemon=True).start()

        def guardar(credencial, nova):
            win32cred.CredWrite({"Type": win32cred.CRED_TYPE_GENERIC, "TargetName": credencial, "UserName": "Jarvis",
                                 "CredentialBlob": nova, "Persist": win32cred.CRED_PERSIST_LOCAL_MACHINE})

        def conectar_fish(nova):
            def testar():
                aceita = False
                try:
                    servico_de_voz.conferir_fish(nova or servico_de_voz.chave_fish())
                    if nova:  # só guarda depois de o serviço aceitar
                        guardar(servico_de_voz.CREDENCIAL_FISH, nova)
                    aceita = True
                    servico_de_voz.testar_fish(nova or servico_de_voz.chave_fish())
                except servico_de_voz.FalhaVoz as erro:
                    inicio = "A chave foi aceita e guardada, mas" if aceita else "Fish Audio:"
                    return f"{inicio} {erro}.", True, None
                except Exception as erro:
                    return f"Fish Audio: resposta inesperada ({type(erro).__name__}).", True, None
                return "Conectado. Clique em Ouvir amostra e depois em Salvar.", False, "fish"
            nova = servico_de_voz.limpar_chave(nova)
            if not nova and not servico_de_voz.chave_fish():
                situacao.config(text="Cole a chave primeiro.", fg="#ffb4a8")
                return
            em_segundo_plano("Conectando... pode levar até 1 minuto.", testar)

        def buscar(nova):
            try:
                achadas = servico_de_voz.vozes_eleven(nova or None)
                restam = servico_de_voz.creditos_eleven(nova or None)
            except servico_de_voz.FalhaVoz as erro:
                return f"ElevenLabs: {erro}.", True, None
            except Exception as erro:
                return f"ElevenLabs: resposta inesperada ({type(erro).__name__}).", True, None
            if nova:  # só guarda depois de o serviço aceitar
                guardar(servico_de_voz.CREDENCIAL, nova)
            creditos = "" if restam is None else f" Restam {restam} créditos neste mês."
            return f"Conectado: {len(achadas)} vozes na sua conta.{creditos}", False, achadas

        def conectar(nova):
            if not nova and not servico_de_voz.chave_eleven():
                situacao.config(text="Cole a chave primeiro.", fg="#ffb4a8")
                return
            em_segundo_plano("Conectando...", lambda: buscar(nova))

        def ouvir_amostra():
            mudancas = escolhas()

            def tocar():
                erro = locutor.previa(**mudancas)
                return erro or "Gostou? Clique em Salvar.", bool(erro), None
            em_segundo_plano("Tocando a amostra...", tocar)

        def salvar():
            locutor.parar()
            locutor.mudar(**escolhas(), iniciar_ligada=ligada.get())
            topo.destroy()
            self.enviar("repete a voz nova")

        def esperar():
            if not topo.winfo_exists():
                return
            while not resultado.empty():
                texto, ruim, achadas = resultado.get()
                situacao.config(text=texto, fg="#ffb4a8" if ruim else "#3ddc97")
                if achadas == "fish":
                    if vozes[(lista.curselection() or (0,))[0]][0] != "fish":  # já deixa marcada a mais grave
                        indice = [item[0] for item in vozes].index("fish")
                        lista.selection_clear(0, "end")
                        lista.selection_set(indice)
                        lista.see(indice)
                elif achadas is not None:
                    preencher(achadas)
            topo.after(150, esperar)

        botoes = tk.Frame(topo, bg=FUNDO)
        botoes.pack(fill="x")
        Botao(botoes, "Salvar", salvar, cor=AZUL, letra=FUNDO).pack(side="right")
        Botao(botoes, "Ouvir amostra", ouvir_amostra).pack(side="right", padx=(0, 8))
        preencher()
        esperar()
        if servico_de_voz.chave_eleven():
            conectar("")
        return topo

    def desenhar(self):
        """O painel da esquerda muda uma vez por segundo. O reator e a caixa de chat quem move é o motor."""
        if time.time() - self.painel_em >= 1:
            self.painel_em = time.time()
            self.desenhar_painel()

    def medir_reator(self, evento):
        raio = max(60, min(round((300 if self.em_pe else 200) * self.escala), min(evento.width, evento.height) // 2 - 4))
        self.reator.place(relx=0.5, rely=0.5, anchor="center", width=raio * 2, height=raio * 2)
        self.reator_visto = raio

    def desenhar_reator(self, agora, tempo, numero):
        """Reator do peito do Homem de Ferro, aceso no meio. Cresce com a janela. Chamado pelo motor a cada quadro."""
        raio = self.reator_visto
        if not raio or not win32gui.IsWindowVisible(self.janela_reator) or win32gui.IsIconic(self.janela_raiz):
            return False
        vezes = 1 if self.motor.na_frente else 3  # com outro programa na frente, gasta um terço
        if numero % vezes:
            return True
        tempo *= vezes
        self.giro = (self.giro + tempo * 55) % 360
        pulso = 0.5 + 0.5 * math.sin(agora * 2 * math.pi / 0.8)  # uma piscada a cada 0,8 segundo
        if locutor and locutor.estado == "falando":  # acompanha a voz
            self.nivel += (locutor.nivel - self.nivel) * (1 - math.exp(-tempo * 22))
            pulso = self.nivel
        k, luz = raio / 84, 20 + 8 * min(1, pulso)
        self.pintura.mostrar(self.janela_reator, raio * 2, raio * 2, FUNDO, (
            ("arcos", AZUL, 6 * k, raio, raio, 72 * k, 18, [self.giro + i * 36 for i in range(10)]),
            *(("bola", cor, raio, raio, (luz + mais) * k) for cor, mais in (("#07182a", 13), ("#0a2a3f", 9), ("#0e4a66", 5), (AZUL, 0), ("#bff3ff", -3)))),
            paradas=(("arco", "#12405a", 1.2 * k, raio, raio, 81 * k, 0, 360), ("arco", AZUL, 2 * k, raio, raio, 61 * k, 0, 360),
                     ("arco", "#12405a", 1.2 * k, raio, raio, 55 * k, 0, 360)))
        return True

    def desenhar_painel(self):
        c, largura, altura = self.painel, self.LATERAL, self.painel.winfo_height() / self.escala
        agora, tarefas, todos = datetime.datetime.now(), ler_tarefas(), ler_lembretes()
        visto = f"{agora:%d/%m %H:%M}", altura, self.escala, self.clima, tarefas, todos
        if visto == self.painel_visto:
            return
        self.painel_visto = visto
        c.delete("info")
        k = self.escala  # as medidas abaixo são as da janela normal

        def escrever(x, y, texto, cor=TEXTO, tamanho=10, estilo="normal", lado="w", familia="Segoe UI"):
            c.create_text(x * k, y * k, text=texto, fill=cor, font=(familia, round(tamanho * k), estilo), anchor=lado, tags="info")

        def cortar(texto, caber, tamanho=10, estilo="normal"):
            return encurtar(c, texto, ("Segoe UI", round(tamanho * k), estilo), caber * k)

        def cartao(y1, y2):
            caixa_redonda(c, 1, y1 * k, (largura - 2) * k, y2 * k, 14 * k, fill=PAINEL, tags="info")

        escrever(largura / 2, 36, agora.strftime("%H:%M"), tamanho=36, lado="center", familia="Segoe UI Light")
        escrever(largura / 2, 72, f"{DIAS[agora.weekday()]}, {agora:%d/%m/%Y}", APAGADO, lado="center")

        cartao(98, 186)
        if self.clima:
            hoje = self.clima["dias"][0]
            desenhar_clima(c, self.clima["desenho"], 38 * k, 142 * k, 1.3 * k, PAINEL)
            escrever(70, 130, f"{self.clima['graus']}°", tamanho=20, estilo="bold")
            escrever(70, 160, cortar(self.clima["texto"].capitalize(), 90, 9), APAGADO, 9)
            escrever(largura - 16, 122, cortar(self.clima["cidade"], 110, estilo="bold"), AZUL,
                     estilo="bold", lado="e")
            escrever(largura - 16, 142, f"{hoje['min']}° a {hoje['max']}°", tamanho=9, lado="e")
            escrever(largura - 16, 160, f"Chuva {hoje['chuva']}%", APAGADO, 9, lado="e")
        else:
            escrever(largura / 2, 142, "Buscando a previsão..." if self.clima is None else "Sem previsão agora",
                     APAGADO, lado="center")

        topo = 338
        if not tarefas and not todos:  # cartões vazios só ocupariam espaço
            escrever(largura / 2, topo + 18, "Nenhuma tarefa ou lembrete", APAGADO, lado="center")
            escrever(largura / 2, topo + 40, 'Diga "anota comprar pão"', APAGADO, 9, lado="center")
            return
        if tarefas:
            cabem = int((altura - topo - 44) // 26)
            if cabem < 1:
                return
            linhas = min(len(tarefas), cabem, 6)
            fim = topo + 44 + 26 * linhas
            cartao(topo, fim)
            escrever(16, topo + 20, "SEU DIA", AZUL, 9, "bold")
            escrever(largura - 16, topo + 20, str(len(tarefas)), APAGADO, 9, lado="e")
            for i, tarefa in enumerate(tarefas[:linhas]):
                y = topo + 48 + 26 * i
                circulo(c, 24 * k, y * k, 8.5 * k, PAINEL, contorno=AZUL, tags="info")
                escrever(24, y, str(i + 1), AZUL, 8, lado="center")
                escrever(42, y, cortar(tarefa, largura - 60))
            topo = fim + 12
        cabem = int((altura - topo - 44) // 26)
        if not todos or cabem < 1:
            return
        lembretes = sorted(todos, key=lambda item: item["quando"])[:min(cabem, 6)]
        cartao(topo, topo + 44 + 26 * len(lembretes))
        escrever(16, topo + 20, "LEMBRETES", AZUL, 9, "bold")
        for i, item in enumerate(lembretes):
            y, quando = topo + 48 + 26 * i, datetime.datetime.fromtimestamp(item["quando"])
            hoje = quando.date() == agora.date()
            escrever(16, y, f"{quando:%H:%M}" if hoje else f"{quando:%d/%m}", AZUL, estilo="bold")
            escrever(62, y, cortar(item["texto"], largura - 80))


def manter_clima(janela):
    """Atualiza a previsão do painel a cada 15 minutos, sem travar a janela."""
    while True:
        try:
            cidade = minha_cidade()
            PREVISOES.pop(cidade.lower(), None)
            janela.clima = (clima_recente(cidade) if cidade else None) or {}
        except Exception:
            janela.clima = janela.clima or {}
        time.sleep(900 if janela.clima else 120)


def trabalhar(janela):
    """Ouve e executa em segundo plano, para a janela não travar."""
    import pythoncom
    pythoncom.CoInitialize()
    status = lambda texto: janela.fila_tela.put((texto,))
    microfone = None
    try:
        reconhecedor = sr.Recognizer()
        gravar = lambda: janela.ouvindo and not (locutor and locutor.estado in ("falando", "pausada")) and not alarme_soando
        try:
            status("Ajustando o microfone, fique em silêncio...")
            microfone = abrir_microfone(reconhecedor, gravar)
            reconhecedor.adjust_for_ambient_noise(microfone, duration=2)
            falar(saudacao())
            print('(Pode falar direto agora. Depois que a conversa acabar, comece com "Jarvis".)')
        except (OSError, AttributeError, AssertionError, sr.WaitTimeoutError):
            if microfone:
                fechar_microfone(microfone)
            microfone = None
            falar("Sem microfone. Digite os comandos.")
        mostrar_barra("fim")
        threading.Thread(target=conferir_relogio, daemon=True).start()

        ativo, conversando, ate, anterior = True, False, 0, ""
        primeira = False  # cumprimentou e está esperando o primeiro pedido
        tentar_em = time.monotonic() + 3  # sem microfone, quando procurar um de novo

        def religar():
            """O fone desconectou, voltou ou foi trocado: passa a ouvir o microfone que o Windows usa agora."""
            nonlocal microfone, tentar_em
            if microfone:
                fechar_microfone(microfone)
                microfone = None
                print("(O microfone mudou ou desconectou. Religando...)")
            if locutor:
                locutor.soltar_audio()
            try:
                microfone = abrir_microfone(reconhecedor, gravar)
                print("(Microfone ligado. Pode falar.)")
            except (OSError, AttributeError, AssertionError):
                tentar_em = time.monotonic() + 3

        def seguir():
            """Acabou de responder: continua ouvindo por um tempo, sem precisar do nome."""
            nonlocal ate
            time.sleep(0.25)  # o finzinho da voz do Jarvis ainda está no ar
            microfone.stream.esquecer()
            ate = time.time() + CONVERSA
            mostrar_barra("continuar")

        def atender():
            """Cumprimentou: o que a pessoa disser em seguida já é com ele."""
            nonlocal conversando, primeira, ate
            if microfone and janela.ouvindo:
                conversando = primeira = True
                seguir()
                ate = time.time() + CONVERSA_INICIAL

        atender()
        while ativo:
            if microfone.stream.caiu() if microfone else time.monotonic() >= tentar_em:
                religar()
            if locutor:
                locutor.nova_vez()
            avisar_lembretes()
            tocar_alarme()
            global acordou, relogio_errado
            if relogio_errado is not None:
                falar_do_relogio(relogio_errado)
                relogio_errado = None
                mostrar_barra("fim")
                if primeira:
                    atender()
            if acordou:
                acordou = False
                if ler_ajustes().get("bom_dia", True) and ultimo_bom_dia != datetime.date.today():
                    dar_bom_dia()
                    mostrar_barra("fim")
                    atender()
            conferir_desligamento()
            conferir_som_pendente()
            if pesquisador.falar_prontas() and conversando and microfone and janela.ouvindo:
                seguir()
            if pesquisador.ignorou:
                pesquisador.ignorou = conversando = False
            falado = continuando = origem.celular = False
            try:
                comando = janela.fila_comandos.get_nowait()
                origem.celular = isinstance(comando, DoCelular)  # volta a ser False na próxima volta
            except queue.Empty:
                if not (microfone and janela.ouvindo):
                    som.devolver()
                    if tecla_chamou.is_set():
                        tecla_chamou.clear()
                        falar("O microfone está desligado.")
                        mostrar_barra("fim")
                    status(pesquisador.etapa or ("Sem microfone. Digite um comando." if janela.ouvindo else
                                                 "Microfone desligado. Digite um comando."))
                    time.sleep(0.2)
                    continue
                na_conversa = conversando and not pesquisador.etapa and time.time() < ate
                pesquisador.seguindo = na_conversa
                if ate and not na_conversa:
                    ate, primeira = 0, False
                    mostrar_barra("fim")
                if not na_conversa and not pesquisador.etapa and not (aguardando_musica and time.time() - som.desde < 15):
                    if som.devolver():
                        microfone.stream.voltou()
                status(pesquisador.etapa or ("Pode continuar, estou ouvindo..." if na_conversa else "Ouvindo... diga \"Jarvis\""))
                if tecla_chamou.is_set():
                    tecla_chamou.clear()
                    if som.abaixar():
                        microfone.stream.abaixou()
                    microfone.stream.esquecer()
                    status("Pode falar...")
                    mostrar_barra("ouvindo")
                    frase = ouvir(reconhecedor, microfone, espera=5, atento=True)
                    if not frase:
                        mostrar_barra("fim")
                        continue
                    frase = "jarvis " + frase
                else:
                    frase = ouvir(reconhecedor, microfone, espera=0.4 if pesquisador.etapa else 1,
                                  ceder=lambda: tecla_chamou.is_set() or not pesquisador.prontas.empty(),
                                  atento="conversa" if na_conversa or alarme_tocando else False)
                if not janela.ouvindo:
                    continue
                chamado = re.search(NOME + "(.*)", frase)
                if alarme_tocando and (quer_parar_alarme(frase) or minutos_de_soneca(frase)):  # para desligar o despertador não precisa do nome
                    comando = frase
                elif chamado:
                    comando = chamado.group(1)
                    falado = True
                    if som.abaixar():
                        microfone.stream.abaixou()
                    if not comando:  # pode ter sido só uma pausa depois do nome: espera um pouco antes de perguntar
                        status("Pode falar...")
                        mostrar_barra("ouvindo")
                        comando = ouvir(reconhecedor, microfone, espera=0.7, atento=True)
                    if not comando:
                        falar("Sim, senhor?")
                        mostrar_barra("ouvindo")
                        comando = ouvir(reconhecedor, microfone, atento=True)
                        if not comando:
                            mostrar_barra("fim")
                elif aguardando_musica and frase:
                    comando = frase
                elif na_conversa and frase and not eco(frase):
                    comando, falado, continuando = completar(frase, anterior), True, not primeira
                else:
                    if na_conversa:
                        mostrar_barra("continuar")
                    continue
            if comando and alarme_tocando:
                tocando, minutos = alarme_tocando, minutos_de_soneca(comando)
                parar_alarme(desligou=not minutos and quer_parar_alarme(comando))
                if minutos and tocando:
                    adiar_alarme(tocando["item"], minutos)
                    mostrar_barra("fim")
                    continue
                if quer_parar_alarme(comando):
                    falar("Alarme desligado.")
                    mostrar_barra("fim")
                    continue
            if comando:
                if locutor:
                    locutor.nova_vez()
                status("Processando...")
                mostrar_barra("pensando", comando)
                pesquisador.falado, pesquisador.continuando = falado, continuando
                # Se ele esperava o nome da música, depois vem música: nada de continuar ouvindo
                conversando = falado and not aguardando_musica and (
                    not re.search(SEM_CONVERSA, pelo_dicionario(comando)) or bool(re.search(r"\b" + TIPOS + r"\b", comando)))
                ate, anterior = 0, comando
                pesquisador.seguindo = False
                if quer_encerrar(comando) or ((continuando or primeira) and not aguardando_musica and ENCERRAR.fullmatch(comando)):
                    encerrar_conversa()
                    conversando, anterior = False, ""
                elif (falado or pelo_celular()) and not aguardando_musica and AGRADECER.fullmatch(comando):
                    esquecer_confirmacao()
                    falar("Às ordens, senhor.")
                    conversando = False
                else:
                    global modo_ligado
                    celular.quieto, antes = True, perguntas_abertas()
                    try:
                        ativo = executar(comando)
                    except Exception as erro:
                        if not pelo_celular():
                            raise
                        print(f"Erro: {erro}")  # longe do PC não dá para reabrir o Jarvis: ele continua de pé
                        falar("Deu um erro nesse pedido, e não consegui fazer.")
                    if pelo_celular():
                        terminar_pedido(antes)
                        conversando = False  # a resposta vem pelo celular, e não pelo microfone
                    elif montando_modo or esperando_sim or esperando_tela or esperando_tarefa:  # ele perguntou alguma coisa: escuta a resposta sem precisar do nome
                        conversando = falado or bool(microfone and janela.ouvindo)
                    elif modo_ligado:
                        conversando = False
                    modo_ligado = False
                primeira = False
                if not pesquisador.etapa:
                    mostrar_barra("fim")
                    if ativo and conversando and not aguardando_musica and pesquisador.prontas.empty():
                        seguir()
        janela.fila_tela.put(None)  # "Jarvis, desligar" fecha a janela
    except Exception as erro:
        print(f"Erro: {erro}")
        status("Algo deu errado. Feche e abra o Jarvis.")
    finally:
        som.devolver()
        if microfone:
            fechar_microfone(microfone)


def console(mostrar):
    """Esconde ou mostra a janela preta do CMD."""
    try:
        ctypes.windll.user32.ShowWindow(ctypes.windll.kernel32.GetConsoleWindow(), 5 if mostrar else 0)
    except AttributeError:
        pass  # fora do Windows


def main():
    # Se o Jarvis já estiver aberto em segundo plano, mostra aquele em vez de abrir outro
    aberto = win32gui.FindWindow(Bandeja.CLASSE, None)
    if aberto:
        win32gui.PostMessage(aberto, win32con.WM_COMMAND, Bandeja.ABRIR, 0)
        return
    # Sem isto o Windows trata a janela como "Python" e usa o ícone dele na barra de tarefas
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ID_WINDOWS)
    janela = Janela()
    global mostrar_barra, pesquisador
    pesquisador = Pesquisador(janela)
    mostrar_barra = lambda estado, dados=None: janela.fila_tela.put((estado, dados))
    saida = sys.stdout
    sys.stdout = janela
    console(False)
    try:
        threading.Thread(target=trabalhar, args=(janela,), daemon=True).start()
        threading.Thread(target=manter_clima, args=(janela,), daemon=True).start()
        celular.janela = janela
        celular.carregar()
        janela.atualizar()
        janela.raiz.mainloop()
    finally:
        if locutor:
            locutor.parar()
        pesquisador.parar()
        som.devolver()
        janela.bandeja.encerrar()
        sys.stdout = saida
        console(True)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nEncerrado.")
    except Exception as erro:
        print(f"Erro: {erro}")
        input("Pressione Enter para sair...")
