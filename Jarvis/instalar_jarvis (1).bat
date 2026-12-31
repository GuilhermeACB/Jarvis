@echo off
title Instalador do Jarvis
cd /d "%~dp0"

if not exist "jarvis.py" goto sem_arquivo

py -3.12 --version >nul 2>&1 && goto bibliotecas

echo Instalando o Python 3.12...
py install 3.12
py -3.12 --version >nul 2>&1 && goto bibliotecas

winget install -e --id Python.Python.3.12 || goto erro_python
echo.
echo Python instalado. Feche esta janela e abra o instalador de novo.
pause
exit /b

:bibliotecas
echo Instalando as bibliotecas...
py -3.12 -m pip install SpeechRecognition PyAudio pywin32 || goto erro_bibliotecas
echo.
echo Instalacao concluida. Iniciando o Jarvis...
py -3.12 jarvis.py
pause
exit /b

:sem_arquivo
echo Coloque o jarvis.py na mesma pasta deste instalador e tente de novo.
pause
exit /b 1

:erro_python
echo Nao foi possivel instalar o Python automaticamente.
echo Baixe em https://www.python.org/downloads/windows/ e marque "Add python.exe to PATH".
pause
exit /b 1

:erro_bibliotecas
echo Falha ao instalar as bibliotecas. Copie a mensagem de erro acima e envie no chat.
pause
exit /b 1
