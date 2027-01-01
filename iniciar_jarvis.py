# Vira o Jarvis.exe: baixa a versão mais nova do jarvis.py no GitHub e abre o Jarvis.
# Gerar: py -3.12 -m PyInstaller --onefile --icon jarvis.ico --name Jarvis iniciar_jarvis.py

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


def main():
    atualizar()
    if not os.path.exists(JARVIS):
        input("jarvis.py nao encontrado. Pressione Enter para sair...")
        return
    try:
        codigo = subprocess.call(["py", "-3.12", JARVIS], cwd=PASTA)
    except OSError as erro:
        print(f"Nao consegui abrir o Python: {erro}")
        codigo = 1
    if codigo != 0:
        input("O Jarvis fechou com erro. Pressione Enter para sair...")


if __name__ == "__main__":
    main()
