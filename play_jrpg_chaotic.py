import time
import mido

# Gentle music-box scale in C major / pentatonic-leaning upper register (MIDI notes)
# C5, D5, E5, G5, A5, C6, D6, E6, G6, A6
MUSIC_BOX_SCALE = [72, 74, 76, 79, 81, 84, 86, 88, 91, 93]

# Consonant anchor indices in MUSIC_BOX_SCALE (C and G tones)
ANCHOR_INDICES = {0, 3, 5, 8}


def logistic_step(x: float, r: float = 3.92) -> float:
    """Advance the logistic map one step in (0, 1)."""
    return r * x * (1.0 - x)


def open_output():
    names = mido.get_output_names()
    if not names:
        raise RuntimeError("No MIDI output port found. Enable IAC/loopMIDI or FluidSynth.")
    return mido.open_output(names[0])


def play_chaos_music_box(
    bpm: int = 96,
    steps: int = 128,
    x_init: float = 0.37,
    r: float = 3.92,
):
    # Sixteenth-note grid for delicate music-box patterns
    step_dur = 60.0 / bpm / 4.0
    port = open_output()
    x = x_init
    idx = len(MUSIC_BOX_SCALE) // 2

    try:
        for s in range(steps):
            is_downbeat = (s % 4 == 0)
            is_bar_start = (s % 16 == 0)

            # Evolve state 1: rhythm / trigger decision
            x = logistic_step(x, r=r)
            # Higher density on downbeats/bar starts; sparser on off-sixteenths
            threshold = 0.28 if is_bar_start else (0.42 if is_downbeat else 0.72)
            play_note = x > threshold

            # Evolve state 2: pitch & velocity when a note triggers
            x = logistic_step(x, r=r)
            if play_note:
                # Map x in (0, 1) to a step delta in {-2, -1, 0, +1, +2}
                delta = int(x * 5) - 2
                nxt = max(0, min(len(MUSIC_BOX_SCALE) - 1, idx + delta))

                # Gently pull toward consonant anchor notes on bar starts
                if is_bar_start and nxt not in ANCHOR_INDICES:
                    closest_anchor = min(ANCHOR_INDICES, key=lambda a: abs(a - nxt))
                    nxt = closest_anchor

                idx = nxt
                note = MUSIC_BOX_SCALE[idx]

                # Advance once more for soft music-box velocity (45..82)
                x = logistic_step(x, r=r)
                vel_base = 64 if is_downbeat else 50
                velocity = max(35, min(90, int(vel_base + (x - 0.5) * 28)))

                port.send(mido.Message("note_on", note=note, velocity=velocity, channel=0))
                time.sleep(step_dur * 0.75)
                port.send(mido.Message("note_off", note=note, velocity=0, channel=0))
                time.sleep(step_dur * 0.25)
            else:
                time.sleep(step_dur)
    finally:
        port.send(mido.Message("control_change", control=123, value=0))
        port.close()


if __name__ == "__main__":
    play_chaos_music_box()