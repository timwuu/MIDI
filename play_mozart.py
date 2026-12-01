import time
import mido

# Functional harmony in C major (MIDI note numbers)
# I  (C major):  C4=60, E4=64, G4=67
# IV (F major):  F4=65, A4=69, C5=72
# V7 (G7):       G4=67, B4=71, D5=74, F5=77 (or G3=55, B3=59, D4=62, F4=65)
HARMONY = [
    {"name": "I",  "triad": [60, 64, 67], "bass_root": 48},  # C major (C3 bass)
    {"name": "IV", "triad": [65, 69, 72], "bass_root": 53},  # F major (F3 bass)
    {"name": "V7", "triad": [67, 71, 74], "bass_root": 55, "seventh": 77},  # G7 (G3 bass, F5 7th)
    {"name": "I",  "triad": [60, 64, 67], "bass_root": 48},  # C major resolution (C3 bass)
]

# Core 1-bar motif in C major (4 eighth-note steps per bar):
# Rising scale cell (C5 -> D5 -> E5) + crisp leap/return (G5 -> E5)
# Represented as (semitone_offset_from_C5, duration_in_beats, velocity)
BASE_MOTIF = [
    (0, 0.5, 92),   # C5
    (2, 0.5, 84),   # D5
    (4, 0.5, 90),   # E5
    (7, 0.5, 96),   # G5 (bright upper leap)
]


def build_alberti_bar_events(bar_idx, chord_info, events, gate=0.82):
    """Add an 8-sixteenth-note (4-beat) Alberti bass pattern: low - high - mid - high."""
    start_beat = bar_idx * 4.0
    triad = chord_info["triad"]  # [root, third, fifth] in octave 4

    # Classic Alberti pattern: root (low), fifth (high), third (mid), fifth (high)
    low, mid, high = triad[0], triad[1], triad[2]
    pattern = [low, high, mid, high, low, high, mid, high]

    step_beats = 0.5  # Eighth-note Alberti motion (4 beats = 8 steps)
    for i, note in enumerate(pattern):
        t_on = start_beat + i * step_beats
        t_off = t_on + step_beats * gate
        vel = 74 if i % 2 == 0 else 60
        events.append((t_on, mido.Message("note_on", note=note, velocity=vel, channel=1)))
        events.append((t_off, mido.Message("note_off", note=note, velocity=0, channel=1)))

    # Subtle low pedal/root anchor on beat 1 in channel 2
    events.append((start_beat, mido.Message("note_on", note=chord_info["bass_root"], velocity=78, channel=2)))
    events.append((start_beat + 1.5, mido.Message("note_off", note=chord_info["bass_root"], velocity=0, channel=2)))


def build_melody_phrase_events(events, gate=0.86):
    """
    Build a 4-bar Classical phrase with a sequenced motif and cadential resolution:
      Bar 0 (I):  Statement of motif on C5 (semitone +0)
      Bar 1 (IV): Sequenced up a fourth to F5 (semitone +5)
      Bar 2 (V7): Sequenced up another step to G5 (semitone +7) + leading tone touch
      Bar 3 (I):  Clear cadence resolving down to C5 (semitone +0)
    """
    # Bar 0: Original motif (C5 -> D5 -> E5 -> G5)
    t = 0.0
    for offset, dur, vel in BASE_MOTIF:
        note = 72 + offset
        events.append((t, mido.Message("note_on", note=note, velocity=vel, channel=0)))
        events.append((t + dur * gate, mido.Message("note_off", note=note, velocity=0, channel=0)))
        t += dur

    # Bar 1: Sequence up a 4th (+5 semitones -> starts on F5 over IV)
    t = 4.0
    for offset, dur, vel in BASE_MOTIF:
        note = 72 + offset + 5
        events.append((t, mido.Message("note_on", note=note, velocity=vel, channel=0)))
        events.append((t + dur * gate, mido.Message("note_off", note=note, velocity=0, channel=0)))
        t += dur

    # Bar 2: Higher sequence (+7 semitones -> G5 over V7) + graceful turn
    bar2_cells = [
        (7, 0.5, 95),   # G5
        (9, 0.5, 88),   # A5
        (11, 0.5, 92),  # B5 (leading tone)
        (14, 0.5, 98),  # D6 (upper peak over V7)
        (12, 1.0, 90),  # C6
        (11, 0.5, 84),  # B5
        (9, 0.5, 82),   # A5
    ]
    t = 8.0
    for offset, dur, vel in bar2_cells:
        note = 72 + offset
        events.append((t, mido.Message("note_on", note=note, velocity=vel, channel=0)))
        events.append((t + dur * gate, mido.Message("note_off", note=note, velocity=0, channel=0)))
        t += dur

    # Bar 3: Authentic cadence resolving cleanly to C5 (I)
    bar3_cells = [
        (7, 0.5, 90),   # G5
        (4, 0.5, 86),   # E5
        (2, 0.5, 84),   # D5
        (0, 2.5, 96),   # C5 held to finish the phrase
    ]
    t = 12.0
    for offset, dur, vel in bar3_cells:
        note = 72 + offset
        events.append((t, mido.Message("note_on", note=note, velocity=vel, channel=0)))
        events.append((t + dur * gate, mido.Message("note_off", note=note, velocity=0, channel=0)))
        t += dur


def generate_events(repeats=2):
    events = []
    phrase_beats = 16.0  # 4 bars * 4 beats

    for rep in range(repeats):
        base_beat = rep * phrase_beats

        # Build one 4-bar phrase and shift by base_beat
        phrase_events = []
        for bar_idx, chord_info in enumerate(HARMONY):
            build_alberti_bar_events(bar_idx, chord_info, phrase_events)
        build_melody_phrase_events(phrase_events)

        for beat_pos, msg in phrase_events:
            events.append((base_beat + beat_pos, msg))

    events.sort(key=lambda item: item[0])
    return events


def open_output():
    names = mido.get_output_names()
    if not names:
        raise RuntimeError("No MIDI output port found. Enable IAC/loopMIDI or FluidSynth.")
    return mido.open_output(names[0])


def play_mozart_snippet(bpm=126, repeats=2):
    beat_sec = 60.0 / bpm
    events = generate_events(repeats=repeats)
    port = open_output()

    try:
        # Acoustic Grand Piano (GM program 0) across channels
        for ch in (0, 1, 2):
            port.send(mido.Message("program_change", program=0, channel=ch))

        prev_beat = 0.0
        for beat_pos, msg in events:
            delta_beats = max(0.0, beat_pos - prev_beat)
            if delta_beats > 0:
                time.sleep(delta_beats * beat_sec)
            port.send(msg)
            prev_beat = beat_pos
    finally:
        port.send(mido.Message("control_change", control=123, value=0))
        port.close()


def save_midi_file(filename="mozart_motif_alberti.mid", bpm=126, repeats=2):
    mid = mido.MidiFile(ticks_per_beat=480)
    track = mido.MidiTrack()
    mid.tracks.append(track)

    tempo = mido.bpm2tempo(bpm)
    track.append(mido.MetaMessage("set_tempo", tempo=tempo, time=0))
    for ch in (0, 1, 2):
        track.append(mido.Message("program_change", program=0, channel=ch, time=0))

    events = generate_events(repeats=repeats)
    last_tick = 0
    for beat_pos, msg in events:
        tick = int(round(beat_pos * mid.ticks_per_beat))
        delta_tick = max(0, tick - last_tick)
        track.append(msg.copy(time=delta_tick))
        last_tick = tick

    mid.save(filename)
    print(f"Saved {filename}")


if __name__ == "__main__":
    # Uncomment to export a .mid file without needing a live MIDI port:
    # save_midi_file("mozart_motif_alberti.mid", bpm=126, repeats=2)
    play_mozart_snippet(bpm=126, repeats=240)