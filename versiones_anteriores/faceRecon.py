import tkinter as tk
from tkinter import Label, Button, filedialog, simpledialog
from PIL import Image, ImageTk
import os
import cv2
import numpy as np
import face_recognition
from concurrent.futures import ThreadPoolExecutor

class SecuritySystemUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sistema de Seguridad")
        self.attributes('-fullscreen', True)  # Activa el modo de pantalla completa
        self.configure(bg="white")
        self.camera_active = True  # Bandera para activar/desactivar la cámara
        self.cap = cv2.VideoCapture(0)  # Inicializa la cámara

        # Cargar imágenes conocidas y obtener las codificaciones faciales
        self.known_face_names = ["Obama", "Biden"]  # Ejemplo de nombres de personas conocidas
        self.known_face_images = [cv2.imread("personas/obama.jpg"), cv2.imread("personas/biden.jpg")]  # Cargar imágenes de ejemplo
        self.known_face_encodings = []

        for image in self.known_face_images:
            encodings = face_recognition.face_encodings(image)
            if len(encodings) > 0:
                self.known_face_encodings.append(encodings[0])

        self.create_widgets()

    def create_widgets(self):
        # Usar un Canvas para permitir la superposición
        self.canvas = tk.Canvas(self, bg="white", width=1920, height=1080)
        self.canvas.grid(row=0, column=0, columnspan=4, rowspan=3, padx=0, pady=0, sticky="nsew")

        # Logo (sin borde), superpuesto sobre la cámara
        self.load_logo_image("recursos/image.png")  # Cargar el logo desde la carpeta

        # Título (centrado y grande)
        title_label = Label(self, text="Sistema de Seguridad", bg="white", font=("Arial", 30, "bold"))
        title_label.grid(row=0, column=1, columnspan=3, padx=300, pady=10, sticky="nsew")

        # Cámara activa
        self.camera_label = Label(self, bg="white", relief="solid", width=400, height=400)
        self.camera_label.grid(row=1, column=1, padx=40, pady=40)

        # Botones (diseño más profesional, sin cambiar la ubicación)
        button1 = Button(self, text="Ingresar Imagen", width=15, bg="#4CAF50", fg="white", font=("Arial", 12, "bold"), relief="flat", command=self.cargar_imagen)
        button1.grid(row=1, column=2, padx=10, pady=5)

        # Botón Cerrar con la acción para cerrar la aplicación
        button2 = Button(self, text="Cerrar", width=15, bg="#f44336", fg="white", font=("Arial", 12, "bold"), relief="flat", command=self.on_closing)
        button2.grid(row=2, column=2, padx=10, pady=5)

         # Imagen
        self.image_label = Label(self, text="Imagen", bg="white", relief="solid", width=50, height=25)
        self.image_label.grid(row=1, column=3, rowspan=2, padx=10, pady=10)

        # Texto
        self.text_label = Label(self, text="Texto", bg="white", relief="solid", width=30, height=2)
        self.text_label.grid(row=2, column=3, columnspan=2, padx=10, pady=10)

        # Mostrar la cámara
        self.update_camera()

        # Configurar las filas y columnas para que se expandan y ocupen espacio proporcionalmente
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=5)
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(1, weight=2)
        self.grid_columnconfigure(2, weight=2)
        self.grid_columnconfigure(3, weight=2)

    def load_logo_image(self, path):
        """Carga una imagen y la coloca en el canvas sobre la cámara."""
        if os.path.exists(path):
            img = Image.open(path)  # Abrir la imagen
            img = img.resize((80, 90), Image.LANCZOS)  # Redimensionar (ajustar tamaño al label)
            img_tk = ImageTk.PhotoImage(img)
            self.logo_img_tk = img_tk  # Guardar referencia para evitar que se borre
            # Dibujar la imagen sobre el canvas en una posición específica, delante del título
            self.canvas.create_image(100, 50, image=img_tk)  # Cambia las coordenadas según necesites
        else:
            print("Logo no encontrado")

    def update_camera(self):
        """Actualizar el frame de la cámara con el reconocimiento de rostros."""
        if self.camera_active:
            ret, frame = self.cap.read()
            if ret:
                # Convertir el frame a RGB y usarlo con PIL
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

                # Procesar las caras en el fotograma
                frame_rgb = self.process_frame(frame_rgb)

                # Convertir a imagen PIL para mostrar en la interfaz
                img = Image.fromarray(frame_rgb)
                img_tk = ImageTk.PhotoImage(image=img)

                # Actualizar el label con el frame de la cámara
                self.camera_label.img_tk = img_tk
                self.camera_label.configure(image=img_tk)

            # Llamar a este método nuevamente después de 10 ms
            self.after(10, self.update_camera)

    def process_frame(self, frame):
        """Procesa un fotograma para detectar y reconocer rostros."""
        # Detectar las caras en el fotograma
        face_locations = face_recognition.face_locations(frame)
        face_encodings = face_recognition.face_encodings(frame, face_locations)

        # Comparar las caras con las conocidas
        for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
            matches = face_recognition.compare_faces(self.known_face_encodings, face_encoding)
            name = "Unknown"

            if True in matches:
                first_match_index = matches.index(True)
                name = self.known_face_names[first_match_index]


                    # Actualizar texto en la etiqueta de texto
                self.text_label.config(text=f"Rostro Detectado: {name}")

                # Actualizar imagen en la etiqueta de imagen (opcional)
                rostro_detectado = frame[top:bottom, left:right]
                if rostro_detectado.size > 0:
                    rostro_detectado = cv2.resize(rostro_detectado, (200, 200))  # Ajusta el tamaño
                    img = Image.fromarray(rostro_detectado)
                    img_tk = ImageTk.PhotoImage(image=img)
                    self.image_label.img_tk = img_tk
                    self.image_label.config(image=img_tk)            

        return frame

    def on_closing(self):
        """Cerrar la cámara al salir."""
        self.camera_active = False
        self.cap.release()
        self.destroy()

    def cargar_imagen(self):
        """Función para cargar y renombrar la imagen."""
        carpeta_personas = "personas"
        if not os.path.exists(carpeta_personas):
            os.makedirs(carpeta_personas)

        ruta_imagen = filedialog.askopenfilename(initialdir=carpeta_personas,
                                                 filetypes=[("Archivos de imagen", "*.jpg *.jpeg *.png *.bmp")])
        if ruta_imagen:
            nuevo_nombre = simpledialog.askstring("Renombrar imagen", "Ingresa el nuevo nombre para la imagen (sin extensión):")
            if nuevo_nombre:
                extension = os.path.splitext(ruta_imagen)[1]
                destino = os.path.join(carpeta_personas, nuevo_nombre + extension)
                os.rename(ruta_imagen, destino)

    def exit_fullscreen(self, event=None):
        """Salir del modo pantalla completa."""
        self.attributes('-fullscreen', False)

if __name__ == "__main__":
    app = SecuritySystemUI()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.bind("<Escape>", app.exit_fullscreen)  # Salir de pantalla completa con Escape
    app.mainloop()
