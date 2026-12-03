package com.bdon.immersivehome;

import java.util.function.UnaryOperator;

final class WakeShuffleTest {
    public static void main(String[] args) {
        WakeShuffle shuffle = new WakeShuffle();
        UnaryOperator<String> pick = spot -> spot.equals("A") ? "B" : "C";

        expect(shuffle.preload("A", pick), "B");
        expect(shuffle.forWake("A", pick), "B");
        // The home engine already saved B. The lock engine handles the same screen-off.
        expect(shuffle.forWake("B", pick), "B");
        shuffle.screenOn();
        expect(shuffle.forWake("B", pick), "C");
        System.out.println("Wake shuffle: both engines replay the same spot per wake");
    }

    private static void expect(String actual, String expected) {
        if (!expected.equals(actual)) {
            throw new AssertionError("Expected " + expected + ", got " + actual);
        }
    }
}
