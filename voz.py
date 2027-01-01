"""Serviço de voz do Jarvis: transforma texto em fala e toca enquanto ainda está sendo gerada.

Provedores, na ordem: Fish Audio ou ElevenLabs (se escolhida), voz neural gratuita da Microsoft e, sem internet, a voz do Windows.
Para acrescentar outro, crie uma classe com "nome" e "gerar" e coloque em PROVEDORES.

A chave da ElevenLabs vem da variável de ambiente ELEVENLABS_API_KEY ou do Gerenciador de Credenciais do Windows.
A da Fish Audio, de FISH_API_KEY ou do mesmo lugar. Elas nunca vão para arquivo, tela ou mensagem de erro. ELEVENLABS_VOICE_ID, se existir, vale mais que a voz escolhida.
"""
import array
import asyncio
import ctypes
import hashlib
import http.client
import json
import math
import os
import queue
import re
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

PASTA = os.path.dirname(os.path.abspath(__file__))
ARQUIVO = os.path.join(PASTA, "voz.json")  # suas preferências, só neste computador
PASTA_CACHE = os.path.join(tempfile.gettempdir(), "jarvis_vozes")
CREDENCIAL = "Jarvis/ElevenLabs"
API = "https://api.elevenlabs.io"
CREDENCIAL_FISH = "Jarvis/FishAudio"
API_FISH = "https://api.fish.audio"
# Modelo sem custo. Não deixe configurável: um nome errado é cobrado como o modelo pago.
# O sucessor, "s3-pro-free", também é grátis, mas em 01/01/2027 não respondia nem em 50 segundos; este responde em 1.
MODELO_FISH = "s2.1-pro-free"
TAXA = 24000          # amostras por segundo; todos os provedores entregam PCM mono de 16 bits
BLOCO = 1200          # amostras tocadas por vez (50 ms): é o tempo máximo para pausar ou parar
ADIANTADO = 45        # segundos de áudio prontos à frente, no máximo
GUARDAR = 60          # segundos da última fala guardados para "repetir"

PADRAO = {
    "provedor": "gratis",            # "gratis", "fish" ou "elevenlabs"
    "voz_gratis": "antonio-grave",
    "voz_eleven": "",
    "voz_fish": "0be7a95f81df42419fa94fc6b6bf5fe9",
    "modelo_eleven": "eleven_flash_v2_5",
    "velocidade": 0.92,
    "volume": 1.0,
    "eco": 0.25,                     # eco de garagem; 0 desliga
    "estabilidade": 0.60,
    "similaridade": 0.80,
    "estilo": 0.10,
    "iniciar_ligada": True,
}
LIMITES = {"velocidade": (0.7, 1.2), "volume": (0.0, 1.0), "eco": (0.0, 1.0), "estabilidade": (0.0, 1.0), "similaridade": (0.0, 1.0),
           "estilo": (0.0, 1.0)}
# Ajuste de velocidade e estabilidade conforme o assunto
TONS = {"normal": (0.0, 0.0), "alerta": (0.05, 0.10), "boa": (0.03, -0.08)}
VOZES_GRATIS = {  # código: (nome na tela, voz da Microsoft, mudança de tom)
    "antonio-grave": ("Antônio grave", "pt-BR-AntonioNeural", "-20Hz"),
    "antonio-profundo": ("Antônio profundo", "pt-BR-AntonioNeural", "-32Hz"),
    "antonio": ("Antônio natural", "pt-BR-AntonioNeural", "-4Hz"),
    "william": ("William, internacional", "en-AU-WilliamMultilingualNeural", "-8Hz"),
    "brian": ("Brian, internacional", "en-US-BrianMultilingualNeural", "-20Hz"),
}
# Jeito fixo de uma voz, somado à emoção da frase. O código da voz vem antes do "#".
ESTILOS_FISH = {"coroa": "elderly man, raspy, slow"}
VOZES_FISH = {  # narradores públicos da Fish Audio, um para cada estilo das vozes de rankingvozes.com.br (não são as mesmas vozes)
    "39ba7b1ab5d44e5dab4ab09d6a0354ad": "Animado, jovem e energético",
    "95cb1b526bca44299362f7a719cb0b65": "Dash, jovem e claro",
    "f1828be24b8049d58f2e74f79104932b": "Expressivo, alegre e caloroso",
    "df1fa6d2ae194b3ebcbae60df48fde35": "Locutor, confiante, de propaganda",
    "0be7a95f81df42419fa94fc6b6bf5fe9": "Grave, profundo e firme",
    "d0e8a87bcf674fa092d458f2af4f4900": "Fernando Will, de contar histórias",
    "4b02d057165c4798b0ceba194b765e90": "Alex, jovem e direto",
    "b59c8403f2354d46ba0003589b947316": "Veterano, mais velho e calmo",
    "7867cd0921824c0fafad69768d111b96#coroa": "Otávio, coroa da sinuca",
}
AMOSTRA = "E aí, beleza? Essa é a minha voz. Pô, ficou maneiro demais! Bora testar?"


class Cancelado(Exception):
    pass


class FalhaVoz(Exception):
    """Motivo pronto para mostrar e por quantos segundos não vale a pena tentar de novo."""
    def __init__(self, motivo, espera=0):
        super().__init__(motivo)
        self.espera = espera


# ---------- Texto: o que se escreve não é igual ao que se fala ----------
UNIDADES = ("zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete "
            "dezoito dezenove").split()
DEZENAS = "- - vinte trinta quarenta cinquenta sessenta setenta oitenta noventa".split()
CENTENAS = "- cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos".split()
MESES = "janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split()
LETRAS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ", ("á bê cê dê é éfe gê agá i jota cá éle ême ene ó pê quê érre ésse tê u vê "
                                                "dáblio xis ípsilon zê").split()))
SOLETRAR = {"INSS", "IBGE", "IA", "URL", "API", "EUA", "USB", "IOF", "IPVA", "IPTU", "UFRJ", "CEO", "FGTS"}
ORDINAIS = ("", "primeir", "segund", "terceir", "quart", "quint", "sext", "sétim", "oitav", "non", "décim")


def limpar(texto):
    """Tira o que não deve ser lido: marcações, links, citações e emojis."""
    texto = re.sub(r"```.*?```", " ", texto, flags=re.S)
    texto = re.sub(r"!?\[([^\]]+)\]\([^)]*\)", r"\1", texto)
    texto = re.sub(r"\s*\[\d+(?:\s*,\s*\d+)*\]", "", texto)
    texto = re.sub(r"(?:https?://|www\.)\S*[^\s.,;:!?)]", "o link", texto)
    texto = re.sub(r"(?m)^\s*(?:[-*•]|#{1,6}|>)\s+", "", texto)
    texto = re.sub(r"[*`~|]+|(?<!\w)_+|_+(?!\w)", "", texto)
    texto = re.sub(r"[\U0001F000-\U0001FAFF\u2190-\u2BFF\uFE0F\u200D\u20E3]", "", texto)
    texto = texto.replace("·", ",")
    texto = re.sub(r"(?<![.!?:;,])\s*\n+\s*", ". ", texto.strip())
    return re.sub(r"\s+([.,;:!?])", r"\1", " ".join(texto.split()))


def numero(n, feminino=False):
    """1743 -> mil setecentos e quarenta e três."""
    if n < 20:
        return {1: "uma", 2: "duas"}.get(n, UNIDADES[n]) if feminino else UNIDADES[n]
    if n < 100:
        return DEZENAS[n // 10] + (f" e {numero(n % 10, feminino)}" if n % 10 else "")
    if n < 1000:
        centena = "cem" if n == 100 else CENTENAS[n // 100]
        if feminino and n >= 200:
            centena = centena[:-2] + "as"
        return centena + (f" e {numero(n % 100, feminino)}" if n % 100 else "")
    for valor, um, varios in ((10 ** 9, "um bilhão", "bilhões"), (10 ** 6, "um milhão", "milhões"), (1000, "mil", "mil")):
        if n >= valor:
            inicio = um if n // valor == 1 else f"{numero(n // valor, feminino and valor == 1000)} {varios}"
            resto = n % valor
            if not resto:
                return inicio
            return f"{inicio}{' e ' if resto <= 100 or (resto < 1000 and resto % 100 == 0) else ' '}{numero(resto, feminino)}"


def ler_numero(escrito, feminino=False):
    """Aceita 1.743, 13,75 e 42."""
    inteiro, _, decimal = escrito.partition(",")
    inteiro = inteiro.replace(".", "")
    if len(inteiro) > 12 or (len(inteiro) > 1 and inteiro[0] == "0"):
        return " ".join(UNIDADES[int(d)] for d in inteiro + decimal)
    texto = numero(int(inteiro), feminino)
    if decimal:
        zeros = len(decimal) - len(decimal.lstrip("0"))
        resto = decimal.lstrip("0")
        texto += " vírgula " + " ".join(["zero"] * zeros + ([numero(int(resto))] if resto and len(resto) < 4 else
                                                           [UNIDADES[int(d)] for d in resto]))
    return texto


def datas(texto):
    """15/01 -> quinze de janeiro. Sem o ano, o mês precisa ter dois dígitos, para não confundir com 24/7."""
    def data(achado):
        dia, mes, ano = int(achado[1]), int(achado[2]), achado[3]
        if not (1 <= dia <= 31 and 1 <= mes <= 12) or not (ano or len(achado[2]) == 2):
            return achado[0]
        return f"{'primeiro' if dia == 1 else numero(dia)} de {MESES[mes - 1]}" + (f" de {numero(int(ano))}" if ano else "")
    return re.sub(r"(?<![\d/])(\d{1,2})/(\d{1,2})(?:/(\d{4}))?(?![\d/])", data, texto)


def por_extenso(texto):
    """Escreve números, datas, horas, moedas e siglas como se fala. O modelo Flash da ElevenLabs não faz isso sozinho."""
    n = r"\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?"

    def dinheiro(achado):
        singular, plural = {"R$": ("real", "reais"), "US$": ("dólar", "dólares"), "€": ("euro", "euros")}[achado[1]]
        valor, grande = achado[2], achado[3]
        if grande:
            return f"{ler_numero(valor)} {grande} de {plural}"
        inteiro, _, centavos = valor.partition(",")
        if centavos and len(centavos) != 2:
            return f"{ler_numero(valor)} {plural}"
        inteiro, centavos = int(inteiro.replace(".", "")), int(centavos or 0)
        de = "de " if inteiro >= 10 ** 6 and inteiro % 10 ** 6 == 0 else ""
        partes = [f"{numero(inteiro)} {de}{singular if inteiro == 1 else plural}"] if inteiro or not centavos else []
        if centavos:
            partes.append(f"{numero(centavos)} centavo{'s' if centavos > 1 else ''}")
        return " e ".join(partes)

    def hora(achado):
        h, m = int(achado[1]), int(achado[2] or 0)
        if h > 23 or m > 59:
            return achado[0]
        horas = f"{numero(h, True)} hora{'s' if h != 1 else ''}"
        if not m:
            return horas
        return f"{numero(h, True)} e {numero(m)}" if m >= 10 else f"{horas} e {numero(m)} minuto{'s' if m > 1 else ''}"

    def ordinal(achado):
        valor, final = int(achado[1]), "a" if achado[2] == "ª" else "o"
        return ORDINAIS[valor] + final if 0 < valor <= 10 else numero(valor)

    texto = re.sub(rf"(US\$|R\$|€)\s*({n})(?:\s+(mil|milhão|milhões|bilhão|bilhões|trilhão|trilhões)\b)?", dinheiro, texto)
    texto = datas(texto)
    texto = re.sub(r"\b(\d{1,2})(?:h|:)(\d{2})(?:min)?\b", hora, texto)
    texto = re.sub(r"\b(\d{1,2})()h\b", hora, texto)
    texto = re.sub(r"\b(\d{1,3})([ºª])", ordinal, texto)
    texto = re.sub(rf"({n})\s*%", lambda a: ler_numero(a[1]) + " por cento", texto)
    texto = re.sub(rf"(-?)({n})\s*°(?:\s*C\b)?", lambda a: ("menos " if a[1] else "") + ler_numero(a[2]) +
                   (" grau" if a[2] == "1" else " graus"), texto)
    texto = re.sub(rf"({n})(\s*)km/h\b", lambda a: ler_numero(a[1]) + " quilômetros por hora", texto)
    texto = re.sub(rf"({n})(\s*)km\b", lambda a: ler_numero(a[1]) + " quilômetros", texto)
    texto = re.sub(rf"(?<![\w.,])({n})(?=\s+(?:horas?|pessoas|vezes|tarefas|notícias|semanas|páginas|fontes)\b)",
                   lambda a: ler_numero(a[1], True), texto)
    texto = re.sub(rf"(?<![\w.,])({n})(?!\w)", lambda a: ler_numero(a[1]), texto)
    return re.sub(r"\b[A-Z]{2,5}\b", lambda a: " ".join(LETRAS[x] for x in a[0]) if a[0] in SOLETRAR
                  or not set(a[0]) & set("AEIOU") else a[0], texto)


def dividir(texto, primeiro=220, demais=420):
    """Quebra em frases inteiras. O começo é curto, para a fala iniciar logo."""
    partes, atual = [], ""
    for frase in re.findall(r".+?(?:[.!?…]+[\"”)]*(?=\s|$)|$)\s*", texto, re.S):
        while len(frase) > demais:  # frase enorme: corta na última vírgula ou espaço
            corte = max(frase.rfind(", ", 0, demais), 0) or max(frase.rfind(" ", 0, demais), 0) or demais
            frase, resto = frase[:corte + 1], frase[corte + 1:]
            if atual:
                partes.append(atual.strip())
            partes.append(frase.strip())
            atual, frase = "", resto
        if atual and len(atual) + len(frase) > (demais if partes else primeiro):
            partes.append(atual.strip())
            atual = ""
        atual += frase
    return [parte for parte in partes + [atual.strip()] if parte]


# ---------- Decodificador de MP3 que já vem no Windows ----------
class Formato(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("tipo", ctypes.c_ushort), ("canais", ctypes.c_ushort), ("taxa", ctypes.c_uint), ("media", ctypes.c_uint),
                ("bloco", ctypes.c_ushort), ("bits", ctypes.c_ushort), ("extra", ctypes.c_ushort)]


class FormatoMp3(ctypes.Structure):
    _pack_ = 1
    _fields_ = [("base", Formato), ("id", ctypes.c_ushort), ("opcoes", ctypes.c_uint), ("bloco", ctypes.c_ushort),
                ("quadros", ctypes.c_ushort), ("atraso", ctypes.c_ushort)]


class Cabecalho(ctypes.Structure):
    _fields_ = [("tamanho", ctypes.c_uint), ("situacao", ctypes.c_uint), ("usuario", ctypes.c_size_t),
                ("origem", ctypes.c_void_p), ("origem_total", ctypes.c_uint), ("origem_usada", ctypes.c_uint),
                ("origem_usuario", ctypes.c_size_t), ("destino", ctypes.c_void_p), ("destino_total", ctypes.c_uint),
                ("destino_usado", ctypes.c_uint), ("destino_usuario", ctypes.c_size_t), ("reservado", ctypes.c_uint * 15)]


class Mp3:
    """Converte MP3 (24 kHz, 48 kbps, mono) em PCM aos poucos, conforme chega da internet."""
    def __init__(self):
        self.acm = ctypes.WinDLL("msacm32")
        self.fluxo, self.resto = ctypes.c_void_p(), b""
        entrada = FormatoMp3(Formato(0x55, 1, TAXA, 6000, 1, 0, 12), 1, 2, 144, 1, 0)
        saida = Formato(1, 1, TAXA, TAXA * 2, 2, 16, 0)
        if self.acm.acmStreamOpen(ctypes.byref(self.fluxo), None, ctypes.byref(entrada), ctypes.byref(saida), None, 0, 0, 4):
            raise FalhaVoz("o Windows não tem o decodificador de MP3", 3600)

    def converter(self, dados):
        dados = self.resto + dados
        origem = ctypes.create_string_buffer(dados, len(dados))
        destino = ctypes.create_string_buffer(len(dados) * 10 + 8192)
        c = Cabecalho(tamanho=ctypes.sizeof(Cabecalho), origem=ctypes.addressof(origem), origem_total=len(dados),
                      destino=ctypes.addressof(destino), destino_total=len(destino))
        if self.acm.acmStreamPrepareHeader(self.fluxo, ctypes.byref(c), 0):
            raise FalhaVoz("não consegui decodificar o áudio")
        erro = self.acm.acmStreamConvert(self.fluxo, ctypes.byref(c), 4)
        pcm, self.resto = destino.raw[:c.destino_usado], dados[c.origem_usada:]
        self.acm.acmStreamUnprepareHeader(self.fluxo, ctypes.byref(c), 0)
        if erro:
            raise FalhaVoz("não consegui decodificar o áudio")
        return pcm

    def fechar(self):
        self.acm.acmStreamClose(self.fluxo, 0)


# ---------- Provedores ----------
class Conexao:
    """Ligação com a voz gratuita, aberta antes da hora: conectar leva mais de 1 segundo, gerar a voz só 0,2."""
    DURA = 25      # segundos parada; depois disso o serviço pode já ter desligado
    ESQUECER = 60  # segundos parada até fechar

    def __init__(self):
        self.trava = threading.Lock()
        self.laco = self.livre = self.abrindo = None  # livre: (ligação, sessão, última vez usada)

    def rodar(self, tarefa):
        with self.trava:
            if not self.laco:
                self.laco = asyncio.new_event_loop()
                threading.Thread(target=self.laco.run_forever, daemon=True).start()
        return asyncio.run_coroutine_threadsafe(tarefa, self.laco)

    def serve(self):
        livre = self.livre
        return livre and not livre[0].closed and time.time() - livre[2] < self.DURA

    def aquecer(self):
        if not self.serve() and not (self.abrindo and not self.abrindo.done()):
            self.abrindo = self.rodar(self.guardar_nova())

    async def guardar_nova(self):
        try:
            await self.devolver(*await self.abrir())
        except Exception:
            pass  # era só um adiantamento; na hora de falar tenta de novo

    async def devolver(self, ligacao, sessao):
        antiga, self.livre = self.livre, (ligacao, sessao, time.time())
        if antiga:
            await self.fechar(*antiga[:2])
        self.laco.call_later(self.ESQUECER, lambda: asyncio.ensure_future(self.esquecer(ligacao)))

    async def esquecer(self, ligacao):
        livre = self.livre
        if livre and livre[0] is ligacao and time.time() - livre[2] >= self.ESQUECER - 1:
            self.livre = None
            await self.fechar(*livre[:2])

    @staticmethod
    async def fechar(ligacao, sessao):
        try:
            await asyncio.wait_for(ligacao.close(), 2)
        except Exception:
            pass
        await sessao.close()

    @staticmethod
    async def abrir():
        import aiohttp
        from edge_tts import constants, drm, network, protocol
        sessao = aiohttp.ClientSession(trust_env=True)
        try:
            ligacao = await asyncio.wait_for(sessao.ws_connect(
                f"{constants.WSS_URL}&ConnectionId={protocol.connect_id()}&Sec-MS-GEC={drm.DRM.generate_sec_ms_gec()}"
                f"&Sec-MS-GEC-Version={constants.SEC_MS_GEC_VERSION}", compress=15,
                headers=drm.DRM.headers_with_muid(constants.WSS_HEADERS), ssl=network.SSL_CTX), 6)
            await ligacao.send_str(
                f"X-Timestamp:{protocol.date_to_string()}\r\nContent-Type:application/json; charset=utf-8\r\n"
                'Path:speech.config\r\n\r\n{"context":{"synthesis":{"audio":{"metadataoptions":{"sentenceBoundaryEnabled":'
                '"false","wordBoundaryEnabled":"false"},"outputFormat":"audio-24khz-48kbitrate-mono-mp3"}}}}\r\n')
            return ligacao, sessao
        except BaseException:
            await sessao.close()
            raise

    async def falar(self, fala, saida):
        """Pede a voz e vai pondo o MP3 na fila "saida"; None marca o fim."""
        import aiohttp
        from edge_tts import protocol
        ligacao = sessao = None
        inteira = False
        try:
            if self.abrindo and not self.abrindo.done():
                await asyncio.wait_for(asyncio.wrap_future(self.abrindo), 7)
            if self.serve():
                (ligacao, sessao, _), self.livre = self.livre, None
            else:
                ligacao, sessao = await self.abrir()
            await ligacao.send_str(protocol.ssml_headers_plus_data(
                protocol.connect_id(), protocol.date_to_string(), protocol.mkssml(fala.tts_config, next(iter(fala.texts)))))
            while not inteira:
                recado = await asyncio.wait_for(ligacao.receive(), 8)
                if recado.type == aiohttp.WSMsgType.BINARY:
                    dados = protocol.parse_binary_message(recado.data)[1]
                    if dados:
                        saida.put(dados)
                elif recado.type == aiohttp.WSMsgType.TEXT:
                    inteira = "Path:turn.end" in recado.data
                else:
                    raise OSError("a ligação caiu")
        finally:
            saida.put(None)
            if inteira:
                await self.devolver(ligacao, sessao)
            elif ligacao:
                await self.fechar(ligacao, sessao)


CONEXAO = Conexao()


class Gratis:
    nome = "Voz gratuita"

    @staticmethod
    def gerar(texto, config, tom, antes, depois, emitir):
        import edge_tts  # pesada (14 MB): só carrega quando há algo novo para falar
        _, voz, altura = VOZES_GRATIS.get(config["voz_gratis"], VOZES_GRATIS[PADRAO["voz_gratis"]])
        ritmo = round((config["velocidade"] + TONS[tom][0] - 1) * 100)

        def nova():
            return edge_tts.Communicate(datas(texto), voz, pitch=altura, rate=f"{ritmo:+d}%", connect_timeout=8,
                                        receive_timeout=12)

        async def baixar():
            decodificador = Mp3()
            try:
                async for parte in nova().stream():
                    if parte["type"] == "audio":
                        emitir(decodificador.converter(parte["data"]))
            finally:
                decodificador.fechar()

        def pela_conexao():
            """Devolve False se não deu e nada foi tocado ainda."""
            saida, decodificador, tocou = queue.Queue(), Mp3(), False
            tarefa = CONEXAO.rodar(CONEXAO.falar(nova(), saida))
            try:
                while (dados := saida.get(timeout=20)) is not None:
                    emitir(decodificador.converter(dados))
                    tocou = True
                tarefa.result(5)
                return tocou
            except Cancelado:
                tarefa.cancel()
                raise
            except Exception:
                tarefa.cancel()
                if tocou:
                    raise
                return False
            finally:
                decodificador.fechar()
        try:
            if not pela_conexao():
                asyncio.run(baixar())
        except (Cancelado, FalhaVoz):
            raise
        except Exception as erro:  # sem internet ou serviço fora do ar
            raise FalhaVoz(f"sem resposta ({type(erro).__name__})", 20)


def chave_eleven():
    return ler_chave("ELEVENLABS_API_KEY", CREDENCIAL)


def chave_fish():
    return ler_chave("FISH_API_KEY", CREDENCIAL_FISH)


def ler_chave(variavel, credencial):
    chave = os.environ.get(variavel, "").strip()
    if chave:
        return chave
    try:
        import win32cred
        return win32cred.CredRead(credencial, win32cred.CRED_TYPE_GENERIC)["CredentialBlob"].decode("utf-16-le").strip()
    except Exception:
        return ""


def pedir_eleven(caminho, corpo=None, chave=None):
    """Abre uma resposta da ElevenLabs ou explica por que não deu."""
    pedido = urllib.request.Request(API + caminho, data=corpo and json.dumps(corpo).encode(), headers={
        "Content-Type": "application/json", "xi-api-key": chave or chave_eleven()})
    try:
        return urllib.request.urlopen(pedido, timeout=10)
    except urllib.error.HTTPError as erro:
        detalhe = erro.read(3000).decode("utf-8", "replace").lower()
        if "quota" in detalhe or "credits" in detalhe:
            raise FalhaVoz("os créditos do mês acabaram", 6 * 3600)
        if "missing_permissions" in detalhe:
            raise FalhaVoz("a chave não tem permissão; crie outra com acesso a Text to Speech e Voices", 86400)
        if erro.code == 402 or "paid_plan" in detalhe or "free users" in detalhe or "upgrade" in detalhe:
            raise FalhaVoz("esta voz exige plano pago; escolha uma voz criada por você", 86400)
        if erro.code in (401, 403):
            raise FalhaVoz("a chave não foi aceita", 86400)
        if erro.code in (400, 404, 422):
            raise FalhaVoz("a voz escolhida não está disponível", 86400)
        raise FalhaVoz("muitos pedidos ao mesmo tempo" if erro.code == 429 else f"o serviço respondeu com erro {erro.code}", 60)
    except (OSError, ValueError, http.client.HTTPException):
        raise FalhaVoz("sem resposta do serviço", 60)


def emitir_pcm(resposta, emitir):
    """Entrega o áudio conforme chega."""
    sobra = b""
    while True:
        try:
            dados = resposta.read1(8192)
        except (OSError, http.client.HTTPException):
            raise FalhaVoz("a conexão caiu no meio da fala", 30)
        if not dados:
            return
        dados = sobra + dados
        sobra = dados[len(dados) // 2 * 2:]  # cada amostra tem 2 bytes
        emitir(dados[:len(dados) // 2 * 2])


class ElevenLabs:
    nome = "ElevenLabs"

    @staticmethod
    def gerar(texto, config, tom, antes, depois, emitir):
        voz = os.environ.get("ELEVENLABS_VOICE_ID", "").strip() or config["voz_eleven"]
        if not re.fullmatch(r"[A-Za-z0-9]{8,40}", voz):
            raise FalhaVoz("nenhuma voz foi escolhida", 86400)
        rapidez, firmeza = TONS[tom]
        corpo = {"text": por_extenso(texto), "model_id": config["modelo_eleven"], "language_code": "pt",
                 "voice_settings": {"speed": round(min(1.2, max(0.7, config["velocidade"] + rapidez)), 2),
                                    "stability": round(min(1, max(0, config["estabilidade"] + firmeza)), 2),
                                    "similarity_boost": config["similaridade"], "style": config["estilo"]}}
        if antes:  # o serviço usa o texto vizinho para manter a entonação entre as partes
            corpo["previous_text"] = antes[-300:]
        if depois:
            corpo["next_text"] = depois[:300]
        with pedir_eleven(f"/v1/text-to-speech/{voz}/stream?output_format=pcm_{TAXA}", corpo) as resposta:
            emitir_pcm(resposta, emitir)


# Emoção de cada frase: o primeiro padrão que combinar vale. A Fish Audio lê o que está entre colchetes como direção, sem falar.
EMOCOES = tuple((re.compile(padrao, re.I), direcao) for padrao, direcao in (
    (r"\bsinto muito\b|\bmeus sentimentos\b|\bluto\b|\bfaleceu\b|\bmorreu\b|\bbarra pesada\b|\bdesabafar\b", "gentle, compassionate"),
    (r"^(?:porra|caralho), (?:não|falta|essa eu)|^puta merda|^essa merda", "frustrated, casual"),
    (r"^atenção\b|\bperigo|\bcuidado\b|\bemergência\b|o que não estiver salvo se perde", "serious"),
    (r"\b(?:ha){2,}|\b(?:he){2,}|\bk{3,}", "laughing"),
    (r"\bfoi mal\b|^ih\b|^pô, (?:não|essa eu)|\bque pena\b|\binfelizmente\b|^ó, falta\b|aí tu me fode", "apologetic, casual"),
    (r"\bt(?:á|a) (?:surdo|de sacanagem)|preguiçoso|folgado|me devendo|vida boa|\btu é (?:ruim|burro|foda)|\bfala, porra", "teasing, playful"),
    (r"\bbora\b|essa é foda|^aí sim|solta o som|\bbrab[ao]\b|^aí sim|^boa!|\bdemais!|\bmaneir|é pra já|\bparabéns\b|\buhu|\bshow\b", "excited"),
    (r"^(?:fala|diz aí|manda|qual foi|e aí|opa|valeu|falou|tamo junto|é nóis|demorou|fechou|beleza|suave|prontinho|feito|tá na mão|bom dia|boa tarde|boa noite)\b", "cheerful, friendly"),
    (r"^(?:ué|nossa|caramba|sério|eita|caraca)\b", "surprised")))


def com_emocao(texto, tom="normal", estilo=""):
    """Põe a direção no começo de cada frase em que o sentimento muda. Num assunto triste, nada de animação no resto."""
    frases = re.findall(r".+?(?:[.!?…]+(?=\s|$)|$)\s*", texto, re.S)
    triste, saida, antes = bool(EMOCOES[0][0].search(texto)), [], ""
    for frase in frases:
        if triste:
            direcao = EMOCOES[0][1]
        elif tom == "alerta":
            direcao = "serious"
        else:
            direcao = next((item for padrao, item in EMOCOES if padrao.search(frase.strip())), "conversational, friendly")
        if estilo:  # repetido em toda frase, para a voz não perder o jeito no meio
            saida.append(f"[{estilo}, {direcao}] {frase}")
        else:
            saida.append((f"[{direcao}] " if direcao != antes else "") + frase)
        antes = direcao
    return "".join(saida)


def falha_de_rede(erro):
    if isinstance(erro, TimeoutError) or isinstance(getattr(erro, "reason", None), TimeoutError):
        return FalhaVoz("o modelo grátis demorou demais para responder", 300)
    if isinstance(erro, ValueError):
        return FalhaVoz("a chave tem caracteres inválidos; copie de novo", 86400)
    return FalhaVoz("sem conexão com o serviço", 60)


class FishAudio:
    nome = "Fish Audio"

    @staticmethod
    def gerar(texto, config, tom, antes, depois, emitir, chave=None, paciencia=6):
        chave = chave or chave_fish()
        if not chave:
            raise FalhaVoz("falta conectar a chave em Ajustes, Voz do Jarvis", 86400)
        # O modelo grátis não aceita mudar a velocidade. Colchetes seriam lidos como instrução de emoção.
        limpo = re.sub(r"\bk{3,}\b", "ha ha ha", re.sub(r"[\[\]<>]", " ", por_extenso(texto)), flags=re.I)
        voz, _, estilo = config["voz_fish"].partition("#")
        corpo = {"text": com_emocao(limpo, tom, ESTILOS_FISH.get(estilo, "")), "temperature": 0.8, "reference_id": voz, "format": "pcm",
                 "sample_rate": TAXA, "latency": "balanced"}
        pedido = urllib.request.Request(API_FISH + "/v1/tts", data=json.dumps(corpo).encode(), headers={
            "Content-Type": "application/json", "Authorization": "Bearer " + chave, "model": MODELO_FISH})
        try:
            resposta = urllib.request.urlopen(pedido, timeout=paciencia)
        except urllib.error.HTTPError as erro:
            erro.close()
            motivo, espera = {
                400: ("a voz escolhida não está disponível", 86400),
                401: ("a chave não foi aceita", 86400),
                402: ("o serviço pediu créditos pagos; não precisa comprar", 6 * 3600),
                403: ("a conta não tem acesso a esta voz", 86400),
                404: ("a voz escolhida não está disponível", 86400),
                429: ("o limite do modelo grátis foi atingido", 600),
            }.get(erro.code, (f"o serviço respondeu com erro {erro.code}", 60))
            raise FalhaVoz(motivo, espera)
        except (OSError, ValueError, http.client.HTTPException) as erro:
            raise falha_de_rede(erro)
        with resposta:
            emitir_pcm(resposta, emitir)


def limpar_chave(texto):
    """Tira espaços, aspas e caracteres invisíveis que vêm junto ao copiar."""
    return re.sub(r"[^\x21-\x7e]|[\"']", "", re.sub(r"(?i)^\s*bearer\s+", "", texto))


def conferir_fish(chave):
    """Pergunta se a chave existe, sem gerar áudio. Só recusa se o serviço disser que ela é inválida."""
    pedido = urllib.request.Request(API_FISH + "/wallet/self/api-credit", headers={"Authorization": "Bearer " + chave})
    try:
        urllib.request.urlopen(pedido, timeout=15).close()
    except urllib.error.HTTPError as erro:
        erro.close()
        if erro.code == 401:
            raise FalhaVoz("a chave não foi aceita; copie de novo no site")
    except (OSError, ValueError, http.client.HTTPException) as erro:
        raise falha_de_rede(erro)


def testar_fish(chave):
    """Gera uma palavra com o modelo grátis, para saber se ele responde, sem custo."""
    recebido = []
    FishAudio.gerar("Olá.", PADRAO, "normal", "", "", recebido.append, chave, paciencia=60)
    if not any(recebido):
        raise FalhaVoz("não veio áudio")


PROVEDORES = {"fish": FishAudio, "elevenlabs": ElevenLabs, "gratis": Gratis}


def vozes_eleven(chave=None):
    """Vozes da conta, as masculinas primeiro: [(id, nome, detalhes)]."""
    with pedir_eleven("/v2/voices?page_size=100", chave=chave) as resposta:
        vozes = json.load(resposta).get("voices", [])
    lista = []
    for item in vozes:
        rotulos = item.get("labels") or {}
        detalhes = [str(rotulos[campo]) for campo in ("gender", "age", "accent", "descriptive") if rotulos.get(campo)]
        lista.append((rotulos.get("gender", "").lower() == "female", item["name"], item["voice_id"],
                      ", ".join(detalhes + [item.get("category") or ""]).strip(", ")))
    return [(codigo, nome, detalhes) for _, nome, codigo, detalhes in sorted(lista)]


def creditos_eleven(chave=None):
    """Créditos que restam no mês, ou None se a chave não puder ver."""
    try:
        with pedir_eleven("/v1/user/subscription", chave=chave) as resposta:
            dados = json.load(resposta)
        return max(0, dados["character_limit"] - dados["character_count"])
    except (FalhaVoz, KeyError, TypeError, ValueError):
        return None


class Garagem:
    """Eco de garagem, aplicado na hora de tocar: as paredes devolvem a voz em tempos diferentes e o som vai sumindo.
    "forca" vai de 0 (voz seca) a 1. O áudio guardado continua seco, então mudar a força não exige gerar de novo."""
    PASSO = 120                                                    # amostras por vez; nenhum atraso pode ser menor
    PAREDES = ((311, 0.50), (557, 0.38), (863, 0.28))              # primeiras batidas: 13, 23 e 36 ms
    SALA = ((1021, 0.70), (1163, 0.67), (1303, 0.64), (1447, 0.61))  # o som que fica rodando, uns 0,8 segundo
    DIFUSAO = (241, 0.55)                                          # espalha as batidas, para não soar metálico
    CAUDA = 0.6                                                    # segundos de eco depois da última palavra

    def __init__(self, forca):
        self.forca = forca
        self.entrada = bytes(2 * 900)
        self.voltas = [bytes(2 * (atraso + 1)) for atraso, _ in self.SALA]
        self.difusa_x = self.difusa_y = bytes(2 * self.DIFUSAO[0])

    def passar(self, pcm):
        return b"".join(self.passo(pcm[i:i + self.PASSO * 2]) for i in range(0, len(pcm), self.PASSO * 2))

    def passo(self, seco):
        import audioop
        n = len(seco)
        antes = lambda memoria, atraso: memoria[len(memoria) - atraso * 2:][:n]
        molhado = bytes(n)
        for atraso, ganho in self.PAREDES:
            molhado = audioop.add(molhado, audioop.mul(antes(self.entrada, atraso), 2, ganho * 0.6), 2)
        baixo, soma = audioop.mul(seco, 2, 0.35), bytes(n)
        for i, (atraso, ganho) in enumerate(self.SALA):
            volta = self.voltas[i]
            # a média de duas amostras vizinhas tira o agudo a cada volta, como concreto faz
            abafado = audioop.add(audioop.mul(antes(volta, atraso), 2, ganho / 2), audioop.mul(antes(volta, atraso + 1), 2, ganho / 2), 2)
            nova = audioop.add(baixo, abafado, 2)
            self.voltas[i] = (volta + nova)[-2 * (atraso + 1):]
            soma = audioop.add(soma, audioop.mul(nova, 2, 0.5), 2)
        atraso, g = self.DIFUSAO
        espalhado = audioop.add(audioop.add(audioop.mul(soma, 2, -g), self.difusa_x[:n], 2), audioop.mul(self.difusa_y[:n], 2, g), 2)
        self.difusa_x, self.difusa_y = (self.difusa_x + soma)[-2 * atraso:], (self.difusa_y + espalhado)[-2 * atraso:]
        molhado = audioop.add(molhado, espalhado, 2)
        self.entrada = (self.entrada + seco)[-2 * 900:]
        return audioop.add(audioop.mul(seco, 2, 1 - 0.3 * self.forca), audioop.mul(molhado, 2, self.forca), 2)

    def resto(self):
        """O eco que sobra depois que a fala acaba."""
        return self.passar(bytes(2 * int(TAXA * self.CAUDA)))


# ---------- O locutor ----------
class Locutor:
    def __init__(self, avisar=print, frases_fixas=()):
        self.avisar, self.frases_fixas = avisar, frases_fixas
        self.config = self.carregar()
        self.ligada = self.config["iniciar_ligada"]
        self.estado = None       # None, "preparando", "falando" ou "pausada"
        self.nivel = 0.0         # força do som agora, de 0 a 1, para as animações
        self.calado = False      # o usuário interrompeu: o resto deste comando fica só por escrito
        self.parou_em = 0
        self.vez = 0             # cada fala tem um número; parar muda o número e o áudio velho é jogado fora
        self.pausada = False
        self.ultima = None       # (texto, tom, áudio ou None, pessoal)
        self.suspensos = {}      # provedor com problema -> até quando não tentar
        self.adiantada = None    # fala que já está sendo gerada, antes da hora de tocar
        self.medida = {}         # dados da última fala, para diagnóstico
        self.uma_por_vez = threading.Lock()
        self.audio = self.sapi = None

    # Preferências
    @staticmethod
    def carregar():
        config = dict(PADRAO)
        try:
            try:
                with open(ARQUIVO, encoding="utf-8") as arquivo:
                    lido = json.load(arquivo)
            except ValueError:  # estragado por uma queda de luz: vale a reserva
                with open(ARQUIVO + ".bak", encoding="utf-8") as arquivo:
                    lido = json.load(arquivo)
            for campo, valor in lido.items():
                if campo in LIMITES and isinstance(valor, (int, float)) and math.isfinite(valor):
                    config[campo] = min(LIMITES[campo][1], max(LIMITES[campo][0], valor))
                elif campo in config and campo not in LIMITES and type(valor) is type(config[campo]):
                    config[campo] = valor
        except (OSError, ValueError, AttributeError):
            pass
        return config

    def mudar(self, **novos):
        """Muda e guarda preferências. O volume vale na hora; o resto, na próxima fala."""
        config = {**self.config, **novos}
        for campo, (minimo, maximo) in LIMITES.items():
            config[campo] = round(min(maximo, max(minimo, config[campo])), 2)
        self.config = config
        self.suspensos.clear()
        for destino in (ARQUIVO, ARQUIVO + ".bak"):  # no disco de verdade, e com reserva
            with open(destino + ".novo", "w", encoding="utf-8") as arquivo:
                json.dump(config, arquivo, ensure_ascii=False, indent=1)
                arquivo.flush()
                os.fsync(arquivo.fileno())
            os.replace(destino + ".novo", destino)

    # Controles: podem ser chamados de qualquer lugar
    def nova_vez(self):
        self.calado = False

    def parar(self):
        """Interrompe na hora, também o que ainda está sendo gerado. Devolve se havia fala."""
        falando = self.estado is not None
        self.vez += 1
        self.pausada = False
        self.calado = True
        if falando:
            self.parou_em = time.time()
        return falando

    def pausar(self):
        if self.estado:
            self.pausada = not self.pausada

    def repetir(self):
        if not self.ultima:
            return False
        texto, tom, audio, pessoal = self.ultima
        return self.falar(texto, tom, sempre=True, pronto=audio, pessoal=pessoal)

    @staticmethod
    def igual(texto, tom, config, vez):
        """O que precisa bater para um áudio adiantado servir. O volume e o eco são aplicados só ao tocar."""
        return texto, tom, vez, {**config, "volume": 0, "eco": 0}

    def ja_preparada(self, texto):
        pronta = self.adiantada
        return bool(pronta) and pronta[0][0] == limpar(texto)

    def aquecer(self):
        """Deixa a ligação com a voz pronta. Chamada quando o usuário começa a falar com o Jarvis."""
        if self.ligada:
            CONEXAO.aquecer()

    def preparar(self, texto, tom="normal", pessoal=False):
        """Começa a gerar já, para o som sair assim que for a hora de falar. Texto pessoal não vai para a Fish Audio."""
        texto = limpar(texto)
        if not self.ligada or not re.search(r"\w", texto):
            return
        config, minha, fila = dict(self.config), self.vez, queue.Queue()
        if pessoal and config["provedor"] == "fish":
            config["provedor"] = "gratis"
        fim = {"provedores": set(), "faltou": "", "falha": ""}
        self.adiantada = self.igual(texto, tom, config, minha), fila, fim
        threading.Thread(target=self.gerar, args=(texto, tom, minha, config, fila, fim), daemon=True).start()

    def falar(self, texto, tom="normal", sempre=False, pronto=None, config=None, pessoal=False, ao_comecar=None):
        """Fala e só volta quando terminar. Devolve False se nada pôde ser falado.

        Textos pessoais (e-mails, tarefas, lembretes) não vão para a Fish Audio, que pode treinar IA com o que recebe."""
        texto = limpar(texto)
        if not re.search(r"\w", texto) or not (self.ligada or sempre) or self.calado:
            return True
        minha = self.vez
        with self.uma_por_vez:  # nunca duas falas ao mesmo tempo
            if minha != self.vez:
                return True  # interrompida enquanto esperava
            self.estado, self.pausada = "preparando", False
            try:
                usada = config or dict(self.config)
                if pessoal and usada["provedor"] == "fish":
                    usada["provedor"] = "gratis"
                return self.tocar(texto, tom, minha, pronto, usada, guardar=config is None, pessoal=pessoal,
                                  ao_comecar=ao_comecar)
            finally:
                self.estado, self.nivel, self.pausada = None, 0.0, False

    def previa(self, **mudancas):
        """Toca uma amostra com ajustes ainda não salvos. Devolve o motivo se não der."""
        self.parar()
        self.calado = False
        config = {**self.config, **mudancas}
        self.suspensos.clear()
        self.medida = {}
        ok = self.falar(AMOSTRA, sempre=True, config=config)
        if self.medida.get("falha"):
            return self.medida["falha"]
        return "" if ok else "Não consegui tocar a amostra."

    # Geração, em outra linha de execução
    def arquivo_guardado(self, texto, config, tom):
        voz = {"elevenlabs": config["voz_eleven"] + config["modelo_eleven"],
               "fish": config["voz_fish"] + " emoção 1"}.get(config["provedor"], config["voz_gratis"])
        chave = json.dumps([voz, VOZES_GRATIS.get(voz), tom, config["velocidade"], config["estabilidade"],
                            config["similaridade"], config["estilo"], texto])
        return os.path.join(PASTA_CACHE, hashlib.sha256(chave.encode()).hexdigest()[:20] + ".pcm")

    def gerar(self, texto, tom, minha, config, fila, fim):
        """Produz o áudio, trocando de provedor se um falhar. O que ninguém conseguiu fica em fim["faltou"]."""
        ordem = [config["provedor"], "gratis"] if config["provedor"] in ("fish", "elevenlabs") else ["gratis"]
        # Na voz gratuita a primeira frase vai sozinha: quanto menor o pedido, antes sai o som
        partes = dividir(texto, 50 if ordem == ["gratis"] else 220)
        emitido = [0]

        def emitir(pcm):
            if pcm:
                emitido[0] += 1
            while True:
                if minha != self.vez:
                    raise Cancelado
                if fila.qsize() * 0.05 < ADIANTADO:  # não gera muito além do que já foi ouvido
                    break
                time.sleep(0.05)
            for i in range(0, len(pcm), BLOCO * 2):
                fila.put(pcm[i:i + BLOCO * 2])
        try:
            for i, parte in enumerate(partes):
                for nome in ordem:
                    if self.suspensos.get(nome, 0) > time.time():
                        continue
                    antes = emitido[0]
                    try:
                        PROVEDORES[nome].gerar(parte, config, tom, " ".join(partes[:i]), " ".join(partes[i + 1:]), emitir)
                        if emitido[0] == antes:
                            raise FalhaVoz("não veio áudio", 30)
                        fim["provedores"].add(nome)
                        break
                    except FalhaVoz as erro:
                        self.suspensos[nome] = time.time() + erro.espera
                        fim["falha"] = f"{PROVEDORES[nome].nome}: {erro}."
                        reserva = "Usando a voz gratuita." if nome != "gratis" else "Usando a voz do Windows."
                        self.avisar(f"({PROVEDORES[nome].nome}: {erro}. {reserva})")
                        if emitido[0] != antes:
                            break  # parte já tocada: segue adiante para não repetir
                else:
                    fim["faltou"] = " ".join(partes[i:])
                    return
        except Cancelado:
            pass
        except Exception as erro:
            fim["falha"] = f"Erro na voz ({type(erro).__name__})."
            self.avisar(f"({fim['falha']})")
        finally:
            fila.put(None)

    def soltar_audio(self):
        """O fone ou o microfone mudou: a lista de aparelhos só é refeita quando ninguém mais usa a antiga."""
        if self.uma_por_vez.acquire(timeout=3):
            try:
                if self.audio:
                    self.audio.terminate()
            finally:
                self.audio = None
                self.uma_por_vez.release()

    def abrir_saida(self):
        import pyaudio
        self.audio = self.audio or pyaudio.PyAudio()
        return self.audio.open(rate=TAXA, channels=1, format=pyaudio.paInt16, output=True, frames_per_buffer=BLOCO)

    def tocar(self, texto, tom, minha, pronto, config, guardar, pessoal=False, ao_comecar=None):
        comeco, fila = time.time(), queue.Queue()
        fim = {"provedores": set(), "faltou": "", "falha": ""}
        guardado = self.arquivo_guardado(texto, config, tom) if texto in self.frases_fixas else None
        if guardado and not pronto:
            try:
                with open(guardado, "rb") as arquivo:
                    pronto = arquivo.read()
            except OSError:
                pass
        adiantada, self.adiantada = self.adiantada, None
        if adiantada and not pronto and adiantada[0] == self.igual(texto, tom, config, minha):
            _, fila, fim = adiantada
        elif pronto:
            for i in range(0, len(pronto), BLOCO * 2):
                fila.put(pronto[i:i + BLOCO * 2])
            fila.put(None)
        else:
            threading.Thread(target=self.gerar, args=(texto, tom, minha, config, fila, fim), daemon=True).start()
        saida, tocado, tamanho, primeiro, completo = None, [], 0, None, False
        garagem = Garagem(config["eco"]) if config["eco"] > 0.01 else None
        # No volume do usuário; o quadrado acompanha melhor o ouvido
        no_volume = lambda pcm: pcm if (volume := (self.config if guardar else config)["volume"] ** 2) >= 0.999 else array.array(
            "h", [int(x * volume) for x in array.array("h", pcm)]).tobytes()
        try:
            while minha == self.vez:
                if self.pausada:
                    self.estado, self.nivel = "pausada", 0.0
                    time.sleep(0.05)
                    continue
                try:
                    bloco = fila.get(timeout=0.1)
                except queue.Empty:
                    self.nivel = 0.0
                    continue
                if bloco is None:
                    completo = True
                    break
                if saida is None:
                    saida = self.abrir_saida()
                    primeiro = time.time() - comeco
                    if ao_comecar:
                        ao_comecar()
                self.estado = "falando"
                if tamanho < GUARDAR * TAXA * 2:
                    tocado.append(bloco)
                tamanho += len(bloco)
                amostras = array.array("h", bloco)
                self.nivel = min(1.0, max(map(abs, amostras), default=0) / 20000)
                saida.write(no_volume(garagem.passar(bloco) if garagem else bloco))
            if saida and completo and garagem:
                resto = garagem.resto()
                for i in range(0, len(resto), BLOCO * 2):
                    if minha != self.vez:
                        break
                    saida.write(no_volume(resto[i:i + BLOCO * 2]))
            if saida and completo:
                saida.stop_stream()  # espera o final sair na caixa de som
        except OSError as erro:
            self.parar()
            self.calado = False
            self.avisar(f"(Não consegui usar a saída de som: {erro}.)")
            return False
        finally:
            if saida:
                saida.close()
        self.medida = {"primeiro_som": primeiro, "segundos": tamanho / TAXA / 2, **fim}
        if completo and fim["faltou"] and minha == self.vez:
            return self.falar_windows(fim["faltou"], minha, config)
        audio = b"".join(tocado) if completo and tamanho <= GUARDAR * TAXA * 2 and not fim["falha"] else None
        if guardar:
            self.ultima = (texto, tom, audio, pessoal)
        if guardado and not pronto and audio and fim["provedores"] == {config["provedor"]}:
            self.guardar_arquivo(guardado, audio)
        return True

    @staticmethod
    def guardar_arquivo(caminho, audio):
        """Só frases fixas vão para o disco. Textos com dados seus, nunca."""
        try:
            os.makedirs(PASTA_CACHE, exist_ok=True)
            with open(caminho + ".novo", "wb") as arquivo:
                arquivo.write(audio)
            os.replace(caminho + ".novo", caminho)
            velhos = sorted((item for item in os.scandir(PASTA_CACHE) if item.name.endswith((".pcm", ".mp3"))),
                            key=lambda item: item.stat().st_mtime)
            for item in velhos[:-60]:
                os.remove(item.path)
        except OSError:
            pass

    def falar_windows(self, texto, minha, config):
        """Último recurso, sem internet."""
        try:
            import pythoncom
            import win32com.client
            pythoncom.CoInitialize()
            sapi = win32com.client.Dispatch("SAPI.SpVoice")
            vozes = sapi.GetVoices("Language=416")  # 416 = português do Brasil
            if vozes.Count:
                sapi.Voice = vozes.Item(0)
            sapi.Rate = round((config["velocidade"] - 1) * 10)
            sapi.Volume = round(self.config["volume"] ** 2 * 100)
            sapi.Speak(texto, 1)  # 1 = sem esperar, para dar para interromper
            pausada = False
            self.estado = "falando"
            while not sapi.WaitUntilDone(50) or pausada:
                self.nivel = 0.0 if pausada else 0.3 + 0.2 * math.sin(time.time() * 9)
                if minha != self.vez:
                    if pausada:
                        sapi.Resume()
                    sapi.Speak("", 3)  # joga fora o resto
                    break
                if pausada != self.pausada:
                    pausada = self.pausada
                    self.estado = "pausada" if pausada else "falando"
                    sapi.Pause() if pausada else sapi.Resume()
                if pausada:
                    time.sleep(0.05)
            return True
        except Exception as erro:
            self.avisar(f"(Sem voz agora: {type(erro).__name__}. A resposta continua por escrito.)")
            return False
