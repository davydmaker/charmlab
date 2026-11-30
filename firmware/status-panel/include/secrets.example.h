#pragma once

// Copy to include/secrets.h (ignored by git) and fill in.
constexpr char kWifiSsid[] = "<wifi-name>";
constexpr char kWifiPassword[] = "<wifi-password>";
// GET /status of charmlab-status on the node, by its fixed IP
constexpr char kStatusUrl[] = "http://<rock-01-ip>:8080/status";
// Password for updates over Wi-Fi, used only by the status-panel-ota and ota builds
constexpr char kOtaPassword[] = "<long-random-password>";
