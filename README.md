# Sistema Distribuido de Seguridad — Reconocimiento Facial con Alertas Push

Proyecto final de los cursos **Tecnología de Información** y **Sistemas Distribuidos**
Universidad Nacional de San Agustín de Arequipa — 2026

## ¿Qué hace?

Un nodo de cámara de seguridad (edge) que reconoce rostros en tiempo real:

- **Rostro conocido** → muestra "ACCESO AUTORIZADO" con la foto de registro de la persona.
- **Rostro desconocido** → marca "ALERTA: INTRUSO", guarda una captura en `capturas/`,
  registra el evento en `eventos.csv` y **envía una notificación push al celular** con la
  foto del intruso (vía ntfy, mensajería publicación/suscripción sobre HTTP).
- **Monitoreo remoto**: el nodo expone un panel web con video en vivo (MJPEG) y una
  API REST con métricas (`/api/estado`), accesible desde cualquier dispositivo de la red local.

## Ejecución rápida

**macOS:** doble clic en `ejecutar.command` (si no abre: clic derecho → Abrir; o en Terminal: `chmod +x ejecutar.command`).
**Linux:** `./ejecutar.sh`

El script detecta si ya tienes las dependencias; si no, crea un entorno virtual `.venv`
y las instala (la primera vez puede tardar varios minutos por la compilación de `dlib`).

### Instalación manual

```bash
# macOS: si dlib falla al compilar, primero:  brew install cmake
pip3 install -r requirements.txt
python3 sistema_seguridad.py
```

## Recibir las alertas en el celular (2 minutos)

1. Instala la app **ntfy** (App Store / Google Play, gratuita, sin registro).
2. En la app: **+ → Subscribe to topic** → escribe el tópico que está en `config.json`
   (por defecto: `alerta-intruso-unsa-p7v3k9`).
3. Listo. Usa el botón **"PROBAR NOTIFICACIÓN PUSH"** del dashboard para verificar.
   Cuando el sistema detecte un rostro no registrado, llegará la alerta con la foto.

> El tópico funciona como un canal público: cámbialo en `config.json` por un nombre
> propio y difícil de adivinar. Opcionalmente se puede activar **Telegram** en
> `config.json` (bot_token y chat_id).

## Panel de monitoreo remoto

Al iniciar, la consola y el dashboard muestran la URL del nodo, por ejemplo
`http://192.168.1.20:8080`. Ábrela desde el celular u otra PC **en la misma red Wi-Fi**:

- `/` — panel web con video en vivo y contadores de eventos
- `/video` — stream MJPEG puro
- `/api/estado` — API REST (JSON) con las métricas del nodo

## Registrar personas

Opción A: botón **"REGISTRAR NUEVO ROSTRO"** en el dashboard.
Opción B: copiar una foto clara (un solo rostro) a la carpeta `personas/` con el nombre
de la persona como nombre de archivo (ej. `piero.jpeg`). El nombre del archivo es la
etiqueta que muestra el sistema.

## Estructura del proyecto

```
sistema_seguridad.py   Programa principal (dashboard + reconocimiento facial)
notificador.py         Alertas push (ntfy pub/sub + Telegram opcional), pool de hilos
streamer.py            Servidor HTTP de monitoreo (MJPEG + API REST), hilo demonio
registro.py            Bitácora de eventos (eventos.csv) con exclusión mutua
config.json            Configuración (tópico ntfy, puertos, tolerancia, cooldowns)
personas/              Base biométrica (fotos de personas autorizadas)
capturas/              Fotos de intrusos detectados (se crea sola)
eventos.csv            Registro de eventos (se crea solo)
versiones_anteriores/  Versiones previas del código
```

## Configuración (`config.json`)

| Clave | Descripción |
|---|---|
| `ntfy.topico` | Canal push al que se suscribe la app del celular |
| `telegram.*` | Canal alternativo opcional (bot_token, chat_id) |
| `cooldown_notificacion_seg` | Segundos mínimos entre alertas (anti-spam, 30 por defecto) |
| `stream.puerto` | Puerto del panel de monitoreo (8080 por defecto) |
| `tolerancia_reconocimiento` | Umbral de distancia entre encodings (0.6; menor = más estricto) |
| `indice_camara` | Índice de la cámara para OpenCV (0 = integrada) |

## Solución de problemas

- **No abre la cámara**: cierra otras apps que la usen; en macOS autoriza Python en
  Ajustes → Privacidad y Seguridad → Cámara. Prueba `indice_camara: 1`.
- **dlib no instala**: `brew install cmake` (macOS) o `sudo apt install cmake build-essential` (Linux) y reintenta.
- **No llega la notificación**: verifica internet en ambos dispositivos y que el tópico
  de la app sea idéntico al de `config.json`. Usa el botón de prueba del dashboard.
- **Panel remoto no carga**: ambos dispositivos deben estar en la misma red; revisa
  que el puerto 8080 no esté ocupado (cámbialo en `config.json`).
- **Tecla ESC**: sale de pantalla completa.
