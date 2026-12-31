# JARVIS - fase 2 (Windows 10)
# Instalar: py -3.12 -m pip install SpeechRecognition PyAudio pywin32
# Rodar:    py -3.12 jarvis.py

import base64
import datetime
import email
import hashlib
import http.server
import imaplib
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from email.header import decode_header, make_header
from email.utils import parseaddr

try:
    import speech_recognition as sr
    import win32com.client
except ImportError as erro:
    print(f"Falta instalar uma biblioteca: {erro.name}")
    print("Rode: py -3.12 -m pip install SpeechRecognition PyAudio pywin32")
    input("Pressione Enter para sair...")
    raise SystemExit(1)

voz = win32com.client.Dispatch("SAPI.SpVoice")

# Usa uma voz em português, se o Windows tiver uma instalada (416 = pt-BR)
vozes_pt = voz.GetVoices("Language=416")
if vozes_pt.Count > 0:
    voz.Voice = vozes_pt.Item(0)


def falar(texto):
    print(f"JARVIS: {texto}")
    voz.Speak(texto)


def ouvir(reconhecedor, microfone):
    """Escuta uma frase e devolve o texto em minúsculas ('' se não entender)."""
    try:
        audio = reconhecedor.listen(microfone, timeout=5, phrase_time_limit=8)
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


def modo_digitado():
    falar("Sem microfone. Digite os comandos.")
    while True:
        comando = input("Você: ").strip().lower()
        comando = re.sub(r"^jarvis\b[, ]*", "", comando)
        if comando and not executar(comando):
            break


def main():
    reconhecedor = sr.Recognizer()
    try:
        microfone = sr.Microphone()
        microfone.__enter__()
    except (OSError, AttributeError):
        modo_digitado()
        return
    try:
        print("Ajustando o microfone, fique em silêncio...")
        reconhecedor.adjust_for_ambient_noise(microfone, duration=2)
        falar("Sistemas online. Diga Jarvis seguido do comando.")

        ativo = True
        while ativo:
            frase = ouvir(reconhecedor, microfone)
            chamado = re.search(r"\b(?:jarvis|j[aá]rvis|jarbas)\b[,]?\s*(.*)", frase)
            if chamado:
                comando = chamado.group(1)
            elif aguardando_musica and frase:
                comando = frase  # resposta a "Qual música?", sem precisar dizer Jarvis
            else:
                continue
            if not comando:
                falar("Sim, senhor?")
                comando = ouvir(reconhecedor, microfone)
            if comando:
                ativo = executar(comando)
    finally:
        microfone.__exit__(None, None, None)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nEncerrado.")
    except Exception as erro:
        print(f"Erro: {erro}")
        input("Pressione Enter para sair...")
