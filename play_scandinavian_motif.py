import random
import time
import mido

# Key: D Dorian (D, E, F, G, A, B, C) -> MIDI offsets from D4 (62)
D_DORIAN_SCALE = [0, 2, 3, 5, 7, 9, 10]
ROOT_MIDI = 62  # D4

# 4-bar folk progression in D Dorian
CHORDS = [
    {"name": "Dm", "root": 62, "tones": [62, 65, 69]},
    {"name": "C", "root": 60, "tones": [60, 64, 67]},
    {"name": "Bb", "root": 58, "tones": [58, 62, 65]},
    {"name": "A7", "root": 57, "tones": [57, 61, 64, 67]},
]

# General MIDI approximations (tuned for plucked folk accompaniment + bowed/wind lead)
NYCKELHARPA_PROG = 110  # Fiddle / bowed string
HUMMEL_PLUCK_PROG = 25   # Steel-string acoustic pluck (cittern/guitar feel)
FLUTE_PROG = 73          # Flute
SAMI_DRUM_NOTE = 45      # Low Tom (percussion channel 9)

# Channels
CH_NYCKELHARPA = 0
CH_HUMMEL = 1
CH_FLUTE = 2
CH_DRUM = 9


def scale_notes_in_range(low: int, high: int) -> list[int]:
    return [
        n for n in range(low, high + 1)
        if (n - ROOT_MIDI) % 12 in D_DORIAN_SCALE
    ]


MELODY_POOL = scale_notes_in_range(62, 79)  # D4 to G5


def nearest_chord_tone(pitch: int, chord_tones: list[int]) -> int:
    candidates = [
        base + shift
        for base in chord_tones
        for shift in (-12, 0, 12)
        if 62 <= base + shift <= 79
    ]
    if not candidates:
        return pitch
    return min(candidates, key=lambda c: (abs(c - pitch), abs(c - 69)))


def stepwise_next(current: int, target_chord: dict, rng: random.Random) -> int:
    idx = MELODY_POOL.index(current) if current in MELODY_POOL else 0
    step = rng.choices([-1, 0, 1], weights=[0.44, 0.12, 0.44], k=1)[0]
    next_idx = max(0, min(len(MELODY_POOL) - 1, idx + step))
    candidate = MELODY_POOL[next_idx]

    if rng.random() < 0.5:
        snapped = nearest_chord_tone(candidate, target_chord["tones"])
        try:
            if abs(MELODY_POOL.index(snapped) - idx) <= 2:
                return snapped
        except:
            return candidate
    return candidate


def generate_anglais_motif_old() -> list[tuple[float, float, int]]:
    """
    4-bar Anglais template (16 beats):
    2-bar call (bars 0-1) + 2-bar response (bars 2-3) with brisk eighth/quarter dance rhythm.
    """
    call = [
        (0.0, 0.5, 0), (0.5, 0.5, 0), (1.0, 1.0, 0), (2.0, 0.5, 0), (2.5, 0.5, 0), (3.0, 1.0, 0),
        (4.0, 0.5, 1), (4.5, 0.5, 1), (5.0, 1.0, 1), (6.0, 1.0, 1), (7.0, 1.0, 1),
    ]
    response = [
        (8.0, 0.5, 2), (8.5, 0.5, 2), (9.0, 1.0, 2), (10.0, 0.5, 2), (10.5, 0.5, 2), (11.0, 1.0, 2),
        (12.0, 0.5, 3), (12.5, 0.5, 3), (13.0, 1.0, 3), (14.0, 2.0, 3),
    ]
    return call + response

def generate_anglais_motif() -> list[tuple[float, float, int]]:
    call = [
        # Bar 0: Replaced beat 1.0 (dur 1.0) with two eighth notes (1.0 and 1.5)
        (0.0, 0.5, 0), (0.5, 0.5, 0), (1.0, 0.5, 0), (1.5, 0.5, 0), 
        (2.0, 0.25, 0), (2.25, 0.25, 0), (2.5, 0.5, 0), (3.0, 1.0, 0), # Added 16th-note run
        # Bar 1
        (4.0, 0.5, 1), (4.5, 0.5, 1), (5.0, 1.0, 1), (6.0, 0.5, 1), (6.5, 0.5, 1), (7.0, 1.0, 1),
    ]
    response = [
        (8.0, 0.5, 2), (8.5, 0.5, 2), (9.0, 1.0, 2), (10.0, 0.5, 2), (10.5, 0.5, 2), (11.0, 1.0, 2),
        (12.0, 0.5, 3), (12.5, 0.5, 3), (13.0, 1.0, 3), (14.0, 2.0, 3),
    ]
    return call + response

def generate_jig_motif() -> list[tuple[float, float, int]]:
    """
    4-bar Jig-feel template (16 beats) using triplet eighth notes (1/3 beat = 0.333):
    Creates a rolling 'rashers-and-sausages' 12/8 bounce inside your 4/4 bar grid.
    """
    t = 1.0 / 3.0  # One triplet eighth note
    call = [
        # Bar 0 (triplets on beats 1 & 2, quarter + triplet on 3 & 4)
        (0.0, t, 0), (t, t, 0), (2*t, t, 0),
        (1.0, t, 0), (1.0 + t, t, 0), (1.0 + 2*t, t, 0),
        (2.0, 2*t, 0), (2.0 + 2*t, t, 0),
        (3.0, 1.0, 0),
        # Bar 1
        (4.0, t, 1), (4.0 + t, t, 1), (4.0 + 2*t, t, 1),
        (5.0, 2*t, 1), (5.0 + 2*t, t, 1),
        (6.0, 1.0, 1), (7.0, 1.0, 1),
    ]
    response = [
        # Bar 2
        (8.0, t, 2), (8.0 + t, t, 2), (8.0 + 2*t, t, 2),
        (9.0, t, 2), (9.0 + t, t, 2), (9.0 + 2*t, t, 2),
        (10.0, 2*t, 2), (10.0 + 2*t, t, 2),
        (11.0, 1.0, 2),
        # Bar 3
        (12.0, t, 3), (12.0 + t, t, 3), (12.0 + 2*t, t, 3),
        (13.0, 1.0, 3), (14.0, 2.0, 3),
    ]
    return call + response


def generate_polska_groove_motif() -> list[tuple[float, float, int]]:
    """
    4-bar Nordic Polska-inspired asymmetric groove (3 + 3 + 2 eighth-note subdivision per bar):
    Gives that signature Scandinavian 'limping/lilting' dance emphasis on beats 1, 2.5, and 4.
    """
    call = [
        # Bar 0: 1.5 + 1.5 + 1.0
        (0.0, 0.5, 0), (0.5, 1.0, 0), (1.5, 0.5, 0), (2.0, 1.0, 0), (3.0, 0.5, 0), (3.5, 0.5, 0),
        # Bar 1
        (4.0, 1.5, 1), (5.5, 0.5, 1), (6.0, 1.0, 1), (7.0, 1.0, 1),
    ]
    response = [
        # Bar 2
        (8.0, 0.5, 2), (8.5, 1.0, 2), (9.5, 0.5, 2), (10.0, 0.5, 2), (10.5, 0.5, 2), (11.0, 1.0, 2),
        # Bar 3
        (12.0, 1.5, 3), (13.5, 0.5, 3), (14.0, 2.0, 3),
    ]
    return call + response



def get_random_motif(rng: random.Random) -> list[tuple[float, float, int]]:
    motif_a = generate_anglais_motif()  # Your original bouncy rhythm
    
    # Motif B: Syncopated / driving eighth-note feel
    motif_b = [
        (0.0, 0.5, 0), (0.5, 0.5, 0), (1.0, 0.5, 0), (1.5, 0.5, 0), (2.0, 1.0, 0), (3.0, 1.0, 0),
        (4.0, 0.5, 1), (4.5, 1.0, 1), (5.5, 0.5, 1), (6.0, 1.0, 1), (7.0, 1.0, 1),
        (8.0, 0.5, 2), (8.5, 0.5, 2), (9.0, 0.5, 2), (9.5, 0.5, 2), (10.0, 1.0, 2), (11.0, 1.0, 2),
        (12.0, 1.0, 3), (13.0, 0.5, 3), (13.5, 0.5, 3), (14.0, 2.0, 3),
    ]
    return rng.choice([motif_a, motif_b])


def choose_output_port(port_name: str | None = None):
    ports = mido.get_output_names()
    if not ports:
        raise RuntimeError(
            "No MIDI output ports found. Open a MIDI synth, virtual MIDI port, or DAW first."
        )
    if port_name:
        if port_name not in ports:
            raise ValueError(f"Port '{port_name}' not found. Available: {ports}")
        return mido.open_output(port_name)
    return mido.open_output(ports[0])


def play_live(
    loops: int = 4,
    tempo_bpm: int = 108,
    seed: int | None = None,
    port_name: str | None = None,
) -> None:
    rng = random.Random(seed)
    sec_per_beat = 60.0 / tempo_bpm
    beats_per_bar = 4.0
    phrase_beats = beats_per_bar * len(CHORDS)  # 16 beats = 4 bars

    # Put all three motif generators in a list
    motif_styles = [
        generate_anglais_motif,
        generate_jig_motif,
        generate_polska_groove_motif,
    ]
    
    current_pitch = 69    # A4
    response_anchor = 65  # F4

    with choose_output_port(port_name) as outport:
        print(f"Playing Anglais groove on MIDI port: {outport.name}")

        outport.send(mido.Message("program_change", channel=CH_NYCKELHARPA, program=NYCKELHARPA_PROG))
        outport.send(mido.Message("program_change", channel=CH_HUMMEL, program=HUMMEL_PLUCK_PROG))
        outport.send(mido.Message("program_change", channel=CH_FLUTE, program=FLUTE_PROG))

        events: list[tuple[float, int, mido.Message]] = []

        def schedule_note(channel: int, note: int, velocity: int, start_beat: float, dur_beats: float):
            end_beat = start_beat + dur_beats
            events.append((start_beat, 1, mido.Message("note_on", channel=channel, note=note, velocity=velocity)))
            events.append((end_beat, 0, mido.Message("note_off", channel=channel, note=note, velocity=0)))

        for loop_idx in range(loops):

            # Pick a random dance style for each 4-bar phrase
            motif = rng.choice(motif_styles)()  
            
            phrase_start = loop_idx * phrase_beats

            # 1. Plucked accompaniment / drone pattern (root + fifth/chord tones on beats 1, 2.5, 3)
            for bar_idx, chord in enumerate(CHORDS):
                bar_start = phrase_start + bar_idx * beats_per_bar
                root_low = chord["root"] - 12
                fifth_low = root_low + 7
                upper_tone = chord["tones"][-1] - 12
                schedule_note(CH_HUMMEL, root_low, 58, bar_start + 0.0, 0.9)
                schedule_note(CH_HUMMEL, fifth_low, 44, bar_start + 1.0, 0.9)
                schedule_note(CH_HUMMEL, upper_tone, 42, bar_start + 2.5, 0.45)
                schedule_note(CH_HUMMEL, fifth_low, 48, bar_start + 3.0, 0.9)

            # 2. Light Sami frame-drum pulse (subtle anchor on beats 1 and 3)
            for bar_idx in range(len(CHORDS)):
                bar_start = phrase_start + bar_idx * beats_per_bar
                schedule_note(CH_DRUM, SAMI_DRUM_NOTE, 46, bar_start + 0.0, 0.25)
                schedule_note(CH_DRUM, SAMI_DRUM_NOTE, 36, bar_start + 2.0, 0.25)

            # 3. Call (Nyckelharpa) + Response (Flute)
            for i, (offset, dur, bar_idx) in enumerate(motif):
                chord = CHORDS[bar_idx]
                note_beat = phrase_start + offset

                jitter = rng.choice([-0.1, 0.0, 0.0, 0.1]) if dur >= 1.0 else 0.0
                actual_dur = max(0.2, min(dur + jitter, (bar_idx + 1) * beats_per_bar - offset))

                if i == 0:
                    current_pitch = nearest_chord_tone(current_pitch, chord["tones"])
                elif bar_idx == 2 and offset == 8.0:
                    current_pitch = nearest_chord_tone(response_anchor, chord["tones"])
                else:
                    current_pitch = stepwise_next(current_pitch, chord, rng)

                if loop_idx == loops - 1 and i == len(motif) - 1:
                    current_pitch = ROOT_MIDI

                if bar_idx < 2:
                    vel = rng.randint(68, 82)
                    schedule_note(CH_NYCKELHARPA, current_pitch, vel, note_beat, actual_dur)
                else:
                    flute_pitch = min(81, current_pitch + 12) if rng.random() < 0.3 else current_pitch
                    vel = rng.randint(60, 74)
                    schedule_note(CH_FLUTE, flute_pitch, vel, note_beat, actual_dur)

        events.sort(key=lambda item: (item[0], item[1]))

        start_clock = time.perf_counter()
        try:
            for beat_time, _, msg in events:
                target_time = start_clock + beat_time * sec_per_beat
                sleep_for = target_time - time.perf_counter()
                if sleep_for > 0:
                    time.sleep(sleep_for)
                outport.send(msg)
        except KeyboardInterrupt:
            print("\nStopped playback.")
        finally:
            for ch in range(16):
                outport.send(mido.Message("control_change", channel=ch, control=123, value=0))


if __name__ == "__main__":
    print("Available MIDI outputs:", mido.get_output_names())
    play_live(loops=400, tempo_bpm=108, seed=None, port_name=None)