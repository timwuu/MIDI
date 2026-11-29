import random
import time
import mido

# Key: D Dorian (D, E, F, G, A, B, C) -> MIDI offsets from D4 (62)
D_DORIAN_SCALE = [0, 2, 3, 5, 7, 9, 10]
ROOT_MIDI = 62  # D4

# A-part progression: grounded D Dorian folk cadence
CHORDS_A = [
    {"name": "Dm", "root": 62, "tones": [62, 65, 69]},
    {"name": "C", "root": 60, "tones": [60, 64, 67]},
    {"name": "Bb", "root": 58, "tones": [58, 62, 65]},
    {"name": "A7", "root": 57, "tones": [57, 61, 64, 67]},
]

# B-part progression: lifts to F major / G / Bb / A7 before returning to A
CHORDS_B = [
    {"name": "F", "root": 65, "tones": [65, 69, 72]},
    {"name": "G", "root": 67, "tones": [67, 71, 74]},
    {"name": "Bb", "root": 58, "tones": [58, 62, 65]},
    {"name": "A7", "root": 57, "tones": [57, 61, 64, 67]},
]

# General MIDI approximations
NYCKELHARPA_PROG = 110  # Fiddle / bowed string
HUMMEL_PLUCK_PROG = 25   # Steel-string acoustic pluck (cittern/guitar feel)
FLUTE_PROG = 73          # Flute
PIZZICATO_PROG = 45      # Pizzicato Strings
SAMI_DRUM_NOTE = 45      # Low Tom (percussion channel 9)

# Channels
CH_NYCKELHARPA = 0
CH_HUMMEL = 1
CH_FLUTE = 2
CH_PIZZ = 3
CH_DRUM = 9

# Registers for A part and higher B part
RANGE_A = (62, 79)  # D4 to G5
RANGE_B = (69, 84)  # A4 to C6


def build_melody_pool(low: int, high: int) -> tuple[list[int], dict[int, int]]:
    pool = [
        n for n in range(low, high + 1)
        if (n - ROOT_MIDI) % 12 in D_DORIAN_SCALE
    ]
    index_map = {pitch: idx for idx, pitch in enumerate(pool)}
    return pool, index_map


POOL_A, INDEX_A = build_melody_pool(*RANGE_A)
POOL_B, INDEX_B = build_melody_pool(*RANGE_B)


def nearest_chord_tone(
    pitch: int,
    chord_tones: list[int],
    pool: list[int],
    index_map: dict[int, int],
    low: int,
    high: int,
    center: int,
) -> int:
    candidates = [
        base + shift
        for base in chord_tones
        for shift in (-12, 0, 12, 24)
        if low <= base + shift <= high and (base + shift) in index_map
    ]
    if not candidates:
        return pitch if pitch in index_map else pool[0]
    return min(candidates, key=lambda c: (abs(c - pitch), abs(c - center)))


def stepwise_next(
    current: int,
    target_chord: dict,
    rng: random.Random,
    pool: list[int],
    index_map: dict[int, int],
    low: int,
    high: int,
    center: int,
) -> int:
    idx = index_map.get(current, 0)
    step = rng.choices([-1, 0, 1], weights=[0.44, 0.12, 0.44], k=1)[0]
    next_idx = max(0, min(len(pool) - 1, idx + step))
    candidate = pool[next_idx]

    if rng.random() < 0.5:
        snapped = nearest_chord_tone(candidate, target_chord["tones"], pool, index_map, low, high, center)
        snapped_idx = index_map.get(snapped)
        if snapped_idx is not None and abs(snapped_idx - idx) <= 2:
            return snapped
    return candidate


def choose_double_stop_drone(melody_pitch: int, chord: dict, rng: random.Random) -> int | None:
    if rng.random() > 0.45:
        return None
    candidates = [
        melody_pitch - 7,
        melody_pitch - 12,
        chord["root"] - 12,
        ROOT_MIDI - 12,
    ]
    valid = [n for n in candidates if 48 <= n < melody_pitch]
    if not valid:
        return None
    return min(valid, key=lambda n: abs((melody_pitch - n) - 7))


def choose_pizzicato_note(
    melody_pitch: int,
    chord: dict,
    rng: random.Random,
    pool: list[int],
    index_map: dict[int, int],
    low: int,
    high: int,
    center: int,
) -> int:
    candidates = [
        melody_pitch,
        nearest_chord_tone(melody_pitch, chord["tones"], pool, index_map, low, high, center),
        nearest_chord_tone(melody_pitch - 5, chord["tones"], pool, index_map, low, high, center),
    ]
    valid = [n for n in candidates if low <= n <= high]
    return rng.choice(valid) if valid else melody_pitch


def generate_motif_a() -> list[tuple[float, float, int]]:
    """4-bar A-part template: 2-bar call + 2-bar response."""
    call = [
        (0.0, 0.5, 0), (0.5, 0.5, 0), (1.0, 1.0, 0), (2.0, 0.5, 0), (2.5, 0.5, 0), (3.0, 1.0, 0),
        (4.0, 0.5, 1), (4.5, 0.5, 1), (5.0, 1.0, 1), (6.0, 1.0, 1), (7.0, 1.0, 1),
    ]
    response = [
        (8.0, 0.5, 2), (8.5, 0.5, 2), (9.0, 1.0, 2), (10.0, 0.5, 2), (10.5, 0.5, 2), (11.0, 1.0, 2),
        (12.0, 0.5, 3), (12.5, 0.5, 3), (13.0, 1.0, 3), (14.0, 2.0, 3),
    ]
    return call + response


def generate_motif_b() -> list[tuple[float, float, int]]:
    """4-bar B-part template: brisker eighth-note pickup energy in the upper register."""
    call = [
        (0.0, 0.5, 0), (0.5, 0.5, 0), (1.0, 0.5, 0), (1.5, 0.5, 0), (2.0, 1.0, 0), (3.0, 1.0, 0),
        (4.0, 0.5, 1), (4.5, 0.5, 1), (5.0, 0.5, 1), (5.5, 0.5, 1), (6.0, 1.0, 1), (7.0, 1.0, 1),
    ]
    response = [
        (8.0, 0.5, 2), (8.5, 0.5, 2), (9.0, 1.0, 2), (10.0, 0.5, 2), (10.5, 0.5, 2), (11.0, 1.0, 2),
        (12.0, 0.5, 3), (12.5, 0.5, 3), (13.0, 1.0, 3), (14.0, 2.0, 3),
    ]
    return call + response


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
    pizz_prob: float = 0.22,
) -> None:
    rng = random.Random(seed)
    sec_per_beat = 60.0 / tempo_bpm
    beats_per_bar = 4.0
    phrase_beats = beats_per_bar * 4  # 16 beats = 4 bars
    motif_a = generate_motif_a()
    motif_b = generate_motif_b()

    current_pitch = 69  # A4

    with choose_output_port(port_name) as outport:
        print(f"Playing A/B Anglais groove on MIDI port: {outport.name}")

        outport.send(mido.Message("program_change", channel=CH_NYCKELHARPA, program=NYCKELHARPA_PROG))
        outport.send(mido.Message("program_change", channel=CH_HUMMEL, program=HUMMEL_PLUCK_PROG))
        outport.send(mido.Message("program_change", channel=CH_FLUTE, program=FLUTE_PROG))
        outport.send(mido.Message("program_change", channel=CH_PIZZ, program=PIZZICATO_PROG))

        events: list[tuple[float, int, mido.Message]] = []

        def schedule_note(channel: int, note: int, velocity: int, start_beat: float, dur_beats: float):
            end_beat = start_beat + dur_beats
            events.append((start_beat, 1, mido.Message("note_on", channel=channel, note=note, velocity=velocity)))
            events.append((end_beat, 0, mido.Message("note_off", channel=channel, note=note, velocity=0)))

        for loop_idx in range(loops):
            is_b_part = (loop_idx % 2 == 1)
            chords = CHORDS_B if is_b_part else CHORDS_A
            motif = motif_b if is_b_part else motif_a
            pool, index_map = (POOL_B, INDEX_B) if is_b_part else (POOL_A, INDEX_A)
            low, high = RANGE_B if is_b_part else RANGE_A
            center = 76 if is_b_part else 69
            response_anchor = 72 if is_b_part else 65
            phrase_start = loop_idx * phrase_beats

            # 1. Plucked Hummel accompaniment (slightly brighter voicing in B part)
            for bar_idx, chord in enumerate(chords):
                bar_start = phrase_start + bar_idx * beats_per_bar
                root_low = chord["root"] - 12
                fifth_low = root_low + 7
                upper_tone = chord["tones"][-1] - (0 if is_b_part else 12)
                schedule_note(CH_HUMMEL, root_low, 58 if not is_b_part else 62, bar_start + 0.0, 0.9)
                schedule_note(CH_HUMMEL, fifth_low, 44, bar_start + 1.0, 0.9)
                schedule_note(CH_HUMMEL, upper_tone, 44 if is_b_part else 42, bar_start + 2.5, 0.45)
                schedule_note(CH_HUMMEL, fifth_low, 48, bar_start + 3.0, 0.9)

            # 2. Sami frame-drum pulse (adds an extra off-beat lift in B part)
            for bar_idx in range(len(chords)):
                bar_start = phrase_start + bar_idx * beats_per_bar
                schedule_note(CH_DRUM, SAMI_DRUM_NOTE, 46, bar_start + 0.0, 0.25)
                schedule_note(CH_DRUM, SAMI_DRUM_NOTE, 36, bar_start + 2.0, 0.25)
                if is_b_part and bar_idx in (1, 3):
                    schedule_note(CH_DRUM, SAMI_DRUM_NOTE, 32, bar_start + 3.5, 0.2)

            # 3. Call (Nyckelharpa + double-stop drone) + Response (Flute) + Pizzicato bursts
            for i, (offset, dur, bar_idx) in enumerate(motif):
                chord = chords[bar_idx]
                note_beat = phrase_start + offset

                jitter = rng.choice([-0.1, 0.0, 0.0, 0.1]) if dur >= 1.0 else 0.0
                actual_dur = max(0.2, min(dur + jitter, (bar_idx + 1) * beats_per_bar - offset))

                if i == 0:
                    start_target = 74 if is_b_part else current_pitch
                    current_pitch = nearest_chord_tone(start_target, chord["tones"], pool, index_map, low, high, center)
                elif bar_idx == 2 and offset == 8.0:
                    current_pitch = nearest_chord_tone(response_anchor, chord["tones"], pool, index_map, low, high, center)
                else:
                    current_pitch = stepwise_next(current_pitch, chord, rng, pool, index_map, low, high, center)

                is_final_note = (loop_idx == loops - 1 and i == len(motif) - 1)
                if is_final_note:
                    current_pitch = 74 if is_b_part else ROOT_MIDI

                if bar_idx < 2:
                    vel = rng.randint(72, 86) if is_b_part else rng.randint(68, 82)
                    schedule_note(CH_NYCKELHARPA, current_pitch, vel, note_beat, actual_dur)

                    drone_note = choose_double_stop_drone(current_pitch, chord, rng)
                    if drone_note is not None:
                        drone_vel = max(32, vel - 24)
                        schedule_note(CH_NYCKELHARPA, drone_note, drone_vel, note_beat, actual_dur)
                else:
                    flute_pitch = min(84, current_pitch + 12) if (not is_b_part and rng.random() < 0.3) else current_pitch
                    vel = rng.randint(64, 78) if is_b_part else rng.randint(60, 74)
                    schedule_note(CH_FLUTE, flute_pitch, vel, note_beat, actual_dur)

                if not is_final_note and rng.random() < pizz_prob:
                    pizz_note = choose_pizzicato_note(current_pitch, chord, rng, pool, index_map, low, high, center)
                    pizz_vel = rng.randint(60, 76)
                    pizz_dur = min(0.22, actual_dur * 0.5)
                    schedule_note(CH_PIZZ, pizz_note, pizz_vel, note_beat, pizz_dur)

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
    play_live(loops=640, tempo_bpm=108, seed=None, port_name=None, pizz_prob=0.22)