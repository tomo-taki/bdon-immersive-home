package com.bdon.immersivehome;

import static com.bdon.immersivehome.PlaybackVisibility.Change.*;
import static com.bdon.immersivehome.PlaybackVisibility.Event.*;

final class PlaybackVisibilityTest {
    private static void expect(PlaybackVisibility state, PlaybackVisibility.Event event,
                               PlaybackVisibility.Change expected) {
        PlaybackVisibility.Change actual = state.update(event);
        if (actual != expected) {
            throw new AssertionError(event + " returned " + actual + ", expected " + expected);
        }
    }

    public static void main(String[] args) {
        PlaybackVisibility home = new PlaybackVisibility();
        expect(home, SCREEN_ON, NONE);
        expect(home, SHOWN, PLAY);
        expect(home, SHOWN, NONE);
        expect(home, HIDDEN, PAUSE);
        expect(home, HIDDEN, NONE);
        expect(home, SHOWN, PLAY);

        // Some lock screens keep their wallpaper visible while the display sleeps.
        expect(home, SCREEN_OFF, PAUSE);
        expect(home, SCREEN_ON, PLAY);
        expect(home, SHOWN, NONE);

        // Waking into a covered app waits for the subsequent return to Home.
        expect(home, HIDDEN, PAUSE);
        expect(home, SCREEN_OFF, NONE);
        expect(home, SCREEN_ON, NONE);
        expect(home, SHOWN, PLAY);

        // Android can also deliver the lock visibility callback before screen-on.
        PlaybackVisibility lock = new PlaybackVisibility();
        expect(lock, SHOWN, NONE);
        expect(lock, SCREEN_ON, PLAY);
        expect(lock, SCREEN_OFF, PAUSE);
        expect(lock, HIDDEN, NONE);
        expect(lock, SHOWN, NONE);
        expect(lock, SCREEN_ON, PLAY);
        System.out.println("Playback visibility: wake, Home return and duplicate callbacks passed");
    }
}
