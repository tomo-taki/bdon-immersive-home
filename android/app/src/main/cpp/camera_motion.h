#pragma once

#include <algorithm>
#include "onp_spot.h"

namespace onp {

// Fit the whole page range inside the measured square frame. Keep the
// same lens through a swipe so changing pages never pumps the zoom.
inline float pagePan(const SpotData& data, Mat4& projection, float aspect, float page, float px) {
    if (aspect >= 1) {
        return 0;
    }

    constexpr float kCoverageFloor = 0.7f; // Coverage.minZoom in the Spot exporter
    constexpr float kSideTravel = 0.18f;
    float squareZoom = data.cover.zoomFor(1);
    float squareFov = fitFov(data.situation, 1, 1);
    float squareScale = 1 / (squareZoom * std::tan(squareFov * kDeg / 2));
    if (squareZoom <= kCoverageFloor && projection.c[1].y <= squareScale) {
        return 0;
    }

    float crop = std::fmax(1.0f, squareScale / projection.c[1].y);
    projection.c[0].x *= crop;
    projection.c[1].y *= crop;

    // A screen spans two clip units. Supplement only the missing yaw travel.
    const auto& scene = data.situation;
    float limit = page > 0 ? scene.maxRightShift : scene.maxLeftShift;
    float turn = std::tan(std::abs(px) * limit * kDeg) * projection.c[0].x;
    float desired = std::abs(page) * kSideTravel * 2;
    float margin = std::fmax(0.0f, projection.c[0].x / squareScale - 1);
    return std::copysign(std::clamp(desired - turn, 0.0f, margin), page);
}

class GyroMotion {
public:
    static GyroMotion fromJson(const json& situation) {
        GyroMotion gyro;
        gyro.gain_ = positive(situation, "gyroSensitivity");
        gyro.threshold_ = positive(situation, "gyroThreshold");
        gyro.left_ = positive(situation, "maxGyroLeftShift");
        gyro.right_ = positive(situation, "maxGyroRightShift");
        gyro.up_ = positive(situation, "maxGyroUpShift");
        gyro.down_ = positive(situation, "maxGyroDownShift");
        return gyro;
    }

    Vec2 angles(Vec2 tilt) const {
        return {angle(tilt.x, left_, right_), angle(tilt.y, down_, up_)};
    }

private:
    static float positive(const json& source, const char* key) {
        return std::fmax(0.0f, valueOr(source, key, 0.0f));
    }

    float angle(float degrees, float negative, float positive) const {
        if (!std::isfinite(degrees)) {
            return 0;
        }
        float outside = std::fmax(0.0f, std::abs(degrees) - threshold_);
        return std::clamp(std::copysign(outside * gain_, degrees), -negative, positive);
    }

    float gain_ = 0, threshold_ = 0;
    float left_ = 0, right_ = 0, up_ = 0, down_ = 0;
};

} // namespace onp
