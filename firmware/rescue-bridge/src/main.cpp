// rescue-bridge: Wi-Fi to USB serial bridge for emergency console access.
//
// The dongle creates its own WPA2 access point and a TCP server. Bytes received
// over TCP are written to the USB serial port and bytes read from the serial
// port are sent back over TCP. On the server, a udev rule starts a login prompt
// (agetty) on the dongle's serial device, so a TCP client gets a console that
// does not depend on the server's network configuration.

#include <Arduino.h>
#include <WiFi.h>
#include <esp_wifi.h>

#include "secrets.h"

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

static_assert(sizeof(kApSsid) - 1 >= 1 && sizeof(kApSsid) - 1 <= 32,
              "kApSsid must have 1 to 32 characters");
static_assert(sizeof(kApPassword) - 1 >= 8 && sizeof(kApPassword) - 1 <= 63,
              "WPA2 requires kApPassword with 8 to 63 characters");

WiFiServer server(kTcpPort);
WiFiClient client;
uint8_t chunk[kChunkSize];

// A client that changed networks never closes its socket, so the newest
// connection always replaces the current one; otherwise the bridge would stay
// locked until the stale socket times out.
void acceptNewestClient() {
    if (!server.hasClient()) {
        return;
    }
    if (client) {
        client.stop();
    }
    client = server.accept();
    client.setNoDelay(true);
}

// Without a client, output from the server (boot messages, prompts) is dropped
// so it does not arrive as a burst when someone connects.
void discardSerialInput() {
    while (Serial.available() > 0) {
        Serial.read();
    }
}

void forwardTcpToSerial() {
    while (client.available() > 0) {
        const size_t count = client.read(chunk, kChunkSize);
        if (count == 0) {
            return;
        }
        Serial.write(chunk, count);
    }
}

void forwardSerialToTcp() {
    const int pending = Serial.available();
    if (pending <= 0) {
        return;
    }
    const size_t wanted = min(static_cast<size_t>(pending), kChunkSize);
    const size_t count = Serial.readBytes(chunk, wanted);
    if (count > 0) {
        client.write(chunk, count);
    }
}

}  // namespace

void setup() {
    Serial.setRxBufferSize(kSerialRxBufferSize);
    Serial.begin(kSerialBaud);

    WiFi.mode(WIFI_AP);
    WiFi.softAP(kApSsid, kApPassword, kWifiChannel, kHiddenSsid, kMaxStations);
    esp_wifi_set_inactive_time(WIFI_IF_AP, kStationInactiveSeconds);

    server.begin();
    server.setNoDelay(true);
}

void loop() {
    acceptNewestClient();

    if (client && client.connected()) {
        forwardTcpToSerial();
        forwardSerialToTcp();
    } else {
        discardSerialInput();
    }

    delay(1);
}
