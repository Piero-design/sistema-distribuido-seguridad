"""
SISTEMA DISTRIBUIDO DE SEGURIDAD — Reconocimiento facial con alertas push
Universidad Nacional de San Agustín de Arequipa
Cursos: Tecnología de Información / Sistemas Distribuidos

Nodo de cámara (edge): captura video, reconoce rostros localmente y
- si el rostro es conocido  -> ACCESO AUTORIZADO (muestra foto de registro)
- si el rostro es desconocido -> ALERTA DE INTRUSO: guarda captura, registra el
  evento y publica una notificación push al celular (ntfy, pub/sub sobre HTTP).
Además expone un panel de monitoreo remoto (HTTP/MJPEG + API REST).

Ejecución rápida:  doble clic en  ejecutar.command   (ver README.md)
"""

import json
import os
import socket

import cv2
import face_recognition
import numpy as np
import tkinter as tk
from tkinter import Button, Frame, Label, filedialog, simpledialog
from PIL import Image, ImageDraw, ImageTk

from notificador import Notificador
from registro import RegistroEventos
from streamer import BufferFrames, ServidorMonitoreo

CONFIG_DEFECTO = {
    "ntfy": {"habilitado": True, "servidor": "https://ntfy.sh",
             "topico": "alerta-intruso-unsa-p7v3k9"},
    "telegram": {"habilitado": False, "bot_token": "", "chat_id": ""},
    "notificar_autorizados": False,
    "cooldown_notificacion_seg": 30,
    "cooldown_registro_seg": 10,
    "stream": {"habilitado": True, "puerto": 8080},
    "tolerancia_reconocimiento": 0.6,
    "indice_camara": 0,
    "carpeta_personas": "personas",
    "carpeta_capturas": "capturas",
}


def cargar_configuracion(ruta="config.json"):
    """Carga config.json y completa con valores por defecto."""
    config = json.loads(json.dumps(CONFIG_DEFECTO))  # copia profunda
    if os.path.exists(ruta):
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                usuario = json.load(f)
            for clave, valor in usuario.items():
                if isinstance(valor, dict) and isinstance(config.get(clave), dict):
                    config[clave].update(valor)
                else:
                    config[clave] = valor
        except Exception as e:
            print(f"[Config] Error al leer {ruta}, se usan valores por defecto: {e}")
    return config


def obtener_ip_local():
    """IP del nodo en la red local (para acceder al panel desde otro dispositivo)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


class SecuritySystemUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sistema Distribuido de Seguridad - Dashboard")
        self.attributes('-fullscreen', True)

        # Paleta de colores (Slate Dark)
        self.bg_color = "#0F172A"
        self.card_color = "#1E293B"
        self.text_main = "#F8FAFC"
        self.text_muted = "#94A3B8"
        self.accent_blue = "#38BDF8"
        self.accent_green = "#10B981"
        self.accent_red = "#EF4444"
        self.border_color = "#334155"

        self.configure(bg=self.bg_color)

        # ---------------- Configuración y servicios ----------------
        self.config_app = cargar_configuracion()
        self.tolerancia = self.config_app.get("tolerancia_reconocimiento", 0.6)
        self.carpeta_personas = self.config_app.get("carpeta_personas", "personas")

        # Bitácora de eventos (CSV) — recurso compartido entre hilos
        self.registro = RegistroEventos(
            cooldown_seg=self.config_app.get("cooldown_registro_seg", 10))

        # Notificador push (ntfy / Telegram) — envía en un pool de hilos
        self.notificador = Notificador(self.config_app)

        # Servidor de monitoreo remoto (hilo demonio, cliente-servidor)
        self.frame_buffer = BufferFrames()
        self.url_panel = "desactivado"
        if self.config_app.get("stream", {}).get("habilitado", True):
            puerto = self.config_app.get("stream", {}).get("puerto", 8080)
            self.servidor = ServidorMonitoreo(self.frame_buffer, self.registro,
                                              puerto=puerto)
            self.servidor.start()
            self.url_panel = f"http://{obtener_ip_local()}:{puerto}"
            print(f"[Sistema] Panel de monitoreo remoto: {self.url_panel}")

        # ---------------- Cámara ----------------
        self.camera_active = True
        self.cap = cv2.VideoCapture(self.config_app.get("indice_camara", 0))
        if not self.cap.isOpened():
            print("[Sistema] ADVERTENCIA: no se pudo abrir la cámara "
                  f"(índice {self.config_app.get('indice_camara', 0)})")

        # Base de datos biométrica
        self.known_face_names = []
        self.known_face_encodings = []

        # Variables de procesamiento acelerado
        self.face_locations = []
        self.face_names = []
        self.process_this_frame = True

        self.load_faces_from_folder(self.carpeta_personas)
        self.create_widgets()

    # ------------------------------------------------------------------ UI
    def create_placeholder(self, width, height, label_text):
        """Imagen de marcador de posición con estética futurista."""
        img = Image.new("RGB", (width, height), color=self.card_color)
        draw = ImageDraw.Draw(img)
        for i in range(0, width, 40):
            draw.line([i, 0, i, height], fill="#1E293B", width=1)
        for j in range(0, height, 40):
            draw.line([0, j, width, j], fill="#1E293B", width=1)

        length = 20
        draw.line([10, 10, 10 + length, 10], fill="#475569", width=2)
        draw.line([10, 10, 10, 10 + length], fill="#475569", width=2)
        draw.line([width - 10, 10, width - 10 - length, 10], fill="#475569", width=2)
        draw.line([width - 10, 10, width - 10, 10 + length], fill="#475569", width=2)
        draw.line([10, height - 10, 10 + length, height - 10], fill="#475569", width=2)
        draw.line([10, height - 10, 10, height - 10 - length], fill="#475569", width=2)
        draw.line([width - 10, height - 10, width - 10 - length, height - 10], fill="#475569", width=2)
        draw.line([width - 10, height - 10, width - 10, height - 10 - length], fill="#475569", width=2)
        return ImageTk.PhotoImage(img)

    def load_faces_from_folder(self, folder_path):
        if not os.path.exists(folder_path):
            os.makedirs(folder_path)

        for file_name in os.listdir(folder_path):
            file_path = os.path.join(folder_path, file_name)
            if os.path.isfile(file_path) and file_name.lower().endswith(('.jpg', '.jpeg', '.png')):
                name = os.path.splitext(file_name)[0]
                try:
                    image = face_recognition.load_image_file(file_path)
                    encodings = face_recognition.face_encodings(image)
                    if len(encodings) > 0:
                        self.known_face_names.append(name)
                        self.known_face_encodings.append(encodings[0])
                        print(f"[Sistema] Rostro cargado: {name}")
                except Exception as e:
                    print(f"[Sistema] Error al cargar rostro de {file_name}: {e}")

    def create_widgets(self):
        # 1. CONTENEDOR PRINCIPAL
        self.main_frame = Frame(self, bg=self.bg_color)
        self.main_frame.pack(fill="both", expand=True, padx=40, pady=20)

        # 2. ENCABEZADO
        self.header_frame = Frame(self.main_frame, bg=self.bg_color)
        self.header_frame.pack(fill="x", pady=(0, 15))

        self.title_label = Label(
            self.header_frame,
            text="SISTEMA DISTRIBUIDO DE SEGURIDAD",
            font=("Helvetica", 28, "bold"),
            fg=self.text_main,
            bg=self.bg_color
        )
        self.title_label.pack(anchor="w")

        self.subtitle_label = Label(
            self.header_frame,
            text="Nodo Edge de Reconocimiento Facial  |  Alertas Push (ntfy)  |  Monitoreo Remoto HTTP",
            font=("Helvetica", 13),
            fg=self.accent_blue,
            bg=self.bg_color
        )
        self.subtitle_label.pack(anchor="w", pady=(5, 0))

        # 3. PANEL CENTRAL (dos columnas)
        self.content_frame = Frame(self.main_frame, bg=self.bg_color)
        self.content_frame.pack(fill="both", expand=True)

        # ================= COLUMNA IZQUIERDA (CÁMARA) =================
        self.left_col = Frame(self.content_frame, bg=self.bg_color)
        self.left_col.pack(side="left", fill="both", expand=True, padx=(0, 20))

        self.cam_card = Frame(self.left_col, bg=self.card_color,
                              highlightbackground=self.border_color, highlightthickness=1)
        self.cam_card.pack(fill="both", expand=True)

        self.status_bar = Frame(self.cam_card, bg=self.card_color)
        self.status_bar.pack(fill="x", padx=15, pady=10)

        self.dot_indicator = Label(self.status_bar, text="●", font=("Helvetica", 14, "bold"),
                                   fg=self.accent_green, bg=self.card_color)
        self.dot_indicator.pack(side="left")

        self.live_label = Label(self.status_bar, text="TRANSMISIÓN EN VIVO | CÁMARA 01",
                                font=("Helvetica", 10, "bold"), fg=self.text_main, bg=self.card_color)
        self.live_label.pack(side="left", padx=8)

        self.camera_label = Label(self.cam_card, bg="#000000")
        self.camera_label.pack(fill="both", expand=True, padx=15, pady=(0, 15))

        self.cam_placeholder = self.create_placeholder(800, 600, "INICIALIZANDO CÁMARA...")
        self.camera_label.configure(image=self.cam_placeholder)

        # ================= COLUMNA DERECHA =================
        self.right_col = Frame(self.content_frame, bg=self.bg_color, width=450)
        self.right_col.pack(side="right", fill="y", padx=(20, 0))
        self.right_col.pack_propagate(False)

        # --- Tarjeta: foto de registro + banner de estado ---
        self.data_card = Frame(self.right_col, bg=self.card_color,
                               highlightbackground=self.border_color, highlightthickness=1)
        self.data_card.pack(fill="both", expand=True, pady=(0, 15))

        self.data_title = Label(self.data_card, text="FOTO DE REGISTRO OFICIAL",
                                font=("Helvetica", 12, "bold"), fg=self.text_muted, bg=self.card_color)
        self.data_title.pack(anchor="w", padx=20, pady=(15, 10))

        self.image_label = Label(self.data_card, bg=self.card_color)
        self.image_label.pack(padx=20, pady=(0, 10))
        self.db_placeholder = self.create_placeholder(350, 230, "ESPERANDO DETECCIÓN")
        self.image_label.configure(image=self.db_placeholder)

        self.status_container = Frame(self.data_card, bg="#1E293B", height=70)
        self.status_container.pack(fill="x", padx=20, pady=(0, 15))
        self.status_container.pack_propagate(False)

        self.text_label = Label(self.status_container, text="SISTEMA ACTIVO\nEsperando Rostro...",
                                font=("Helvetica", 13, "bold"), fg=self.text_muted,
                                bg="#0F172A", justify="center")
        self.text_label.pack(fill="both", expand=True)

        # --- Tarjeta: métricas y conectividad del nodo ---
        self.stats_card = Frame(self.right_col, bg=self.card_color,
                                highlightbackground=self.border_color, highlightthickness=1)
        self.stats_card.pack(fill="x", pady=(0, 15))

        Label(self.stats_card, text="MÉTRICAS Y CONECTIVIDAD DEL NODO",
              font=("Helvetica", 11, "bold"), fg=self.text_muted,
              bg=self.card_color).pack(anchor="w", padx=20, pady=(12, 8))

        fila = Frame(self.stats_card, bg=self.card_color)
        fila.pack(fill="x", padx=20)
        self.lbl_autorizados = Label(fila, text="✔ Autorizados: 0", font=("Helvetica", 11, "bold"),
                                     fg=self.accent_green, bg=self.card_color)
        self.lbl_autorizados.pack(side="left")
        self.lbl_intrusos = Label(fila, text="⚠ Intrusos: 0", font=("Helvetica", 11, "bold"),
                                  fg=self.accent_red, bg=self.card_color)
        self.lbl_intrusos.pack(side="left", padx=(25, 0))

        self.lbl_ultimo = Label(self.stats_card, text="Último evento: —",
                                font=("Helvetica", 10), fg=self.text_muted,
                                bg=self.card_color, anchor="w")
        self.lbl_ultimo.pack(fill="x", padx=20, pady=(6, 0))

        self.lbl_panel = Label(self.stats_card, text=f"Panel remoto: {self.url_panel}",
                               font=("Helvetica", 10), fg=self.accent_blue,
                               bg=self.card_color, anchor="w")
        self.lbl_panel.pack(fill="x", padx=20, pady=(4, 0))

        topico = self.config_app.get("ntfy", {}).get("topico", "-")
        self.lbl_topico = Label(self.stats_card, text=f"Canal push (ntfy): {topico}",
                                font=("Helvetica", 10), fg=self.accent_blue,
                                bg=self.card_color, anchor="w")
        self.lbl_topico.pack(fill="x", padx=20, pady=(4, 12))

        # --- Tarjeta: acciones ---
        self.actions_card = Frame(self.right_col, bg=self.card_color,
                                  highlightbackground=self.border_color, highlightthickness=1)
        self.actions_card.pack(fill="x")

        self.actions_title = Label(self.actions_card, text="ACCIONES DISPONIBLES",
                                   font=("Helvetica", 11, "bold"), fg=self.text_muted, bg=self.card_color)
        self.actions_title.pack(anchor="w", padx=20, pady=(12, 8))

        self.btn_registrar = Button(
            self.actions_card,
            text="➕  REGISTRAR NUEVO ROSTRO",
            font=("Helvetica", 11, "bold"),
            bg=self.accent_green, fg="white",
            activebackground="#059669", activeforeground="white",
            relief="flat", bd=0, cursor="hand2", padx=15, pady=10,
            command=self.cargar_imagen
        )
        self.btn_registrar.pack(fill="x", padx=20, pady=(5, 8))
        self.btn_registrar.bind("<Enter>", lambda e: self.btn_registrar.configure(bg="#059669"))
        self.btn_registrar.bind("<Leave>", lambda e: self.btn_registrar.configure(bg=self.accent_green))

        self.btn_probar = Button(
            self.actions_card,
            text="🔔  PROBAR NOTIFICACIÓN PUSH",
            font=("Helvetica", 11, "bold"),
            bg=self.accent_blue, fg="white",
            activebackground="#0284C7", activeforeground="white",
            relief="flat", bd=0, cursor="hand2", padx=15, pady=10,
            command=self.probar_notificacion
        )
        self.btn_probar.pack(fill="x", padx=20, pady=(0, 8))
        self.btn_probar.bind("<Enter>", lambda e: self.btn_probar.configure(bg="#0284C7"))
        self.btn_probar.bind("<Leave>", lambda e: self.btn_probar.configure(bg=self.accent_blue))

        self.btn_cerrar = Button(
            self.actions_card,
            text="❌  APAGAR SISTEMA",
            font=("Helvetica", 11, "bold"),
            bg=self.accent_red, fg="white",
            activebackground="#DC2626", activeforeground="white",
            relief="flat", bd=0, cursor="hand2", padx=15, pady=10,
            command=self.on_closing
        )
        self.btn_cerrar.pack(fill="x", padx=20, pady=(0, 15))
        self.btn_cerrar.bind("<Enter>", lambda e: self.btn_cerrar.configure(bg="#DC2626"))
        self.btn_cerrar.bind("<Leave>", lambda e: self.btn_cerrar.configure(bg=self.accent_red))

        self.update_camera()
        self.bind("<Escape>", self.exit_fullscreen)

    # ------------------------------------------------------------- Cámara
    def update_camera(self):
        if self.camera_active:
            ret, frame = self.cap.read()
            if ret:
                # 1. BGR -> RGB
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

                # 2. Reconocimiento optimizado (1/4 de resolución, frames alternos)
                frame_processed = self.process_frame(frame_rgb)

                # 3. Redimensionar para la interfaz
                frame_large = cv2.resize(frame_processed, (800, 600),
                                         interpolation=cv2.INTER_AREA)

                # 4. Publicar el frame para el servidor de monitoreo remoto
                self.frame_buffer.actualizar(frame_large)

                img = Image.fromarray(frame_large)
                img_tk = ImageTk.PhotoImage(image=img)
                self.camera_label.img_tk = img_tk
                self.camera_label.configure(image=img_tk)

            self.after(10, self.update_camera)

    def process_frame(self, frame_rgb):
        """Detecta y reconoce rostros; dibuja recuadros y gestiona eventos."""
        # Optimización: 1/4 de resolución => 16x menos píxeles por frame
        small_frame = cv2.resize(frame_rgb, (0, 0), fx=0.25, fy=0.25)
        procesado_ahora = self.process_this_frame

        if self.process_this_frame:
            self.face_locations = face_recognition.face_locations(small_frame)
            face_encodings = face_recognition.face_encodings(small_frame, self.face_locations)

            self.face_names = []
            if len(face_encodings) == 0:
                self.text_label.config(text="SISTEMA ACTIVO\nEsperando Rostro...",
                                       fg=self.text_muted, bg="#0F172A")
                self.image_label.configure(image=self.db_placeholder)
            else:
                for face_encoding in face_encodings:
                    name = "Unknown"
                    # Mejor coincidencia por distancia euclidiana entre encodings
                    if len(self.known_face_encodings) > 0:
                        distancias = face_recognition.face_distance(
                            self.known_face_encodings, face_encoding)
                        mejor = int(np.argmin(distancias))
                        if distancias[mejor] <= self.tolerancia:
                            name = self.known_face_names[mejor]

                    if name != "Unknown":
                        self.text_label.config(
                            text=f"ACCESO AUTORIZADO\n{name.upper()}",
                            fg="#FFFFFF", bg=self.accent_green)
                        self.mostrar_imagen_persona(name)
                    else:
                        self.text_label.config(
                            text="ALERTA: INTRUSO\nRostro Desconocido",
                            fg="#FFFFFF", bg=self.accent_red)
                        self.image_label.configure(image=self.db_placeholder)

                    self.face_names.append(name)

        self.process_this_frame = not self.process_this_frame

        # Dibujar recuadros de esquinas sobre el frame en alta resolución
        for (top, right, bottom, left), name in zip(self.face_locations, self.face_names):
            top *= 4; right *= 4; bottom *= 4; left *= 4
            color_rgb = (16, 185, 129) if name != "Unknown" else (239, 68, 68)
            thickness = 2
            length = 25

            cv2.line(frame_rgb, (left, top), (left + length, top), color_rgb, thickness + 1)
            cv2.line(frame_rgb, (left, top), (left, top + length), color_rgb, thickness + 1)
            cv2.line(frame_rgb, (right, top), (right - length, top), color_rgb, thickness + 1)
            cv2.line(frame_rgb, (right, top), (right, top + length), color_rgb, thickness + 1)
            cv2.line(frame_rgb, (left, bottom), (left + length, bottom), color_rgb, thickness + 1)
            cv2.line(frame_rgb, (left, bottom), (left, bottom - length), color_rgb, thickness + 1)
            cv2.line(frame_rgb, (right, bottom), (right - length, bottom), color_rgb, thickness + 1)
            cv2.line(frame_rgb, (right, bottom), (right, bottom - length), color_rgb, thickness + 1)

            tag = "AUTORIZADO" if name != "Unknown" else "INTRUSO"
            font = cv2.FONT_HERSHEY_SIMPLEX
            cv2.rectangle(frame_rgb, (left, bottom + 5), (right, bottom + 30), color_rgb, cv2.FILLED)
            cv2.putText(frame_rgb, f"{name.upper()} ({tag})", (left + 6, bottom + 24),
                        font, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

        # Gestionar eventos (registro + notificaciones) sobre el frame ya anotado
        if procesado_ahora and self.face_names:
            self.gestionar_eventos(frame_rgb)

        return frame_rgb

    # ------------------------------------------------------- Eventos y alertas
    def gestionar_eventos(self, frame_anotado):
        """Registra eventos en la bitácora y dispara la alerta push si hay intruso."""
        hay_intruso = False
        for name in self.face_names:
            if name == "Unknown":
                hay_intruso = True
            else:
                self.registro.registrar("AUTORIZADO", name)
                self.notificador.notificar_autorizado(name)

        if hay_intruso:
            ruta_captura = self.notificador.notificar_intruso(frame_anotado)
            self.registro.registrar("INTRUSO", "Desconocido", ruta_captura or "")

        self.actualizar_metricas()

    def actualizar_metricas(self):
        datos = self.registro.resumen()
        self.lbl_autorizados.config(text=f"✔ Autorizados: {datos['autorizados']}")
        self.lbl_intrusos.config(text=f"⚠ Intrusos: {datos['intrusos']}")
        self.lbl_ultimo.config(text=f"Último evento: {datos['ultimo_evento']}")

    def probar_notificacion(self):
        """Envía una notificación de prueba al canal push (para verificar la app)."""
        enviado = self.notificador._executor.submit(
            self.notificador._enviar_ntfy,
            "Prueba del sistema",
            "Notificacion de prueba: el nodo de camara esta en linea.",
            None, "default", "white_check_mark")
        print("[Sistema] Notificación de prueba encolada:", enviado)

    def mostrar_imagen_persona(self, name):
        folder_path = self.carpeta_personas
        supported_extensions = ['.jpg', '.jpeg', '.png']
        image_path = None

        for ext in supported_extensions:
            file_path = os.path.join(folder_path, f"{name}{ext}")
            if os.path.exists(file_path):
                image_path = file_path
                break

        if image_path:
            try:
                image = Image.open(image_path)
                image = image.resize((350, 230), Image.LANCZOS)
                img_tk = ImageTk.PhotoImage(image)
                self.image_label.img_tk = img_tk
                self.image_label.configure(image=img_tk)
            except Exception as e:
                print(f"[Sistema] Error al mostrar imagen de {name}: {e}")

    # ------------------------------------------------------------ Utilidades
    def on_closing(self):
        self.camera_active = False
        try:
            self.cap.release()
        except Exception:
            pass
        self.notificador.cerrar()
        self.destroy()

    def exit_fullscreen(self, event=None):
        self.attributes('-fullscreen', False)

    def cargar_imagen(self):
        carpeta_personas = self.carpeta_personas
        if not os.path.exists(carpeta_personas):
            os.makedirs(carpeta_personas)

        ruta_imagen = filedialog.askopenfilename(
            initialdir=carpeta_personas,
            filetypes=[("Archivos de imagen", "*.jpg *.jpeg *.png *.bmp")]
        )
        if ruta_imagen:
            nuevo_nombre = simpledialog.askstring(
                "Registrar Rostro", "Ingresa el nombre de la persona (sin extensión):")
            if nuevo_nombre:
                extension = os.path.splitext(ruta_imagen)[1]
                destino = os.path.join(carpeta_personas, nuevo_nombre + extension)
                try:
                    if os.path.dirname(ruta_imagen) == os.path.abspath(carpeta_personas):
                        os.rename(ruta_imagen, destino)
                    else:
                        img = Image.open(ruta_imagen)
                        img.save(destino)

                    self.known_face_names = []
                    self.known_face_encodings = []
                    self.load_faces_from_folder(carpeta_personas)
                    print(f"[Sistema] Rostro '{nuevo_nombre}' agregado a la base biométrica.")
                except Exception as e:
                    print(f"[Sistema] Error al registrar imagen: {e}")


if __name__ == "__main__":
    app = SecuritySystemUI()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
