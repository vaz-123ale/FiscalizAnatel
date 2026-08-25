"""Captura documental pública opcional, específica e desativada por padrão."""

from __future__ import annotations

import hashlib
import re
from datetime import UTC, datetime

import requests

from fiscalizanatel.citizen.validation import validate_url


class PublicCaptureDisabled(RuntimeError):
    pass


class PublicCapture:
    def __init__(self, *, enabled: bool = False, timeout: float = 15) -> None:
        self.enabled, self.timeout = enabled, timeout

    def capture(self, url: str) -> dict:
        safe = validate_url(url)
        if not self.enabled:
            raise PublicCaptureDisabled(
                "Captura pública desativada; exige autorização para URL específica."
            )
        response = requests.get(
            safe.value,
            timeout=self.timeout,
            allow_redirects=False,
            headers={"User-Agent": "FiscalizAnatel/0.1 public-evidence"},
        )
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "")
        if "text/html" not in content_type and "text/plain" not in content_type:
            raise ValueError("Content-Type não permitido para captura mínima")
        text = re.sub(r"<[^>]+>", " ", response.text)
        excerpt = " ".join(text.split())[:500]
        title = re.search(r"<title[^>]*>(.*?)</title>", response.text, re.I | re.S)
        return {
            "url": safe.value,
            "captured_at": datetime.now(UTC).isoformat(),
            "title": " ".join(title.group(1).split())[:160] if title else None,
            "sha256": hashlib.sha256(response.content).hexdigest(),
            "excerpt": excerpt,
            "status_http": response.status_code,
            "content_type": content_type,
            "collector_version": "public-capture-1.0.0",
            "limitations": "Trecho mínimo; não comprova oferta vigente, cobertura ou identidade.",
        }
