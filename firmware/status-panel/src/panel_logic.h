// Status panel logic without hardware: parses GET /status, decides the LED and the screen, and handles the button.
// main.cpp feeds it the HTTP answers, the button pin and the clock; test/host runs it on a computer.
#pragma once

#include <ArduinoJson.h>
#include <stdint.h>
#include <stdio.h>

#include <string>
#include <vector>

namespace panel {

enum class Color : uint8_t { Green, Yellow, Red, Blue };
enum class Mode : uint8_t { Solid, Slow, Fast };
enum class Lang : uint8_t { En, PtBr };

struct Rgb {
  uint8_t r, g, b;
  bool operator==(const Rgb& o) const { return r == o.r && g == o.g && b == o.b; }
};

constexpr Rgb kBlack{0, 0, 0};

inline Rgb rgb(Color c) {
  switch (c) {
    case Color::Green: return {0, 255, 0};
    case Color::Yellow: return {255, 140, 0};
    case Color::Red: return {255, 0, 0};
    case Color::Blue: return {0, 60, 255};
  }
  return kBlack;
}

struct Alert {
  std::string id;
  std::string text;
};

struct Status {
  Color color = Color::Blue;
  Mode mode = Mode::Slow;
  std::string summary;
  std::vector<Alert> alerts;
  bool hasTemp = false;
  float tempC = 0;
  int cpu = -1;
  int ram = -1;
  std::string ip;
};

inline bool parseColor(const char* s, Color& out) {
  if (!s) return false;
  std::string v(s);
  if (v == "green") out = Color::Green;
  else if (v == "yellow") out = Color::Yellow;
  else if (v == "red") out = Color::Red;
  else if (v == "blue") out = Color::Blue;
  else return false;
  return true;
}

inline bool parseMode(const char* s, Mode& out) {
  if (!s) return false;
  std::string v(s);
  if (v == "solid") out = Mode::Solid;
  else if (v == "slow") out = Mode::Slow;
  else if (v == "fast") out = Mode::Fast;
  else return false;
  return true;
}

// Body of GET /status (docs/status-api.md). Only the fields the panel shows are kept.
inline bool parseStatus(const char* json, size_t len, Status& out) {
  JsonDocument filter;
  filter["led"] = true;
  filter["summary"] = true;
  filter["alerts"][0]["id"] = true;
  filter["alerts"][0]["text"] = true;
  filter["node"]["temp_c"] = true;
  filter["node"]["cpu"] = true;
  filter["node"]["ram"] = true;
  filter["network"]["ip"] = true;
  JsonDocument doc;
  if (deserializeJson(doc, json, len, DeserializationOption::Filter(filter))) return false;
  Status s;
  if (!parseColor(doc["led"]["color"].as<const char*>(), s.color)) return false;
  if (!parseMode(doc["led"]["mode"].as<const char*>(), s.mode)) return false;
  s.summary = doc["summary"] | "";
  for (JsonObject a : doc["alerts"].as<JsonArray>()) {
    Alert alert{a["id"] | "", a["text"] | ""};
    if (!alert.text.empty()) s.alerts.push_back(alert);
  }
  JsonVariant temp = doc["node"]["temp_c"];
  s.hasTemp = temp.is<float>();
  s.tempC = temp | 0.0f;
  s.cpu = doc["node"]["cpu"].is<float>() ? (int)(doc["node"]["cpu"].as<float>() + 0.5f) : -1;
  s.ram = doc["node"]["ram"].is<float>() ? (int)(doc["node"]["ram"].as<float>() + 0.5f) : -1;
  s.ip = doc["network"]["ip"] | "";
  out = s;
  return true;
}

enum class Text : uint8_t { NotResponding, LastAnswer, Acknowledged };

inline const char* text(Lang lang, Text t) {
  const bool pt = lang == Lang::PtBr;
  switch (t) {
    case Text::NotResponding: return pt ? "rock-01 não responde" : "rock-01 not responding";
    case Text::LastAnswer: return pt ? "última resposta há %u s" : "last answer %u s ago";
    case Text::Acknowledged: return pt ? "confirmado" : "acknowledged";
  }
  return "";
}

// What the strip display shows.
struct Screen {
  Color color = Color::Blue;
  std::string headline;  // the problem text, or the summary
  std::string detail;    // page counter, numbers or time since the last answer
  bool on = true;
};

struct Timing {
  uint32_t offlineMs = 30000;  // no answer for this long: rock-01 not responding
  uint32_t pageMs = 3000;      // problem texts in turn
  uint32_t debounceMs = 30;
  uint32_t ackHoldMs = 2000;     // held this long: acknowledge
  uint32_t screenHoldMs = 5000;  // held this long: screen off or on
};

class Panel {
 public:
  explicit Panel(Lang lang, Timing timing = Timing()) : lang_(lang), t_(timing) {}

  void onStatus(const Status& s, uint32_t now) {
    // a problem that was not there when the user acknowledged brings the blinking back
    if (acked_) {
      for (const Alert& a : s.alerts) {
        if (!contains(ackedIds_, a.id)) {
          acked_ = false;
          break;
        }
      }
    }
    if (s.alerts.empty()) acked_ = false;
    if (s.alerts.size() != status_.alerts.size()) pageStart_ = now;
    status_ = s;
    hasStatus_ = true;
    lastAnswer_ = now;
  }

  // The pin level after the pull-up: true while the button is held down.
  void onButton(bool down, uint32_t now) {
    if (down != rawDown_) {
      rawDown_ = down;
      rawSince_ = now;
      return;
    }
    if (down == stableDown_ || now - rawSince_ < t_.debounceMs) return;
    stableDown_ = down;
    if (down) {
      pressStart_ = now;
      return;
    }
    const uint32_t held = now - pressStart_;
    if (held >= t_.screenHoldMs) {
      screenOn_ = !screenOn_;
    } else if (held >= t_.ackHoldMs) {
      acknowledge();
    } else {
      page_ += (now - pageStart_) / t_.pageMs + 1;  // from the page that the time has reached
      pageStart_ = now;
    }
  }

  bool offline(uint32_t now) const { return !hasStatus_ ? now >= t_.offlineMs : now - lastAnswer_ >= t_.offlineMs; }

  Color color(uint32_t now) const { return offline(now) ? Color::Red : status_.color; }

  Mode mode(uint32_t now) const {
    if (offline(now)) return Mode::Slow;
    if (acked_) return Mode::Solid;
    return status_.mode;
  }

  // LED color at this instant, with the blink phase applied (slow: 1 Hz, fast: 4 Hz).
  Rgb led(uint32_t now) const {
    const Rgb c = rgb(color(now));
    switch (mode(now)) {
      case Mode::Solid: return c;
      case Mode::Slow: return (now / 500) % 2 == 0 ? c : kBlack;
      case Mode::Fast: return (now / 125) % 2 == 0 ? c : kBlack;
    }
    return c;
  }

  Screen screen(uint32_t now) const {
    Screen s;
    s.on = screenOn_;
    s.color = color(now);
    char buf[64];
    if (offline(now)) {
      s.headline = text(lang_, Text::NotResponding);
      if (hasStatus_) {
        snprintf(buf, sizeof buf, text(lang_, Text::LastAnswer), (unsigned)((now - lastAnswer_) / 1000));
        s.detail = buf;
      }
      return s;
    }
    const size_t n = status_.alerts.size();
    if (n > 0) {
      const size_t i = (page_ + (now - pageStart_) / t_.pageMs) % n;
      s.headline = status_.alerts[i].text;
      if (n > 1) {
        snprintf(buf, sizeof buf, "%u/%u", (unsigned)(i + 1), (unsigned)n);
        s.detail = buf;
      }
      if (acked_) s.detail += s.detail.empty() ? text(lang_, Text::Acknowledged) : std::string(" · ") + text(lang_, Text::Acknowledged);
      return s;
    }
    s.headline = status_.summary;
    std::string d;
    if (status_.hasTemp) {
      snprintf(buf, sizeof buf, "%d °C", (int)(status_.tempC + 0.5f));
      d += buf;
    }
    if (status_.cpu >= 0) {
      snprintf(buf, sizeof buf, "%sCPU %d%%", d.empty() ? "" : "  ", status_.cpu);
      d += buf;
    }
    if (status_.ram >= 0) {
      snprintf(buf, sizeof buf, "  RAM %d%%", status_.ram);
      d += buf;
    }
    if (!status_.ip.empty()) d += (d.empty() ? "" : "  ") + status_.ip;
    s.detail = d;
    return s;
  }

  bool acknowledged() const { return acked_; }
  bool screenOn() const { return screenOn_; }

 private:
  static bool contains(const std::vector<std::string>& v, const std::string& x) {
    for (const auto& e : v)
      if (e == x) return true;
    return false;
  }

  void acknowledge() {
    if (status_.alerts.empty()) return;
    acked_ = true;
    ackedIds_.clear();
    for (const Alert& a : status_.alerts) ackedIds_.push_back(a.id);
  }

  Lang lang_;
  Timing t_;
  Status status_;
  bool hasStatus_ = false;
  uint32_t lastAnswer_ = 0;
  bool acked_ = false;
  std::vector<std::string> ackedIds_;
  size_t page_ = 0;
  uint32_t pageStart_ = 0;
  bool screenOn_ = true;
  bool rawDown_ = false;
  bool stableDown_ = false;
  uint32_t rawSince_ = 0;
  uint32_t pressStart_ = 0;
};

}  // namespace panel
