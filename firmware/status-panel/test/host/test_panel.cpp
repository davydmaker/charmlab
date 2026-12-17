// Host tests for src/panel_logic.h. Run with test/host/run.sh.
#include <cassert>
#include <cstdio>
#include <cstring>

#include "../../src/panel_logic.h"

using namespace panel;

static int failures = 0;
#define CHECK(cond)                                                    \
  do {                                                                 \
    if (!(cond)) {                                                     \
      std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);     \
      failures++;                                                      \
    }                                                                  \
  } while (0)

static Status parse(const char* json) {
  Status s;
  bool ok = parseStatus(json, std::strlen(json), s);
  CHECK(ok);
  return s;
}

static const char* kProblems = R"({
  "led": { "color": "red", "mode": "fast" },
  "summary": "SSD disconnected",
  "alerts": [
    { "id": "ssd", "level": "critical", "text": "SSD disconnected", "since": 1764420000 },
    { "id": "backup", "level": "warning", "text": "Backup late", "since": 1764420000 }
  ],
  "node": { "temp_c": 48.5, "cpu": 7, "ram": 38.4, "emmc": 22, "ssd": null, "uptime_s": 86400 },
  "network": { "ip": "192.168.1.20", "eth_mbps": 1000 },
  "internet": { "ok": true, "latency_ms": 18 },
  "access": { "tailscale": true, "tunnel": true },
  "services": [ { "name": "web-app", "ok": false } ]
})";

static const char* kGood = R"({"led":{"color":"green","mode":"solid"},"summary":"All good","alerts":[],
  "node":{"temp_c":48.5,"cpu":7,"ram":38,"emmc":22,"ssd":10,"uptime_s":5},"network":{"ip":"192.168.1.20","eth_mbps":1000}})";

static void testParse() {
  Status s = parse(kProblems);
  CHECK(s.color == Color::Red && s.mode == Mode::Fast);
  CHECK(s.alerts.size() == 2 && s.alerts[1].id == "backup" && s.alerts[1].text == "Backup late");
  CHECK(s.hasTemp && s.tempC > 48.4f && s.cpu == 7 && s.ram == 38 && s.ip == "192.168.1.20");
  Status bad;
  CHECK(!parseStatus("{\"led\":{\"color\":\"pink\",\"mode\":\"solid\"}}", 40, bad));
  CHECK(!parseStatus("not json", 8, bad));
  Status t = parse(R"({"led":{"color":"blue","mode":"slow"},"summary":"Starting","node":{"temp_c":null}})");
  CHECK(!t.hasTemp && t.cpu == -1 && t.alerts.empty());
}

static void testLedBlink() {
  Panel p(Lang::En);
  p.onStatus(parse(kProblems), 1000);
  CHECK(p.led(1000) == rgb(Color::Red));
  CHECK(p.led(1125) == kBlack);  // fast: 4 Hz
  CHECK(p.led(1250) == rgb(Color::Red));
  p.onStatus(parse(kGood), 2000);
  CHECK(p.led(2000) == rgb(Color::Green) && p.led(2600) == rgb(Color::Green));
}

static void testButtonAlwaysChangesThePage() {
  for (uint32_t at : {500u, 3500u, 6500u, 9500u}) {  // in any page that the time has reached
    Panel p(Lang::En);
    p.onStatus(parse(kProblems), 0);
    const std::string before = p.screen(at).headline;
    p.onButton(true, at);
    p.onButton(true, at + 40);
    p.onButton(false, at + 100);
    p.onButton(false, at + 140);
    CHECK(p.screen(at + 150).headline != before);
  }
}

static void testPagesAndButton() {
  Panel p(Lang::En);
  p.onStatus(parse(kProblems), 0);
  CHECK(p.screen(0).headline == "SSD disconnected" && p.screen(0).detail == "1/2");
  CHECK(p.screen(3000).headline == "Backup late");
  CHECK(p.screen(6000).headline == "SSD disconnected");
  // short press: next page, and the 3 s count starts again
  p.onButton(true, 7000);
  p.onButton(true, 7040);
  p.onButton(false, 7200);
  p.onButton(false, 7240);
  CHECK(p.screen(7300).headline == "Backup late");
  CHECK(p.screen(10200).headline == "Backup late");
  CHECK(p.screen(10300).headline == "SSD disconnected");
}

static void press(Panel& p, uint32_t at, uint32_t hold) {
  p.onButton(true, at);
  p.onButton(true, at + 40);
  p.onButton(false, at + hold);
  p.onButton(false, at + hold + 40);
}

static void testAcknowledge() {
  Panel p(Lang::En);
  p.onStatus(parse(kProblems), 0);
  press(p, 1000, 2500);
  CHECK(p.acknowledged());
  CHECK(p.led(3625) == rgb(Color::Red) && p.led(3750) == rgb(Color::Red));  // solid
  CHECK(p.screen(4000).detail.find("acknowledged") != std::string::npos);
  // same problems: still acknowledged; a new one: blinking again
  p.onStatus(parse(kProblems), 10000);
  CHECK(p.acknowledged());
  Status more = parse(kProblems);
  more.alerts.push_back({"temp", "Temperature 82 °C"});
  p.onStatus(more, 20000);
  CHECK(!p.acknowledged());
}

static void testScreenToggle() {
  Panel p(Lang::En);
  p.onStatus(parse(kGood), 0);
  press(p, 1000, 5200);
  CHECK(!p.screenOn() && !p.screen(7000).on);
  CHECK(!p.acknowledged());
  press(p, 8000, 5200);
  CHECK(p.screenOn());
}

static void testGoodScreen() {
  Panel p(Lang::En);
  p.onStatus(parse(kGood), 0);
  Screen s = p.screen(100);
  CHECK(s.headline == "All good");
  CHECK(s.detail == "49 °C  CPU 7%  RAM 38%  192.168.1.20");
  CHECK(s.color == Color::Green);
}

static void testOffline() {
  Panel p(Lang::En);
  CHECK(!p.offline(29000));
  CHECK(p.offline(30000) && p.screen(30000).headline == "rock-01 not responding");
  p.onStatus(parse(kGood), 31000);
  CHECK(!p.offline(60000));
  CHECK(p.offline(61000));
  CHECK(p.color(61000) == Color::Red && p.mode(61000) == Mode::Slow);
  CHECK(p.screen(76000).detail == "last answer 45 s ago");
  // the other language comes from the same table
  Panel pt(Lang::PtBr);
  CHECK(pt.screen(30000).headline == text(Lang::PtBr, Text::NotResponding));
  CHECK(pt.screen(30000).headline != text(Lang::En, Text::NotResponding));
  // millis() wraps after 49 days
  Panel q(Lang::En);
  q.onStatus(parse(kGood), 0xFFFFF000u);
  CHECK(!q.offline(0x00001000u));
}

int main() {
  testParse();
  testLedBlink();
  testButtonAlwaysChangesThePage();
  testPagesAndButton();
  testAcknowledge();
  testScreenToggle();
  testGoodScreen();
  testOffline();
  if (failures) {
    std::printf("%d failure(s)\n", failures);
    return 1;
  }
  std::printf("all panel tests passed\n");
  return 0;
}
