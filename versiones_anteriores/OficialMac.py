import tkinter as tk
from tkinter import Label, Button, filedialog, simpledialog, Frame
from PIL import Image, ImageTk, ImageDraw
import os
import cv2
import numpy as np
import face_recognition

class SecuritySystemUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sistema Inteligente de Videovigilancia - Dashboard")
        self.attributes('-fullscreen', True)
        
        # Paleta de colores Premium (Slate Dark & Cyberpunk Accents)
        self.bg_color = "#0F172A"       # Fondo general (Slate 900)
        self.card_color = "#1E293B"     # Fondo de tarjetas (Slate 800)
        self.text_main = "#F8FAFC"      # Texto principal (Slate 50)
        self.text_muted = "#94A3B8"     # Texto secundario (Slate 400)
        self.accent_blue = "#38BDF8"    # Azul brillante (Sky 400)
        self.accent_green = "#10B981"   # Verde esmeralda (Emerald 500)
        self.accent_red = "#EF4444"     # Rojo coral (Red 500)
        self.border_color = "#334155"   # Bordes (Slate 700)

        self.configure(bg=self.bg_color)
        
        self.camera_active = True
        self.cap = cv2.VideoCapture(0)

        # Inicializar base de datos de rostros
        self.known_face_names = []
        self.known_face_encodings = []

        # Variables de procesamiento acelerado
        self.face_locations = []
        self.face_names = []
        self.process_this_frame = True

        # Cargar rostros conocidos
        self.load_faces_from_folder("personas")

        # Dibujar la interfaz premium
        self.create_widgets()

    def create_placeholder(self, width, height, label_text):
        """Crea una imagen de marcador de posición futurista en memoria."""
        img = Image.new("RGB", (width, height), color=self.card_color)
        draw = ImageDraw.Draw(img)
        # Dibujar rejilla decorativa
        for i in range(0, width, 40):
            draw.line([i, 0, i, height], fill="#1E293B", width=1)
        for j in range(0, height, 40):
            draw.line([0, j, width, j], fill="#1E293B", width=1)
        
        # Dibujar líneas de enfoque en las esquinas
        length = 20
        # Sup Izq
        draw.line([10, 10, 10 + length, 10], fill="#475569", width=2)
        draw.line([10, 10, 10, 10 + length], fill="#475569", width=2)
        # Sup Der
        draw.line([width - 10, 10, width - 10 - length, 10], fill="#475569", width=2)
        draw.line([width - 10, 10, width - 10, 10 + length], fill="#475569", width=2)
        # Inf Izq
        draw.line([10, height - 10, 10 + length, height - 10], fill="#475569", width=2)
        draw.line([10, height - 10, 10, height - 10 - length], fill="#475569", width=2)
        # Inf Der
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
                        print(f"Rostro cargado: {name}")
                except Exception as e:
                    print(f"Error al cargar rostro de {file_name}: {e}")

    def create_widgets(self):
        # 1. CONTENEDOR PRINCIPAL
        self.main_frame = Frame(self, bg=self.bg_color)
        self.main_frame.pack(fill="both", expand=True, padx=40, pady=25)

        # 2. ENCABEZADO DE LA APLICACIÓN
        self.header_frame = Frame(self.main_frame, bg=self.bg_color)
        self.header_frame.pack(fill="x", pady=(0, 20))

        # Título y Subtítulo estilizados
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
            text="Nodo Local de Reconocimiento y Registro Facial Biométrico", 
            font=("Helvetica", 13), 
            fg=self.accent_blue, 
            bg=self.bg_color
        )
        self.subtitle_label.pack(anchor="w", pady=(5, 0))

        # 3. PANEL CENTRAL DE CONTENIDO (Dos Columnas)
        self.content_frame = Frame(self.main_frame, bg=self.bg_color)
        self.content_frame.pack(fill="both", expand=True)

        # ================= COLUMNA IZQUIERDA (CÁMARA DE VIDEO) =================
        self.left_col = Frame(self.content_frame, bg=self.bg_color)
        self.left_col.pack(side="left", fill="both", expand=True, padx=(0, 20))

        # Tarjeta contenedora de la cámara
        self.cam_card = Frame(self.left_col, bg=self.card_color, highlightbackground=self.border_color, highlightthickness=1)
        self.cam_card.pack(fill="both", expand=True)

        # Indicador de estado "LIVE"
        self.status_bar = Frame(self.cam_card, bg=self.card_color)
        self.status_bar.pack(fill="x", padx=15, pady=10)
        
        self.dot_indicator = Label(self.status_bar, text="●", font=("Helvetica", 14, "bold"), fg=self.accent_green, bg=self.card_color)
        self.dot_indicator.pack(side="left")
        
        self.live_label = Label(self.status_bar, text="TRANSMISIÓN EN VIVO | CÁMARA 01", font=("Helvetica", 10, "bold"), fg=self.text_main, bg=self.card_color)
        self.live_label.pack(side="left", padx=8)

        # Label de la Cámara (Grande y Proporcional)
        self.camera_label = Label(self.cam_card, bg="#000000")
        self.camera_label.pack(fill="both", expand=True, padx=15, pady=(0, 15))

        # Inicializar la cámara con un cargador estético en negro
        self.cam_placeholder = self.create_placeholder(800, 600, "INICIALIZANDO CÁMARA...")
        self.camera_label.configure(image=self.cam_placeholder)

        # ================= COLUMNA DERECHA (DATOS DE DETECCIÓN Y REGISTRO) =================
        self.right_col = Frame(self.content_frame, bg=self.bg_color, width=450)
        self.right_col.pack(side="right", fill="y", padx=(20, 0))
        self.right_col.pack_propagate(False)

        # Tarjeta de Datos del Individuo
        self.data_card = Frame(self.right_col, bg=self.card_color, highlightbackground=self.border_color, highlightthickness=1)
        self.data_card.pack(fill="both", expand=True, pady=(0, 20))

        self.data_title = Label(
            self.data_card, 
            text="FOTO DE REGISTRO OFICIAL", 
            font=("Helvetica", 12, "bold"), 
            fg=self.text_muted, 
            bg=self.card_color
        )
        self.data_title.pack(anchor="w", padx=20, pady=(20, 15))

        # Cuadro de Imagen Oficial
        self.image_label = Label(self.data_card, bg=self.card_color)
        self.image_label.pack(padx=20, pady=(0, 15))
        self.db_placeholder = self.create_placeholder(350, 250, "ESPERANDO DETECCIÓN")
        self.image_label.configure(image=self.db_placeholder)

        # Banner de Estado del Reconocimiento
        self.status_container = Frame(self.data_card, bg="#1E293B", height=80)
        self.status_container.pack(fill="x", padx=20, pady=10)
        self.status_container.pack_propagate(False)

        self.text_label = Label(
            self.status_container, 
            text="SISTEMA ACTIVO\nEsperando Rostro...", 
            font=("Helvetica", 13, "bold"), 
            fg=self.text_muted, 
            bg="#0F172A",
            justify="center"
        )
        self.text_label.pack(fill="both", expand=True)

        # Tarjeta de Acciones (Botones Claros)
        self.actions_card = Frame(self.right_col, bg=self.card_color, highlightbackground=self.border_color, highlightthickness=1)
        self.actions_card.pack(fill="x")

        self.actions_title = Label(
            self.actions_card, 
            text="ACCIONES DISPONIBLES", 
            font=("Helvetica", 11, "bold"), 
            fg=self.text_muted, 
            bg=self.card_color
        )
        self.actions_title.pack(anchor="w", padx=20, pady=(15, 10))

        # Botón 1: Registrar Rostro
        self.btn_registrar = Button(
            self.actions_card,
            text="➕  REGISTRAR NUEVO ROSTRO",
            font=("Helvetica", 11, "bold"),
            bg=self.accent_green,
            fg="white",
            activebackground="#059669",
            activeforeground="white",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=15,
            pady=12,
            command=self.cargar_imagen
        )
        self.btn_registrar.pack(fill="x", padx=20, pady=(5, 10))
        self.btn_registrar.bind("<Enter>", lambda e: self.btn_registrar.configure(bg="#059669"))
        self.btn_registrar.bind("<Leave>", lambda e: self.btn_registrar.configure(bg=self.accent_green))

        # Botón 2: Cerrar
        self.btn_cerrar = Button(
            self.actions_card,
            text="❌  APAGAR SISTEMA",
            font=("Helvetica", 11, "bold"),
            bg=self.accent_red,
            fg="white",
            activebackground="#DC2626",
            activeforeground="white",
            relief="flat",
            bd=0,
            cursor="hand2",
            padx=15,
            pady=12,
            command=self.on_closing
        )
        self.btn_cerrar.pack(fill="x", padx=20, pady=(5, 20))
        self.btn_cerrar.bind("<Enter>", lambda e: self.btn_cerrar.configure(bg="#DC2626"))
        self.btn_cerrar.bind("<Leave>", lambda e: self.btn_cerrar.configure(bg=self.accent_red))

        # Activar el bucle de cámara
        self.update_camera()

        # Teclas de control rápido
        self.bind("<Escape>", self.exit_fullscreen)

    def update_camera(self):
        if self.camera_active:
            ret, frame = self.cap.read()
            if ret:
                # 1. Convertir frame original a RGB
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # 2. Ejecutar procesamiento optimizado (1/4 tamaño y dibujo de bordes)
                frame_processed = self.process_frame(frame_rgb)
                
                # 3. Redimensionar para mostrarlo GRANDE y ESPECTACULAR en la pantalla (800x600)
                frame_large = cv2.resize(frame_processed, (800, 600), interpolation=cv2.INTER_AREA)
                
                img = Image.fromarray(frame_large)
                img_tk = ImageTk.PhotoImage(image=img)
                self.camera_label.img_tk = img_tk
                self.camera_label.configure(image=img_tk)
                
            self.after(10, self.update_camera)

    def process_frame(self, frame_rgb):
        """Procesa y dibuja recuadros inteligentes sobre el frame de video original."""
        # Reducir imagen a 1/4 para velocidad extrema de procesamiento en CPU
        small_frame = cv2.resize(frame_rgb, (0, 0), fx=0.25, fy=0.25)

        if self.process_this_frame:
            self.face_locations = face_recognition.face_locations(small_frame)
            face_encodings = face_recognition.face_encodings(small_frame, self.face_locations)

            self.face_names = []
            if len(face_encodings) == 0:
                # Si no hay rostros, restaurar el banner y la imagen por defecto
                self.text_label.config(text="SISTEMA ACTIVO\nEsperando Rostro...", fg=self.text_muted, bg="#0F172A")
                self.image_label.configure(image=self.db_placeholder)
            else:
                for face_encoding in face_encodings:
                    matches = face_recognition.compare_faces(self.known_face_encodings, face_encoding)
                    name = "Unknown"
                    
                    if True in matches:
                        first_match_index = matches.index(True)
                        name = self.known_face_names[first_match_index]
                        
                        # Actualizar Banner de Estado en Verde (Permitido)
                        self.text_label.config(
                            text=f"ACCESO AUTORIZADO\n{name.upper()}", 
                            fg="#FFFFFF", 
                            bg=self.accent_green
                        )
                        self.mostrar_imagen_persona(name)
                    else:
                        # Actualizar Banner de Estado en Rojo (Alerta)
                        self.text_label.config(
                            text="ALERTA: INTRUSO\nRostro Desconocido", 
                            fg="#FFFFFF", 
                            bg=self.accent_red
                        )
                        self.image_label.configure(image=self.db_placeholder)
                    
                    self.face_names.append(name)
        
        self.process_this_frame = not self.process_this_frame

        # Dibujar rectángulos en el frame de alta definición
        for (top, right, bottom, left), name in zip(self.face_locations, self.face_names):
            top *= 4
            right *= 4
            bottom *= 4
            left *= 4

            # Elegir color (Verde para conocidos, Rojo para intrusos)
            # Nota: Los colores de OpenCV para dibujo son RGB ya que convertimos el frame
            color_rgb = (16, 185, 129) if name != "Unknown" else (239, 68, 68)

            # Dibujar un recuadro de esquina moderno (futurista) en lugar de una caja cerrada clásica
            thickness = 2
            length = 25
            
            # Caja de fondo semitransparente o líneas en las esquinas
            cv2.line(frame_rgb, (left, top), (left + length, top), color_rgb, thickness + 1)
            cv2.line(frame_rgb, (left, top), (left, top + length), color_rgb, thickness + 1)
            
            cv2.line(frame_rgb, (right, top), (right - length, top), color_rgb, thickness + 1)
            cv2.line(frame_rgb, (right, top), (right, top + length), color_rgb, thickness + 1)
            
            cv2.line(frame_rgb, (left, bottom), (left + length, bottom), color_rgb, thickness + 1)
            cv2.line(frame_rgb, (left, bottom), (left, bottom - length), color_rgb, thickness + 1)
            
            cv2.line(frame_rgb, (right, bottom), (right - length, bottom), color_rgb, thickness + 1)
            cv2.line(frame_rgb, (right, bottom), (right, bottom - length), color_rgb, thickness + 1)

            # Escribir la etiqueta de estado
            tag = "AUTORIZADO" if name != "Unknown" else "INTRUSO"
            font = cv2.FONT_HERSHEY_SIMPLEX
            # Fondo para el texto
            cv2.rectangle(frame_rgb, (left, bottom + 5), (right, bottom + 30), color_rgb, cv2.FILLED)
            cv2.putText(frame_rgb, f"{name.upper()} ({tag})", (left + 6, bottom + 24), font, 0.5, (255, 255, 255), 1, cv2.LINE_AA)

        return frame_rgb

    def mostrar_imagen_persona(self, name):
        folder_path = "personas"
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
                image = image.resize((350, 250), Image.LANCZOS)
                img_tk = ImageTk.PhotoImage(image)
                self.image_label.img_tk = img_tk
                self.image_label.configure(image=img_tk)
            except Exception as e:
                print(f"Error al mostrar imagen de {name}: {e}")

    def on_closing(self):
        self.camera_active = False
        self.cap.release()
        self.destroy()

    def exit_fullscreen(self, event=None):
        self.attributes('-fullscreen', False)

    def cargar_imagen(self):
        carpeta_personas = "personas"
        if not os.path.exists(carpeta_personas):
            os.makedirs(carpeta_personas)

        ruta_imagen = filedialog.askopenfilename(
            initialdir=carpeta_personas,
            filetypes=[("Archivos de imagen", "*.jpg *.jpeg *.png *.bmp")]
        )
        if ruta_imagen:
            nuevo_nombre = simpledialog.askstring("Registrar Rostro", "Ingresa el nombre de la persona (sin extensión):")
            if nuevo_nombre:
                extension = os.path.splitext(ruta_imagen)[1]
                destino = os.path.join(carpeta_personas, nuevo_nombre + extension)
                try:
                    # Si el archivo origen ya está en la carpeta destino, mover/renombrar
                    if os.path.dirname(ruta_imagen) == os.path.abspath(carpeta_personas):
                        os.rename(ruta_imagen, destino)
                    else:
                        # Si es externo, copiarlo
                        img = Image.open(ruta_imagen)
                        img.save(destino)
                    
                    self.known_face_names = []
                    self.known_face_encodings = []
                    self.load_faces_from_folder(carpeta_personas)
                    print(f"Rostro '{nuevo_nombre}' agregado a base biométrica.")
                except Exception as e:
                    print(f"Error al registrar imagen: {e}")

if __name__ == "__main__":
    app = SecuritySystemUI()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
