# YouTube Video Summarizer Telegram Bot

## Descripción

Este es un bot de Telegram que resume videos de YouTube. Simplemente envía un enlace de YouTube al bot y este te devolverá un resumen del contenido del video, tanto en formato de texto como de audio.

## Características

- **Resumen de Videos:** Proporciona resúmenes concisos de videos de YouTube.
- **Transcripción Automática:** Si el video no tiene subtítulos en español, el bot descarga el audio y lo transcribe automáticamente usando el modelo Whisper de OpenAI.
- **Resumen con IA:** Utiliza un modelo de lenguaje grande (LLM) a través de Ollama (específicamente `gemma:2b`) para generar un resumen de alta calidad a partir de la transcripción.
- **Salida de Audio:** Convierte el resumen de texto a voz y lo envía como un archivo de audio MP3.
- **Manejo de Errores y Cancelación:** El bot es robusto, maneja errores y puede ser detenido en cualquier momento con `Ctrl+C` sin dejar procesos en segundo plano.

## Cómo Funciona

1.  El usuario envía un enlace de YouTube al bot de Telegram.
2.  El bot intenta descargar los subtítulos en español del video.
3.  Si los subtítulos no están disponibles, descarga el audio del video y usa Whisper para transcribirlo.
4.  El texto de la transcripción se envía a un servidor local de Ollama para ser resumido por el modelo `gemma:2b`.
5.  El resumen en texto se envía al usuario.
6.  El mismo resumen se convierte en un archivo de audio usando gTTS (Google Text-to-Speech).
7.  El archivo de audio se envía al usuario.
8.  Todos los archivos temporales (subtítulos, audio, etc.) se eliminan.

## Requisitos

- Python 3.7+
- Un token de bot de Telegram.
- Una instancia de [Ollama](https://ollama.ai/) corriendo localmente.
- El modelo `gemma:2b` de Ollama. Puedes obtenerlo con `ollama pull gemma:2b`.
- Las dependencias de Python listadas en `requirements.txt`.

## Instalación y Configuración

1.  **Clona el repositorio:**
    ```bash
    git clone <URL_DEL_REPOSITORIO>
    cd <NOMBRE_DEL_DIRECTORIO>
    ```

2.  **Instala las dependencias:**
    ```bash
    pip install -r requirements.txt
    ```

3.  **Configura tus variables de entorno:**
    - Crea un archivo llamado `.env` en la raíz del proyecto.
    - Añade tu token de bot de Telegram al archivo `.env` de la siguiente manera:
      ```
      TELEGRAM_TOKEN="TU_TOKEN_DE_TELEGRAM_AQUI"
      ```

4.  **Asegúrate de que Ollama esté corriendo:**
    - Inicia tu servidor local de Ollama.
    - Descarga el modelo necesario si aún no lo has hecho:
      ```bash
      ollama pull gemma:2b
      ```

5.  **Ejecuta el bot:**
    ```bash
    python bot.py
    ```

## Uso

1.  Abre Telegram y busca tu bot.
2.  Envía el comando `/start` para iniciar la conversación.
3.  Envía cualquier enlace de un video de YouTube.
4.  Espera a que el bot procese el video y te envíe el resumen en texto y audio.
