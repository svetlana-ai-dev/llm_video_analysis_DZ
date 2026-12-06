import wave
from unittest.mock import patch
import httpx
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.models.schemas import MeetingNotes
from app.services.audio_analysis import AudioAnalyzer
from app.services.budget import processing_budget, timeout
from app.services.download import download_video

client = TestClient(app)


def test_real_api_pipeline_contract(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    notes = MeetingNotes(content='Обсудили релиз.', decisions=['Выпустить в пятницу.'])
    with patch('app.api.routes.download_video') as download, patch.object(AudioAnalyzer, 'extract_audio') as extract, patch.object(AudioAnalyzer, 'transcribe', return_value='Текст записи') as transcribe, patch('app.api.routes.summarize', return_value=notes) as summary:
        response = client.post('/api/analyze', json={'url': 'https://example.com/video.mp4'})
    assert response.status_code == 200
    assert response.json()['transcript'] == 'Текст записи'
    assert response.json()['notes']['content'] == notes.content
    assert all(mock.call_count == 1 for mock in [download, extract, transcribe, summary])
    assert 'test-key' not in response.text


def test_missing_key_and_no_server_storage(monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    assert client.post('/api/analyze', json={'url': 'https://example.com/a'}).status_code == 503
    assert client.get('/api/meetings').status_code == 404
    assert client.get('/api/archive').status_code == 404


def test_no_fabricated_result_and_partial_transcript(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    with patch('app.api.routes.download_video', side_effect=ValueError('Ошибка ссылки')):
        assert client.post('/api/analyze', json={'url': 'https://example.com/a'}).status_code == 422
    with patch('app.api.routes.download_video'), patch.object(AudioAnalyzer, 'extract_audio'), patch.object(AudioAnalyzer, 'transcribe', return_value='Полученный текст'), patch('app.api.routes.summarize', side_effect=RuntimeError('secret')):
        response = client.post('/api/analyze', json={'url': 'https://example.com/a'})
    assert response.json()['transcript'] == 'Полученный текст'
    assert response.json()['notes'] is None
    assert 'secret' not in response.text


def test_short_video_limit_does_not_send_truncated_audio(tmp_path):
    wav = tmp_path / 'audio.wav'
    def extract(*args, **kwargs):
        with wave.open(str(wav), 'wb') as audio:
            audio.setparams((1, 2, 10, 0, 'NONE', 'not compressed'))
            audio.writeframes(b'\0\0' * 1810)
    with patch('app.services.audio_analysis.subprocess.run', side_effect=extract):
        with pytest.raises(ValueError, match='3 минут'):
            AudioAnalyzer().extract_audio(tmp_path / 'video', wav)


def test_transcription_is_sdk_call_without_automatic_retries(tmp_path, monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY', 'test-key')
    audio = tmp_path / 'audio.wav'
    audio.write_bytes(b'audio-test-fixture')
    with patch('app.services.audio_analysis.OpenAI') as sdk:
        sdk.return_value.audio.transcriptions.create.return_value.text = 'Настоящий ответ API'
        assert AudioAnalyzer().transcribe(audio) == 'Настоящий ответ API'
        assert sdk.call_args.kwargs['max_retries'] == 0
        assert sdk.return_value.audio.transcriptions.create.call_count == 1


def test_budget_expires_before_next_paid_call():
    with patch('app.services.budget.time.monotonic', side_effect=[100, 341]):
        with processing_budget():
            with pytest.raises(TimeoutError):
                timeout()


def test_video_size_limit_before_body_download(tmp_path):
    transport = httpx.MockTransport(lambda request: httpx.Response(200, headers={'content-length': str(51 * 1024 * 1024)}))
    original = httpx.Client
    with patch('app.services.download.validate_url'), patch('app.services.download.httpx.Client', side_effect=lambda **kwargs: original(transport=transport, **kwargs)):
        with pytest.raises(ValueError, match='50 МБ'):
            download_video('https://example.com/a', tmp_path / 'video')
