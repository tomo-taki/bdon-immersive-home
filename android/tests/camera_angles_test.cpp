#include "camera_motion.h"
#include <cstdlib>
#include <iostream>

using namespace onp;

static void expect(float actual, float expected) {
    if (!std::isfinite(actual) || std::abs(actual - expected) > 0.001f) {
        std::cerr << "Expected " << expected << ", got " << actual << '\n';
        std::exit(1);
    }
}

static void cropBounds() {
    SpotData spot;
    spot.situation.originalOffset = {0, 0, 4};
    spot.cover = {{0.5625f, 0.75f, 1}, {0.8f, 0.79f, 0.77f}};
    auto cam = spotCamera(spot, 1080, 1920);
    float pan = pagePan(spot, cam.projection, 0.5625f, -1, -1);
    auto square = spotCamera(spot, 1920, 1920);
    if (pan >= 0 || cam.projection.c[1].y < square.projection.c[1].y - 0.001f) {
        std::cerr << "page crop exceeds the measured vertical coverage\n";
        std::exit(1);
    }

    // A clamped coverage sample cannot guarantee any additional room.
    spot.cover.zoom = {0.7f, 0.7f, 0.7f};
    cam = spotCamera(spot, 1080, 1920);
    expect(pagePan(spot, cam.projection, 0.5625f, 1, 1), 0);
    expect(pagePan(spot, cam.projection, 1, 1, 1), 0);
}

int main() {
    cropBounds();
    auto tilt = GyroMotion::fromJson({
        {"gyroSensitivity", 0.1f}, {"gyroThreshold", 0.5f},
        {"maxGyroLeftShift", 1.0f}, {"maxGyroRightShift", 5.0f},
        {"maxGyroUpShift", 2.0f}, {"maxGyroDownShift", 0.5f},
    });
    auto subtle = tilt.angles({10.5f, -2.5f});
    expect(subtle.x, 1.0f);
    expect(subtle.y, -0.2f);
    auto limited = tilt.angles({-90, 90});
    expect(limited.x, -1);
    expect(limited.y, 2);
    expect(tilt.angles({0.4f, -0.4f}).x, 0);
    expect(tilt.angles({0.4f, -0.4f}).y, 0);
    expect(GyroMotion::fromJson(json::object()).angles({90, 90}).x, 0);

    // Vertical tilt still moves a tall phone, where cursor pitch can be zero.
    SpotData spot;
    spot.situation.originalOffset = {0, 0, 4};
    spot.situation.defaultPositionOffset = {0, 0, 2};
    spot.situation.maxUpShift = 5;
    auto idle = spotCamera(spot, 1080, 2400);
    auto moved = spotCamera(spot, 1080, 2400, 0, 0, limited);
    if (std::abs(moved.view.c[2].y - idle.view.c[2].y) < 0.01f) {
        return 1;
    }
    expect(moved.sortViewProjection.c[2].y, idle.sortViewProjection.c[2].y);
    std::cout << "PASS: authored tilt parameters and independent portrait camera pitch\n";
}
