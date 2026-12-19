// Wire format between FastAPI and the model server (spec section 4):
// 1 byte type, 4 bytes payload length (big-endian), payload.
// Audio payloads are float32 little-endian PCM, 24 kHz, mono, 1920 samples (80 ms).
#pragma once
#include <cstdint>
#include <string>
#include <sys/socket.h>
#include <sys/types.h>
#include <unistd.h>

namespace duplex {

enum Type : uint8_t { START = 1, AUDIO = 2, END = 3, READY = 4, TEXT = 5, BUSY = 6, ERROR = 7 };

constexpr size_t FRAME_SAMPLES = 1920;
constexpr size_t FRAME_BYTES = FRAME_SAMPLES * sizeof(float);
constexpr uint32_t MAX_PAYLOAD = 64 * 1024;

inline bool read_all(int fd, void *buf, size_t n) {
    auto *p = static_cast<char *>(buf);
    while (n > 0) {
        ssize_t r = ::recv(fd, p, n, 0);
        if (r <= 0) return false;  // closed, error, or receive timeout
        p += r;
        n -= static_cast<size_t>(r);
    }
    return true;
}

inline bool write_all(int fd, const void *buf, size_t n) {
    auto *p = static_cast<const char *>(buf);
    while (n > 0) {
        ssize_t w = ::send(fd, p, n, MSG_NOSIGNAL);
        if (w <= 0) return false;
        p += w;
        n -= static_cast<size_t>(w);
    }
    return true;
}

// false on disconnect, timeout, or a payload over MAX_PAYLOAD.
inline bool read_frame(int fd, uint8_t &type, std::string &payload) {
    uint8_t h[5];
    if (!read_all(fd, h, 5)) return false;
    uint32_t len = uint32_t(h[1]) << 24 | uint32_t(h[2]) << 16 | uint32_t(h[3]) << 8 | h[4];
    if (len > MAX_PAYLOAD) return false;
    type = h[0];
    payload.resize(len);
    return len == 0 || read_all(fd, payload.data(), len);
}

inline bool write_frame(int fd, uint8_t type, const void *data = nullptr, size_t len = 0) {
    uint8_t h[5] = {type, uint8_t(len >> 24), uint8_t(len >> 16), uint8_t(len >> 8), uint8_t(len)};
    return write_all(fd, h, 5) && (len == 0 || write_all(fd, data, len));
}

inline bool write_frame(int fd, uint8_t type, const std::string &s) { return write_frame(fd, type, s.data(), s.size()); }

}  // namespace duplex
