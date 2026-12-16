// The password of "skip the password next time": encrypted here, with a key that only the browser keeps.
#pragma once

#include <Preferences.h>
#include <esp_system.h>
#include <mbedtls/gcm.h>

#include <string>

namespace vault {

constexpr size_t kKey = 32, kNonce = 12, kTag = 16;

inline bool crypt(int mode, const uint8_t* key, const uint8_t* nonce, uint8_t* tag, const std::string& in, std::string& out) {
  out.assign(in.size(), '\0');
  mbedtls_gcm_context c;
  mbedtls_gcm_init(&c);
  int e = mbedtls_gcm_setkey(&c, MBEDTLS_CIPHER_ID_AES, key, kKey * 8);
  const auto* from = reinterpret_cast<const uint8_t*>(in.data());
  auto* to = reinterpret_cast<uint8_t*>(&out[0]);
  if (e == 0) {
    e = mode == MBEDTLS_GCM_ENCRYPT ? mbedtls_gcm_crypt_and_tag(&c, mode, in.size(), nonce, kNonce, nullptr, 0, from, to, kTag, tag)
                                    : mbedtls_gcm_auth_decrypt(&c, in.size(), nonce, kNonce, nullptr, 0, tag, kTag, from, to);
  }
  mbedtls_gcm_free(&c);
  return e == 0;
}

inline std::string hex(const uint8_t* d, size_t n) {
  static const char* const digits = "0123456789abcdef";
  std::string s;
  for (size_t i = 0; i < n; i++) (s += digits[d[i] >> 4]) += digits[d[i] & 15];
  return s;
}

inline bool unhex(const std::string& s, uint8_t* d, size_t n) {
  if (s.size() != n * 2) return false;
  for (size_t i = 0; i < s.size(); i++) {
    const char c = s[i];
    const int v = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : -1;
    if (v < 0) return false;
    d[i / 2] = i % 2 ? d[i / 2] | v : v << 4;
  }
  return true;
}

inline void clear() {
  Preferences p;
  if (p.begin("rescue", false)) p.clear(), p.end();
}

// Returns the key for the browser, or nothing when it could not be saved.
inline std::string save(const std::string& user, const std::string& password) {
  uint8_t key[kKey], head[kNonce + kTag];
  esp_fill_random(key, sizeof key);
  esp_fill_random(head, kNonce);
  std::string box;
  if (!crypt(MBEDTLS_GCM_ENCRYPT, key, head, head + kNonce, user + '\n' + password, box)) return "";
  box.insert(0, reinterpret_cast<char*>(head), sizeof head);
  Preferences p;
  if (!p.begin("rescue", false)) return "";
  const bool ok = p.putBytes("login", box.data(), box.size()) == box.size();
  p.end();
  return ok ? hex(key, sizeof key) : "";
}

inline bool open(const std::string& keyHex, std::string& user, std::string& password) {
  uint8_t key[kKey];
  Preferences p;
  if (!unhex(keyHex, key, sizeof key) || !p.begin("rescue", true)) return false;
  std::string box(p.getBytesLength("login"), '\0'), text;
  if (!box.empty()) p.getBytes("login", &box[0], box.size());
  p.end();
  if (box.size() <= kNonce + kTag) return false;
  auto* head = reinterpret_cast<uint8_t*>(&box[0]);
  if (!crypt(MBEDTLS_GCM_DECRYPT, key, head, head + kNonce, box.substr(kNonce + kTag), text)) return false;
  const size_t cut = text.find('\n');
  if (cut == std::string::npos) return false;
  user = text.substr(0, cut);
  password = text.substr(cut + 1);
  return true;
}

}  // namespace vault
