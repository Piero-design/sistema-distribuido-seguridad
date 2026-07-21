"""
Servidor de monitoreo remoto (nodo de video sobre HTTP).

Expone el nodo de cámara como un servicio en la red local:
  /            -> panel web de monitoreo (cliente ligero, ver desde el celular/otra PC)
  /video       -> transmisión MJPEG en vivo (multipart/x-mixed-replace)
  /api/estado  -> API REST con las métricas del nodo (JSON)

Relación con los cursos:
- SD : arquitectura cliente-servidor, paso de mensajes HTTP, concurrencia
       (el servidor corre en su propio hilo, atiende varios clientes),
       exclusión mutua sobre el buffer de frames compartido.
- TI : APIs REST e integración de sistemas, omnicanalidad (web + móvil).
"""

import threading
import time

import cv2

PAGINA_HTML = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Monitoreo Remoto - Sistema de Seguridad</title>
<style>
  body { margin:0; background:#0F172A; color:#F8FAFC; font-family: Helvetica, Arial, sans-serif; }
  header { padding:16px 20px; border-bottom:1px solid #334155; }
  h1 { margin:0; font-size:18px; letter-spacing:1px; }
  .sub { color:#38BDF8; font-size:12px; margin-top:4px; }
  .contenido { max-width:900px; margin:0 auto; padding:16px; }
  img { width:100%; border:1px solid #334155; border-radius:8px; background:#000; }
  .metricas { display:flex; gap:10px; margin-top:14px; flex-wrap:wrap; }
  .tarjeta { flex:1; min-width:120px; background:#1E293B; border:1px solid #334155;
             border-radius:8px; padding:12px; text-align:center; }
  .tarjeta .valor { font-size:26px; font-weight:bold; }
  .tarjeta .nombre { font-size:11px; color:#94A3B8; margin-top:4px; letter-spacing:1px; }
  .verde { color:#10B981; } .rojo { color:#EF4444; } .azul { color:#38BDF8; }
  .ultimo { margin-top:12px; font-size:13px; color:#94A3B8; }
</style>
</head>
<body>
<header>
  <h1>SISTEMA DISTRIBUIDO DE SEGURIDAD</h1>
  <div class="sub">Cliente de monitoreo remoto &mdash; conectado al nodo de camara</div>
</header>
<div class="contenido">
  <img src="/video" alt="Video en vivo">
  <div class="metricas">
    <div class="tarjeta"><div class="valor verde" id="aut">0</div><div class="nombre">AUTORIZADOS</div></div>
    <div class="tarjeta"><div class="valor rojo" id="intr">0</div><div class="nombre">INTRUSOS</div></div>
    <div class="tarjeta"><div class="valor azul" id="tot">0</div><div class="nombre">EVENTOS</div></div>
  </div>
  <div class="ultimo" id="ultimo">Ultimo evento: &mdash;</div>
</div>
<script>
  async function refrescar() {
    try {
      const r = await fetch('/api/estado');
      const d = await r.json();
      document.getElementById('aut').textContent = d.autorizados;
      document.getElementById('intr').textContent = d.intrusos;
      document.getElementById('tot').textContent = d.eventos_totales;
      document.getElementById('ultimo').textContent = 'Ultimo evento: ' + d.ultimo_evento;
    } catch (e) {}
  }
  refrescar();
  setInterval(refrescar, 3000);
</script>
</body>
</html>"""


class BufferFrames:
    """Buffer del último frame, compartido entre el hilo de la cámara (productor)
    y los hilos del servidor web (consumidores). Acceso protegido con Lock."""

    def __init__(self):
        self._lock = threading.Lock()
        self._frame = None
        self._jpeg = None  # caché del JPEG codificado

    def actualizar(self, frame_rgb):
        with self._lock:
            self._frame = frame_rgb
            self._jpeg = None  # invalidar caché

    def jpeg(self):
        with self._lock:
            if self._frame is None:
                return None
            if self._jpeg is None:
                bgr = cv2.cvtColor(self._frame, cv2.COLOR_RGB2BGR)
                ok, buf = cv2.imencode(".jpg", bgr, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
                self._jpeg = buf.tobytes() if ok else None
            return self._jpeg


class ServidorMonitoreo(threading.Thread):
    """Corre el servidor Flask en un hilo demonio, en paralelo a la interfaz."""

    def __init__(self, buffer, registro, puerto=8080, nombre_nodo="CAM-01"):
        super().__init__(daemon=True, name="ServidorMonitoreo")
        self.buffer = buffer
        self.registro = registro
        self.puerto = puerto
        self.nombre_nodo = nombre_nodo

    def _generar_mjpeg(self):
        while True:
            data = self.buffer.jpeg()
            if data is not None:
                yield (b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + data + b"\r\n")
            time.sleep(0.08)  # ~12 fps hacia los clientes

    def run(self):
        try:
            import logging
            from datetime import datetime

            from flask import Flask, Response, jsonify

            logging.getLogger("werkzeug").setLevel(logging.ERROR)
            app = Flask(__name__)

            @app.route("/")
            def index():
                return PAGINA_HTML

            @app.route("/video")
            def video():
                return Response(self._generar_mjpeg(),
                                mimetype="multipart/x-mixed-replace; boundary=frame")

            @app.route("/api/estado")
            def estado():
                datos = self.registro.resumen()
                datos.update({
                    "nodo": self.nombre_nodo,
                    "estado": "activo",
                    "hora": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                })
                return jsonify(datos)

            app.run(host="0.0.0.0", port=self.puerto, threaded=True,
                    use_reloader=False, debug=False)
        except Exception as e:
            print(f"[Streamer] No se pudo iniciar el servidor de monitoreo: {e}")
