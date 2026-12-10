#include <array>
#include <cstdio>
#include <stdexcept>

#include <EGL/egl.h>
#include "gl_renderer.h"
#include "gl_stage.h"

namespace {
constexpr int imageSize = 64;
constexpr int channelBits = 8;

void startGL() {
    EGLDisplay display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
    if (!eglInitialize(display, nullptr, nullptr)) {
        throw std::runtime_error("EGL display");
    }
    const EGLint attributes[] = {EGL_RENDERABLE_TYPE, EGL_OPENGL_ES3_BIT,
        EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RED_SIZE, channelBits,
        EGL_GREEN_SIZE, channelBits, EGL_BLUE_SIZE, channelBits, EGL_NONE};
    EGLConfig config;
    EGLint count = 0;
    if (!eglChooseConfig(display, attributes, &config, 1, &count) || !count) {
        throw std::runtime_error("EGL config");
    }
    const EGLint version[] = {EGL_CONTEXT_CLIENT_VERSION, 3, EGL_NONE};
    EGLContext context = eglCreateContext(display, config, EGL_NO_CONTEXT, version);
    const EGLint dimensions[] = {EGL_WIDTH, imageSize, EGL_HEIGHT, imageSize, EGL_NONE};
    EGLSurface surface = eglCreatePbufferSurface(display, config, dimensions);
    if (!eglMakeCurrent(display, surface, surface, context)) {
        throw std::runtime_error("EGL context");
    }
}
}

int main(int argc, char** argv) {
    if (argc != 2) {
        return 2;
    }
    startGL();
    onp::installSpineTextureBridge();
    onp::GLContext renderer;
    std::string error;
    if (!renderer.init(error)) {
        throw std::runtime_error(error);
    }
    onp::GLTarget target;
    if (!target.make(renderer, imageSize, imageSize)) {
        throw std::runtime_error("GL target");
    }
    const auto view = onp::lookAt({0, 0, 1}, {0, 0, 0});
    const auto projection = onp::perspective(32, 1, 0.3f, 100);
    struct Case { const char* name; std::array<unsigned char, 3> color; };
    const Case cases[] = {{"default", {0, 255, 0}}, {"writes", {0, 255, 0}},
                          {"read-only", {255, 0, 0}}, {"after-writers", {0, 255, 0}}};
    int failures = 0;
    for (const auto& test : cases) {
        onp::Stage stage(argv[1], std::string(test.name) + "/1");
        onp::drawStage(renderer, target, stage, view, projection, projection * view, false, 0);
        std::array<unsigned char, 4> pixel{};
        glReadPixels(imageSize / 2, imageSize / 2, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, pixel.data());
        if (std::equal(test.color.begin(), test.color.end(), pixel.begin())) {
            continue;
        }
        ++failures;
        std::fprintf(stderr, "%s: got (%u, %u, %u), expected (%u, %u, %u)\n", test.name,
                     pixel[0], pixel[1], pixel[2], test.color[0], test.color[1], test.color[2]);
    }
    target.release();
    renderer.shutdown();
    if (failures) {
        return 1;
    }
    std::puts("PASS: cutout depth writes and decoration pass on GLES");
}
