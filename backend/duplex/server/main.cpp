// Model server: loads PersonaPlex once and serves one conversation at a time on 127.0.0.1.
// Usage: duplex-server --model-dir DIR [--port N] [--context N]
// DIR holds models/ as written by setup-duplex.sh (personaplex-7b-v1-q4_k-GGUF/ and moshi-common/).
#include <csignal>
#include <cstdio>
#include <cstdlib>
#include <string>

#include "common_ggml.h"
#include <moshi/moshi.h>
#include <moshi/ptrs.h>

#include "serve.h"

namespace {

std::atomic<bool> g_stop{false};

struct MoshiEngine : duplex::Engine {
    common_ggml_t ggml{};
    std::string persona_dir, common_dir;
    moshi_config_t config{};
    unref_ptr<moshi_context_t> moshi;
    unref_ptr<moshi_lm_t> lm;
    unref_ptr<tokenizer_t> tok;
    unref_ptr<mimi_codec_t> codec;
    unref_ptr<mimi_encode_context_t> encoder;
    unref_ptr<mimi_decode_context_t> decoder;
    unref_ptr<moshi_lm_gen_t> gen;
    std::vector<int16_t> tokens;

    bool load(const std::string &models, int context) {
        persona_dir = models + "/personaplex-7b-v1-q4_k-GGUF/";
        common_dir = models + "/moshi-common/";
        init_ggml(ggml, nullptr, 0);
        if (moshi_get_config(&config, (persona_dir + "personaplex-config.json").c_str()) != 0) {
            fprintf(stderr, "error: cannot read personaplex-config.json in %s\n", persona_dir.c_str());
            return false;
        }
        // Same memory rule as moshi.cpp's own personaplex tool.
        if (context < 0 && ggml.memory_free_mb - 100 < 7264 && ggml.memory_free_mb >= 5368)
            context = (ggml.memory_free_mb - 100 - 4990) * 1000 / 758;
        if (context > 0) config.context = context;
        fprintf(stderr, "free memory: %d MiB, context: %d\n", ggml.memory_free_mb, int(config.context));

        moshi = moshi_alloc(ggml.backend, ggml.backend_cpu);
        lm = moshi_lm_from_files(moshi, &config, (persona_dir + "model-q4_k.gguf").c_str());
        if (!lm) return false;
        tok = tokenizer_alloc((common_dir + config.tokenizer_name).c_str(), config.cross_attention);
        codec = mimi_alloc(moshi, (common_dir + "mimi-e351c8d8-125.gguf").c_str(), 8);
        if (!tok || !codec) return false;
        moshi_lm_load(lm);
        encoder = mimi_encode_alloc_context(codec);
        decoder = mimi_decode_alloc_context(codec);
        tokens.resize(8);
        return true;
    }

    bool begin(const std::string &voice, const std::string &prompt, std::string &err) override {
        std::string voice_file = persona_dir + "voices/" + voice + ".gguf";
        if (access(voice_file.c_str(), R_OK) != 0) {
            err = "unknown voice: " + voice;
            return false;
        }
        gen = moshi_lm_generator(lm);  // fresh state: nothing carries over from the last conversation
        mimi_encode_reset(encoder);
        mimi_decode_reset(decoder);
        moshi_lm_personaplex_load_voice(moshi, gen, voice_file.c_str());
        if (!prompt.empty()) moshi_lm_personaplex_system_prompt(moshi, gen, tok, prompt.c_str());
        moshi_lm_start(moshi, gen, 0.8f, 0.7f);  // primes voice and prompt, a few seconds
        return true;
    }

    bool step(const float *in, float *out, std::string &text) override {
        int text_token = 0;
        mimi_encode_send(encoder, const_cast<float *>(in));
        mimi_encode_receive(encoder, tokens.data());
        moshi_lm_send2(gen, tokens);
        if (!moshi_lm_receive(gen, text_token, tokens)) return false;
        mimi_decode_send(decoder, tokens.data());
        mimi_decode_receive(decoder, out);
        if (text_token != 0 && text_token != 3) {
            text = tokenizer_id_to_piece(tok, text_token);
            for (size_t p; (p = text.find("\xE2\x96\x81")) != std::string::npos;) text.replace(p, 3, " ");
        }
        return true;
    }

    void end() override { gen.reset(); }
};

}  // namespace

int main(int argc, char **argv) {
    std::string models;
    int port = 4100, context = -1;
    for (int i = 1; i + 1 < argc; i += 2) {
        std::string a = argv[i];
        if (a == "--model-dir") models = argv[i + 1];
        else if (a == "--port") port = std::atoi(argv[i + 1]);
        else if (a == "--context") context = std::atoi(argv[i + 1]);
        else { fprintf(stderr, "unknown option %s\n", argv[i]); return 2; }
    }
    if (models.empty()) {
        fprintf(stderr, "usage: %s --model-dir DIR [--port N] [--context N]\n", argv[0]);
        return 2;
    }
    signal(SIGINT, [](int) { g_stop = true; });
    signal(SIGTERM, [](int) { g_stop = true; });

    MoshiEngine engine;
    if (!engine.load(models, context)) return 1;
    uint16_t bound = 0;
    int fd = duplex::listen_local(uint16_t(port), &bound);
    if (fd < 0) {
        perror("listen");
        return 1;
    }
    printf("listening on 127.0.0.1:%d\n", bound);
    fflush(stdout);
    duplex::serve(engine, fd, g_stop);
    close(fd);
    return 0;
}
