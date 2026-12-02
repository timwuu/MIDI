import time
import mido

# (midi_note_or_None, beats) — 4 bars in 4/4 time (C major)
MELODY = [
    # Bar 1: C5 - E5 - G5 - E5
    (72, 1.0), (76, 1.0), (79, 1.0), (76, 1.0),
    # Bar 2: D5 - F5 - A5 - F5
    (74, 1.0), (77, 1.0), (81, 1.0), (77, 1.0),
    # Bar 3: E5 - G5 - B5 - G5
    (76, 1.0), (79, 1.0), (83, 1.0), (79, 1.0),
    # Bar 4: D5 - B4 - G4 - C5
    (74, 1.0), (71, 1.0), (67, 1.0), (72, 1.0),
]

# Candidate triads in C major: name -> (pitch_classes, left_hand_voicing_midi)
CANDIDATE_CHORDS = {
    "C": ({0, 4, 7}, [48, 55, 60]),   # C3, G3, C4
    "Dm": ({2, 5, 9}, [50, 57, 62]),  # D3, A3, D4
    "Em": ({4, 7, 11}, [52, 59, 64]), # E3, B3, E4
    "F": ({5, 9, 0}, [53, 60, 65]),   # F3, C4, F4
    "G": ({7, 11, 2}, [55, 62, 67]),  # G3, D4, G4
    "Am": ({9, 0, 4}, [57, 64, 69]),  # A3, E4, A4
}


def pick_chord_for_bar(bar_notes):
    """Pick the chord with the most matching pitch classes in a 4-beat bar."""
    pcs = [n % 12 for n, _ in bar_notes if n is not None]
    best_voicing = CANDIDATE_CHORDS["C"][1]
    best_score = -1
    for _, (chord_pcs, voicing) in CANDIDATE_CHORDS.items():
        score = sum(1 for pc in pcs if pc in chord_pcs)
        if score > best_score:
            best_score = score
            best_voicing = voicing
    return best_voicing


def open_output():
    names = mido.get_output_names()
    if not names:
        raise RuntimeError("No MIDI output port found. Open a synth/DAW or virtual MIDI port.")
    return mido.open_output(names[0])


def play_piece(bpm=108, gate=0.85):
    beat_sec = 60.0 / bpm
    port = open_output()

    # Slice melody into 4-beat bars
    bars = []
    current_bar = []
    acc_beats = 0.0
    for note, dur in MELODY:
        current_bar.append((note, dur))
        acc_beats += dur
        if acc_beats >= 4.0 - 1e-6:
            bars.append(current_bar)
            current_bar = []
            acc_beats = 0.0

    try:
        for bar in bars:
            voicing = pick_chord_for_bar(bar)

            # Start left-hand chord on beat 1 (channel 1)
            for c_note in voicing:
                port.send(mido.Message("note_on", note=c_note, velocity=68, channel=1))

            bar_elapsed = 0.0
            for note, dur in bar:
                total_dur = dur * beat_sec
                if note is not None:
                    play_dur = total_dur * gate
                    rest_dur = total_dur - play_dur
                    port.send(mido.Message("note_on", note=note, velocity=86, channel=0))
                    time.sleep(play_dur)
                    port.send(mido.Message("note_off", note=note, velocity=0, channel=0))
                    if rest_dur > 0:
                        time.sleep(rest_dur)
                else:
                    time.sleep(total_dur)
                bar_elapsed += total_dur

            # Release left-hand chord at end of bar
            for c_note in voicing:
                port.send(mido.Message("note_off", note=c_note, velocity=0, channel=1))
    finally:
        port.send(mido.Message("control_change", control=123, value=0))
        port.close()


if __name__ == "__main__":
    play_piece()