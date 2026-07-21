"""
Módulo de notificaciones push al celular.

Canal principal: ntfy.sh — servicio de mensajería publicación/suscripción (pub/sub)
sobre HTTP. El nodo de cámara PUBLICA la alerta en un tópico y la app móvil
(suscrita al tópico) la recibe como notificación push con la foto del intruso.
Canal opcional: bot de Telegram (configurable en config.json).

Relación con los cursos:
- SD : arquitectura publicación-suscripción, paso de mensajes (HTTP/REST),
       concurrencia (ThreadPoolExecutor: el envío no bloquea el hilo de video),
       tolerancia a fallos (reintentos) y control de flujo (cooldown).
- TI : app móvil como canal digital, integración vía APIs, omnicanalidad.
"""

import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import cv2
import requests


class Notificador:
    def __init__(self, config, dry_run=False):
        self.cfg_ntfy = config.get("ntfy", {})
        self.cfg_telegram = config.get("telegram", {})
        self.cooldown_seg = config.get("cooldown_notificacion_seg", 30)
        self.notificar_autorizados = config.get("notificar_autorizados", False)
        self.carpeta_capturas = config.get("carpeta_capturas", "capturas")
        self.dry_run = dry_run  # modo prueba: no envía nada por red

        os.makedirs(self.carpeta_capturas, exist_ok=True)

        # Pool de hilos: el envío por red (lento) se hace en paralelo,
        # sin congelar el hilo que procesa el video.
        self._executor = ThreadPoolExecutor(max_workers=2)
        self._lock = threading.Lock()
        self._ultimo_envio = {}  # clave -> timestamp

    # ------------------------------------------------------------------ utils
    def _cooldown_ok(self, clave):
        """Evita spam de notificaciones: máximo 1 cada cooldown_seg por clave."""
        with self._lock:
            ahora = time.time()
            if ahora - self._ultimo_envio.get(clave, 0) < self.cooldown_seg:
                return False
            self._ultimo_envio[clave] = ahora
            return True

    def url_ntfy(self):
        servidor = self.cfg_ntfy.get("servidor", "https://ntfy.sh").rstrip("/")
        topico = self.cfg_ntfy.get("topico", "")
        return f"{servidor}/{topico}"

    # ------------------------------------------------------------- API pública
    def notificar_intruso(self, frame_rgb):
        """Guarda la captura y encola el envío de la alerta.
        Devuelve la ruta de la captura, o None si está en cooldown."""
        if not self._cooldown_ok("intruso"):
            return None

        marca = datetime.now().strftime("%Y%m%d_%H%M%S")
        ruta = os.path.join(self.carpeta_capturas, f"intruso_{marca}.jpg")
        self._executor.submit(self._procesar_intruso, frame_rgb.copy(), ruta)
        return ruta

    def notificar_autorizado(self, nombre):
        """(Opcional) Notificación de bajo nivel cuando entra alguien conocido."""
        if not self.notificar_autorizados:
            return
        if not self._cooldown_ok(f"aut:{nombre}"):
            return
        mensaje = f"Acceso autorizado: {nombre} - {datetime.now().strftime('%H:%M:%S')}"
        self._executor.submit(
            self._enviar_ntfy, "Acceso autorizado", mensaje, None,
            "default", "white_check_mark"
        )

    def cerrar(self):
        self._executor.shutdown(wait=False)

    # ------------------------------------------------------------ hilo trabajador
    def _procesar_intruso(self, frame_rgb, ruta):
        try:
            cv2.imwrite(ruta, cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2BGR))
        except Exception as e:
            print(f"[Notificador] Error al guardar captura: {e}")
            ruta = None

        # ASCII puro en los textos: viajan como cabeceras HTTP
        titulo = "ALERTA: Rostro no reconocido"
        mensaje = ("Se detecto una persona NO registrada. "
                   f"Camara 01 - {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")

        if self.cfg_ntfy.get("habilitado", False):
            self._enviar_ntfy(titulo, mensaje, ruta, "urgent", "rotating_light,camera")
        if self.cfg_telegram.get("habilitado", False):
            self._enviar_telegram(mensaje, ruta)

    def _enviar_ntfy(self, titulo, mensaje, ruta_imagen=None,
                     prioridad="default", tags=""):
        """Publica el mensaje en el tópico ntfy. 2 intentos (tolerancia a fallos)."""
        if self.dry_run:
            print(f"[Notificador][dry-run] ntfy -> {titulo}: {mensaje}")
            return True

        url = self.url_ntfy()
        headers = {"Title": titulo, "Priority": prioridad, "Tags": tags}

        datos = mensaje.encode("utf-8")
        if ruta_imagen and os.path.exists(ruta_imagen):
            headers["Message"] = mensaje
            headers["Filename"] = os.path.basename(ruta_imagen)
            with open(ruta_imagen, "rb") as f:
                datos = f.read()

        for intento in (1, 2):
            try:
                r = requests.post(url, data=datos, headers=headers, timeout=10)
                if r.status_code == 200:
                    print(f"[Notificador] Alerta enviada por ntfy ({titulo})")
                    return True
                print(f"[Notificador] ntfy respondió {r.status_code} (intento {intento})")
            except Exception as e:
                print(f"[Notificador] Error de red con ntfy (intento {intento}): {e}")
            time.sleep(2)
        return False

    def _enviar_telegram(self, mensaje, ruta_imagen=None):
        if self.dry_run:
            print(f"[Notificador][dry-run] telegram -> {mensaje}")
            return True

        token = self.cfg_telegram.get("bot_token", "")
        chat_id = self.cfg_telegram.get("chat_id", "")
        if not token or not chat_id:
            return False

        try:
            if ruta_imagen and os.path.exists(ruta_imagen):
                url = f"https://api.telegram.org/bot{token}/sendPhoto"
                with open(ruta_imagen, "rb") as f:
                    r = requests.post(url, data={"chat_id": chat_id, "caption": mensaje},
                                      files={"photo": f}, timeout=15)
            else:
                url = f"https://api.telegram.org/bot{token}/sendMessage"
                r = requests.post(url, data={"chat_id": chat_id, "text": mensaje}, timeout=15)
            if r.status_code == 200:
                print("[Notificador] Alerta enviada por Telegram")
                return True
            print(f"[Notificador] Telegram respondió {r.status_code}")
        except Exception as e:
            print(f"[Notificador] Error de red con Telegram: {e}")
        return False
