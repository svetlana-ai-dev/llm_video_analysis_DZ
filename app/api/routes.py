import os
import tempfile
from pathlib import Path
from fastapi import APIRouter, HTTPException
from openai import APITimeoutError, APIStatusError
import httpx
from app.models.schemas import AnalyzeRequest, AnalysisResponse
from app.services.download import download_video
from app.services.audio_analysis import AudioAnalyzer
from app.services.llm_analysis import summarize
from app.services.budget import processing_budget

router = APIRouter(prefix="/api")

@router.post("/analyze", response_model=AnalysisResponse)
def analyze_video(request: AnalyzeRequest):
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(503, "Добавьте OPENAI_API_KEY в Environment Variables нового проекта Vercel.")
    with processing_budget(), tempfile.TemporaryDirectory(prefix="video_notes_") as directory:
        video = Path(directory) / "video"
        audio = Path(directory) / "audio.wav"
        try:
            download_video(str(request.url), video)
            analyzer = AudioAnalyzer()
            analyzer.extract_audio(video, audio)
            transcript = analyzer.transcribe(audio)
        except APITimeoutError:
            raise HTTPException(504, "OpenAI не успел вернуть транскрипцию в доступное время.") from None
        except APIStatusError as exc:
            raise HTTPException(502, f"OpenAI отклонил транскрибацию (HTTP {exc.status_code}). Проверьте ключ, API-баланс и доступность модели.") from None
        except httpx.TimeoutException:
            raise HTTPException(504, "Истекло время скачивания видео по облачной ссылке.") from None
        except TimeoutError as exc:
            raise HTTPException(504, str(exc)) from None
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from None
        except Exception:
            raise HTTPException(502, "Не удалось скачать видео или распознать речь. Проверьте публичный доступ, ключ OpenAI и его API-баланс.") from None
        result = AnalysisResponse(transcript=transcript)
        try:
            result.notes = summarize(transcript)
        except Exception:
            result.message = "Транскрипция готова, но конспект не получен: ошибка API или истёк бюджет времени."
        return result
