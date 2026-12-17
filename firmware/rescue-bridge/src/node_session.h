// Talks to the login prompt and the shell of the node over the serial line: logs in, runs `charmlab-rescue` and opens a
// terminal. No hardware here: main.cpp feeds it bytes and the clock, and test/host runs it on a computer.
#pragma once

#include <stdint.h>
#include <stdio.h>

#include <functional>
#include <string>
#include <utility>
#include <vector>

namespace rescue {

constexpr char kDone = '\x1e';    // printed by the shell when a command ends; the echo of a command never has it
constexpr char kAskPass = '\x1d';  // prompt given to sudo
constexpr size_t kMaxAnswer = 24 * 1024;
constexpr size_t kMaxTerminal = 8 * 1024;
constexpr size_t kMaxSeen = 256;

inline bool isPrintable(const std::string& s) {
  for (unsigned char c : s)
    if (c < 0x20 || c == 0x7f) return false;
  return true;
}

inline bool validUser(const std::string& s) {
  if (s.empty() || s.size() > 32) return false;
  for (char c : s)
    if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-' || c == '.')) return false;
  return s[0] != '-';
}

inline bool validAction(const std::string& s) {
  if (s.empty() || s.size() > 32 || s[0] == '-') return false;
  for (char c : s)
    if (!((c >= 'a' && c <= 'z') || c == '-')) return false;
  return true;
}

// Text without escape sequences (colors, window title, cursor) and carriage returns.
inline std::string plain(const std::string& s) {
  std::string out;
  for (size_t i = 0; i < s.size(); i++) {
    const char c = s[i];
    if (c == '\r') continue;
    if (c != '\x1b') {
      out += c;
      continue;
    }
    if (++i >= s.size()) break;
    if (s[i] == '[') {
      while (++i < s.size() && !(s[i] >= '@' && s[i] <= '~')) {}
    } else if (s[i] == ']') {
      while (++i < s.size() && s[i] != '\x07' && s[i] != '\x1b') {}
      if (i < s.size() && s[i] == '\x1b') i++;
    }
  }
  return out;
}

inline std::string jsonString(const std::string& s) {
  std::string out = "\"";
  for (unsigned char c : s) {
    if (c == '"' || c == '\\') {
      out += '\\';
      out += (char)c;
    } else if (c < 0x20 || c == 0x7f) {
      char b[8];
      snprintf(b, sizeof b, "\\u%04x", c);
      out += b;
    } else {
      out += (char)c;
    }
  }
  return out + '"';
}

inline std::string failure(const std::string& line) { return "{\"ok\":false,\"lines\":[" + jsonString(line) + "]}"; }

enum class State : uint8_t { Out, Login, Ready, Running, Terminal, Closing };

class NodeSession {
 public:
  explicit NodeSession(std::function<void(const std::string&)> send) : send_(std::move(send)) {}

  State state() const { return state_; }
  const std::string& error() const { return error_; }  // why the last login failed
  bool quiet() const { return queue_.empty() && state_ != State::Closing; }  // nothing left to send, as after a logout

  bool login(const std::string& user, const std::string& password, uint32_t now) {
    if (!validUser(user) || password.empty() || password.size() > 128 || !isPrintable(password)) {
      logout(now);  // the shell of who was logged in does not stay open
      error_ = "Wrong user or password";
      return false;
    }
    queue_.clear();
    user_ = user;
    password_ = password;
    error_.clear();
    result_.clear();
    state_ = State::Login;
    enter(Step::Probe, now, 15000);
    send_("\r");
    // no prompt: a shell was left open on this line. Close it, so the password is always checked
    later(now + 2500, "\x03");
    later(now + 2800, "\x04");
    later(now + 4200, "\x04");  // a shell inside a shell
    later(now + 6000, "\r");
    return true;
  }

  void logout(uint32_t now) {
    if (state_ != State::Out) {
      queue_.clear();
      later(now, "\x03");
      if (state_ == State::Terminal) later(now + 250, "\x04");
      later(now + 600, "\x03");
      later(now + 800, " exit\r");
    }
    forget();
  }

  // The raw console was left: nobody knows what is open on the line, so it is closed until the login prompt is back.
  void hangup(uint32_t now) {
    queue_.clear();
    forget();
    if (atLogin()) return;
    state_ = State::Closing;
    enter(Step::None, now, 15000);
    closeShell(now);
  }

  // Output that goes to the raw console; only the end is kept, to know whether the login prompt is there.
  void watch(const char* data, size_t size) {
    seen_.append(data, size);
    if (seen_.size() > kMaxSeen) seen_.erase(0, seen_.size() - kMaxSeen);
  }

  // `action` is an id of charmlab-rescue, or "list".
  bool run(const std::string& action, const std::string& ssid, const std::string& wifiPassword, uint32_t now) {
    if (state_ != State::Ready || !validAction(action) || ssid.size() > 32 || wifiPassword.size() > 63 || !isPrintable(ssid) ||
        !isPrintable(wifiPassword))
      return false;
    const bool user = action == "list" || action == "status";
    ssid_ = ssid;
    wifiPassword_ = wifiPassword;
    asked_ = 0;
    joining_ = action == "wifi-join" ? 1 : 0;
    result_.clear();
    state_ = State::Running;
    enter(Step::Command, now, action == "wifi-join" ? 240000 : 150000);
    std::string c = " LC_ALL=C ";
    if (!user) c += "sudo -k -S -p \"$(printf '\\035')\" ";
    c += "/usr/local/sbin/charmlab-rescue --json " + (action == "list" ? action : "run " + action);
    send_(c + "; printf '\\036%d\\n' $?\r");
    return true;
  }

  // JSON of the last command, once; empty while it runs.
  std::string takeResult() { return take(result_); }

  bool openTerminal(uint32_t now) {
    if (state_ != State::Ready) return false;
    terminal_.clear();
    state_ = State::Terminal;
    enter(Step::Shell, now, 0);
    send_(" stty echo; bash; stty -echo; printf '\\036T\\n'\r");
    return true;
  }

  void keys(const std::string& k) {
    if (state_ == State::Terminal && step_ == Step::Shell) send_(k);
  }

  std::string takeTerminal() { return take(terminal_); }

  void closeTerminal(uint32_t now) {
    if (state_ != State::Terminal || step_ != Step::Shell) return;
    enter(Step::Closing, now, 4000);
    later(now, "\x03");
    later(now + 250, "\x04");
  }

  void feed(const char* data, size_t size, uint32_t now) {
    watch(data, size);
    if (state_ == State::Out || size == 0) return;
    heard_ = now;
    if (state_ == State::Closing) return;
    in_.append(data, size);
    if (state_ == State::Terminal) feedTerminal(now);
    else if (state_ == State::Running) feedCommand();
    else if (in_.size() > kMaxAnswer) in_.erase(0, in_.size() - 4096);
  }

  void tick(uint32_t now) {
    while (!queue_.empty() && (int32_t)(now - queue_.front().first) >= 0) {
      const std::string s = queue_.front().second;
      queue_.erase(queue_.begin());
      send_(s);
    }
    if (state_ == State::Login) tickLogin(now);
    if (state_ == State::Closing) tickClosing(now);
    if (limit_ && now - started_ >= limit_) expire(now);
  }

 private:
  enum class Step : uint8_t { None, Probe, User, Password, Setup, Command, Shell, Closing };

  void enter(Step s, uint32_t now, uint32_t limit) {
    step_ = s;
    started_ = heard_ = now;
    limit_ = limit;
    in_.clear();
  }

  static std::string take(std::string& s) {
    std::string out;
    out.swap(s);
    return out;
  }

  void later(uint32_t at, const std::string& s) { queue_.emplace_back(at, s); }

  // Leaves a pager, then stops a command, then ends the shell. Nothing here runs a line that was left half typed.
  void closeShell(uint32_t now) {
    later(now, "q");
    later(now + 150, "\x03");
    later(now + 450, "\x04");
    retry_ = now + 2500;
  }

  void tickClosing(uint32_t now) {
    if (now - heard_ >= 200 && atLogin()) {
      queue_.clear();
      forget();
    } else if ((int32_t)(now - retry_) >= 0) {
      closeShell(now);  // a shell inside a shell
    }
  }

  // "<host> login:", perhaps with a user name half typed. "Last login: ..." is a greeting, and a shell may show the words.
  bool atLogin() const {
    const std::string l = lastLine(seen_);
    const std::string host = l.substr(0, l.find(" login:"));
    if (host.empty() || host.size() == l.size() || host == "Last") return false;
    for (char c : host)
      if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '-' || c == '.')) return false;
    return true;
  }

  void forget() {
    state_ = State::Out;
    step_ = Step::None;
    limit_ = 0;
    for (std::string* s : {&user_, &password_, &ssid_, &wifiPassword_, &in_, &terminal_, &result_}) {
      s->assign(s->size(), '\0');
      s->clear();
    }
  }

  void fail(const std::string& why) {
    forget();
    queue_.clear();
    error_ = why;
  }

  void expire(uint32_t now) {
    if (state_ == State::Running) {
      // ends the command and checks that the shell is still there
      result_ = failure("rock-01 took too long to answer");
      send_("\x03");
      state_ = State::Ready;
      step_ = Step::None;
      limit_ = 0;
      return;
    }
    if (state_ == State::Closing) {
      queue_.clear();
      forget();
      return;
    }
    if (state_ == State::Terminal) {
      logout(now);
      error_ = "The terminal was closed. Log in again";
      return;
    }
    // with the password already sent, a shell may still open: close it
    if (step_ == Step::Password || step_ == Step::Setup) logout(now);
    else queue_.clear();
    forget();
    error_ = "rock-01 does not answer. Unplug the dongle, wait 5 seconds and plug it in again";
  }

  // The line the cursor is on: prompts do not end with a line break.
  static std::string lastLine(const std::string& s) {
    const std::string p = plain(s);
    const size_t nl = p.rfind('\n');
    std::string l = nl == std::string::npos ? p : p.substr(nl + 1);
    while (!l.empty() && l.back() == ' ') l.pop_back();
    return l;
  }

  static bool endsWith(const std::string& s, const char* end) {
    const std::string e(end);
    return s.size() >= e.size() && s.compare(s.size() - e.size(), e.size(), e) == 0;
  }

  // The prompts may be translated, so only their last character counts, after a moment of silence.
  void tickLogin(uint32_t now) {
    if (step_ == Step::Setup) {
      if (in_.find(std::string(1, kDone) + "R") != std::string::npos) {
        state_ = State::Ready;
        step_ = Step::None;
        limit_ = 0;
        in_.clear();
      }
      return;
    }
    const uint32_t silence = now - heard_;
    if (in_.empty() || silence < 200) return;
    const std::string p = lastLine(in_);
    if (p.empty()) return;
    if (step_ == Step::Probe) {
      if (!endsWith(p, "login:")) return;
      queue_.clear();
      enter(Step::User, now, 15000);
      send_(user_ + "\r");
    } else if (step_ == Step::User) {
      if (p.back() != ':' || endsWith(p, "login:")) return;
      enter(Step::Password, now, 40000);
      send_(password_ + "\r");
    } else if (step_ == Step::Password && silence >= 500) {
      if (p.back() == ':') {
        fail("Wrong user or password");
      } else if (p.back() == '$' || p.back() == '#' || p.back() == '%' || p.back() == '>') {
        enter(Step::Setup, now, 8000);
        send_(" stty -echo; unset HISTFILE; PS1=; PS2=; PROMPT_COMMAND=; printf '\\036R\\n'\r");
      }
    }
  }

  void feedCommand() {
    size_t seen = 0;
    for (char c : in_) seen += c == kAskPass;
    if (seen > asked_) {
      asked_ = seen;
      // asked again: the user may log in but not use sudo
      send_(seen == 1 ? password_ + "\n" : std::string("\x03"));
    }
    if (joining_ == 1 && in_.find("Network name: ") != std::string::npos) {
      joining_ = 2;
      send_(ssid_ + "\n");
    } else if (joining_ == 2 && in_.find("Password (") != std::string::npos) {
      joining_ = 3;
      send_(wifiPassword_ + "\n");
    }
    const size_t done = in_.find(kDone);
    if (done != std::string::npos && in_.find('\n', done) != std::string::npos) {
      finish(plain(in_.substr(0, done)));
    } else if (in_.size() > kMaxAnswer) {
      in_.erase(0, in_.size() - kMaxAnswer / 2);
    }
  }

  void finish(const std::string& text) {
    // system messages may land around the answer, so it is looked up by how it starts
    size_t at = text.rfind("{\"action\"");
    if (at == std::string::npos) at = text.rfind("[{\"id\"");
    if (at != std::string::npos) {
      result_ = text.substr(at, text.find('\n', at) - at);
    } else if (asked_ > 1) {
      result_ = failure("This user is not allowed to repair rock-01");
    } else {
      result_ = failure("rock-01 refused the action. Is charmlab-rescue installed?");
    }
    state_ = State::Ready;
    step_ = Step::None;
    limit_ = 0;
    in_.clear();
  }

  void feedTerminal(uint32_t now) {
    (void)now;
    const size_t done = in_.find(std::string(1, kDone) + "T");
    const bool half = done == std::string::npos && in_.back() == kDone;  // the rest of the mark is still on its way
    terminal_ += in_.substr(0, half ? in_.size() - 1 : done);
    if (terminal_.size() > kMaxTerminal) terminal_.erase(0, terminal_.size() - kMaxTerminal);
    in_.assign(half ? 1 : 0, kDone);
    if (done != std::string::npos) {
      state_ = State::Ready;
      step_ = Step::None;
      limit_ = 0;
      queue_.clear();
    }
  }

  std::function<void(const std::string&)> send_;
  State state_ = State::Out;
  Step step_ = Step::None;
  std::vector<std::pair<uint32_t, std::string>> queue_;
  std::string user_, password_, ssid_, wifiPassword_, in_, terminal_, result_, error_, seen_;
  uint32_t started_ = 0, heard_ = 0, limit_ = 0, retry_ = 0;
  size_t asked_ = 0;
  int joining_ = 0;
};

}  // namespace rescue
