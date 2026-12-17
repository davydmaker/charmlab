// Host tests for src/node_session.h, against a fake node that behaves like getty, login, a shell and sudo.
// Run with test/host/run.sh.
#include <cstdio>

#include "../../src/node_session.h"

using namespace rescue;

static int failures = 0;
#define CHECK(cond)                                                    \
  do {                                                                 \
    if (!(cond)) {                                                     \
      std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #cond);     \
      failures++;                                                      \
    }                                                                  \
  } while (0)

struct Node {
  enum { Login, Password, Shell, Sudo, Ssid, WifiPass, Nested, Dead } at = Login;
  std::string out, line, sent, action, ssid;
  std::string promptText = "Password: ", secret = "right horse:$";
  bool sudoer = true, echo = true, stuckSetup = false;
  int wrongSudo = 0;

  void prompt() {
    if (at == Login) out += "\r\nArmbian trixie ttyrescue\r\n\r\nrock-01 login: ";
    if (at == Shell) out += "\x1b[?2004h" + std::string(echo ? "\x1b]0;user@rock-01: ~\x07\x1b[01;32muser@rock-01\x1b[00m:\x1b[01;34m~\x1b[00m$ " : "");
    if (at == Nested) out += "user@rock-01:~$ ";
  }
  void done(const std::string& code) { out += "\x1e" + code + "\r\n", at = Shell, prompt(); }
  void answer() {
    if (action == "list") out += "[{\"id\":\"status\",\"label\":\"Network status\"}]\r\n";
    else out += "{\"action\": \"" + action + "\", \"ok\": true, \"lines\": [\"" + (ssid.empty() ? "done" : ssid) + "\"]}\r\n";
    done("0");
  }
  void enter(const std::string& l) {
    switch (at) {
      case Login:
        if (l.empty()) return prompt();
        out += promptText, at = Password;
        return;
      case Password:
        if (l == secret) out += "\r\nLast login: Tue Dec 15\r\nWelcome\r\n", at = Shell;
        else out += "\r\nLogin incorrect\r\n", at = Login;
        return prompt();
      case Shell: {
        if (l.find("036R") != std::string::npos && stuckSetup) return;
        if (l.find("036R") != std::string::npos) return echo = false, done("R");
        if (l == " exit") return at = Login, echo = true, prompt();
        if (l.find("; bash;") != std::string::npos) return at = Nested, prompt();
        const size_t r = l.find("--json ");
        if (r == std::string::npos) return prompt();
        const size_t end = l.find(';', r);
        action = l.substr(r + 7, end - r - 7);
        if (action.rfind("run ", 0) == 0) action = action.substr(4);
        if (l.find("sudo") != std::string::npos) return out += "\x1d", at = Sudo, (void)0;
        return answer();
      }
      case Sudo:
        if (!sudoer || l != secret) return wrongSudo++, out += "\r\nSorry, try again.\r\n\x1d", (void)0;
        out += "\r\n";
        if (action == "wifi-join") return out += "Network name: ", at = Ssid, (void)0;
        return answer();
      case Ssid: ssid = l, out += "Password (empty for an open network): ", at = WifiPass; return;
      case WifiPass: out += "\r\n"; return answer();
      case Nested: out += l + "\r\n" + (l == "hostname" ? "rock-01\r\n" : ""); return prompt();
      case Dead: return;
    }
  }
  void receive(const std::string& s) {
    sent += s;
    for (char c : s) {
      if (c == '\r' || c == '\n') {
        const std::string l = line;
        line.clear();
        enter(l);
      } else if (c == '\x03') {
        line.clear();
        if (at == Sudo) out += "\r\n", done("1");
        else if (at == Password) at = Login, prompt();
        else if (at == Shell || at == Nested) prompt();
      } else if (c == '\x04') {
        if (at == Nested) out += "exit\r\n", done("T");
        else if (at == Shell) at = Login, echo = true, prompt();
      } else {
        line += c;
      }
    }
  }
};

struct Rig {
  Node node;
  NodeSession s{[this](const std::string& x) { node.receive(x); }};
  uint32_t now = 0xFFFFF000u;  // the clock wraps during the tests
  size_t chunk = 5;
  void go(uint32_t ms) {
    for (uint32_t t = 0; t < ms; t += 20) {
      now += 20;
      // a few bytes at a time, as the serial port delivers them
      for (size_t i = 0; i < 7 && !node.out.empty(); i++) {
        const std::string part = node.out.substr(0, chunk);
        node.out.erase(0, part.size());
        s.feed(part.data(), part.size(), now);
      }
      s.tick(now);
    }
  }
  bool login(const std::string& password = "right horse:$") {
    s.login("user", password, now);
    go(20000);
    return s.state() == State::Ready;
  }
  std::string run(const std::string& a, const std::string& ssid = "", const std::string& pass = "") {
    if (!s.run(a, ssid, pass, now)) return "refused";
    go(5000);
    return s.takeResult();
  }
};

static void testLogin() {
  Rig r;
  CHECK(r.login() && r.s.error().empty());
  Rig w;
  CHECK(!w.login("wrong") && w.s.state() == State::Out && w.s.error() == "Wrong user or password");
  CHECK(w.login());
  Rig t;  // translated prompt
  t.node.promptText = "Senha: ";
  CHECK(t.login());
  Rig d;
  d.node.at = Node::Dead;
  CHECK(!d.login() && d.s.error().find("does not answer") != std::string::npos);
}

static void testInputThatCouldTypeCommandsIsRefused() {
  Rig r;
  for (const char* u : {"", "-f root", "a b", "a\rb", "$(x)"}) CHECK(!r.s.login(u, "x", r.now));
  CHECK(!r.s.login("user", "a\nreboot\n", r.now) && !r.s.login("user", "", r.now));
  CHECK(r.node.sent.empty());
  CHECK(r.login());
  r.node.sent.clear();
  for (const char* a : {"", "status; reboot", "--help", "Status", "a b"}) CHECK(!r.s.run(a, "", "", r.now));
  CHECK(!r.s.run("wifi-join", "a\nb", "12345678", r.now) && !r.s.run("wifi-join", std::string(33, 'x'), "", r.now));
  CHECK(r.node.sent.empty());
}

static void testOpenShellIsClosedBeforeTheLogin() {
  Rig r;
  r.node.at = Node::Shell;  // someone left without logging out
  CHECK(!r.login("wrong") && r.s.error() == "Wrong user or password");
  r.node.at = Node::Nested;
  r.node.at = Node::Shell;
  CHECK(r.login());
}

static void testNoShellIsLeftOpen() {
  Rig r;  // the shell opened, but did not answer in time
  r.node.stuckSetup = true;
  CHECK(!r.login() && r.s.error().find("does not answer") != std::string::npos);
  CHECK(r.node.at == Node::Login);
  Rig b;  // a second login that is refused before it reaches the node
  CHECK(b.login());
  CHECK(!b.s.login("user", "", b.now));
  b.go(1500);
  CHECK(b.node.at == Node::Login);
}

static void testActions() {
  Rig r;
  CHECK(r.login());
  CHECK(r.run("list").rfind("[{\"id\"", 0) == 0);
  CHECK(r.run("status") == "{\"action\": \"status\", \"ok\": true, \"lines\": [\"done\"]}");
  r.node.sent.clear();
  CHECK(r.run("reboot").find("\"ok\": true") != std::string::npos);
  CHECK(r.node.sent.find("sudo -k -S") != std::string::npos);
  CHECK(r.run("wifi-join", "Caf\xc3\xa9 $(x)", "12345678").find("Caf\xc3\xa9 $(x)") != std::string::npos);
  CHECK(r.s.state() == State::Ready && r.s.takeResult().empty());
}

static void testUserWithoutSudo() {
  Rig r;
  r.node.sudoer = false;
  CHECK(r.login());
  CHECK(r.run("reboot").find("not allowed") != std::string::npos);
  CHECK(r.node.wrongSudo == 1 && r.s.state() == State::Ready);
  CHECK(r.run("status").find("\"ok\": true") != std::string::npos);
}

static void testTerminal() {
  Rig r;
  CHECK(r.login() && r.s.openTerminal(r.now));
  r.go(500);
  r.s.keys("hostname\r");
  r.go(500);
  CHECK(r.s.takeTerminal().find("rock-01\r\n") != std::string::npos);
  CHECK(!r.s.run("status", "", "", r.now));
  r.s.closeTerminal(r.now);
  r.go(1000);
  CHECK(r.s.state() == State::Ready && r.run("status").find("true") != std::string::npos);
}

static void testTerminalEndsWithOneByteAtATime() {
  Rig r;
  CHECK(r.login() && r.s.openTerminal(r.now));
  r.go(500);
  r.chunk = 1;
  r.s.closeTerminal(r.now);
  r.go(1500);
  CHECK(r.s.state() == State::Ready && r.s.takeTerminal().find('\x1e') == std::string::npos);
}

static void testConsoleLeftWithoutExit() {
  Rig r;  // a shell inside a shell, with a line half typed
  r.node.at = Node::Nested;
  r.node.receive("rm -rf x");
  r.node.sent.clear();
  r.s.hangup(r.now);
  CHECK(!r.s.quiet());
  r.go(8000);
  CHECK(r.node.at == Node::Login && r.s.quiet() && r.s.state() == State::Out);
  CHECK(r.node.sent.find('\r') == std::string::npos);
  CHECK(r.login());

  Rig p;  // in the middle of the login
  p.node.at = Node::Password;
  p.s.hangup(p.now);
  p.go(6000);
  CHECK(p.node.at == Node::Login && p.s.quiet());

  for (const char* end : {"rock-01 login: ", "\x1b[0mrock-01 login: us"}) {  // left after exit: nothing to close
    Rig l;
    const std::string seen = std::string("bye\r\n") + end;
    l.s.watch(seen.data(), seen.size());
    l.s.hangup(l.now);
    CHECK(l.s.quiet() && l.node.sent.empty());
  }
  for (const char* end : {"Last login: Tue Dec 15", "user@rock-01:~$ grep login: x", "user@rock-01:~$ login: x"}) {  // not the prompt
    Rig g;
    const std::string seen = std::string("\r\n") + end;
    g.s.watch(seen.data(), seen.size());
    g.s.hangup(g.now);
    CHECK(!g.s.quiet());
  }

  Rig d;  // a node that does not answer does not hold the next connection for long
  d.node.at = Node::Dead;
  d.s.hangup(d.now);
  d.go(16000);
  CHECK(d.s.quiet() && d.s.state() == State::Out);
}

static void testLogout() {
  Rig r;
  CHECK(r.login());
  r.s.logout(r.now);
  CHECK(r.s.state() == State::Out && !r.s.quiet());
  r.go(1500);
  CHECK(r.s.quiet() && r.node.at == Node::Login);
  Rig t;
  CHECK(t.login() && t.s.openTerminal(t.now));
  t.go(300);
  t.s.logout(t.now);
  t.go(1500);
  CHECK(t.node.at == Node::Login);
}

static void testCommandThatHangs() {
  Rig r;
  CHECK(r.login());
  r.node.at = Node::Dead;
  CHECK(r.s.run("status", "", "", r.now));
  r.go(151000);
  CHECK(r.s.takeResult().find("too long") != std::string::npos);
}

static void testText() {
  CHECK(plain("\x1b[?2004h\x1b]0;t\x07\x1b[01;32ma\x1b[0mb\r\n") == "ab\n");
  CHECK(plain("a\x1b") == "a" && plain("a\x1b[") == "a" && plain("a\x1b]0;x") == "a");
  CHECK(jsonString("a\"\\\n") == "\"a\\\"\\\\\\u000a\"");
}

int main() {
  testLogin();
  testInputThatCouldTypeCommandsIsRefused();
  testOpenShellIsClosedBeforeTheLogin();
  testNoShellIsLeftOpen();
  testActions();
  testUserWithoutSudo();
  testTerminal();
  testTerminalEndsWithOneByteAtATime();
  testConsoleLeftWithoutExit();
  testLogout();
  testCommandThatHangs();
  testText();
  if (failures == 0) std::puts("all session tests passed");
  return failures != 0;
}
