import telegram
import os
import requests
import json
import re
import whisper
import asyncio
import httpx
from gtts import gTTS
from moviepy.editor import *
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# Cargar variables de entorno desde el archivo .env
load_dotenv()

TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
OLLAMA_API_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "gemma:2b"

# Cargar el modelo de Whisper al inicio
print("Cargando modelo de Whisper...")
WHISPER_MODEL = whisper.load_model("base")
print("Modelo de Whisper cargado.")

SUMMARIZER_PROMPT = '''
Eres un experto en resumir videos de YouTube. Tu tarea es generar un resumen claro, conciso y fácil de entender a partir de la transcripción de un video.

**Instrucciones:**

1.  **Título del Video:** El resumen debe comenzar con el título del video.
2.  **Puntos Clave:** Identifica y enumera los 3-5 puntos más importantes del video.
3.  **Desarrollo:** Para cada punto clave, escribe un párrafo corto que lo desarrolle, basándote únicamente en la transcripción.
4.  **Conclusión:** Termina con un párrafo corto que resuma la conclusión o el mensaje principal del video.
5.  **Tono:** El tono del resumen debe ser objetivo, informativo y fácil de seguir.
6.  **Formato:** Utiliza negritas para el título y los puntos clave.
7.  **Idioma:** Tu respuesta debe ser en español. Si el video en un idioma que no sea español, debes traducirlo, tarea que no te supondrá ningún problema teniendo en cuenta que además de buen sintetizador de información, eres experto traductor a español.
8.  **Libros:** Si en el video se recomienda o menciona algún libro, quiero que lo indiques en el resumen, indicando título y autor, especificando cuáles se recomiendan y cuáles simplemente se mencionan.
9.  **Fuentes:** Para terminar, quiero que se listen las fuentes de información empleadas en el video si se mencionan.

**No inventes información, básate estrictamente en la transcripción proporcionada.**

A continuación te pasaré la transcripción del video a resumir.
'''

async def get_deepseek_response(user_prompt: str, system_prompt: str) -> str:
    '''
    Se conecta a la API de Ollama para obtener una respuesta del modelo de forma síncrona (sin streaming).
    '''
    try:
        async with httpx.AsyncClient(timeout=900.0) as client:
            payload = {
                "model": MODEL_NAME,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                "stream": False  # Desactivamos el streaming
            }
            response = await client.post(OLLAMA_API_URL, json=payload)
            response.raise_for_status()  # Esto lanzará un error para respuestas 4xx o 5xx

            # Decodificar la respuesta JSON completa
            data = response.json()
            
            # Extraer el contenido de la respuesta
            return data['message']['content']

    except httpx.HTTPStatusError as e:
        # Captura errores HTTP específicos (como 500, 404, etc.)
        print(f"Error HTTP al contactar con Ollama: {e.response.status_code} - {e.response.text}")
        return f"Error del servidor de resumen ({e.response.status_code}). Por favor, inténtalo de nuevo más tarde."
    except httpx.RequestError as e:
        print(f"Error de conexión al contactar con Ollama: {e}")
        return "Error de conexión con el servicio de resumen. Por favor, inténtalo de nuevo más tarde."
    except (json.JSONDecodeError, KeyError) as e:
        print(f"Error al procesar la respuesta de Ollama: {e}")
        return "Error al procesar la respuesta del servicio de resumen."
    except asyncio.CancelledError:
        print("Ollama request cancelled by user.")
        raise


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    '''Envía un mensaje de bienvenida cuando se ejecuta el comando /start.'''
    await update.message.reply_text(
        "Hola! Soy un bot que resume videos de YouTube. Envíame un enlace de YouTube y te daré un resumen del video."
    )

async def send_long_message(update: Update, text: str):
    '''Divide un mensaje largo en trozos y los envía por separado.'''
    MAX_LENGTH = 4096
    for i in range(0, len(text), MAX_LENGTH):
        await update.message.reply_text(text[i:i + MAX_LENGTH])

import yt_dlp

async def handle_youtube_link(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    '''Maneja los enlaces de YouTube.'''
    url = update.message.text
    print(f"Procesando URL: {url}")
    await update.message.reply_text("He recibido tu enlace de YouTube. Dame un momento para procesarlo.")

    try:
        # Extraer info del video sin descargar nada aun
        ydl_opts_info = {'quiet': True, 'no_warnings': True}
        with yt_dlp.YoutubeDL(ydl_opts_info) as ydl:
            info_dict = ydl.extract_info(url, download=False)
            video_id = info_dict.get("id", None)
            video_title = info_dict.get('title', None)
            
        # Intentar descargar subtitulos
        transcription = None
        subtitle_path = f"{video_id}.es.vtt"
        
        ydl_opts_subs = {
            'writeautomaticsub': True,
            'subtitleslangs': ['es'],
            'skip_download': True,
            'outtmpl': f'{video_id}',
        }

        def download_subs_sync(url, opts):
            with yt_dlp.YoutubeDL(opts) as ydl:
                ydl.extract_info(url, download=True)

        await asyncio.to_thread(download_subs_sync, url, ydl_opts_subs)

        if os.path.exists(subtitle_path):
            await update.message.reply_text("He encontrado subtítulos, los usaré para el resumen.")
            with open(subtitle_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # Limpiar el contenido de etiquetas VTT y otras basuras
            cleaned_content = re.sub(r'<.*?>', '', content)
            cleaned_content = re.sub(r'WEBVTT', '', cleaned_content)
            cleaned_content = re.sub(r'Kind: captions', '', cleaned_content)
            cleaned_content = re.sub(r'Language: es', '', cleaned_content)
            cleaned_content = re.sub(r'\d{2}:\d{2}:\d{2}\.\d{3} --> \d{2}:\d{2}:\d{2}\.\d{3}.*', '', cleaned_content)
            cleaned_content = re.sub(r'\[.*?\]', '', cleaned_content)
            cleaned_content = re.sub(r'^\d+$', '', cleaned_content, flags=re.MULTILINE)
            
            lines = cleaned_content.strip().splitlines()
            text_lines = [line.strip() for line in lines if line.strip()]
            
            if not text_lines:
                transcription = ""
            else:
                unique_lines = [text_lines[0]]
                for i in range(1, len(text_lines)):
                    if unique_lines[-1] in text_lines[i]:
                        unique_lines[-1] = text_lines[i]
                    elif text_lines[i] in unique_lines[-1]:
                        pass
                    else:
                        unique_lines.append(text_lines[i])
                transcription = " ".join(unique_lines)
            os.remove(subtitle_path)
            print("Transcripción a partir de subtítulos completada.")

        # Si no hay subtitulos, transcribir audio
        if not transcription:
            await update.message.reply_text("No he encontrado subtítulos en español. Transcribiré el audio (esto puede tardar).")
            ydl_opts_audio = {
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
                'outtmpl': f'{video_id}.%(ext)s',
            }
            audio_file = f"{video_id}.mp3"
            
            def download_audio_sync(url, opts):
                with yt_dlp.YoutubeDL(opts) as ydl:
                    ydl.download([url])
            
            await asyncio.to_thread(download_audio_sync, url, ydl_opts_audio)
            
            print(f"Audio descargado y convertido a: {audio_file}")
            
            print("Transcribiendo...")
            result = await asyncio.to_thread(WHISPER_MODEL.transcribe, audio_file)
            transcription = result["text"]
            os.remove(audio_file)
            print("Transcripción a partir de audio completada.")

        print("\n\n--- INICIO DE LA TRANSCRIPCIÓN ---")
        print(transcription)
        print("--- FIN DE LA TRANSCRIPCIÓN ---\\n\n")

        # Resumir texto
        await update.message.reply_text("Estoy resumiendo el texto...")
        print("Generando resumen...")
        summary = await get_deepseek_response(f"Título del video: {video_title}\n\nTranscripción:\n{transcription}", system_prompt=SUMMARIZER_PROMPT)
        print("Resumen generado.")
        
        # Enviar resumen
        await send_long_message(update, f"Resumen del video:\n\n{summary}")
        
        # Convertir a audio y enviar
        await update.message.reply_text("Estoy convirtiendo el resumen a audio...")
        print("Generando audio del resumen...")
        tts = gTTS(summary, lang='es')
        summary_audio_file = "summary.mp3"
        await asyncio.to_thread(tts.save, summary_audio_file)
        print("Audio del resumen guardado.")
        await update.message.reply_audio(audio=open(summary_audio_file, 'rb'))
        
        # Limpiar archivos
        print("Limpiando archivos temporales...")
        os.remove(summary_audio_file)
        print("Limpieza completada.")

    except asyncio.CancelledError:
        print("Operación cancelada por el usuario.")
        await update.message.reply_text("La operación ha sido cancelada.")
    except Exception as e:
        print(f"Error detallado al procesar el video de YouTube: {e}")
        await update.message.reply_text("Lo siento, ha ocurrido un error al procesar el video. Asegúrate de que el enlace es correcto y que no es un video privado o restringido por edad. Revisa la consola para más detalles.")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    '''Maneja los mensajes de texto de los usuarios.'''
    user_message = update.message.text
    
    # Verificar si es un enlace de YouTube
    youtube_regex = (
        r'(https?://)?(www.)?'
        '(youtube|youtu|youtube-nocookie).(com|be)/'
        '(watch\?v=|embed/|v/|.+\?v=)?([^&=%\?]{11})')
    
    if re.match(youtube_regex, user_message):
        await handle_youtube_link(update, context)
    else:
        await update.message.reply_text(
            "Por favor, envíame un enlace de YouTube para que pueda procesarlo. "
            "No respondo a otros mensajes."
        )


async def shutdown_handler(application: Application):
    '''Envía un mensaje cuando el bot se apaga.'''
    ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID")
    if ADMIN_CHAT_ID:
        try:
            chat_id = int(ADMIN_CHAT_ID)
            await application.bot.send_message(chat_id=chat_id, text="Bot detenido. ¡Adiós!")
            print("Mensaje de apagado enviado al administrador.")
        except (ValueError, TypeError):
            print("ADMIN_CHAT_ID no es un número válido. No se enviará mensaje de apagado.")
        except Exception as e:
            print(f"No se pudo enviar el mensaje de apagado: {e}")

def main() -> None:
    '''Inicia el bot de Telegram.'''
    if not TELEGRAM_TOKEN:
        print("Error: No se ha encontrado el TELEGRAM_TOKEN. Asegúrate de que tu archivo .env está configurado.")
        return

    print("Iniciando bot...")

    # Usamos post_shutdown, que es el nombre correcto del método
    application = Application.builder().token(TELEGRAM_TOKEN).post_shutdown(shutdown_handler).build()

    # Registrar handlers
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))

    # Iniciar el bot
    application.run_polling()

if __name__ == "__main__":
    main()
