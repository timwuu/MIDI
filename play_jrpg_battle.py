import random
import time
import mido

# Minor / Phrygian-flavored battle progression (MIDI note numbers)
# Em -> C -> D -> B7 (classic high-energy JRPG tension & turnaround)
CHORDS = [
    [64, 67, 71, 74],  # Em7
    [60, 64, 67, 71],  # Cmaj7
    [62, 66, 69, 74],  # D6/9
    [59, 63, 66, 69],  # B7 (D# major third creates strong tension)
]

# Urgent lead pool in E minor / B Phrygian-dominant flavor
LEAD_POOL = [76, 79, 81, 82, 83, 86, 88]  # E5, G5, A5, Bb5, B5, D6, E6

# General MIDI percussion note numbers (used on channel 9, which is GM channel 10)
KICK = 36
SNARE = 38
CLOSED_HAT = 42
CRASH = 49


def open_output():
    names = mido.get_output_names()
    if not names:
        raise RuntimeError("No MIDI output port found. Enable IAC/loopMIDI or FluidSynth.")
    return mido.open_output(names[0])


def play_battle_bgm(bpm=168, bars=8):
    # 16th-note grid: 4 steps per beat -> 16 steps per 4/4 bar
    step_dur = 60.0 / bpm / 4.0
    port = open_output()

    try:
        for bar in range(bars):
            chord = CHORDS[bar % len(CHORDS)]
            root = chord[0] - 24  # Low bass register (e.g., E2 = 40)
            is_turnaround = (bar % len(CHORDS)) == (len(CHORDS) - 1)

            for step in range(16):
                # 1. Driving bass: octave pump + classic JRPG gallop on beats/off-beats
                bass_note = None
                bass_vel = 95
                if step % 2 == 0:
                    # Octave jump on even 8th positions, rising fifth on bar 4 turnaround
                    if is_turnaround and step >= 12:
                        bass_note = root + 7
                    else:
                        bass_note = root if step % 4 == 0 else root + 12
                    bass_vel = 105 if step % 4 == 0 else 88
                elif step in (3, 7, 11, 14):
                    # Gallop pickup note
                    bass_note = root + 12
                    bass_vel = 76

                # 2. Rhythmic ostinato / chord stabs (channel 0)
                stab_note = None
                stab_vel = 78
                if step in (0, 2, 3, 6, 8, 10, 11, 14):
                    voicing_idx = (step // 2) % len(chord)
                    stab_note = chord[voicing_idx]
                    stab_vel = 86 if step in (0, 6, 8, 14) else 70

                # 3. Urgent lead melody (channel 2)
                lead_note = None
                lead_vel = 102
                if bar == 0 and step == 0:
                    port.send(mido.Message("note_on", note=CRASH, velocity=96, channel=9))
                if step in (0, 3, 6, 8, 11, 13) and random.random() < (0.85 if is_turnaround else 0.72):
                    lead_note = random.choice(LEAD_POOL)
                    lead_vel = random.randint(94, 114)

                # 4. Drum groove (channel 9 = GM channel 10)
                drum_notes = []
                if step in (0, 6, 8, 10):
                    drum_notes.append((KICK, 108))
                if step in (4, 12):
                    drum_notes.append((SNARE, 104))
                elif is_turnaround and step in (14, 15):
                    drum_notes.append((SNARE, 94 + step * 2))
                if step % 2 == 0:
                    drum_notes.append((CLOSED_HAT, 74 if step % 4 == 0 else 58))

                # Trigger note-ons
                if bass_note is not None:
                    port.send(mido.Message("note_on", note=bass_note, velocity=bass_vel, channel=1))
                if stab_note is not None:
                    port.send(mido.Message("note_on", note=stab_note, velocity=stab_vel, channel=0))
                if lead_note is not None:
                    port.send(mido.Message("note_on", note=lead_note, velocity=lead_vel, channel=2))
                for d_note, d_vel in drum_notes:
                    port.send(mido.Message("note_on", note=d_note, velocity=d_vel, channel=9))

                # Short gate for punchy, aggressive articulation
                time.sleep(step_dur * 0.72)

                # Release melodic/harmonic notes
                if bass_note is not None:
                    port.send(mido.Message("note_off", note=bass_note, velocity=0, channel=1))
                if stab_note is not None:
                    port.send(mido.Message("note_off", note=stab_note, velocity=0, channel=0))
                if lead_note is not None:
                    port.send(mido.Message("note_off", note=lead_note, velocity=0, channel=2))
                for d_note, _ in drum_notes:
                    port.send(mido.Message("note_off", note=d_note, velocity=0, channel=9))

                time.sleep(step_dur * 0.28)
    finally:
        port.send(mido.Message("control_change", control=123, value=0))
        port.close()


if __name__ == "__main__":
    play_battle_bgm(bars=640)