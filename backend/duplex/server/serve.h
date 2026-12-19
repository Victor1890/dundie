// One conversation at a time over localhost TCP. Model-independent so tests can use a fake Engine.
#pragma once
#include <arpa/inet.h>
#include <atomic>
#include <cctype>
#include <cstring>
#include <netinet/in.h>
#include <poll.h>
#include <thread>
#include <vector>

#include "protocol.h"

namespace duplex {

struct Engine {
    virtual ~Engine() = default;
    // Prepare a conversation. May take seconds (prompt priming). On failure fill err.
    virtual bool begin(const std::string &voice, const std::string &prompt, std::string &err) = 0;
    // Feed one input frame. Returns true when it filled one output frame; text may be set.
    virtual bool step(const float *in, float *out, std::string &text) = 0;
    virtual void end() = 0;
};

// Value of a top-level JSON string field. Handles \" \\ \/ \n \r \t. false when absent or malformed.
inline bool json_string(const std::string &j, const std::string &key, std::string &out) {
    size_t k = j.find("\"" + key + "\"");
    if (k == std::string::npos) return false;
    size_t i = j.find(':', k);
    if (i == std::string::npos) return false;
    i = j.find_first_not_of(" \t\r\n", i + 1);
    if (i == std::string::npos || j[i] != '"') return false;
    out.clear();
    for (++i; i < j.size(); ++i) {
        char c = j[i];
        if (c == '"') return true;
        if (c != '\\') { out += c; continue; }
        if (++i >= j.size()) return false;
        switch (j[i]) {
            case 'n': out += '\n'; break;
            case 'r': out += '\r'; break;
            case 't': out += '\t'; break;
            case '"': case '\\': case '/': out += j[i]; break;
            default: return false;
        }
    }
    return false;
}

inline bool valid_voice(const std::string &v) {
    if (v.empty() || v.size() > 32) return false;
    for (char c : v) if (!std::isalnum(static_cast<unsigned char>(c))) return false;
    return true;
}

// Runs one conversation on a connected socket. Returns when the client ends or disconnects.
inline void converse(Engine &engine, int fd) {
    timeval tv{10, 0};  // a dead peer must not hold the model forever
    setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv);

    uint8_t type;
    std::string payload, voice, prompt, err;
    if (!read_frame(fd, type, payload) || type != START) return;
    if (!json_string(payload, "voice", voice) || !valid_voice(voice)) {
        write_frame(fd, ERROR, std::string("start: bad or missing voice"));
        return;
    }
    json_string(payload, "prompt", prompt);
    if (!engine.begin(voice, prompt, err)) {
        write_frame(fd, ERROR, err);
        return;
    }
    if (write_frame(fd, READY)) {
        std::vector<float> in(FRAME_SAMPLES), out(FRAME_SAMPLES);
        std::string text;
        while (read_frame(fd, type, payload) && type != END) {
            if (type != AUDIO || payload.size() != FRAME_BYTES) {
                write_frame(fd, ERROR, std::string("audio: expected one 1920-sample float32 frame"));
                break;
            }
            std::memcpy(in.data(), payload.data(), FRAME_BYTES);
            text.clear();
            if (!engine.step(in.data(), out.data(), text)) continue;
            if (!write_frame(fd, AUDIO, out.data(), FRAME_BYTES)) break;
            if (!text.empty() && !write_frame(fd, TEXT, text)) break;
        }
    }
    engine.end();
}

// Binds 127.0.0.1:port (0 = any). Returns the listening fd, or -1.
inline int listen_local(uint16_t port, uint16_t *bound = nullptr) {
    int fd = ::socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0) return -1;
    int one = 1;
    setsockopt(fd, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
    sockaddr_in a{};
    a.sin_family = AF_INET;
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    a.sin_port = htons(port);
    socklen_t len = sizeof a;
    if (::bind(fd, reinterpret_cast<sockaddr *>(&a), sizeof a) < 0 || ::listen(fd, 4) < 0 ||
        getsockname(fd, reinterpret_cast<sockaddr *>(&a), &len) < 0) {
        ::close(fd);
        return -1;
    }
    if (bound) *bound = ntohs(a.sin_port);
    return fd;
}

// Accept loop. A second client while one is running gets BUSY. Returns when stop is set.
inline void serve(Engine &engine, int listen_fd, std::atomic<bool> &stop) {
    std::atomic<bool> busy{false};
    std::thread worker;
    while (!stop) {
        pollfd p{listen_fd, POLLIN, 0};
        if (::poll(&p, 1, 200) <= 0) continue;
        int fd = ::accept(listen_fd, nullptr, nullptr);
        if (fd < 0) continue;
        if (busy.exchange(true)) {
            write_frame(fd, BUSY);
            ::close(fd);
            continue;
        }
        if (worker.joinable()) worker.join();  // the previous conversation already finished
        worker = std::thread([&engine, &busy, fd] {
            converse(engine, fd);
            ::close(fd);
            busy = false;
        });
    }
    if (worker.joinable()) worker.join();
}

}  // namespace duplex
