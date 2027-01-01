# Vira o Jarvis.exe: baixa a versão mais nova do jarvis.py no GitHub e abre o Jarvis.
# Gerar: py -3.12 -m PyInstaller --onefile --noconsole --icon jarvis.ico --name Jarvis iniciar_jarvis.py

import ctypes
import os
import shutil
import subprocess
import sys
import urllib.request

URL = "https://raw.githubusercontent.com/GuilhermeACB/Jarvis/main/jarvis.py"
PASTA = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
JARVIS = os.path.join(PASTA, "jarvis.py")


def ler_local():
    if not os.path.exists(JARVIS):
        return b""
    with open(JARVIS, "rb") as arquivo:
        return arquivo.read()


def atualizar():
    try:
        with urllib.request.urlopen(URL, timeout=10) as resposta:
            novo = resposta.read()
        atual = ler_local()
        if novo.replace(b"\r\n", b"\n") == atual.replace(b"\r\n", b"\n"):
            print("Jarvis ja esta atualizado.")
            return
        if not novo.strip():
            raise ValueError("arquivo vazio")
        compile(novo, "jarvis.py", "exec")  # não troca por um arquivo quebrado
        if atual:
            shutil.copy2(JARVIS, JARVIS + ".bak")
        with open(JARVIS + ".novo", "wb") as arquivo:
            arquivo.write(novo)
        os.replace(JARVIS + ".novo", JARVIS)
        print("Jarvis atualizado!")
    except Exception as erro:
        print(f"Nao foi possivel atualizar ({erro}). Usando a versao atual.")


def avisar(texto):
    """Sem a janela preta, os erros aparecem numa mensagem do Windows."""
    ctypes.windll.user32.MessageBoxW(None, texto, "Jarvis", 0x10 | 0x10000)  # ícone de erro, na frente


def main():
    atualizar()
    if not os.path.exists(JARVIS):
        avisar("Não encontrei o jarvis.py e não consegui baixá-lo. Verifique a internet e abra de novo.")
        return
    try:
        # CREATE_NO_WINDOW esconde a janela preta; sem entrada, um input() não trava o programa escondido
        fim = subprocess.run(["py", "-3.12", JARVIS], cwd=PASTA, creationflags=subprocess.CREATE_NO_WINDOW,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    except OSError as erro:
        avisar(f"Não consegui abrir o Python 3.12: {erro}")
        return
    if fim.returncode != 0:
        avisar("O Jarvis fechou com erro.\n\n" + fim.stdout.decode("utf-8", "replace").strip()[-800:])


if __name__ == "__main__":
    main()
