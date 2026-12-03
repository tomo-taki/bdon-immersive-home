#include <cstdio>
#include <cstring>
#include <stdexcept>

#include <EGL/egl.h>
#include "gl_stage.h"

namespace {
constexpr double frameStep = 1.0 / 30.0;
constexpr int playedFrames = 75;

struct Pose {
    std::vector<SBVertex> vertices;
    std::vector<uint32_t> indices;
    std::vector<int> commands;
    bool visible;
};

Pose poseOf(const onp::Resident& resident) {
    const SBVertex* vertices;
    const uint32_t* indices;
    const SBCommand* commands;
    int vc, ic, cc;
    sb_render(resident.drawable, &vertices, &vc, &indices, &ic, &commands, &cc);
    Pose result{{}, {}, {}, resident.visible};
    if (vc) { result.vertices.assign(vertices, vertices + vc); }
    if (ic) { result.indices.assign(indices, indices + ic); }
    for (int i = 0; i < cc; ++i) {
        result.commands.insert(result.commands.end(), {commands[i].blend, commands[i].indexStart, commands[i].indexCount});
    }
    return result;
}

bool samePose(const Pose& a, const Pose& b) {
    if (a.visible != b.visible || a.indices != b.indices || a.commands != b.commands
        || a.vertices.size() != b.vertices.size()) { return false; }
    return a.vertices.empty() || std::memcmp(a.vertices.data(), b.vertices.data(), a.vertices.size() * sizeof(SBVertex)) == 0;
}

enum class Scene { original, hideTaki, noCharacters, loopFirst };

bool replayMatches(const std::string& root, const std::string& dir, Scene scene) {
    onp::Stage cold(root, dir), played(root, dir);
    for (auto* stage : {&cold, &played}) {
        stage->setCharactersVisible(scene != Scene::noCharacters);
        if (scene == Scene::hideTaki) { stage->setHiddenMembers({"taki"}); }
        if (scene == Scene::loopFirst) {
            auto& first = stage->residents.front();
            first.character.loop = true;
            sb_set_animation(first.drawable, first.animation.c_str(), 1);
        }
        stage->advance(0, false);
    }
    for (int frame = 0; frame < playedFrames; ++frame) { played.advance(frameStep, false); }
    played.resetToStart();

    // Compare the actual draw input both before and after the first moving frame.
    bool ok = played.clock == 0;
    for (int frame = 0; frame <= 1; ++frame) {
        for (size_t i = 0; i < cold.residents.size(); ++i) {
            if (!samePose(poseOf(cold.residents[i]), poseOf(played.residents[i]))) {
                std::fprintf(stderr, "%s %s frame %d differs\n", dir.c_str(), cold.residents[i].character.name.c_str(), frame);
                ok = false;
            }
        }
        cold.advance(frameStep, false);
        played.advance(frameStep, false);
    }
    if (scene == Scene::loopFirst) {
        // Uika's entrance lasts four seconds. Its loop must survive a rewind.
        constexpr int pastEntrance = 150;
        for (int frame = 0; frame < pastEntrance; ++frame) { played.advance(frameStep, false); }
        if (!sb_is_animating(played.residents.front().drawable)) {
            std::fputs("rewound entrance stopped looping\n", stderr);
            ok = false;
        }
    }
    return ok;
}

void startGL() {
    EGLDisplay display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    if (!eglInitialize(display, nullptr, nullptr)) { throw std::runtime_error("EGL display"); }
    const EGLint attrs[] = {EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT, EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_NONE};
    EGLConfig config;
    EGLint count = 0;
    if (!eglChooseConfig(display, attrs, &config, 1, &count) || !count) { throw std::runtime_error("EGL config"); }
    const EGLint version[] = {EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE};
    EGLContext context = eglCreateContext(display, config, EGL_NO_CONTEXT, version);
    const EGLint size[] = {EGL_WIDTH, 1, EGL_HEIGHT, 1, EGL_NONE};
    EGLSurface surface = eglCreatePbufferSurface(display, config, size);
    if (!eglMakeCurrent(display, surface, surface, context)) { throw std::runtime_error("EGL context"); }
}
}

int main(int argc, char** argv) {
    if (argc < 2) { return 2; }
    startGL();
    onp::installSpineTextureBridge();
    const std::string root = argv[1];
    bool ok = replayMatches(root, "home_002_mujica_01_studio_0101/20002", Scene::original);
    ok &= replayMatches(root, "home_003_yumemita_01_vrfloor_03/30001", Scene::original);
    ok &= replayMatches(root, "home_001_mygo_01_cafe_0101/10001", Scene::hideTaki);
    ok &= replayMatches(root, "home_003_yumemita_01_vrfloor_03/30001", Scene::noCharacters);
    ok &= replayMatches(root, "home_002_mujica_01_studio_0101/20002", Scene::loopFirst);
    // This scene includes static attachments whose residents have no entrance clip.
    ok &= replayMatches(root, "home_005_ikka_02_living-dormitory_0202/50007", Scene::original);
    if (ok) { std::puts("PASS: rewound Android Spot poses match a cold start"); }
    return ok ? 0 : 1;
}
