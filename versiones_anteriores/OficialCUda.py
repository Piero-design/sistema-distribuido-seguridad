import tkinter as tk
from tkinter import Label, Button, filedialog, simpledialog
from PIL import Image, ImageTk
import os
import cv2
import numpy as np
import face_recognition

class SecuritySystemUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Sistema de Seguridad")
        self.attributes('-fullscreen', True)
        self.configure(bg="white")
        self.camera_active = True
        self.cap = cv2.VideoCapture(0)

        # Inicializar listas para rostros conocidos
        self.known_face_names = []
        self.known_face_encodings = []

        # Cargar rostros desde la carpeta 'personas'
        self.load_faces_from_folder("personas")

        self.create_widgets()

    def load_faces_from_folder(self, folder_path):
        """Carga imágenes y codificaciones faciales desde una carpeta."""
        if not os.path.exists(folder_path):
            os.makedirs(folder_path)

        for file_name in os.listdir(folder_path):
            file_path = os.path.join(folder_path, file_name)
            if os.path.isfile(file_path) and file_name.lower().endswith(('.jpg', '.jpeg', '.png')):
                # Extraer el nombre sin la extensión para usarlo como etiqueta
                name = os.path.splitext(file_name)[0]
                image = face_recognition.load_image_file(file_path)
                encodings = face_recognition.face_encodings(image)

                if len(encodings) > 0:
                    self.known_face_names.append(name)
                    self.known_face_encodings.append(encodings[0])
                    print(f"Rostro cargado: {name}")

    def create_widgets(self):
        self.canvas = tk.Canvas(self, bg="white", width=1920, height=1080)
        self.canvas.grid(row=0, column=0, columnspan=4, rowspan=3, padx=0, pady=0, sticky="nsew")

        self.load_logo_image("recursos/image.png")

        title_label = Label(self, text="Sistema de Seguridad", bg="white", font=("Arial", 30, "bold"))
        title_label.grid(row=0, column=1, columnspan=3, padx=300, pady=10, sticky="nsew")

        self.camera_label = Label(self, bg="white", relief="solid", width=400, height=400)
        self.camera_label.grid(row=1, column=1, padx=40, pady=40)

        button1 = Button(self, text="Ingresar Imagen", width=15, bg="#4CAF50", fg="white", font=("Arial", 12, "bold"), relief="flat", command=self.cargar_imagen)
        button1.grid(row=1, column=2, padx=10, pady=5)

        button2 = Button(self, text="Cerrar", width=15, bg="#f44336", fg="white", font=("Arial", 12, "bold"), relief="flat", command=self.on_closing)
        button2.grid(row=2, column=2, padx=10, pady=5)

            # Imagen
        self.image_label = Label(self, text="Imagen", bg="white", relief="solid", width=50, height=25)
        self.image_label.grid(row=1, column=3, rowspan=2, padx=10, pady=10)

        # Texto
        self.text_label = Label(self, text="Texto", bg="white", relief="solid", width=30, height=2)
        self.text_label.grid(row=2, column=3, columnspan=2, padx=10, pady=10)

        self.update_camera()

        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=5)
        self.grid_rowconfigure(2, weight=1)
        self.grid_columnconfigure(1, weight=2)
        self.grid_columnconfigure(2, weight=2)
        self.grid_columnconfigure(3, weight=2)

    def load_logo_image(self, path):
        if os.path.exists(path):
            img = Image.open(path)
            img = img.resize((80, 90), Image.LANCZOS)
            img_tk = ImageTk.PhotoImage(img)
            self.logo_img_tk = img_tk
            self.canvas.create_image(100, 50, image=img_tk)
        else:
            print("Logo no encontrado")

    def update_camera(self):
        if self.camera_active:
            ret, frame = self.cap.read()
            if ret:
                frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                frame_rgb = self.process_frame(frame_rgb)
                img = Image.fromarray(frame_rgb)
                img_tk = ImageTk.PhotoImage(image=img)
                self.camera_label.img_tk = img_tk
                self.camera_label.configure(image=img_tk)
            self.after(10, self.update_camera)

    def process_frame(self, frame):
        face_locations = face_recognition.face_locations(frame)
        face_encodings = face_recognition.face_encodings(frame, face_locations)

        for (top, right, bottom, left), face_encoding in zip(face_locations, face_encodings):
            matches = face_recognition.compare_faces(self.known_face_encodings, face_encoding)
            name = "Unknown"
            if True in matches:
                first_match_index = matches.index(True)
                name = self.known_face_names[first_match_index]

                 # Actualizar texto en la etiqueta de texto
                self.text_label.config(text=f"{name}")

                # Buscar y cargar imagen desde la carpeta 'personas'
                # Buscar y cargar imagen desde la carpeta 'personas'
                folder_path = "personas"
                supported_extensions = ['.jpg', '.jpeg', '.png']
                image_path = None

                # Buscar el archivo con cualquier extensión soportada
                for ext in supported_extensions:
                    file_path = os.path.join(folder_path, f"{name}{ext}")
                    if os.path.exists(file_path):
                        image_path = file_path
                        break

                # Cargar y mostrar la imagen si se encuentra
                if image_path:
                    try:
                        image = Image.open(image_path)
                        image = image.resize((350, 250), Image.LANCZOS)
                        img_tk = ImageTk.PhotoImage(image)
                        self.image_label.img_tk = img_tk
                        self.image_label.config(image=img_tk)
                        self.image_label.config(height=420, width=300)
                    except Exception as e:
                        print(f"Error al cargar la imagen: {e}")
                else:
                    print(f"No se encontró un archivo para: {name}")



        return frame

    def on_closing(self):
        """Cerrar la cámara al salir."""
        self.camera_active = False
        self.cap.release()
        self.destroy()


    def exit_fullscreen(self, event=None):
        """Salir del modo pantalla completa."""
        self.attributes('-fullscreen', False)  # Desactiva la pantalla completa


    def cargar_imagen(self):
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

                self.known_face_names = []  # Limpiar listas actuales
                self.known_face_encodings = []
                print("Lista de rostros conocida actualizada.")
                self.load_faces_from_folder(carpeta_personas)


if __name__ == "__main__":
    app = SecuritySystemUI()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.bind("<Escape>", app.exit_fullscreen)
    app.mainloop()
