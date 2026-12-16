#!/bin/sh
# Builds and runs the session tests on this computer. Needs a C++11 compiler, the version the firmware is built with.
set -eu
cd "$(dirname "$0")"
${CXX:-c++} -std=c++11 -Wall -Wextra -Werror -fsanitize=address,undefined -o .session-test test_session.cpp
./.session-test
rm -rf .session-test .session-test.dSYM
