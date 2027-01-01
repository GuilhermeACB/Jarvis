# Vira o Jarvis.exe: baixa a versão mais nova do jarvis.py e dos serviços no GitHub e abre o Jarvis.
# Gerar: py -3.12 -m PyInstaller --onefile --noconsole --icon jarvis.ico --name Jarvis iniciar_jarvis.py

import concurrent.futures
import ctypes
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import winreg

URL = "https://raw.githubusercontent.com/GuilhermeACB/Jarvis/main/"
ARQUIVOS = ("pesquisa.py", "voz.py", "jarvis.py")  # o programa e os serviços de pesquisa e de voz
PASTA = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
JARVIS = os.path.join(PASTA, "jarvis.py")


def ler_local(caminho):
    if not os.path.exists(caminho):
        return b""
    with open(caminho, "rb") as arquivo:
        return arquivo.read()


def atualizar(nome):
    caminho = os.path.join(PASTA, nome)
    try:
        with urllib.request.urlopen(URL + nome, timeout=10) as resposta:
            novo = resposta.read()
        atual = ler_local(caminho)
        if novo.replace(b"\r\n", b"\n") == atual.replace(b"\r\n", b"\n"):
            print(f"{nome} ja esta atualizado.")
            return
        if not novo.strip():
            raise ValueError("arquivo vazio")
        compile(novo, nome, "exec")  # não troca por um arquivo quebrado
        if atual:
            shutil.copy2(caminho, caminho + ".bak")
        with open(caminho + ".novo", "wb") as arquivo:
            arquivo.write(novo)
        os.replace(caminho + ".novo", caminho)
        print(f"{nome} atualizado!")
    except Exception as erro:
        print(f"Nao foi possivel atualizar ({erro}). Usando a versao atual.")


def avisar(texto):
    """Sem a janela preta, os erros aparecem numa mensagem do Windows."""
    ctypes.windll.user32.MessageBoxW(None, texto, "Jarvis", 0x10 | 0x10000)  # ícone de erro, na frente


def achar_python():
    """Caminho do pythonw do Python 3.12: sem janela preta e sem o py.exe ocupando memória no meio."""
    for raiz in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(raiz, r"Software\Python\PythonCore\3.12\InstallPath") as chave:
                caminho = winreg.QueryValueEx(chave, "WindowedExecutablePath")[0]
        except OSError:
            continue
        if os.path.exists(caminho):
            return [caminho]
    return ["py", "-3.12"]


def main():
    with concurrent.futures.ThreadPoolExecutor() as grupo:  # ao mesmo tempo, para abrir rápido
        list(grupo.map(atualizar, ARQUIVOS))
    if not os.path.exists(JARVIS):
        avisar("Não encontrei o jarvis.py e não consegui baixá-lo. Verifique a internet e abra de novo.")
        return
    if getattr(sys, "frozen", False):
        ctypes.windll.kernel32.SetDllDirectoryW(None)  # o Jarvis não deve usar as DLLs deste iniciador
    registro = os.path.join(tempfile.gettempdir(), "jarvis_saida.txt")
    try:
        with open(registro, "wb") as saida:
            # CREATE_NO_WINDOW esconde a janela preta; sem entrada, um input() não trava o programa escondido
            jarvis = subprocess.Popen(achar_python() + [JARVIS], cwd=PASTA, stdin=subprocess.DEVNULL,
                                      creationflags=subprocess.CREATE_NO_WINDOW, stdout=saida,
                                      stderr=subprocess.STDOUT, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    except OSError as erro:
        avisar(f"Não consegui abrir o Python 3.12: {erro}")
        return
    # Espera só até o Jarvis aparecer; depois sai, para não ocupar memória
    limite = time.time() + 30
    while jarvis.poll() is None and time.time() < limite:
        dono = ctypes.c_ulong()
        ctypes.windll.user32.GetWindowThreadProcessId(ctypes.windll.user32.FindWindowW("JarvisBandeja", None),
                                                      ctypes.byref(dono))
        if dono.value == jarvis.pid:  # é a janela deste, e não a de um Jarvis que já estava aberto
            return
        time.sleep(0.1)
    if jarvis.poll():
        with open(registro, "rb") as saida:
            avisar("O Jarvis fechou com erro.\n\n" + saida.read().decode("utf-8", "replace").strip()[-800:])


if __name__ == "__main__":
    main()
