package com.bdon.immersivehome;

import android.hardware.Sensor;
import android.hardware.SensorEvent;
import android.hardware.SensorEventListener;
import android.hardware.SensorManager;
import android.view.Display;
import android.view.Surface;

/** Screen-relative attitude, sampled only while the wallpaper can draw. */
final class TiltSensor implements SensorEventListener {
    private static final int SAMPLE_PERIOD_US = 33_333;
    private static final float MIN_CHANGE_DEGREES = 0.1f;

    interface Sink { void update(float yaw, float pitch); }

    private final SensorManager manager;
    private final Sensor sensor;
    private final Display display;
    private final Sink sink;
    private final TiltPose pose = new TiltPose();
    private final float[] rotation = new float[9];
    private final float[] screen = new float[9];
    private boolean listening;
    private int orientation = -1;
    private float lastYaw, lastPitch;

    TiltSensor(SensorManager manager, Display display, Sink sink) {
        this.manager = manager;
        this.display = display;
        this.sink = sink;
        Sensor game = manager == null ? null : manager.getDefaultSensor(Sensor.TYPE_GAME_ROTATION_VECTOR);
        sensor = game != null || manager == null ? game : manager.getDefaultSensor(Sensor.TYPE_ROTATION_VECTOR);
    }

    void start() {
        if (!listening && sensor != null) {
            listening = manager.registerListener(this, sensor, SAMPLE_PERIOD_US);
        }
    }

    void stop() {
        if (!listening) {
            return;
        }
        manager.unregisterListener(this);
        listening = false;
        orientation = -1;
        pose.reset();
        lastYaw = lastPitch = 0;
        sink.update(0, 0);
    }

    @Override public void onSensorChanged(SensorEvent event) {
        if (!listening) {
            return;
        }
        int current = display == null ? Surface.ROTATION_0 : display.getRotation();
        if (current != orientation) {
            pose.reset();
            orientation = current;
        }
        SensorManager.getRotationMatrixFromVector(rotation, event.values);
        int x = SensorManager.AXIS_X;
        int y = SensorManager.AXIS_Y;
        switch (orientation) {
            case Surface.ROTATION_90: x = SensorManager.AXIS_Y; y = SensorManager.AXIS_MINUS_X; break;
            case Surface.ROTATION_180: x = SensorManager.AXIS_MINUS_X; y = SensorManager.AXIS_MINUS_Y; break;
            case Surface.ROTATION_270: x = SensorManager.AXIS_MINUS_Y; y = SensorManager.AXIS_X; break;
            default: break;
        }
        if (!SensorManager.remapCoordinateSystem(rotation, x, y, screen)) {
            return;
        }
        pose.update(screen);
        float yaw = pose.yaw(), pitch = pose.pitch();
        if (Math.abs(yaw - lastYaw) >= MIN_CHANGE_DEGREES
                || Math.abs(pitch - lastPitch) >= MIN_CHANGE_DEGREES) {
            lastYaw = yaw;
            lastPitch = pitch;
            sink.update(yaw, pitch);
        }
    }

    @Override public void onAccuracyChanged(Sensor sensor, int accuracy) {}
}
