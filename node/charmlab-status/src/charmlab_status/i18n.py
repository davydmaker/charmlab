"""Texts shown on the display and the panel and sent in alerts, in English and Brazilian Portuguese."""

from __future__ import annotations

TEXTS: dict[str, dict[str, str]] = {
    "ssd": {"en": "SSD disconnected", "pt-BR": "SSD desconectado"},
    "docker": {"en": "Docker stopped", "pt-BR": "Docker parado"},
    "temp": {"en": "Temperature {value} °C", "pt-BR": "Temperatura {value} °C"},
    "disk": {"en": "{disk} {value}%", "pt-BR": "{disk} {value}%"},
    "service": {"en": "{name} down", "pt-BR": "{name} fora do ar"},
    "tunnel": {"en": "Tunnel down", "pt-BR": "Túnel fora do ar"},
    "backup": {"en": "Backup late", "pt-BR": "Backup atrasado"},
    "internet": {"en": "No internet", "pt-BR": "Sem internet"},
    "starting": {"en": "Starting", "pt-BR": "Iniciando"},
    "since": {"en": "{host}: {text} since {time}", "pt-BR": "{host}: {text} desde {time}"},
    "still": {"en": "{host}: {text}, still going after {duration}", "pt-BR": "{host}: {text}, continua depois de {duration}"},
    "resolved": {"en": "{host}: {text} resolved after {duration}", "pt-BR": "{host}: {text} resolvido depois de {duration}"},
    "resolved_title": {"en": "Resolved: {text}", "pt-BR": "Resolvido: {text}"},
    "offline_title": {"en": "{count} alerts while offline", "pt-BR": "{count} alertas sem internet"},
    "all_good": {"en": "All good", "pt-BR": "Tudo certo"},
}


def t(key: str, language: str, **values: object) -> str:
    entry = TEXTS[key]
    return entry.get(language, entry["en"]).format(**values)


def duration(seconds: float) -> str:
    """Short duration: 45 s, 12 min, 1 h 12 min, 2 d 3 h."""
    s = int(max(0, seconds))
    if s < 60:
        return f"{s} s"
    m = s // 60
    if m < 60:
        return f"{m} min"
    h, m = divmod(m, 60)
    if h < 24:
        return f"{h} h {m} min" if m else f"{h} h"
    d, h = divmod(h, 24)
    return f"{d} d {h} h" if h else f"{d} d"
