import os
import subprocess
import wave
from pathlib import Path
import imageio_ffmpeg
from openai import OpenAI
from app.services.budget import timeout

class AudioAnalyzer:
    def extract_audio(self, video_path: Path, wav_path: Path):
        try:
            subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-nostdin", "-y", "-i", str(video_path), "-t", "181", "-vn", "-threads", "1", "-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le", str(wav_path)], capture_output=True, timeout=timeout(60), check=True)
        except subprocess.TimeoutExpired:
            raise TimeoutError("Извлечение аудио не уложилось в доступное время. Используйте короткое видео.") from None
        except (subprocess.SubprocessError, OSError):
            raise ValueError("Не удалось извлечь аудио из видео.") from None
        with wave.open(str(wav_path), "rb") as audio:
            duration = audio.getnframes() / audio.getframerate()
        if duration > 180:
            raise ValueError("Для этой простой версии используйте запись с аудио не длиннее 3 минут. Файл не был отправлен в OpenAI.")

    def transcribe(self, wav_path: Path) -> str:
        client = OpenAI(api_key=os.environ["OPENAI_API_KEY"], timeout=timeout(), max_retries=0)
        with wav_path.open("rb") as audio:
            result = client.audio.transcriptions.create(model=os.getenv("OPENAI_TRANSCRIPTION_MODEL", "whisper-1"), file=audio, response_format="json")
        text = (result.text or "").strip()
        if not text:
            raise ValueError("В аудио не распознана речь.")
        return text
