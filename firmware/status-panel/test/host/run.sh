#!/bin/sh
# Builds and runs the logic tests on this computer. Needs a C++17 compiler.
# ArduinoJson comes from the PlatformIO library folder after a build, or is downloaded once into test/host/.cache.
set -eu
cd "$(dirname "$0")"
inc=""
for d in ../../.pio/libdeps/*/ArduinoJson/src; do
  [ -f "$d/ArduinoJson.h" ] && inc="$d" && break
done
if [ -z "$inc" ]; then
  mkdir -p .cache
  [ -f .cache/ArduinoJson.h ] || curl -fsSL -o .cache/ArduinoJson.h https://github.com/bblanchon/ArduinoJson/releases/download/v7.4.2/ArduinoJson-v7.4.2.h
  sum=$( { sha256sum 2>/dev/null || shasum -a 256; } < .cache/ArduinoJson.h | cut -d ' ' -f 1)
  [ "$sum" = "a05ac98f4481d2398c103ca5ffcce8e2fcd7fa2fa1d8d9f38d5757454f448d97" ] || {
    echo "ArduinoJson.h checksum mismatch" >&2
    rm -f .cache/ArduinoJson.h
    exit 1
  }
  inc=.cache
fi
${CXX:-c++} -std=c++17 -Wall -Wextra -Werror -I "$inc" -o .cache-test test_panel.cpp
./.cache-test
rm -f .cache-test
