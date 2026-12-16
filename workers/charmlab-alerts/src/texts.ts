import type { Language } from "./monitors";

const TEXTS = {
  down: { en: "{name} unreachable", "pt-BR": "{name} fora do ar" },
  back: { en: "{name} is back", "pt-BR": "{name} voltou" },
  since: { en: "{name}, since {time}", "pt-BR": "{name}, desde {time}" },
  still: { en: "{name}, still going after {duration}", "pt-BR": "{name}, continua depois de {duration}" },
  after: { en: "{name}, after {duration}", "pt-BR": "{name}, depois de {duration}" },
  field_address: { en: "Address", "pt-BR": "Endereço" },
  field_answer: { en: "Answer", "pt-BR": "Resposta" },
  no_answer: { en: "no answer", "pt-BR": "sem resposta" },
  hint_offline: {
    en: "The node is off, frozen or without internet. Check its power and the router.",
    "pt-BR": "O nó está desligado, travado ou sem internet. Confira a energia dele e o roteador.",
  },
  hint_service: {
    en: "The node is online, but its status service does not answer. Try: `sudo systemctl restart charmlab-status`",
    "pt-BR": "O nó está na internet, mas o serviço de status não responde. Tente: `sudo systemctl restart charmlab-status`",
  },
  hint_token: {
    en: "The node may be fine: the health address refused the check. Compare the health token and the path of the tunnel.",
    "pt-BR": "O nó pode estar bem: o endereço de saúde recusou a consulta. Confira o token de saúde e o caminho do túnel.",
  },
  hint_site: {
    en: "It does not open from the internet. Check the server and the DNS.",
    "pt-BR": "Não abre pela internet. Confira o servidor e o DNS.",
  },
  since_at: { en: "since", "pt-BR": "desde" },
  resolved_at: { en: "resolved at", "pt-BR": "resolvido às" },
  lasted: { en: "It lasted", "pt-BR": "Durou" },
  what_happened: { en: "What happened", "pt-BR": "O que aconteceu" },
  alert_sent: { en: "Alert sent", "pt-BR": "Alerta enviado" },
  reminder: { en: "Still going, reminder sent", "pt-BR": "Continua, lembrete enviado" },
  still_going: { en: "still going after {duration}", "pt-BR": "continua depois de {duration}" },
  resolved_after: { en: "resolved after {duration}", "pt-BR": "resolvido depois de {duration}" },
  copy_command: { en: "Copy command", "pt-BR": "Copiar comando" },
} satisfies Record<string, Record<Language, string>>;

export type TextKey = keyof typeof TEXTS;

export function t(key: TextKey, language: Language, values: Record<string, string> = {}): string {
  return TEXTS[key][language].replace(/\{(\w+)\}/g, (all, name: string) => values[name] ?? all);
}

/** Language chosen in the MONITORS secret, English without it. */
export function languageOf(monitors: string | undefined): Language {
  try {
    return monitors && (JSON.parse(monitors) as { language?: unknown }).language === "pt-BR" ? "pt-BR" : "en";
  } catch {
    return "en";
  }
}

/** Short duration, as in charmlab-status: 45 s, 12 min, 1 h 12 min, 2 d 3 h. */
export function duration(ms: number): string {
  const seconds = Math.max(0, Math.round(ms / 1000));
  if (seconds < 60) {
    return `${seconds} s`;
  }
  const minutes = Math.floor(seconds / 60);
  if (minutes < 60) {
    return `${minutes} min`;
  }
  const hours = Math.floor(minutes / 60);
  if (hours < 24) {
    return minutes % 60 ? `${hours} h ${minutes % 60} min` : `${hours} h`;
  }
  return hours % 24 ? `${Math.floor(hours / 24)} d ${hours % 24} h` : `${hours / 24} d`;
}
