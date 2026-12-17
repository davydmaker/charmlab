// rescue-bridge: emergency access to a server over a USB serial port, without its network.
//
// The dongle creates its own WPA2 access point. A phone or a computer that joins it gets a page (captive portal) with
// ready-made repairs and a simple terminal; `nc` to port 23 gets the raw serial console. On the server, a udev rule
// starts a login prompt (agetty) on the dongle's serial device, so neither depends on the server's network.

#include <Arduino.h>
#include <DNSServer.h>
#include <WebServer.h>
#include <WiFi.h>
#include <esp_system.h>
#include <esp_wifi.h>

#include "node_session.h"
#include "page.h"
#include "secrets.h"
#include "vault.h"

namespace {

constexpr uint32_t kSerialBaud = 115200;
constexpr size_t kSerialRxBufferSize = 2048;
constexpr uint16_t kTcpPort = 23;
constexpr uint8_t kWifiChannel = 1;
constexpr bool kHiddenSsid = false;
constexpr uint8_t kMaxStations = 1;
// Seconds without traffic before the access point drops a station. Short, so a
// computer that left without disconnecting frees the only slot quickly.
constexpr uint16_t kStationInactiveSeconds = 60;
constexpr size_t kChunkSize = 512;
// The page asks all the time while it is busy, and the user is logged out when it goes quiet.
constexpr uint32_t kPageIdleMs = 15 * 60 * 1000;
// A short Wi-Fi drop keeps the console; a station gone for longer closes it.
constexpr uint32_t kConsoleGapMs = 30 * 1000;
constexpr uint32_t kResumeGapMs = 1000;
constexpr size_t kMaxKeys = 1024;

static_assert(sizeof(kApSsid) - 1 >= 1 && sizeof(kApSsid) - 1 <= 32, "kApSsid must have 1 to 32 characters");
static_assert(sizeof(kApPassword) - 1 >= 8 && sizeof(kApPassword) - 1 <= 63,
              "WPA2 requires kApPassword with 8 to 63 characters");

WiFiServer server(kTcpPort);
WiFiClient client;
uint8_t chunk[kChunkSize];
bool consoleOpen = false;

WebServer web(80);
DNSServer dns;
rescue::NodeSession node([](const std::string& s) { Serial.write(reinterpret_cast<const uint8_t*>(s.data()), s.size()); });
bool webOn = true;
std::string token;        // of the page that is logged in, or logging in
uint32_t lastRequest = 0;
std::string saveUser, savePassword, newKey;  // kept until the login works, then encrypted
volatile bool stationLeft = false;

// ---------- raw console (nc) ----------

// A client that changed networks never closes its socket, so the newest
// connection always replaces the current one; otherwise the bridge would stay
// locked until the stale socket times out.
void acceptNewestClient() {
  if (!server.hasClient()) return;
  if (client) client.stop();
  if (consoleOpen) node.hangup(millis());
  client = server.accept();
  client.setNoDelay(true);
  consoleOpen = true;
}

bool consoleInUse() { return client && client.connected(); }

// Whoever connects next finds the login prompt, also when the last one left without typing exit.
void closeLeftConsole() {
  static uint32_t checked = 0, present = 0;
  const uint32_t now = millis();
  if (!consoleOpen) {
    present = now;
    return;
  }
  if (now - checked >= 500) {
    checked = now;
    if (WiFi.softAPgetStationNum() > 0) present = now;
  }
  if (consoleInUse() && now - present < kConsoleGapMs) return;
  client.stop();
  consoleOpen = false;
  node.hangup(now);
}

void forwardTcpToSerial() {
  while (client.available() > 0) {
    const int count = client.read(chunk, kChunkSize);  // negative when the connection broke
    if (count <= 0) return;
    Serial.write(chunk, count);
  }
}

size_t readSerial() {
  const int pending = Serial.available();
  return pending <= 0 ? 0 : Serial.readBytes(chunk, min(static_cast<size_t>(pending), kChunkSize));
}

// ---------- page ----------

void wipe(std::string& s) {
  s.assign(s.size(), '\0');
  s.clear();
}

void endPage() {
  node.logout(millis());
  token.clear();
  wipe(saveUser);
  wipe(savePassword);
  wipe(newKey);
}

void reply(int code, const std::string& body, const char* type = "application/json") {
  web.sendHeader("Cache-Control", "no-store");
  web.sendHeader("X-Content-Type-Options", "nosniff");
  web.setContentLength(body.size());
  web.send(code, type, "");
  if (!body.empty()) web.sendContent(body.data(), body.size());
}

void refuse(int code, const char* why) { reply(code, "{\"ok\":false,\"error\":" + rescue::jsonString(why) + "}"); }

std::string arg(const char* name) {
  const String v = web.arg(name);
  return std::string(v.c_str(), v.length());
}

bool atHome() { return web.hostHeader() == WiFi.softAPIP().toString(); }

// The custom header cannot be sent by a page of another site, and the host check stops names that point here.
bool fromPage() {
  if (atHome() && web.hasHeader("X-Rescue")) return true;
  refuse(403, "Open http://192.168.4.1");
  return false;
}

bool loggedIn() {
  if (!fromPage()) return false;
  const String given = web.header("X-Rescue");
  uint8_t different = token.empty() || given.length() != token.size();
  for (size_t i = 0; i < token.size() && !different; i++) different |= given[i] ^ token[i];
  if (different) {
    refuse(401, "Log in again");
    return false;
  }
  lastRequest = millis();
  return true;
}

void startLogin(const std::string& user, const std::string& password) {
  const uint32_t now = millis();
  if (!node.login(user, password, now)) return refuse(200, "Wrong user or password");
  uint8_t random[16];
  esp_fill_random(random, sizeof random);
  token = vault::hex(random, sizeof random);
  lastRequest = now;
  newKey.clear();
  reply(200, "{\"ok\":true,\"token\":\"" + token + "\"}");
}

bool consoleFree() {
  if (!consoleInUse()) return true;
  refuse(200, "The terminal app is connected. Close it first");
  return false;
}

void onLogin() {
  if (!fromPage() || !consoleFree()) return;
  std::string user = arg("user"), password = arg("password");
  wipe(saveUser);
  wipe(savePassword);
  if (web.arg("remember") == "1") {
    saveUser = user;
    savePassword = password;
  }
  startLogin(user, password);
  wipe(password);
}

void onResume() {
  static uint32_t last = 0;
  if (!fromPage() || !consoleFree()) return;
  const uint32_t now = millis();
  if (last && now - last < kResumeGapMs) return refuse(200, "Try again");
  last = now;
  std::string user, password;
  if (!vault::open(arg("key"), user, password)) return refuse(200, "Log in with the password");
  startLogin(user, password);
  wipe(password);
}

void onPoll() {
  if (!loggedIn()) return;
  static const char* const names[] = {"out", "login", "ready", "running", "terminal", "closing"};
  if (node.state() == rescue::State::Ready && !saveUser.empty()) {
    newKey = vault::save(saveUser, savePassword);
    wipe(saveUser);
    wipe(savePassword);
  }
  std::string out = std::string("{\"state\":\"") + names[static_cast<int>(node.state())] + "\"";
  if (!node.error().empty()) out += ",\"error\":" + rescue::jsonString(node.error());
  if (node.state() == rescue::State::Ready) {
    if (!newKey.empty()) out += ",\"key\":\"" + newKey + "\"";
    wipe(newKey);
    const std::string result = node.takeResult();
    if (!result.empty()) out += ",\"result\":" + result;
  }
  reply(200, out + "}");
  if (node.state() == rescue::State::Out) token.clear();
}

void onRun() {
  if (!loggedIn()) return;
  if (!node.run(arg("action"), arg("ssid"), arg("password"), millis())) return refuse(200, "The dongle is busy. Try again");
  reply(200, "{\"ok\":true}");
}

void onLogout() {
  if (!loggedIn()) return;
  if (web.arg("forget") == "1") vault::clear();
  endPage();
  reply(200, "{\"ok\":true}");
}

void onTerminalOpen() {
  if (!loggedIn()) return;
  if (!node.openTerminal(millis())) return refuse(200, "busy");
  reply(200, "{\"ok\":true}");
}

void onTerminalRead() {
  if (!loggedIn()) return;
  const bool open = node.state() == rescue::State::Terminal;
  reply(open ? 200 : 410, node.takeTerminal(), "text/plain; charset=utf-8");
}

void onTerminalKeys() {
  if (!loggedIn()) return;
  const std::string keys = arg("keys");
  if (keys.size() <= kMaxKeys) node.keys(keys);
  reply(200, "{\"ok\":true}");
}

void onTerminalClose() {
  if (!loggedIn()) return;
  node.closeTerminal(millis());
  reply(200, "{\"ok\":true}");
}

void onTerminalOnly() {
  if (!loggedIn()) return;
  reply(200, "{\"ok\":true}");
  endPage();
  webOn = false;  // until the dongle is plugged in again
}

void onPage() {
  if (!atHome()) {
    // any other address is the phone testing the connection: this answer makes it open the page
    web.sendHeader("Location", String("http://") + WiFi.softAPIP().toString() + "/");
    web.sendHeader("Cache-Control", "no-store");
    web.send(302, "text/plain", "");
    return;
  }
  if (web.uri() != "/") return refuse(404, "Not found");
  web.sendHeader("Content-Encoding", "gzip");
  web.sendHeader("Content-Security-Policy", kPageCsp);
  web.sendHeader("X-Content-Type-Options", "nosniff");
  web.sendHeader("Referrer-Policy", "no-referrer");
  web.sendHeader("Cache-Control", "no-store");
  web.send_P(200, "text/html; charset=utf-8", reinterpret_cast<const char*>(kPage), sizeof kPage);
}

void startPage() {
  static const char* headers[] = {"X-Rescue"};
  web.collectHeaders(headers, 1);
  web.on("/api/login", HTTP_POST, onLogin);
  web.on("/api/resume", HTTP_POST, onResume);
  web.on("/api/poll", HTTP_POST, onPoll);
  web.on("/api/run", HTTP_POST, onRun);
  web.on("/api/logout", HTTP_POST, onLogout);
  web.on("/api/terminal-open", HTTP_POST, onTerminalOpen);
  web.on("/api/terminal-read", HTTP_POST, onTerminalRead);
  web.on("/api/terminal-keys", HTTP_POST, onTerminalKeys);
  web.on("/api/terminal-close", HTTP_POST, onTerminalClose);
  web.on("/api/terminal-only", HTTP_POST, onTerminalOnly);
  web.onNotFound(onPage);
  web.begin();
  dns.setErrorReplyCode(DNSReplyCode::NoError);
  dns.start(53, "*", WiFi.softAPIP());
}

void stopPage() {
  web.stop();
  dns.stop();
}

// Someone else may take the place of the station that left, so its session does not stay open. A repair in progress
// goes on: changing the Wi-Fi of the node may disturb this network for a moment.
void closeAbandonedPage() {
  if (token.empty()) {
    stationLeft = false;
    return;
  }
  const bool busy = node.state() == rescue::State::Running || node.state() == rescue::State::Login;
  if (busy) return;
  if ((stationLeft && WiFi.softAPgetStationNum() == 0 && millis() - lastRequest > 30000) || millis() - lastRequest > kPageIdleMs) {
    endPage();
    stationLeft = false;
  }
}

}  // namespace

void setup() {
  Serial.setRxBufferSize(kSerialRxBufferSize);
  Serial.begin(kSerialBaud);

  WiFi.onEvent([](arduino_event_id_t) { stationLeft = true; }, ARDUINO_EVENT_WIFI_AP_STADISCONNECTED);
  WiFi.mode(WIFI_AP);
  WiFi.softAP(kApSsid, kApPassword, kWifiChannel, kHiddenSsid, kMaxStations);
  esp_wifi_set_inactive_time(WIFI_IF_AP, kStationInactiveSeconds);

  server.begin();
  server.setNoDelay(true);
  startPage();
}

void loop() {
  static bool wasOn = true;
  acceptNewestClient();
  closeLeftConsole();
  if (webOn) {
    dns.processNextRequest();
    web.handleClient();
  } else if (wasOn) {
    wasOn = false;
    stopPage();
  }

  // The console and the page share one serial line: the console wins, after the page's shell is closed, so it starts
  // at a login prompt and never inside the session of someone else.
  if (consoleInUse() && !token.empty()) endPage();
  node.tick(millis());
  const size_t count = readSerial();
  if (consoleInUse()) {
    if (node.quiet()) {
      forwardTcpToSerial();
      if (count > 0) client.write(chunk, count);
      node.watch(reinterpret_cast<const char*>(chunk), count);
    } else {
      node.feed(reinterpret_cast<const char*>(chunk), count, millis());
    }
  } else {
    // without a client, output from the server is dropped so it does not arrive as a burst when someone connects
    node.feed(reinterpret_cast<const char*>(chunk), count, millis());
    closeAbandonedPage();
  }
  delay(1);
}
