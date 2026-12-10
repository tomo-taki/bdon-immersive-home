package com.bdon.immersivehome;

final class TiltPose {
    private final float[] neutral = new float[9];
    private boolean calibrated;
    private float yaw, pitch;

    void update(float[] rotation) {
        if (!calibrated) {
            System.arraycopy(rotation, 0, neutral, 0, neutral.length);
            calibrated = true;
        }

        // Express the screen normal in the reference pose's coordinate system.
        float x = forwardAlong(rotation, 0);
        float y = forwardAlong(rotation, 1);
        float z = forwardAlong(rotation, 2);
        yaw = (float) Math.toDegrees(Math.atan2(x, z));
        pitch = (float) Math.toDegrees(Math.atan2(-y, Math.hypot(x, z)));
    }

    private float forwardAlong(float[] rotation, int axis) {
        return neutral[axis] * rotation[2] + neutral[axis + 3] * rotation[5]
                + neutral[axis + 6] * rotation[8];
    }

    float yaw() { return yaw; }
    float pitch() { return pitch; }

    void reset() {
        calibrated = false;
        yaw = pitch = 0;
    }
}
