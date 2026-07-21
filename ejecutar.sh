#!/bin/bash
# Ejecución rápida — Sistema Distribuido de Seguridad (Linux)
cd "$(dirname "$0")"
echo "==============================================="
echo "  SISTEMA DISTRIBUIDO DE SEGURIDAD - UNSA"
echo "==============================================="

PY=python3
DEPS="import cv2, face_recognition, PIL, flask, requests, numpy, tkinter"

if [ -x ".venv/bin/python" ] && ./.venv/bin/python -c "$DEPS" 2>/dev/null; then
    echo "[OK] Entorno virtual listo. Iniciando..."
    exec ./.venv/bin/python sistema_seguridad.py
fi

if $PY -c "$DEPS" 2>/dev/null; then
    echo "[OK] Dependencias del sistema listas. Iniciando..."
    exec $PY sistema_seguridad.py
fi

echo "[..] Instalando dependencias en .venv (la primera vez puede tardar)..."
echo "     Requisitos del sistema: sudo apt install cmake build-essential python3-tk python3-venv"
[ -d ".venv" ] || $PY -m venv .venv
./.venv/bin/pip install --upgrade pip
./.venv/bin/pip install -r requirements.txt
echo "[OK] Instalación completa. Iniciando..."
exec ./.venv/bin/python sistema_seguridad.py
