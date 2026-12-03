package com.bdon.immersivehome;

/** A lock or home wallpaper can be shown before the device becomes interactive. */
final class PlaybackVisibility {
    enum Event { SHOWN, HIDDEN, SCREEN_ON, SCREEN_OFF }
    enum Change { NONE, PLAY, PAUSE }

    private boolean shown;
    private boolean interactive;

    Change update(Event event) {
        boolean wasPlaying = shown && interactive;
        switch (event) {
            case SHOWN:      shown = true; break;
            case HIDDEN:     shown = false; break;
            case SCREEN_ON:  interactive = true; break;
            case SCREEN_OFF: interactive = false; break;
        }

        boolean playing = shown && interactive;
        if (playing == wasPlaying) {
            return Change.NONE;
        }
        return playing ? Change.PLAY : Change.PAUSE;
    }
}
