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
CHORD_MELODY_POOLS = [
    [71, 72, 74, 76, 79, 83, 84],  # Over Cmaj7: B4, C5, D5, E5, G5, B5, C6
    [69, 72, 74, 76, 79, 81, 84],  # Over Am7:   A4, C5, D5, E5, G5, A5, C6
    [69, 72, 74, 76, 77, 81, 84],  # Over Fmaj7: A4, C5, D5, E5, F5, A5, C6
    [71, 74, 76, 79, 81, 83, 86],  # Over G6:    B4, D5, E5, G5, A5, B5, D6
]

STRONG_INDICES = {0, 2, 3, 4, 6}

# 4-bar call-and-response blueprint:
# Each entry maps eighth-note `step` (0..7) -> (pool_index, velocity)
# Bars 0 & 1 = Call (hook + open question)
# Bars 2 & 3 = Response (varied hook + cadential resolution)
PHRASE_PATTERNS = [
    # Bar 1 (Call part A - hook): E5 (idx 3), G5 (idx 4), E5 (idx 3), D5 (idx 2)
    {0: (3, 92), 2: (4, 82), 4: (3, 88), 6: (2, 78)},
    # Bar 2 (Call part B - open lift): A5 (idx 5), G5 (idx 4), A5 (idx 5)
    {0: (5, 90), 3: (4, 80), 5: (5, 84)},
    # Bar 3 (Response part A - varied hook over Fmaj7): A5 (idx 5), G5 (idx 4), F5 (idx 4), E5 (idx 3)
    {0: (5, 92), 2: (4, 82), 4: (4, 86), 6: (3, 78)},
    # Bar 4 (Response part B - resolution toward C5/E5): D5 (idx 2), C5 (idx 1), E5 (idx 3)
    {0: (2, 88), 3: (1, 82), 6: (3, 90)},
]


def pick_stepwise_note(pool, current_idx, prefer_strong=False):
    if current_idx is None:
        candidates = list(STRONG_INDICES) if prefer_strong else list(range(len(pool)))
        valid = [i for i in candidates if 0 <= i < len(pool)]
        idx = random.choice(valid)
        return pool[idx], idx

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


def play_jrpg_bgm(bpm=112, bars=8, motif_variation=0.2):
    """
    motif_variation (0.0 to 1.0): probability of slightly varying a motif note
    using stepwise motion instead of playing the exact planned index.
    """
    step_dur = 60.0 / bpm / 2  # Eighth-note step in seconds
    port = open_output()
    mel_idx = 3

    try:
        for bar in range(bars):
            phrase_pos = bar % 4
            chord_i = bar % len(CHORDS)
            chord = CHORDS[chord_i]
            mel_pool = CHORD_MELODY_POOLS[chord_i]
            pattern = PHRASE_PATTERNS[phrase_pos]
            root = chord[0] - 24  # Bass two octaves below

            # Bass note on beat 1
            port.send(mido.Message("note_on", note=root, velocity=85, channel=1))
            bass_off_step = 4

            for step in range(8):
                # Arpeggio pattern (up-down feel with slight variation)
                arp_note = chord[step % len(chord)] + (12 if step in (6, 7) and random.random() < 0.4 else 0)
                arp_vel = 72 if step % 2 == 0 else 56
                port.send(mido.Message("note_on", note=arp_note, velocity=arp_vel, channel=0))

                # Call-and-response motif with subtle stepwise variation
                mel_note = None
                if step in pattern:
                    planned_idx, mel_vel = pattern[step]
                    if random.random() < motif_variation:
                        prefer_strong = step in (0, 4)
                        mel_note, mel_idx = pick_stepwise_note(
                            mel_pool, planned_idx, prefer_strong=prefer_strong
                        )
                    else:
                        mel_idx = max(0, min(len(mel_pool) - 1, planned_idx))
                        mel_note = mel_pool[mel_idx]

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
    play_jrpg_bgm(bars=640)