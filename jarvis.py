# JARVIS - fase 2 (Windows 10)
# Instalar: py -3.12 -m pip install SpeechRecognition PyAudio pywin32
# Rodar:    py -3.12 jarvis.py

import datetime
import email
import imaplib
import os
import re
import urllib.parse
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


def executar(comando):
    """Executa o comando. Devolve False quando for para encerrar."""
    pesquisa = re.search(r"\b(?:pesquisar?|pesquise|procurar?|procure)\b(?: por| sobre)? (.+)", comando)
    midia = re.search(r"\b(?:tocar?|toque|pesquisar?|pesquise|procurar?|procure)\b (.+?) no (spotify|youtube)", comando)

    if midia:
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
        falar("Abrindo o Spotify")
        abrir_app("spotify:", "https://open.spotify.com")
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
            if not chamado:
                continue
            comando = chamado.group(1)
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
