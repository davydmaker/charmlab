#pragma once

// Pins, display geometry and appearance. Values specific to one home (Wi-Fi, node address) go in secrets.h.

#include <stdint.h>

#include "../src/panel_logic.h"

// Language of the texts the panel writes itself; the problem texts come translated from the node.
constexpr panel::Lang kLang = panel::Lang::En;  // or PtBr

// ESP32-C3 SuperMini. GPIO 8 and 9 (onboard LED and BOOT button) stay free.
constexpr int8_t kPinTftSck = 4;
constexpr int8_t kPinTftMosi = 6;
constexpr int8_t kPinTftCs = 7;
constexpr int8_t kPinTftDc = 5;
constexpr int8_t kPinTftRst = 10;
constexpr int8_t kPinTftBl = 3;
constexpr int8_t kPinLedR = 0;
constexpr int8_t kPinLedG = 1;
constexpr int8_t kPinLedB = 21;
constexpr int8_t kPinButton = 20;  // to GND, internal pull-up
constexpr int8_t kPinStrip = 2;    // WS2812B data in

// 2.25" ST7789 strip: 76 x 284 pixels inside a 240 x 320 controller window.
// If the image is shifted or shows noise on one edge, adjust the offsets.
constexpr int16_t kTftWidth = 76;
constexpr int16_t kTftHeight = 284;
constexpr uint8_t kColOffset1 = 82;
constexpr uint8_t kRowOffset1 = 18;
constexpr uint8_t kColOffset2 = 82;
constexpr uint8_t kRowOffset2 = 18;
constexpr uint8_t kRotation = 1;  // landscape, pins on the right as seen from the front: use 3 if upside down

// Brightness, 0 to 255
constexpr uint8_t kLedBrightness = 90;
constexpr uint8_t kStripLeds = 6;
constexpr uint8_t kStripRed = 255, kStripGreen = 0, kStripBlue = 0;
constexpr uint8_t kStripBrightness = 60;

// Network
constexpr uint32_t kPollMs = 10000;
constexpr uint32_t kWifiCheckMs = 250;  // while not connected, so the first answer comes right after the Wi-Fi
constexpr uint16_t kHttpTimeoutMs = 5000;
