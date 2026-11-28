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

# Chord-aware upper melody pools (ordered low-to-high for stepwise motion)
# Strong beats favor chord tones; passing steps include scale neighbors
CHORD_MELODY_POOLS = [
    [71, 72, 74, 76, 79, 83, 84],  # Over Cmaj7: B4, C5, D5, E5, G5, B5, C6
    [69, 72, 74, 76, 79, 81, 84],  # Over Am7:   A4, C5, D5, E5, G5, A5, C6
    [69, 72, 74, 76, 77, 81, 84],  # Over Fmaj7: A4, C5, D5, E5, F5, A5, C6
    [71, 74, 76, 79, 81, 83, 86],  # Over G6:    B4, D5, E5, G5, A5, B5, D6
]

STRONG_INDICES = {0, 2, 3, 4, 6}  # Consonant/chord-leaning positions in each pool


def pick_stepwise_note(pool, current_idx, prefer_strong=False):
    if current_idx is None:
        candidates = list(STRONG_INDICES) if prefer_strong else list(range(len(pool)))
        valid = [i for i in candidates if 0 <= i < len(pool)]
        idx = random.choice(valid)
        return pool[idx], idx

    # Stepwise weights: stay/step by 1 is most common, occasional leap of 2
    step_choices = [
        (-2, 0.12),
        (-1, 0.34),
        (0, 0.14),
        (1, 0.30),
        (2, 0.10),
    ]
    weighted = []
    for delta, weight in step_choices:
        nxt = current_idx + delta
        if 0 <= nxt < len(pool):
            bonus = 1.4 if (prefer_strong and nxt in STRONG_INDICES) else 1.0
            weighted.append((nxt, weight * bonus))

    total = sum(w for _, w in weighted)
    r = random.uniform(0, total)
    acc = 0.0
    for nxt, w in weighted:
        acc += w
        if r <= acc:
            return pool[nxt], nxt

    fallback = max(0, min(len(pool) - 1, current_idx))
    return pool[fallback], fallback


def open_output():
    names = mido.get_output_names()
    if not names:
        raise RuntimeError("No MIDI output port found. Enable IAC/loopMIDI or FluidSynth.")
    return mido.open_output(names[0])


def play_jrpg_bgm(bpm=112, bars=8):
    step_dur = 60.0 / bpm / 2  # Eighth-note step in seconds
    port = open_output()
    mel_idx = 2  # Start near middle of the melody range

    try:
        for bar in range(bars):
            chord_i = bar % len(CHORDS)
            chord = CHORDS[chord_i]
            mel_pool = CHORD_MELODY_POOLS[chord_i]
            root = chord[0] - 24  # Bass two octaves below

            # Bass note on beat 1
            port.send(mido.Message("note_on", note=root, velocity=85, channel=1))
            bass_off_step = 4  # Hold for half a bar

            for step in range(8):
                # Arpeggio pattern (up-down feel with slight variation)
                arp_note = chord[step % len(chord)] + (12 if step in (6, 7) and random.random() < 0.4 else 0)
                arp_vel = 72 if step % 2 == 0 else 56
                port.send(mido.Message("note_on", note=arp_note, velocity=arp_vel, channel=0))

                # Chord-aware, stepwise melody on beats/key eighth-notes
                mel_note = None
                trigger_prob = 0.75 if step in (0, 4) else 0.55
                if step in (0, 2, 4, 6) and random.random() < trigger_prob:
                    prefer_strong = step in (0, 4)
                    mel_note, mel_idx = pick_stepwise_note(
                        mel_pool, mel_idx, prefer_strong=prefer_strong
                    )
                    mel_vel = 90 if step in (0, 4) else 76
                    port.send(mido.Message("note_on", note=mel_note, velocity=mel_vel, channel=2))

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