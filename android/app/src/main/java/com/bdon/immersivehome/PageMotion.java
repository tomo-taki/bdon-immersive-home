package com.bdon.immersivehome;

/** Prefer launcher offsets; step the camera on horizontal swipes if they stay static. */
final class PageMotion {
    private static final float SWIPE_STEP = 0.5f;
    private static final float HORIZONTAL_BIAS = 1.5f;
    private static final float OFFSET_EPSILON = 0.0001f;

    private float position;
    private float lastOffset = Float.NaN;
    private boolean tracking;
    private boolean offsetDuringSwipe;
    private float downX, downY;
    private float pendingStep;

    float position() { return position; }

    void offset(float value, float step) {
        if (!Float.isFinite(value) || value < 0 || value > 1) {
            return;
        }
        if (Float.isNaN(lastOffset)) {
            if (step > 0 && step <= 1) {
                position = value * 2 - 1;
            }
        } else if (Math.abs(value - lastOffset) > OFFSET_EPSILON) {
            offsetDuringSwipe = tracking;
            pendingStep = 0;
            position = value * 2 - 1;
        }
        lastOffset = value;
    }

    void begin(float x, float y) {
        tracking = true;
        offsetDuringSwipe = false;
        downX = x;
        downY = y;
    }

    void end(float x, float y, float minDistance) {
        if (!tracking) {
            return;
        }
        tracking = false;
        if (offsetDuringSwipe) {
            return;
        }
        float dx = x - downX;
        float dy = y - downY;
        if (Math.abs(dx) >= minDistance && Math.abs(dx) > Math.abs(dy) * HORIZONTAL_BIAS) {
            pendingStep += Math.copySign(SWIPE_STEP, -dx);
        }
    }

    void settleSwipe() {
        position = Math.max(-1, Math.min(1, position + pendingStep));
        pendingStep = 0;
    }

    void cancel() {
        tracking = false;
        pendingStep = 0;
    }
}
