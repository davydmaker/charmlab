// status-panel: shows the state of rock-01 on a 2.25" strip display, an RGB LED and a WS2812B strip.
//
// A background task reads GET /status every 10 seconds; the main loop runs the panel logic (panel_logic.h),
// drives the LED blink, redraws the display when its content changes and reads the button.

#include <Arduino.h>
#if CHARMLAB_OTA
#include <ArduinoOTA.h>
#endif
#include <HTTPClient.h>
#include <WiFi.h>

#include <Adafruit_NeoPixel.h>
#include <U8g2lib.h>
#include <Arduino_GFX_Library.h>

#include "config.h"
#include "panel_logic.h"
#include "secrets.h"

namespace {

constexpr uint8_t kLedChannels[3] = {0, 1, 2};
constexpr uint32_t kLedPwmHz = 5000;
constexpr uint8_t kLedPwmBits = 8;
constexpr uint16_t kBar = 8;  // width of the color bar on the left of the display

constexpr uint16_t rgb565(uint8_t r, uint8_t g, uint8_t b) {
  return ((r & 0xF8) << 8) | ((g & 0xFC) << 3) | (b >> 3);
}
constexpr uint16_t kBlack565 = 0x0000;
constexpr uint16_t kWhite565 = 0xFFFF;

Arduino_DataBus* bus = new Arduino_HWSPI(kPinTftDc, kPinTftCs, kPinTftSck, kPinTftMosi, GFX_NOT_DEFINED);
Arduino_GFX* gfx = new Arduino_ST7789(bus, kPinTftRst, kRotation, true, kTftWidth, kTftHeight, kColOffset1, kRowOffset1,
                                      kColOffset2, kRowOffset2);
Adafruit_NeoPixel strip(kStripLeds, kPinStrip, NEO_GRB + NEO_KHZ800);
panel::Panel logic(kLang);

// Last status read by the network task, handed to the main loop.
SemaphoreHandle_t inboxLock;
panel::Status inbox;
bool inboxFull = false;

uint16_t color565(panel::Color c) {
  switch (c) {
    case panel::Color::Green: return rgb565(46, 204, 113);
    case panel::Color::Yellow: return rgb565(241, 196, 15);
    case panel::Color::Red: return rgb565(231, 76, 60);
    case panel::Color::Blue: return rgb565(52, 152, 219);
  }
  return kWhite565;
}

void connectWifi() {
  WiFi.mode(WIFI_STA);
  WiFi.setHostname("status-panel");
  WiFi.setAutoReconnect(true);
  WiFi.begin(kWifiSsid, kWifiPassword);
}

// One line on the USB serial port when the connection or the answer of the node changes.
void logNetwork(bool connected, int httpCode, bool parsed) {
  static int last = -1;
  const int state = !connected ? 0 : httpCode != HTTP_CODE_OK ? 1 : parsed ? 3 : 2;
  if (state == last) return;
  last = state;
  if (state == 0) Serial.printf("wifi: not connected (status %d)\n", (int)WiFi.status());
  if (state == 1) Serial.printf("node: no answer (http %d), panel at %s, %d dBm\n", httpCode, WiFi.localIP().toString().c_str(), WiFi.RSSI());
  if (state == 2) Serial.println("node: answer not understood");
  if (state == 3) Serial.printf("node: ok, panel at %s, %d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
}

void networkTask(void*) {
  for (;;) {
    const bool connected = WiFi.status() == WL_CONNECTED;
    int httpCode = 0;
    bool parsed = false;
    if (connected) {
      HTTPClient http;
      http.setConnectTimeout(kHttpTimeoutMs);
      http.setTimeout(kHttpTimeoutMs);
      if (http.begin(kStatusUrl)) {
        httpCode = http.GET();
        if (httpCode == HTTP_CODE_OK) {
          String body = http.getString();
          panel::Status s;
          if (panel::parseStatus(body.c_str(), body.length(), s)) {
            parsed = true;
            xSemaphoreTake(inboxLock, portMAX_DELAY);
            inbox = s;
            inboxFull = true;
            xSemaphoreGive(inboxLock);
          }
        }
        http.end();
      }
    }
    logNetwork(connected, httpCode, parsed);
    vTaskDelay(pdMS_TO_TICKS(connected ? kPollMs : kWifiCheckMs));
  }
}

void setLed(const panel::Rgb& c) {
  const uint8_t v[3] = {c.r, c.g, c.b};
  for (int i = 0; i < 3; i++) ledcWrite(kLedChannels[i], (uint16_t)v[i] * kLedBrightness / 255);
}

void setStrip(bool on) {
  static int last = -1;
  if (last == (int)on) return;
  last = on;
  strip.setBrightness(kStripBrightness);
  for (uint8_t i = 0; i < kStripLeds; i++) strip.setPixelColor(i, on ? strip.Color(kStripRed, kStripGreen, kStripBlue) : 0);
  strip.show();
}

// Largest of the fonts in which the text fits the width.
void fitFont(const std::string& text, int16_t width) {
  static const uint8_t* const fonts[] = {u8g2_font_helvB18_te, u8g2_font_helvB14_te, u8g2_font_helvB12_te};
  for (const uint8_t* f : fonts) {
    gfx->setFont(f);
    int16_t x, y;
    uint16_t w, h;
    gfx->getTextBounds(text.c_str(), 0, 0, &x, &y, &w, &h);
    if ((int16_t)w <= width) return;
  }
}

void draw(const panel::Screen& s) {
  digitalWrite(kPinTftBl, s.on ? HIGH : LOW);
  gfx->fillScreen(kBlack565);
  if (!s.on) return;
  const int16_t w = gfx->width(), h = gfx->height();
  gfx->fillRect(0, 0, kBar, h, color565(s.color));
  const int16_t x = kBar + 10, textWidth = w - x - 6;
  fitFont(s.headline, textWidth);
  gfx->setTextColor(kWhite565);
  gfx->setCursor(x, 34);
  gfx->print(s.headline.c_str());
  gfx->setFont(u8g2_font_helvR12_te);
  gfx->setTextColor(rgb565(160, 166, 178));
  gfx->setCursor(x, 62);
  gfx->print(s.detail.c_str());
}

bool sameScreen(const panel::Screen& a, const panel::Screen& b) {
  return a.on == b.on && a.color == b.color && a.headline == b.headline && a.detail == b.detail;
}

}  // namespace

void setup() {
  Serial.begin(115200);
  pinMode(kPinButton, INPUT_PULLUP);
  pinMode(kPinTftBl, OUTPUT);
  const int8_t ledPins[3] = {kPinLedR, kPinLedG, kPinLedB};
  for (int i = 0; i < 3; i++) {
    ledcSetup(kLedChannels[i], kLedPwmHz, kLedPwmBits);
    ledcAttachPin(ledPins[i], kLedChannels[i]);
  }
  strip.begin();
  setStrip(true);

  gfx->begin();
  gfx->setUTF8Print(true);
  gfx->fillScreen(kBlack565);
  digitalWrite(kPinTftBl, HIGH);

  connectWifi();
#if CHARMLAB_OTA
  ArduinoOTA.setHostname("status-panel");
  ArduinoOTA.setPassword(kOtaPassword);
  ArduinoOTA.begin();
#endif

  inboxLock = xSemaphoreCreateMutex();
  xTaskCreate(networkTask, "network", 8192, nullptr, 1, nullptr);
}

void loop() {
  const uint32_t now = millis();
#if CHARMLAB_OTA
  ArduinoOTA.handle();
#endif

  xSemaphoreTake(inboxLock, portMAX_DELAY);
  if (inboxFull) {
    logic.onStatus(inbox, now);
    inboxFull = false;
  }
  xSemaphoreGive(inboxLock);

  logic.onButton(digitalRead(kPinButton) == LOW, now);
  setLed(logic.led(now));  // the LED keeps showing the state with the screen off
  setStrip(logic.screenOn());

  static panel::Screen shown;
  static bool first = true;
  const panel::Screen s = logic.screen(now);
  if (first || !sameScreen(s, shown)) {
    draw(s);
    Serial.printf("screen: %s | %s\n", s.headline.c_str(), s.detail.c_str());
    shown = s;
    first = false;
  }
  delay(5);
}
