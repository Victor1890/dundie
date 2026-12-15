// Wire-protocol tests against a fake Engine, over real localhost sockets. No model, no GPU.
// Build: g++ -std=c++20 -pthread serve_test.cpp -o serve_test
#include <cstdio>
#include <cstdlib>

#include "serve.h"

using namespace duplex;

#define CHECK(c) do { if (!(c)) { fprintf(stderr, "FAIL %s:%d: %s\n", __FILE__, __LINE__, #c); exit(1); } } while (0)

struct Fake : Engine {
    std::atomic<int> began{0}, ended{0};
    std::string voice, prompt;
    bool begin(const std::string &v, const std::string &p, std::string &err) override {
        if (v == "BAD") { err = "unknown voice: BAD"; return false; }
        voice = v; prompt = p; ++began; return true;
    }
    bool step(const float *in, float *out, std::string &text) override {
        for (size_t i = 0; i < FRAME_SAMPLES; ++i) out[i] = in[i] * 2;
        text = "hi";
        return true;
    }
    void end() override { ++ended; }
};

static int connect_to(uint16_t port) {
    int fd = ::socket(AF_INET, SOCK_STREAM, 0);
    sockaddr_in a{};
    a.sin_family = AF_INET;
    a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    a.sin_port = htons(port);
    CHECK(::connect(fd, reinterpret_cast<sockaddr *>(&a), sizeof a) == 0);
    return fd;
}

static void start(int fd, const std::string &json) { CHECK(write_frame(fd, START, json)); }

static void expect(int fd, uint8_t want, std::string *out = nullptr) {
    uint8_t t = 0; std::string p;
    CHECK(read_frame(fd, t, p));
    CHECK(t == want);
    if (out) *out = p;
}

// Start a conversation; the server may still be freeing the previous one, so retry on BUSY.
static int begin_conversation(uint16_t port, const std::string &json) {
    for (int i = 0; i < 100; ++i) {
        int fd = connect_to(port);
        start(fd, json);
        uint8_t t = 0; std::string p;
        CHECK(read_frame(fd, t, p));
        if (t == READY) return fd;
        CHECK(t == BUSY);
        ::close(fd);
        usleep(50 * 1000);
    }
    CHECK(false);
    return -1;
}

int main() {
    Fake engine;
    std::atomic<bool> stop{false};
    uint16_t port = 0;
    int lfd = listen_local(0, &port);
    CHECK(lfd >= 0);
    std::thread server([&] { serve(engine, lfd, stop); });

    // start, audio, end -> ready, audio, text
    int c1 = begin_conversation(port, R"({"voice": "VARF0", "prompt": "You are \"Emma\".\nBe kind."})");
    CHECK(engine.voice == "VARF0");
    CHECK(engine.prompt == "You are \"Emma\".\nBe kind.");
    std::vector<float> in(FRAME_SAMPLES, 0.25f);
    CHECK(write_frame(c1, AUDIO, in.data(), FRAME_BYTES));
    std::string audio, text;
    expect(c1, AUDIO, &audio);
    CHECK(audio.size() == FRAME_BYTES);
    float first; std::memcpy(&first, audio.data(), 4);
    CHECK(first == 0.5f);
    expect(c1, TEXT, &text);
    CHECK(text == "hi");

    // a second conversation while one runs
    int c2 = connect_to(port);
    start(c2, R"({"voice": "VARF0"})");
    expect(c2, BUSY);
    ::close(c2);

    CHECK(write_frame(c1, END));
    ::close(c1);

    // disconnect without end, then a new conversation works
    int c3 = begin_conversation(port, R"({"voice": "VARF0"})");
    ::close(c3);
    int c4 = begin_conversation(port, R"({"voice": "VARF0"})");
    CHECK(write_frame(c4, AUDIO, in.data(), FRAME_BYTES));
    expect(c4, AUDIO);
    ::close(c4);

    // refusals leave the server usable
    int c5 = connect_to(port);
    start(c5, R"({"voice": "../etc/passwd"})");
    expect(c5, ERROR);
    ::close(c5);
    int c6 = connect_to(port);
    start(c6, R"({"voice": "BAD"})");
    std::string err;
    expect(c6, ERROR, &err);
    CHECK(err == "unknown voice: BAD");
    ::close(c6);
    int c7 = begin_conversation(port, R"({"voice": "VARF0"})");
    CHECK(write_frame(c7, AUDIO, in.data(), 100));  // wrong size
    expect(c7, ERROR);
    ::close(c7);
    int c8 = begin_conversation(port, R"({"voice": "VARF0"})");
    ::close(c8);

    stop = true;
    server.join();
    ::close(lfd);
    // ended: c1, c3, c4, c7, c8
    CHECK(engine.began == 5 && engine.ended == 5);
    puts("ok");
    return 0;
}
