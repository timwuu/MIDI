import random
import time
import mido

# 4-bar slow jazz progression in F major (ii - V - I - VI7alt/13 feel)
# Each entry has:
#   voicing: MIDI notes for warm jazz comping (rootless/extended style)
#   bass:    root / walking-friendly low notes
#   pool:    chord-aware pitch pool (chord tones + color extensions like 9th, 11th, 13th)
PHRASE_BARS = [
    {
        "name": "Gm9",
        "voicing": [62, 65, 69, 72, 74],   # D4, F4, A4, C5, D5
        "bass": [43, 46, 50, 48],          # G2, Bb2, D3, C3
        "pool": [65, 67, 69, 70, 72, 74, 76, 77, 79],  # F4..G5 (G Dorian-friendly)
    },
    {
        "name": "C13",
        "voicing": [60, 64, 70, 74, 79],   # C4, E4, Bb4, D5, G5
        "bass": [36, 43, 41, 39],          # C2, G2, F2, Eb2
        "pool": [64, 65, 67, 69, 70, 72, 74, 76, 77],  # E4..F5 (C Mixolydian)
    },
    {
        "name": "Fmaj9",
        "voicing": [60, 65, 69, 72, 76],   # C4, F4, A4, C5, E5
        "bass": [41, 48, 45, 43],          # F2, C3, A2, G2
        "pool": [65, 67, 69, 72, 74, 76, 77, 79, 81],  # F4..A5 (F Major / Lydian hint)
    },
    {
        "name": "D7alt",
        "voicing": [62, 66, 68, 72, 75],   # D4, F#4, Ab4, C5, Eb5
        "bass": [38, 44, 41, 39],          # D2, Ab2, F2, Eb2
        "pool": [62, 63, 66, 68, 70, 72, 74, 75, 78],  # D4..F#5 (D altered/half-whole feel)
    },
]

# Rhythmic templates (in eighth-note steps per bar: 8 steps = 4/4 at eighth-note resolution)
# Values: 1 = play note, 0 = rest/sustain
CALL_RHYTHMS = [
    [1, 0, 1, 0, 0, 1, 0, 0],  # Laid-back syncopated call
    [0, 1, 0, 1, 0, 0, 1, 0],  # Upbeat pickup-style call
]

RESPONSE_RHYTHMS = [
    [1, 0, 0, 1, 0, 1, 0, 0],  # Answering phrase with gentle movement
    [0, 0, 1, 0, 1, 0, 0, 1],  # Floating turnaround answer
    [1, 0, 1, 0, 1, 0, 0, 0],  # Settling cadence into the loop
]


def open_output():
    names = mido.get_output_names()
    if not names:
        raise RuntimeError(
            "No MIDI output port found. Enable IAC Driver (macOS), loopMIDI (Windows), or FluidSynth."
        )
    return mido.open_output(names[0])


def snap_to_pool(note, pool):
    """Return the note in `pool` closest in pitch to `note`."""
    return min(pool, key=lambda n: (abs(n - note), n))


def stepwise_next(current_note, pool, bias_up=0.0):
    """Pick a note roughly 1-2 scale/pool steps away to keep melody smooth."""
    sorted_pool = sorted(pool)
    if current_note is None:
        mid = len(sorted_pool) // 2
        return sorted_pool[max(0, min(len(sorted_pool) - 1, mid + random.choice([-1, 0, 1])))]

    closest = snap_to_pool(current_note, sorted_pool)
    idx = sorted_pool.index(closest)

    # Stepwise offsets in pool index (-2 to +2), favoring small steps (-1, +1)
    candidates = [-2, -1, 1, 2]
    weights = [
        0.15 * (1.0 - bias_up),
        0.35 * (1.0 - 0.5 * bias_up),
        0.35 * (1.0 + 0.5 * bias_up),
        0.15 * (1.0 + bias_up),
    ]
    step = random.choices(candidates, weights=weights, k=1)[0]
    new_idx = max(0, min(len(sorted_pool) - 1, idx + step))
    return sorted_pool[new_idx]


def build_phrase_melody(bars_data, loop_idx, base_call_motif=None):
    """
    Build a 4-bar melody (32 eighth-note slots):
      - Bars 0-1: Call (establishes or subtly varies a 2-bar motif)
      - Bars 2-3: Response (answers the call and adapts across loops)
    Returns (melody_notes_by_step, updated_call_motif).
    """
    melody = [None] * (len(bars_data) * 8)

    # Create a 2-bar call motif on loop 0, then occasionally refresh or vary it
    if base_call_motif is None or (loop_idx > 0 and random.random() < 0.25):
        call_rhythm = random.choice(CALL_RHYTHMS)
        motif_steps = []
        prev = None
        for b in range(2):
            pool = bars_data[b]["pool"]
            rhythm = call_rhythm if b == 0 else random.choice(CALL_RHYTHMS)
            for s in range(8):
                if rhythm[s]:
                    prev = stepwise_next(prev, pool, bias_up=0.15 if b == 0 else -0.1)
                    motif_steps.append((b * 8 + s, prev, random.randint(74, 88)))
        base_call_motif = motif_steps

    # Place Call (bars 0-1), adapting notes to current chord pools & adding subtle loop randomness
    for slot, raw_note, vel in base_call_motif:
        bar_idx = slot // 8
        pool = bars_data[bar_idx]["pool"]
        note = snap_to_pool(raw_note, pool)

        # Occasional neighbor-tone ornament or rhythmic skip in later loops
        if loop_idx > 0 and random.random() < 0.2:
            note = stepwise_next(note, pool)
        if loop_idx > 0 and random.random() < 0.12:
            continue  # Slight breath/rest for jazz phrasing

        melody[slot] = (note, max(65, min(94, vel + random.randint(-5, 5))))

    # Build Response (bars 2-3), answering the call's contour
    resp_rhythm = random.choice(RESPONSE_RHYTHMS)
    last_call_note = next((item[1] for item in reversed(base_call_motif) if item is not None), 72)
    prev = snap_to_pool(last_call_note - 2, bars_data[2]["pool"])

    for b in range(2, 4):
        pool = bars_data[b]["pool"]
        rhythm = resp_rhythm if b == 2 else random.choice(RESPONSE_RHYTHMS)
        for s in range(8):
            slot = b * 8 + s
            # On the final bar's downbeat, resolve gently toward a chord/pool anchor
            if b == 3 and s == 0 and random.random() < 0.7:
                prev = snap_to_pool(prev, pool)
                melody[slot] = (prev, random.randint(76, 86))
                continue

            if rhythm[s]:
                # Tend slightly downward at the end of bar 3 for resolution
                bias = -0.25 if b == 3 else 0.05
                prev = stepwise_next(prev, pool, bias_up=bias)
                melody[slot] = (prev, random.randint(72, 86))

    return melody, base_call_mlody if False else base_call_motif


def play_slow_jazz(bpm=68, phrases=4, swing=0.14):
    """
    Play slow jazz loops using mido.
      - Channel 0: Electric piano / jazz comping chords
      - Channel 1: Upright / warm bass
      - Channel 2: Lead melody
    `swing` shifts even-numbered eighth notes slightly later (0.0 = straight, ~0.12-0.18 = slow jazz).
    """
    eighth_dur = 60.0 / bpm / 2.0
    port = open_output()
    call_motif = None

    try:
        for loop_idx in range(phrases):
            phrase_melody, call_motif = build_phrase_melody(PHRASE_BARS, loop_idx, call_motif)

            for bar_idx, bar in enumerate(PHRASE_BARS):
                voicing = bar["voicing"]
                bass_notes = bar["bass"]

                # Comp chord on beat 1 (step 0), and gently re-voice/stabs on step 5 or 6
                comp_steps = {0}
                if random.random() < 0.65:
                    comp_steps.add(random.choice([4, 5, 6]))

                active_comp = []
                active_bass = None

                for step in range(8):
                    # Subtle swing on off-beat eighths (steps 1, 3, 5, 7)
                    swing_offset = eighth_dur * swing if step % 2 == 1 else 0.0
                    next_swing = eighth_dur * swing if (step + 1) % 2 == 1 else 0.0
                    step_time = max(0.02, eighth_dur + next_swing - swing_offset)

                    # Bass on beats 1, 2, 3, 4 (even eighth-note steps: 0, 2, 4, 6)
                    if step % 2 == 0:
                        if active_bass is not None:
                            port.send(mido.Message("note_off", note=active_bass, velocity=0, channel=1))
                        bass_idx = (step // 2) % len(bass_notes)
                        active_bass = bass_notes[bass_idx]
                        bass_vel = 78 if step == 0 else random.randint(64, 74)
                        port.send(mido.Message("note_on", note=active_bass, velocity=bass_vel, channel=1))

                    # Jazz chord comping
                    if step in comp_steps:
                        for n in active_comp:
                            port.send(mido.Message("note_off", note=n, velocity=0, channel=0))
                        # Occasionally omit top extension or shift one voice slightly
                        current_voicing = list(voicing)
                        if step != 0 and random.random() < 0.4 and len(current_voicing) > 3:
                            current_voicing = current_voicing[:-1]
                        active_comp = current_voicing
                        comp_vel = 62 if step == 0 else random.randint(48, 58)
                        for n in active_comp:
                            port.send(mido.Message("note_on", note=n, velocity=comp_vel, channel=0))

                    # Lead melody (2-bar call in bars 0-1, 2-bar response in bars 2-3)
                    global_step = bar_idx * 8 + step
                    mel_event = phrase_melody[global_step]
                    played_mel = None
                    if mel_event is not None:
                        played_mel, mel_vel = mel_event
                        port.send(mido.Message("note_on", note=played_mel, velocity=mel_vel, channel=2))

                    # Hold melody/comp with smooth articulation
                    hold_ratio = 0.86 if played_mel is not None else 0.90
                    time.sleep(step_time * hold_ratio)

                    if played_mel is not None:
                        port.send(mido.Message("note_off", note=played_mel, velocity=0, channel=2))

                    time.sleep(step_time * (1.0 - hold_ratio))

                # Clean up remaining chord & bass notes at end of bar
                for n in active_comp:
                    port.send(mido.Message("note_off", note=n, velocity=0, channel=0))
                if active_bass is not None:
                    port.send(mido.Message("note_off", note=active_bass, velocity=0, channel=1))

    finally:
        for ch in range(16):
            port.send(mido.Message("control_change", channel=ch, control=123, value=0))
        port.close()


if __name__ == "__main__":
    play_slow_jazz(bpm=68, phrases=4, swing=0.14)