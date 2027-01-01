# JARVIS - fase 3: janela própria (Windows 10)
# Instalar: py -3.12 -m pip install SpeechRecognition PyAudio pywin32
# Rodar:    py -3.12 jarvis.py

import base64
import ctypes
import datetime
import email
import hashlib
import http.server
import imaplib
import json
import os
import queue
import re
import secrets
import struct
import sys
import tempfile
import threading
import time
import tkinter as tk
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from email.header import decode_header, make_header
from email.utils import parseaddr

try:
    import speech_recognition as sr
    import win32api
    import win32com.client
    import win32con
    import win32gui
except ImportError as erro:
    print(f"Falta instalar uma biblioteca: {erro.name}")
    print("Rode: py -3.12 -m pip install SpeechRecognition PyAudio pywin32")
    input("Pressione Enter para sair...")
    raise SystemExit(1)

voz = None


def criar_voz():
    nova = win32com.client.Dispatch("SAPI.SpVoice")
    # Usa uma voz em português, se o Windows tiver uma instalada (416 = pt-BR)
    vozes_pt = nova.GetVoices("Language=416")
    if vozes_pt.Count > 0:
        nova.Voice = vozes_pt.Item(0)
    return nova


# Voz neural masculina; pitch negativo deixa mais grave
VOZ_NEURAL = "pt-BR-AntonioNeural"
TOM = "-8Hz"
VELOCIDADE = "+5%"


def falar_neural(texto):
    """Fala com a voz neural. Devolve False se não der (sem internet ou sem edge-tts)."""
    try:
        import edge_tts
        with tempfile.TemporaryDirectory() as pasta:
            audio = os.path.join(pasta, "fala.mp3")
            edge_tts.Communicate(texto, VOZ_NEURAL, pitch=TOM, rate=VELOCIDADE).save_sync(audio)
            mci = ctypes.windll.winmm.mciSendStringW
            if mci(f'open "{audio}" type mpegvideo alias fala', None, 0, None):
                return False
            try:
                return mci("play fala wait", None, 0, None) == 0
            finally:
                mci("close fala", None, 0, None)
    except Exception as erro:
        print(f"(voz neural indisponível: {erro})")
        return False


def falar(texto):
    print(f"JARVIS: {texto}")
    if not falar_neural(texto):
        voz.Speak(texto)


def ouvir(reconhecedor, microfone, espera=5):
    """Escuta uma frase e devolve o texto em minúsculas ('' se não entender)."""
    try:
        audio = reconhecedor.listen(microfone, timeout=espera, phrase_time_limit=8)
        texto = reconhecedor.recognize_google(audio, language="pt-BR")
    except (sr.WaitTimeoutError, sr.UnknownValueError):
        return ""
    except sr.RequestError:
        print("Sem acesso ao reconhecimento de voz. Verifique a internet.")
        return ""
    print(f"Você: {texto}")
    return texto.lower()


PASTA = os.path.dirname(os.path.abspath(__file__))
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


def ler_emails():
    """Fala remetente e assunto dos e-mails não lidos do Gmail, sem marcá-los como lidos."""
    if not os.path.exists(ARQUIVO_EMAIL):
        falar("Falta configurar o e-mail. Vou abrir o Gmail.")
        webbrowser.open("https://mail.google.com")
        return
    try:
        with open(ARQUIVO_EMAIL, encoding="utf-8-sig") as arquivo:
            linhas = [linha.strip() for linha in arquivo if linha.strip()]
        endereco, senha = linhas[0], linhas[1].replace(" ", "")
        with imaplib.IMAP4_SSL("imap.gmail.com", timeout=20) as caixa:
            caixa.login(endereco, senha)
            caixa.select("INBOX", readonly=True)
            _, dados = caixa.search(None, "UNSEEN")
            ids = dados[0].split()
            if not ids:
                falar("Nenhum e-mail novo.")
                return
            falar(f"E-mails não lidos: {len(ids)}. Os mais recentes são:")
            for numero in reversed(ids[-3:]):
                _, partes = caixa.fetch(numero, "(BODY.PEEK[HEADER.FIELDS (FROM SUBJECT)])")
                mensagem = email.message_from_bytes(partes[0][1])
                nome, origem = parseaddr(mensagem.get("From", ""))
                assunto = decodificar(mensagem.get("Subject")) or "sem assunto"
                falar(f"De {decodificar(nome) or origem}: {assunto}")
    except Exception as erro:
        print(f"Erro no e-mail: {erro}")
        falar("Não consegui acessar o e-mail.")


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
aguardando_musica = False


def pedir_token(dados):
    corpo = urllib.parse.urlencode(dados).encode()
    with urllib.request.urlopen("https://accounts.spotify.com/api/token", corpo, timeout=15) as resposta:
        token = json.load(resposta)
    token["expira"] = time.time() + token["expires_in"] - 60
    token.setdefault("refresh_token", dados.get("refresh_token"))
    with open(ARQUIVO_TOKEN, "w", encoding="utf-8") as arquivo:
        json.dump(token, arquivo)
    return token["access_token"]


def autorizar(client_id):
    """Abre o navegador uma vez para você permitir o Jarvis no Spotify."""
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
            "scope": "user-read-playback-state user-modify-playback-state", "state": estado,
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
            with open(ARQUIVO_TOKEN, encoding="utf-8") as arquivo:
                token = json.load(arquivo)
            if time.time() < token["expira"]:
                return token["access_token"]
            return pedir_token({"grant_type": "refresh_token", "client_id": client_id,
                                "refresh_token": token["refresh_token"]})
        except (ValueError, KeyError, urllib.error.HTTPError):
            pass  # token inválido: pede autorização de novo
    return autorizar(client_id)


def api_spotify(metodo, caminho, corpo=None):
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


def tocar_spotify(nome):
    termo = urllib.parse.quote(nome)
    if not os.path.exists(ARQUIVO_ID):
        falar("Falta configurar o Spotify. Vou abrir a busca.")
        abrir_app(f"spotify:search:{termo}", f"https://open.spotify.com/search/{termo}")
        return
    try:
        faixas = api_spotify("GET", f"/search?type=track&limit=1&q={termo}")["tracks"]["items"]
        if not faixas:
            falar("Não encontrei essa música.")
            return
        aparelho = dispositivo_spotify()
        if not aparelho:
            falar("Abra o Spotify neste computador e peça de novo.")
            return
        falar(f"Tocando {faixas[0]['name']}, de {faixas[0]['artists'][0]['name']}")
        api_spotify("PUT", "/me/player/play?device_id=" + urllib.parse.quote(aparelho),
                    {"uris": [faixas[0]["uri"]]})
    except Exception as erro:
        print(f"Erro no Spotify: {erro}")
        falar("Não consegui tocar no Spotify.")


def controlar_spotify(acao):
    try:
        api_spotify("PUT", "/me/player/" + acao)
    except Exception as erro:
        print(f"Erro no Spotify: {erro}")
        falar("Não consegui controlar o Spotify.")


def executar(comando):
    """Executa o comando. Devolve False quando for para encerrar."""
    pesquisa = re.search(r"\b(?:pesquisar?|pesquise|procurar?|procure)\b(?: por| sobre)? (.+)", comando)
    midia = re.search(r"\b(?:tocar?|toque|pesquisar?|pesquise|procurar?|procure)\b (.+?) no (spotify|youtube)", comando)

    global aguardando_musica
    respondendo, aguardando_musica = aguardando_musica, False
    musica = re.search(r"\b(?:tocar?|toque|coloc(?:a|ar)|coloque|bot(?:a|ar)|bote)\b\s*(.*)", comando)

    if respondendo and re.fullmatch(r"(?:cancela|cancelar|nada|deixa|deixa pra lá)", comando):
        falar("Certo.")
    elif re.search(r"\b(?:pausa|pausar|pause|para a música|parar a música)\b", comando):
        controlar_spotify("pause")
    elif re.search(r"\b(?:continua|continuar|continue)\b", comando):
        controlar_spotify("play")
    elif musica or (respondendo and not re.search(r"\b(?:sair|desligar|encerrar|tchau)\b", comando)):
        nome = musica.group(1) if musica else comando
        no_youtube = "youtube" in comando
        nome = re.sub(r"\b(?:no|do) (?:youtube|spotify)\b|\bpra mim\b", "", nome)
        nome = re.sub(r"^\s*(?:(?:uma|a|o) )?(?:música|musica|som)\b(?: (?:do|da|de))?", "", nome).strip()
        if not nome:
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
        falar(f"Pesquisando {termo}")
        webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote_plus(termo))
    elif "spotify" in comando:
        abrir_app("spotify:", "https://open.spotify.com")
        falar("Qual música, senhor?")
        aguardando_musica = True
    elif re.search(r"whats ?app|zap", comando):
        falar("Abrindo o WhatsApp")
        abrir_app("whatsapp:", "https://web.whatsapp.com")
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
    elif "hora" in comando:
        falar(datetime.datetime.now().strftime("Agora são %H:%M"))
    elif "data" in comando or "que dia" in comando:
        falar(datetime.date.today().strftime("Hoje é %d/%m/%Y"))
    elif re.search(r"\b(sair|desligar|encerrar|tchau)\b", comando):
        falar("Até logo, senhor.")
        return False
    else:
        falar("Ainda não sei fazer isso.")
    return True


# ---------- Janela ----------
FUNDO, PAINEL, AZUL, TEXTO, APAGADO = "#050b14", "#0b1828", "#35d6ff", "#d9f6ff", "#5d7f95"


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


class Bandeja:
    """Ícone ao lado do relógio. Roda em outra thread e avisa a janela por uma fila."""
    CLASSE = "JarvisBandeja"
    AVISO = win32con.WM_USER + 20
    ABRIR, MICROFONE, SAIR = 1, 2, 3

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
                # O Windows avisa quando a barra de tarefas reinicia e perde os ícones
                win32gui.RegisterWindowMessage("TaskbarCreated"): self.mostrar_icone,
            }
            win32gui.RegisterClass(classe)
            self.hwnd = win32gui.CreateWindow(self.CLASSE, self.CLASSE, 0, 0, 0, 0, 0, 0, 0,
                                              classe.hInstance, None)
            self.imagem = win32gui.LoadImage(0, self.icone, win32con.IMAGE_ICON, 0, 0,
                                             win32con.LR_LOADFROMFILE | win32con.LR_DEFAULTSIZE)
            self.mostrar_icone()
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


class Janela:
    def __init__(self):
        self.fila_tela = queue.Queue()      # o que vai aparecer na janela
        self.fila_comandos = queue.Queue()  # comandos digitados ou dos botões
        self.fila_bandeja = queue.Queue()   # cliques no ícone perto do relógio
        self.ouvindo = True
        self.avisou = False
        self.passo = 0

        self.raiz = tk.Tk()
        self.raiz.title("J.A.R.V.I.S.")
        self.raiz.geometry("480x680")
        self.raiz.minsize(420, 600)
        self.raiz.configure(bg=FUNDO)

        self.reator = tk.Canvas(self.raiz, width=220, height=220, bg=FUNDO, highlightthickness=0)
        self.reator.pack(pady=(16, 0))
        tk.Label(self.raiz, text="J.A.R.V.I.S.", font=("Segoe UI", 22, "bold"), fg=AZUL, bg=FUNDO).pack()
        self.status = tk.Label(self.raiz, text="Iniciando...", font=("Segoe UI", 10), fg=APAGADO, bg=FUNDO)
        self.status.pack(pady=(0, 8))

        # Rodapé é posicionado antes do histórico para nunca sumir da janela
        rodape = tk.Frame(self.raiz, bg=FUNDO)
        rodape.pack(side="bottom", fill="x", padx=16, pady=(8, 16))
        botoes = tk.Frame(self.raiz, bg=FUNDO)
        botoes.pack(side="bottom", fill="x", padx=16)

        self.historico = tk.Text(self.raiz, bg=PAINEL, fg=TEXTO, font=("Segoe UI", 10), wrap="word",
                                 relief="flat", padx=12, pady=10, height=8, state="disabled")
        self.historico.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        self.historico.tag_config("jarvis", foreground=AZUL)

        self.botao_mic = self.botao(botoes, "Microfone: ligado", self.alternar_microfone)
        self.botao(botoes, "Pausar música", lambda: self.enviar("pausa"))
        self.botao(botoes, "Continuar", lambda: self.enviar("continua"))

        self.entrada = tk.Entry(rodape, bg=PAINEL, fg=TEXTO, insertbackground=AZUL,
                                font=("Segoe UI", 11), relief="flat")
        self.entrada.pack(side="left", fill="x", expand=True, ipady=7)
        self.entrada.bind("<Return>", lambda evento: self.digitado())
        tk.Button(rodape, text="Enviar", command=self.digitado, bg=AZUL, fg=FUNDO, relief="flat",
                  font=("Segoe UI", 10, "bold"), padx=14).pack(side="left", padx=(8, 0), fill="y")
        self.entrada.focus_set()

        icone = criar_icone()
        self.raiz.iconbitmap(icone)
        self.bandeja = Bandeja(self, icone)
        self.raiz.protocol("WM_DELETE_WINDOW", self.esconder)
        self.raiz.bind("<Unmap>", self.minimizou)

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

    def mostrar(self):
        self.raiz.deiconify()
        self.raiz.lift()
        self.raiz.focus_force()
        self.entrada.focus_set()

    def botao(self, pai, texto, acao):
        botao = tk.Button(pai, text=texto, command=acao, bg=PAINEL, fg=TEXTO, relief="flat",
                          activebackground=AZUL, activeforeground=FUNDO, font=("Segoe UI", 9), pady=5)
        botao.pack(side="left", fill="x", expand=True, padx=2)
        return botao

    def alternar_microfone(self):
        self.ouvindo = not self.ouvindo
        self.botao_mic.config(text="Microfone: ligado" if self.ouvindo else "Microfone: desligado")

    def enviar(self, comando):
        self.fila_comandos.put(comando)

    def digitado(self):
        texto = self.entrada.get().strip().lower()
        self.entrada.delete(0, "end")
        if texto:
            print(f"Você: {texto}")
            self.enviar(re.sub(r"^jarvis\b[, ]*", "", texto))

    # write e flush fazem os print() aparecerem na janela
    def write(self, texto):
        self.fila_tela.put(texto)

    def flush(self):
        pass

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
            if isinstance(item, tuple):
                self.status.config(text=item[0])
                continue
            self.historico.config(state="normal")
            self.historico.insert("end", item, "jarvis" if item.startswith("JARVIS") else "")
            self.historico.see("end")
            self.historico.config(state="disabled")
        if self.raiz.state() != "withdrawn":
            self.desenhar()
        self.raiz.after(60, self.atualizar)

    def desenhar(self):
        """Reator animado do peito do Homem de Ferro."""
        self.passo += 1
        c, meio = self.reator, 110
        c.delete("all")
        for raio, largura, cor in ((100, 2, "#12405a"), (78, 6, AZUL), (50, 2, "#1b6f8f")):
            c.create_oval(meio - raio, meio - raio, meio + raio, meio + raio, outline=cor, width=largura)
        for i in range(10):
            c.create_arc(meio - 90, meio - 90, meio + 90, meio + 90, start=self.passo * 3 + i * 36,
                         extent=18, style="arc", outline=AZUL, width=8)
        pulso = 24 + abs((self.passo % 30) - 15) / 3
        c.create_oval(meio - pulso, meio - pulso, meio + pulso, meio + pulso, fill="#bff3ff", outline=AZUL, width=5)


def trabalhar(janela):
    """Ouve e executa em segundo plano, para a janela não travar."""
    global voz
    import pythoncom
    pythoncom.CoInitialize()
    status = lambda texto: janela.fila_tela.put((texto,))
    microfone = None
    try:
        voz = criar_voz()
        reconhecedor = sr.Recognizer()
        try:
            microfone = sr.Microphone()
            microfone.__enter__()
            status("Ajustando o microfone, fique em silêncio...")
            reconhecedor.adjust_for_ambient_noise(microfone, duration=2)
            falar("Sistemas online. Diga Jarvis seguido do comando.")
        except (OSError, AttributeError):
            microfone = None
            falar("Sem microfone. Digite os comandos.")

        ativo = True
        while ativo:
            try:
                comando = janela.fila_comandos.get_nowait()
            except queue.Empty:
                if not (microfone and janela.ouvindo):
                    status("Microfone desligado. Digite um comando.")
                    time.sleep(0.2)
                    continue
                status("Ouvindo... diga \"Jarvis\"")
                frase = ouvir(reconhecedor, microfone, espera=1)
                if not janela.ouvindo:
                    continue
                chamado = re.search(r"\b(?:jarvis|j[aá]rvis|jarbas)\b[,]?\s*(.*)", frase)
                if chamado:
                    comando = chamado.group(1)
                    if not comando:
                        falar("Sim, senhor?")
                        status("Pode falar...")
                        comando = ouvir(reconhecedor, microfone)
                elif aguardando_musica and frase:
                    comando = frase
                else:
                    continue
            if comando:
                status("Processando...")
                ativo = executar(comando)
        janela.fila_tela.put(None)  # "Jarvis, desligar" fecha a janela
    except Exception as erro:
        print(f"Erro: {erro}")
        status("Algo deu errado. Feche e abra o Jarvis.")
    finally:
        if microfone:
            microfone.__exit__(None, None, None)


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
    janela = Janela()
    saida = sys.stdout
    sys.stdout = janela
    console(False)
    try:
        threading.Thread(target=trabalhar, args=(janela,), daemon=True).start()
        janela.atualizar()
        janela.raiz.mainloop()
    finally:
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
