"""
Módulo de registro de eventos (bitácora del sistema).
Guarda cada evento en un CSV (eventos.csv) y mantiene contadores en memoria
protegidos con exclusión mutua (Lock), ya que son accedidos por varios hilos:
el hilo de la interfaz y el hilo del servidor de monitoreo.

Relación con los cursos:
- TI : cultura data-driven, los eventos alimentan métricas/KPIs y futuros dashboards de BI.
- SD : sincronización y exclusión mutua (threading.Lock) sobre un recurso compartido.
"""

import csv
import os
import threading
import time
from datetime import datetime


class RegistroEventos:
    CABECERA = ["fecha_hora", "tipo", "nombre", "captura"]

    def __init__(self, archivo="eventos.csv", cooldown_seg=10):
        self.archivo = archivo
        self.cooldown_seg = cooldown_seg
        self._lock = threading.Lock()
        self._ultimo_registro = {}   # clave (tipo:nombre) -> timestamp
        self._autorizados = 0
        self._intrusos = 0
        self._ultimo_evento = "—"

        # Crear el archivo con cabecera si no existe
        if not os.path.exists(self.archivo):
            with open(self.archivo, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(self.CABECERA)

    def registrar(self, tipo, nombre, captura=""):
        """Registra un evento respetando el cooldown por (tipo, nombre).
        Devuelve True si el evento fue registrado, False si estaba en cooldown."""
        clave = f"{tipo}:{nombre}"
        ahora = time.time()

        with self._lock:
            if ahora - self._ultimo_registro.get(clave, 0) < self.cooldown_seg:
                return False
            self._ultimo_registro[clave] = ahora

            fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            try:
                with open(self.archivo, "a", newline="", encoding="utf-8") as f:
                    csv.writer(f).writerow([fecha, tipo, nombre, captura])
            except Exception as e:
                print(f"[Registro] Error al escribir en {self.archivo}: {e}")

            if tipo == "AUTORIZADO":
                self._autorizados += 1
            elif tipo == "INTRUSO":
                self._intrusos += 1
            self._ultimo_evento = f"{tipo}: {nombre} ({fecha[11:]})"
            return True

    def resumen(self):
        """Devuelve un resumen thread-safe (lo consume la API REST y la interfaz)."""
        with self._lock:
            return {
                "autorizados": self._autorizados,
                "intrusos": self._intrusos,
                "eventos_totales": self._autorizados + self._intrusos,
                "ultimo_evento": self._ultimo_evento,
            }
