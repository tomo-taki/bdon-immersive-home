package com.bdon.immersivehome;

import java.util.function.UnaryOperator;

/** The service's home and lock engines receive the same screen broadcasts on the main thread. */
final class WakeShuffle {
    private String next;
    private String selected;

    String preload(String current, UnaryOperator<String> pick) {
        if (selected != null) {
            return null;
        }
        if (next == null || next.equals(current)) {
            next = pick.apply(current);
        }
        return next;
    }

    String forWake(String current, UnaryOperator<String> pick) {
        if (selected == null) {
            selected = preload(current, pick);
            next = null;
        }
        return selected;
    }

    void screenOn() {
        selected = null;
    }
}
