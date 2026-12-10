package com.bdon.immersivehome;

final class CameraInputTest {
    public static void main(String[] args) {
        PageMotion pages = new PageMotion();
        expect(pages.position(), 0);
        pages.offset(0.5f, 0);
        pages.begin(800, 400);
        pages.end(200, 420, 30);
        pages.settleSwipe();
        expect(pages.position(), 0.5f);
        pages.begin(800, 400);
        pages.end(795, 900, 30);
        pages.settleSwipe();
        expect(pages.position(), 0.5f);

        // A real launcher offset takes precedence over a pending swipe.
        pages.begin(800, 400);
        pages.end(200, 410, 30);
        pages.offset(1, 0.5f);
        pages.settleSwipe();
        expect(pages.position(), 1);
        pages.begin(200, 400);
        pages.end(800, 400, 30);
        pages.settleSwipe();
        expect(pages.position(), 0.5f);
        // Launching a different home screen can produce a fixed offset once.
        // Its subsequent swipes still need the fallback.
        pages.offset(0.5f, 0);
        expect(pages.position(), 0);
        pages.begin(800, 400);
        pages.offset(0.5f, 0);
        pages.end(200, 400, 30);
        pages.settleSwipe();
        expect(pages.position(), 0.5f);
        pages.offset(Float.NaN, 0.5f);
        expect(pages.position(), 0.5f);

        TiltPose pose = new TiltPose();
        float[] level = {1, 0, 0, 0, 1, 0, 0, 0, 1};
        pose.update(level);
        expect(pose.yaw(), 0);
        expect(pose.pitch(), 0);
        // Rotate the phone 90 degrees about its screen's vertical axis.
        pose.update(new float[]{0, 0, 1, 0, 1, 0, -1, 0, 0});
        expect(pose.yaw(), 90);
        expect(pose.pitch(), 0);
        pose.reset();
        pose.update(new float[]{0, 0, 1, 0, 1, 0, -1, 0, 0});
        expect(pose.yaw(), 0);
        pose.update(level);
        expect(pose.yaw(), -90);
        pose.reset();
        pose.update(level);
        pose.update(new float[]{1, 0, 0, 0, 0, -1, 0, 1, 0});
        expect(pose.yaw(), 0);
        expect(pose.pitch(), 90);
        System.out.println("PASS: launcher and fallback swipe precedence, relative tilt and recalibration");
    }

    private static void expect(float actual, float expected) {
        if (!Float.isFinite(actual) || Math.abs(actual - expected) > 0.001f) {
            throw new AssertionError("Expected " + expected + ", got " + actual);
        }
    }
}
