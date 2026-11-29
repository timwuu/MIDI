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

# B-part progression: lifts to F major / G / Bb / A7 before resolving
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

# Traditional folk tune form: AABB
TUNE_FORM = ["A", "A", "B", "B"]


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


def neighbor_pitch(
    pitch: int,
    offset_steps: int,
    pool: list[int],
    index_map: dict[int, int],
) -> int:
    idx = index_map.get(pitch)
    if idx is None:
        return pitch
    target_idx = max(0, min(len(pool) - 1, idx + offset_steps))
    return pool[target_idx]


def build_ornament_events(
    channel: int,
    target_pitch: int,
    vel: int,
    note_beat: float,
    actual_dur: float,
    rng: random.Random,
    pool: list[int],
    index_map: dict[int, int],
) -> tuple[list[tuple[float, int, mido.Message]], float, float]:
    """
    On repeated A2/B2 phrases, optionally steals a tiny slice at the start of a note
    for a grace note or upper-lower neighbor turn. Returns (extra_events, start_beat, dur).
    """
    if actual_dur < 0.5 or rng.random() > 0.28:
        return [], note_beat, actual_dur

    style = rng.choice(["grace", "turn"])
    extra: list[tuple[float, int, mido.Message]] = []

    def add_ev(ch: int, note: int, v: int, st: float, d: float):
        extra.append((st, 1, mido.Message("note_on", channel=ch, note=note, velocity=v)))
        extra.append((st + d, 0, mido.Message("note_off", channel=ch, note=note, velocity=0)))

    if style == "grace":
        grace_dur = min(0.11, actual_dur * 0.22)
        grace_step = rng.choice([-1, 1])
        grace_note = neighbor_pitch(target_pitch, grace_step, pool, index_map)
        add_ev(channel, grace_note, max(35, vel - 16), note_beat, grace_dur)
        return extra, note_beat + grace_dur, max(0.15, actual_dur - grace_dur)

    # Neighbor turn: upper -> target -> lower, taking first 0.24 beats of a >= 0.75-beat note
    if actual_dur < 0.75:
        return [], note_beat, actual_dur

    step_dur = 0.08
    upper = neighbor_pitch(target_pitch, 1, pool, index_map)
    lower = neighbor_pitch(target_pitch, -1, pool, index_map)
    orn_vel = max(35, vel - 14)

    add_ev(channel, upper, orn_vel, note_beat, step_dur)
    add_ev(channel, target_pitch, orn_vel, note_beat + step_dur, step_dur)
    add_ev(channel, lower, orn_vel, note_beat + 2 * step_dur, step_dur)

    turn_span = 3 * step_dur
    return extra, note_beat + turn_span, max(0.2, actual_dur - turn_span)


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
    cycles: int = 2,
    tempo_bpm: int = 108,
    seed: int | None = None,
    port_name: str | None = None,
    pizz_prob: float = 0.22,
) -> None:
    """
    Plays the tune in AABB form repeated `cycles` times
    (cycles=2 -> A A B B A A B B, 8 phrases total).
    """
    rng = random.Random(seed)
    sec_per_beat = 60.0 / tempo_bpm
    beats_per_bar = 4.0
    phrase_beats = beats_per_bar * 4  # 16 beats = 4 bars
    motif_a = generate_motif_a()
    motif_b = generate_motif_b()

    sequence = TUNE_FORM * cycles
    total_phrases = len(sequence)
    current_pitch = 69  # A4

    with choose_output_port(port_name) as outport:
        print(f"Playing {''.join(sequence)} Anglais form on MIDI port: {outport.name}")

        outport.send(mido.Message("program_change", channel=CH_NYCKELHARPA, program=NYCKELHARPA_PROG))
        outport.send(mido.Message("program_change", channel=CH_HUMMEL, program=HUMMEL_PLUCK_PROG))
        outport.send(mido.Message("program_change", channel=CH_FLUTE, program=FLUTE_PROG))
        outport.send(mido.Message("program_change", channel=CH_PIZZ, program=PIZZICATO_PROG))

        events: list[tuple[float, int, mido.Message]] = []

        def schedule_note(channel: int, note: int, velocity: int, start_beat: float, dur_beats: float):
            end_beat = start_beat + dur_beats
            events.append((start_beat, 1, mido.Message("note_on", channel=channel, note=note, velocity=velocity)))
            events.append((end_beat, 0, mido.Message("note_off", channel=channel, note=note, velocity=0)))

        for phrase_idx, section in enumerate(sequence):
            is_b_part = (section == "B")
            is_repeat = (phrase_idx > 0 and sequence[phrase_idx - 1] == section)

            chords = CHORDS_B if is_b_part else CHORDS_A
            motif = motif_b if is_b_part else motif_a
            pool, index_map = (POOL_B, INDEX_B) if is_b_part else (POOL_A, INDEX_A)
            low, high = RANGE_B if is_b_part else RANGE_A
            center = 76 if is_b_part else 69
            response_anchor = 72 if is_b_part else 65
            phrase_start = phrase_idx * phrase_beats

            # 1. Plucked Hummel accompaniment
            for bar_idx, chord in enumerate(chords):
                bar_start = phrase_start + bar_idx * beats_per_bar
                root_low = chord["root"] - 12
                fifth_low = root_low + 7
                upper_tone = chord["tones"][-1] - (0 if is_b_part else 12)
                schedule_note(CH_HUMMEL, root_low, 58 if not is_b_part else 62, bar_start + 0.0, 0.9)
                schedule_note(CH_HUMMEL, fifth_low, 44, bar_start + 1.0, 0.9)
                schedule_note(CH_HUMMEL, upper_tone, 44 if is_b_part else 42, bar_start + 2.5, 0.45)
                schedule_note(CH_HUMMEL, fifth_low, 48, bar_start + 3.0, 0.9)

            # 2. Sami frame-drum pulse
            for bar_idx in range(len(chords)):
                bar_start = phrase_start + bar_idx * beats_per_bar
                schedule_note(CH_DRUM, SAMI_DRUM_NOTE, 46, bar_start + 0.0, 0.25)
                schedule_note(CH_DRUM, SAMI_DRUM_NOTE, 36, bar_start + 2.0, 0.25)
                if (is_b_part or is_repeat) and bar_idx in (1, 3):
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

                is_last_note_in_phrase = (i == len(motif) - 1)
                is_final_note = (phrase_idx == total_phrases - 1 and is_last_note_in_phrase)
                if is_last_note_in_phrase:
                    if is_final_note:
                        current_pitch = 74
                    elif is_repeat:
                        current_pitch = 74 if is_b_part else ROOT_MIDI
                    else:
                        current_pitch = 76 if is_b_part else 69

                if bar_idx < 2:
                    vel = rng.randint(72, 86) if is_b_part else rng.randint(68, 82)
                    if is_repeat:
                        vel = min(92, vel + 4)

                    main_start, main_dur = note_beat, actual_dur
                    if is_repeat and not is_final_note:
                        orn_events, main_start, main_dur = build_ornament_events(
                            CH_NYCKELHARPA, current_pitch, vel, note_beat, actual_dur, rng, pool, index_map
                        )
                        events.extend(orn_events)

                    schedule_note(CH_NYCKELHARPA, current_pitch, vel, main_start, main_dur)

                    drone_note = choose_double_stop_drone(current_pitch, chord, rng)
                    if drone_note is not None:
                        drone_vel = max(32, vel - 24)
                        schedule_note(CH_NYCKELHARPA, drone_note, drone_vel, main_start, main_dur)
                else:
                    flute_pitch = min(84, current_pitch + 12) if (not is_b_part and rng.random() < 0.3) else current_pitch
                    vel = rng.randint(64, 78) if is_b_part else rng.randint(60, 74)

                    main_start, main_dur = note_beat, actual_dur
                    if is_repeat and not is_final_note:
                        orn_events, main_start, main_dur = build_ornament_events(
                            CH_FLUTE, flute_pitch, vel, note_beat, actual_dur, rng, pool, index_map
                        )
                        events.extend(orn_events)

                    schedule_note(CH_FLUTE, flute_pitch, vel, main_start, main_dur)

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
    play_live(cycles=120, tempo_bpm=108, seed=None, port_name=None, pizz_prob=0.22)