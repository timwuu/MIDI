import time
import mido

# Warm, dreamy chord voicings in C major / Lydian-tinged music-box range (MIDI notes)
CHORD_VOICINGS = [
    [60, 64, 67, 71],  # Cmaj7:  C4, E4, G4, B4
    [57, 60, 64, 67],  # Am7:    A3, C4, E4, G4
    [53, 57, 62, 64],  # Fmaj9 (no 3rd/root clutter): F3, A3, D4, E4
    [55, 59, 62, 67],  # G6:     G3, B3, D4, G4
    [62, 65, 69, 72],  # Dm7:    D4, F4, A4, C5
    [64, 67, 71, 74],  # Em7:    E4, G4, B4, D5
]

# High music-box melody scale (C5 to A6)
MELODY_SCALE = [72, 74, 76, 79, 81, 84, 86, 88, 91, 93]


def logistic_step(x: float, r: float = 3.92) -> float:
    """Advance the logistic map one step in (0, 1)."""
    return r * x * (1.0 - x)


def open_output():
    names = mido.get_output_names()
    if not names:
        raise RuntimeError("No MIDI output port found. Enable IAC/loopMIDI or FluidSynth.")
    return mido.open_output(names[0])


def play_polyphonic_chaos_box(
    bpm: int = 96,
    bars: int = 16,
    x_init: float = 0.37,
    r: float = 3.92,
):
    # 16 sixteenth-note steps per 4/4 bar
    step_dur = 60.0 / bpm / 4.0
    port = open_output()
    x = x_init
    chord_idx = 0
    mel_idx = 4
    active_chord_notes: list[int] = []

    def release_chord():
        nonlocal active_chord_notes
        for n in active_chord_notes:
            port.send(mido.Message("note_off", note=n, velocity=0, channel=0))
        active_chord_notes = []

    try:
        total_steps = bars * 16
        for s in range(total_steps):
            step_in_bar = s % 16
            is_bar_start = step_in_bar == 0
            is_downbeat = step_in_bar % 4 == 0

            # 1. At the start of each bar, let chaos decide whether to change chord
            if is_bar_start:
                release_chord()
                x = logistic_step(x, r=r)
                if s == 0:
                    chord_idx = 0
                else:
                    # Step forward/back through CHORD_VOICINGS based on chaotic value
                    move = int(x * 3) - 1  # -1, 0, or +1
                    chord_idx = (chord_idx + move) % len(CHORD_VOICINGS)

                chord = CHORD_VOICINGS[chord_idx]
                # Slightly stagger (roll) chord notes like a real music box / harp
                for i, note in enumerate(chord):
                    x = logistic_step(x, r=r)
                    vel = max(42, min(78, int(58 + (x - 0.5) * 24)))
                    port.send(mido.Message("note_on", note=note, velocity=vel, channel=0))
                    active_chord_notes.append(note)
                    if i < len(chord) - 1:
                        time.sleep(step_dur * 0.08)

                # Optional mid-bar gentle chord re-strike on beat 3 (step 8)
            elif step_in_bar == 8:
                x = logistic_step(x, r=r)
                if x > 0.62:
                    release_chord()
                    chord = CHORD_VOICINGS[chord_idx]
                    for note in chord:
                        port.send(mido.Message("note_on", note=note, velocity=50, channel=0))
                        active_chord_notes.append(note)

            # Release chord before next bar's downbeat
            if step_in_bar == 15:
                release_chord()

            # 2. Chaotic upper melody voice (Channel 1)
            x = logistic_step(x, r=r)
            trigger_threshold = 0.30 if is_bar_start else (0.45 if is_downbeat else 0.74)
            mel_note = None

            if x > trigger_threshold:
                x = logistic_step(x, r=r)
                delta = int(x * 5) - 2  # -2..+2 scale steps
                mel_idx = max(0, min(len(MELODY_SCALE) - 1, mel_idx + delta))
                mel_note = MELODY_SCALE[mel_idx]

                x = logistic_step(x, r=r)
                mel_vel = max(45, min(88, int((68 if is_downbeat else 54) + (x - 0.5) * 24)))
                port.send(mido.Message("note_on", note=mel_note, velocity=mel_vel, channel=1))

            # Advance time and turn off melody note cleanly
            mel_hold = step_dur * (0.85 if mel_note is not None else 1.0)
            time.sleep(mel_hold)

            if mel_note is not None:
                port.send(mido.Message("note_off", note=mel_note, velocity=0, channel=1))
                time.sleep(step_dur * 0.15)
    finally:
        release_chord()
        port.send(mido.Message("control_change", control=123, value=0))
        port.close()


if __name__ == "__main__":
    play_polyphonic_chaos_box()