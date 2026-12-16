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
    "since": {"en": "{host}, since {time}", "pt-BR": "{host}, desde {time}"},
    "still": {"en": "{host}, still going after {duration}", "pt-BR": "{host}, continua depois de {duration}"},
    "resolved": {"en": "{host}, after {duration}", "pt-BR": "{host}, depois de {duration}"},
    "resolved_title": {"en": "Resolved: {text}", "pt-BR": "Resolvido: {text}"},
    "field_node": {"en": "Node", "pt-BR": "Nó"},
    "field_since": {"en": "Since", "pt-BR": "Desde"},
    "field_duration": {"en": "Duration", "pt-BR": "Duração"},
    "field_temperature": {"en": "Temperature", "pt-BR": "Temperatura"},
    "offline_title": {"en": "{count} alerts while offline", "pt-BR": "{count} alertas sem internet"},
    "all_good": {"en": "All good", "pt-BR": "Tudo certo"},
}


# What to do about a problem, by the first part of its id; goes in the alert, not on the displays
HINTS: dict[str, dict[str, str]] = {
    "ssd": {
        "en": "Docker is down with it. Check the cable of the SSD, then reboot the node.",
        "pt-BR": "O Docker parou junto. Confira o cabo do SSD e reinicie o nó.",
    },
    "docker": {
        "en": "Every service is down. Try: `sudo systemctl restart docker`",
        "pt-BR": "Todos os serviços pararam. Tente: `sudo systemctl restart docker`",
    },
    "temp": {"en": "Check the fans and the air around the rack.", "pt-BR": "Confira as ventoinhas e o ar em volta do rack."},
    "disk": {"en": "Free some space before it fills up.", "pt-BR": "Libere espaço antes que encha."},
    "service": {"en": "Check its log on the node.", "pt-BR": "Veja o log dele no nó."},
    "tunnel": {
        "en": "Public addresses are unreachable. Try: `sudo systemctl restart cloudflared`",
        "pt-BR": "Os endereços públicos estão fora do ar. Tente: `sudo systemctl restart cloudflared`",
    },
    "backup": {"en": "See why with: `journalctl -u charmlab-backup`", "pt-BR": "Veja o motivo com: `journalctl -u charmlab-backup`"},
}


def hint(problem_id: str, language: str) -> str:
    entry = HINTS.get(problem_id.split(":")[0].split("-")[0], {})
    return entry.get(language, entry.get("en", ""))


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
