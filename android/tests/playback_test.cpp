// Run the production render thread with a recording stage and a windowless EGL driver.
#include "engine.h"
#include <iostream>
#include <stdexcept>

using namespace std::chrono_literals;

namespace {
struct Frame {
    std::string dir;
    double time;
    unsigned rewinds;
    bool cast;
    float screenX;
};

std::mutex gate;
std::condition_variable changed;
std::vector<Frame> frames;
unsigned permits, rewinds, failedLoads;
bool staleBuilt;
bool freeRunning;
int gpu;

void expect(bool ok, const char* message) {
    if (!ok) { throw std::runtime_error(message); }
}

// Each draw publishes its frame, then waits so test callbacks land between renders.
Frame readFrame(unsigned index, const char* timeout = "no frame after surface/settings became ready") {
    std::unique_lock<std::mutex> lock(gate);
    permits = index;
    changed.notify_all();
    if (!changed.wait_for(lock, 1s, [&] { return frames.size() > index; })) {
        throw std::runtime_error(timeout);
    }
    return frames[index];
}

struct Fixture {
    ANativeWindow window;
    onp::Engine engine{"spots"};
    onp::EngineSettings settings;
    Fixture() {
        std::lock_guard<std::mutex> lock(gate);
        frames.clear();
        permits = rewinds = failedLoads = 0;
        freeRunning = staleBuilt = false;
        settings.spotDir = "chosen";
        settings.showCharacters = false;
    }
    ~Fixture() {
        {
            std::lock_guard<std::mutex> lock(gate);
            freeRunning = true;
            changed.notify_all();
        }
        engine.stop();
    }
    void present() {
        engine.setSettings(settings);
        engine.setVisible(true);
        engine.setSurface(&window);
        engine.start();
    }
};

// A stationary landmark must follow both page directions even with little yaw.
void portraitPages() {
    Fixture run;
    run.window = {1080, 2400};
    run.settings.spotDir = "narrow-turn";
    run.present();
    auto center = readFrame(0).screenX;
    constexpr float minTravel = 0.06f;
    constexpr int transitionFrames = 12;
    run.engine.setPage(0.5f);
    auto right = readFrame(transitionFrames).screenX;
    expect(center - right >= minTravel, "right page barely moves the portrait wallpaper");

    run.engine.setPage(-0.5f);
    auto left = readFrame(2 * transitionFrames).screenX;
    expect(left - center >= minTravel, "left page barely moves the portrait wallpaper");

    run.settings.parallax = false;
    run.engine.setSettings(run.settings);
    expect(std::abs(readFrame(2 * transitionFrames + 1).screenX - center) < 0.001f,
           "disabled page motion changed framing");
}

void replayOnReturn() {
    Fixture run;
    run.present();
    auto first = readFrame(0);
    auto playing = readFrame(1);
    expect(playing.time > first.time, "animation never advanced");

    run.engine.setVisible(false);
    run.engine.setVisible(true);
    auto resumed = readFrame(2);
    expect(resumed.time == 0 && resumed.rewinds == playing.rewinds + 1,
           "quick hide/show presented the old timeline");
    run.engine.setVisible(true);
    auto repeated = readFrame(3);
    expect(repeated.time > 0 && repeated.rewinds == resumed.rewinds,
           "duplicate visibility callback restarted playback");
}

void settingsBeforeSurface() {
    Fixture run;
    run.engine.setSettings(run.settings);
    run.engine.setVisible(true);
    run.engine.start();
    // The acknowledgement forces a render iteration before EGL exists.
    run.engine.prepareForScreenOff();
    run.engine.setSurface(&run.window);
    auto frame = readFrame(0);
    expect(frame.dir == "chosen" && !frame.cast && frame.time == 0,
           "first draw lost the pending scene or character settings");
}

void initialCharacters() {
    Fixture run;
    run.present();
    expect(!readFrame(0).cast, "newly loaded stage ignored hidden characters");
}

void pendingStage() {
    Fixture run;
    run.present();
    auto playing = readFrame(1);
    run.engine.setVisible(false);
    run.settings.spotDir = "unavailable";
    run.engine.setSettings(run.settings);
    run.engine.setVisible(true);
    {
        std::unique_lock<std::mutex> lock(gate);
        permits = 2;
        changed.notify_all();
        expect(changed.wait_for(lock, 1s, [] { return failedLoads != 0; }), "load failure not exercised");
    }
    run.settings.spotDir = "ready";
    run.engine.setSettings(run.settings);
    auto ready = readFrame(2);
    expect(ready.dir == "ready" && ready.time == 0 && ready.rewinds == playing.rewinds + 1,
           "failed stage load consumed visible replay");
}

void overlappingSwaps() {
    Fixture run;
    run.present();
    readFrame(1);
    run.engine.setVisible(false);
    run.engine.setNextSpot("first");
    run.engine.prepareForScreenOff();
    expect(readFrame(2).dir == "first", "first swap missed");

    // The bounded caller wait can expire during a slow upload/present.
    run.engine.setNextSpot("second");
    run.engine.prepareForScreenOff();
    expect(readFrame(3, "earlier acknowledgement erased the later swap").dir == "second", "wrong later swap");
}

void stalePreload() {
    Fixture run;
    run.engine.setNextSpot("stale");
    run.present();
    readFrame(2);
    {
        std::lock_guard<std::mutex> lock(gate);
        expect(staleBuilt, "stale stage was never preloaded");
    }
    run.engine.setVisible(false);
    run.engine.setNextSpot("selected");
    run.engine.prepareForScreenOff();
    expect(readFrame(3).dir == "selected", "stale preload displaced shared selection");
}

void hiddenSwap() {
    Fixture run;
    run.present();
    readFrame(1);
    run.engine.setVisible(false);
    run.engine.setNextSpot("next");
    // The render thread receives the swap while it is finishing the old frame.
    run.engine.prepareForScreenOff();
    auto hidden = readFrame(2);
    {
        std::lock_guard<std::mutex> lock(gate);
        permits = 3;
        changed.notify_all();
    }
    expect(hidden.dir == "next" && hidden.time == 0, "hidden swap used a stale scene");
    run.settings.spotDir = "next";
    run.engine.setSettings(run.settings);
    run.engine.setVisible(true);
    auto visible = readFrame(3);
    expect(visible.dir == "next" && visible.time == 0 && visible.rewinds == hidden.rewinds + 1,
           "hidden swap consumed visible replay");
}
} // namespace

// The stage records playback values at the same point as the real GLES draw.
namespace onp {
Stage::Stage(const std::string&, const std::string& name) : dir(name), data{} {
    data.situation.originalOffset = {0, 0, 5};
    if (name == "narrow-turn") {
        data.situation.maxLeftShift = 0;
        data.situation.maxRightShift = 0.5f;
    }
    if (name == "stale") {
        std::lock_guard<std::mutex> lock(gate);
        staleBuilt = true;
    }
    if (name == "unavailable") {
        std::lock_guard<std::mutex> lock(gate);
        ++failedLoads;
        changed.notify_all();
        throw std::runtime_error("stage unavailable");
    }
}
Stage::~Stage() = default;
void Stage::setCharactersVisible(bool v) { charactersVisible = v; }
void Stage::setHiddenMembers(const std::set<std::string>&) {}
void Stage::resetToStart() { ++rewinds; clock = 0; }
bool Stage::advance(double delta, bool) { clock += delta; return false; }
void installSpineTextureBridge() {}
bool GLContext::init(std::string&) { return true; }
void GLContext::shutdown() {}
bool GLTarget::resize(GLContext&, int w, int h) { width = w; height = h; return true; }
void GLTarget::release() {}
void drawStage(GLContext&, GLTarget&, Stage& stage, const Mat4& view, const Mat4& projection,
               const Mat4&, bool, GLuint) {
    Vec4 point = mul(projection * view, {0, 0, -5, 1});
    float screenX = (1 + point.x / point.w) / 2;
    std::unique_lock<std::mutex> lock(gate);
    frames.push_back({stage.dir, stage.clock, rewinds, stage.charactersVisible, screenX});
    changed.notify_all();
    changed.wait(lock, [] { return freeRunning || permits >= frames.size(); });
}
} // namespace onp

extern "C" {
EGLDisplay eglGetDisplay(EGLNativeDisplayType) { return &gpu; }
EGLBoolean eglInitialize(EGLDisplay, EGLint*, EGLint*) { return EGL_TRUE; }
EGLBoolean eglChooseConfig(EGLDisplay, const EGLint*, EGLConfig* config, EGLint, EGLint* count) {
    *config = &gpu; *count = 1; return EGL_TRUE;
}
EGLContext eglCreateContext(EGLDisplay, EGLConfig, EGLContext, const EGLint*) { return &gpu; }
EGLSurface eglCreateWindowSurface(EGLDisplay, EGLConfig, EGLNativeWindowType, const EGLint*) { return &gpu; }
EGLBoolean eglMakeCurrent(EGLDisplay, EGLSurface, EGLSurface, EGLContext) { return EGL_TRUE; }
EGLBoolean eglDestroySurface(EGLDisplay, EGLSurface) { return EGL_TRUE; }
EGLBoolean eglDestroyContext(EGLDisplay, EGLContext) { return EGL_TRUE; }
EGLBoolean eglSwapBuffers(EGLDisplay, EGLSurface) { return EGL_TRUE; }
EGLBoolean eglTerminate(EGLDisplay) { return EGL_TRUE; }
void glFinish() {}
}

int main() {
    unsigned failures = 0;
    for (auto test : {portraitPages, replayOnReturn, settingsBeforeSurface, initialCharacters, hiddenSwap, stalePreload, pendingStage, overlappingSwaps}) {
        try { test(); }
        catch (const std::exception& error) { std::cerr << error.what() << '\n'; ++failures; }
    }
    if (failures) { return 1; }
    std::cout << "Wallpaper playback: visibility, initial settings, hidden shuffle passed\n";
}
