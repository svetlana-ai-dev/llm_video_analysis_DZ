from contextlib import closing
import ipaddress
import socket
from urllib.parse import urlparse, parse_qs
from pathlib import Path
import httpx
from app.services.budget import timeout


def validate_url(url: str):
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Нужна публичная HTTP(S)-ссылка на видео.")
    try:
        addresses = socket.getaddrinfo(parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80))
    except (OSError, ValueError):
        raise ValueError("Не удалось найти сервер по ссылке.") from None
    if not addresses or any(not ipaddress.ip_address(a[4][0]).is_global for a in addresses):
        raise ValueError("Ссылка должна вести на публичный облачный сервер.")


def get_public(client, url: str):
    for _ in range(6):
        timeout()
        validate_url(url)
        request = client.build_request("GET", url)
        response = client.send(request, stream=True)
        if response.is_redirect:
            location = response.headers.get("location")
            next_url = str(response.url.join(location)) if location else None
            response.close()
            if not next_url:
                raise ValueError("Некорректное перенаправление.")
            url = next_url
            continue
        try:
            response.raise_for_status()
        except Exception:
            response.close()
            raise
        return response
    raise ValueError("Слишком много перенаправлений.")


def download_video(url: str, destination: Path):
    limit = 50 * 1024 * 1024
    with httpx.Client(timeout=timeout(45), follow_redirects=False, trust_env=False) as client:
        host = urlparse(url).hostname or ""
        if host in {"disk.yandex.ru", "disk.yandex.com", "yadi.sk"}:
            endpoint = str(httpx.URL("https://cloud-api.yandex.net/v1/disk/public/resources/download", params={"public_key": url}))
            with closing(get_public(client, endpoint)) as response:
                response.read()
                url = response.json()["href"]
        elif host in {"drive.google.com", "www.drive.google.com"}:
            parsed = urlparse(url)
            parts = parsed.path.split("/")
            file_id = parts[3] if len(parts) > 3 and parts[1:3] == ["file", "d"] else parse_qs(parsed.query).get("id", [None])[0]
            if not file_id:
                raise ValueError("В ссылке Google Drive не найден файл.")
            url = str(httpx.URL("https://drive.google.com/uc", params={"export": "download", "id": file_id}))
        with closing(get_public(client, url)) as response:
            if "text/html" in response.headers.get("content-type", "").lower():
                raise ValueError("Облако вернуло страницу вместо файла. Откройте доступ по ссылке или укажите прямую ссылку на скачивание.")
            if int(response.headers.get("content-length", "0")) > limit:
                raise ValueError("Файл превышает лимит 50 МБ для демо.")
            size = 0
            with destination.open("wb") as target:
                for chunk in response.iter_bytes(1024 * 1024):
                    timeout()
                    size += len(chunk)
                    if size > limit:
                        raise ValueError(f"Видео превышает лимит {limit // 1024 // 1024} МБ.")
                    target.write(chunk)
            if not size:
                raise ValueError("Получен пустой файл.")
