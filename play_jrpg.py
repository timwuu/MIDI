import random
import time
import mido

# Chord progressions in C major (MIDI note numbers)
CHORDS = [
    [60, 64, 67, 71],  # Cmaj7
    [57, 60, 64, 67],  # Am7
    [53, 57, 60, 64],  # Fmaj7
    [55, 59, 62, 67],  # G6
]

# C major pentatonic
MELODY_POOL = [72, 74, 76, 79, 81, 84]  # C5, D5, E5, G5, A5, C6
# Full C Major (Diatonic)
MELODY_POOL = [72, 74, 76, 77, 79, 81, 83, 84] #C 5, D5, E5, F5, G5, A5, B5, C6
# Higher Sparkle / Music Box
# MELODY_POOL = [84, 86, 88, 91, 93, 96] # C6, D6, E6, G6, A6, C7
# Lydian / Floating JRPG	
# MELODY_POOL = [72, 74, 76, 78, 79, 81, 83, 84] # C5, D5, E5, F#5, G5, A5, B5, C6


def open_output():
    names = mido.get_output_names()
    if not names:
        raise RuntimeError("No MIDI output port found. Enable IAC/loopMIDI or FluidSynth.")
    return mido.open_output(names[0])


def play_jrpg_bgm(bpm=112, bars=8):
    step_dur = 60.0 / bpm / 2  # Eighth-note step in seconds
    port = open_output()

    try:
        for bar in range(bars):
            chord = CHORDS[bar % len(CHORDS)]
            root = chord[0] - 24  # Bass two octaves below

            # Bass note on beat 1
            port.send(mido.Message("note_on", note=root, velocity=85, channel=1))
            bass_off_step = 4  # Hold for half a bar

            for step in range(8):
                # Arpeggio pattern (up-down feel with slight variation)
                arp_note = chord[step % len(chord)] + (12 if step in (6, 7) and random.random() < 0.4 else 0)
                arp_vel = 72 if step % 2 == 0 else 56
                port.send(mido.Message("note_on", note=arp_note, velocity=arp_vel, channel=0))

                # Occasional lyrical melody note on off-beats or strong steps
                mel_note = None
                if step in (0, 3, 5) and random.random() < 0.65:
                    mel_note = random.choice(MELODY_POOL)
                    port.send(mido.Message("note_on", note=mel_note, velocity=88, channel=2))

                time.sleep(step_dur * 0.85)

                port.send(mido.Message("note_off", note=arp_note, velocity=0, channel=0))
                if mel_note is not None:
                    port.send(mido.Message("note_off", note=mel_note, velocity=0, channel=2))

                if step == bass_off_step:
                    port.send(mido.Message("note_off", note=root, velocity=0, channel=1))

                time.sleep(step_dur * 0.15)

            port.send(mido.Message("note_off", note=root, velocity=0, channel=1))
    finally:
        port.send(mido.Message("control_change", control=123, value=0))  # All notes off
        port.close()


if __name__ == "__main__":
    play_jrpg_bgm( bars=640)