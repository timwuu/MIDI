import struct

def write_varlen(val):
    res = bytearray([val & 0x7F])
    val >>= 7
    while val > 0:
        res.append(0x80 | (val & 0x7F))
        val >>= 7
    res.reverse()
    return bytes(res)

def create_track(events):
    events.sort(key=lambda x: (
        x[0],
        0 if x[1][0] == 0xFF else (1 if (x[1][0] & 0xF0) == 0xC0 else (2 if (x[1][0] & 0xF0) == 0x80 else 3))
    ))
    data = bytearray()
    last_tick = 0
    for tick, msg in events:
        delta = tick - last_tick
        last_tick = tick
        data.extend(write_varlen(delta))
        data.extend(msg)
    data.extend(write_varlen(0) + b'\xFF\x2F\x00')
    return b'MTrk' + struct.pack('>I', len(data)) + bytes(data)

TPQ = 480
BPM = 104
TEMPO = int(60_000_000 / BPM)

def b(bars, beats=0.0):
    return int(round((bars * 4.0 + beats) * TPQ))

def add_note(events, ch, pitch, start_tick, dur_tick, vel):
    events.append((start_tick, bytes([0x90 | ch, pitch, vel])))
    events.append((start_tick + dur_tick, bytes([0x80 | ch, pitch, 0])))

t0 = [
    (0, b'\xFF\x51\x03' + TEMPO.to_bytes(3, 'big')),
    (0, b'\xFF\x58\x04\x04\x02\x18\x08'),
    (0, b'\xFF\x59\x02\x01\x00'), # G Major
]

t1 = [(0, bytes([0xC0 | 0, 73]))] # Flute
t2 = [(0, bytes([0xC0 | 1, 48]))] # String Ensemble
t3 = [(0, bytes([0xC0 | 2, 46]))] # Orchestral Harp
t4 = [(0, bytes([0xC0 | 3, 45]))] # Pizzicato Strings

chords = [
    # Section A (Bars 0-7)
    ([55, 59, 62], 43),     # G
    ([54, 57, 62], 42),     # D/F#
    ([52, 55, 59], 40),     # Em
    ([55, 59, 62], 47),     # G/B
    ([55, 60, 64], 48),     # C
    ([55, 59, 62], 47),     # G/B
    ([57, 60, 64], 45),     # Am
    ([54, 57, 60], 50),     # D7
    # Section B (Bars 8-15)
    ([55, 60, 64], 48),     # C
    ([54, 57, 62], 50),     # D
    ([55, 59, 62], 43),     # G
    ([52, 55, 59], 40),     # Em
    ([57, 60, 64], 45),     # Am
    ([54, 57, 62], 50),     # D
    ([55, 59, 62], 43),     # G
    ([54, 57, 60], 50),     # D7 turnaround
]

for bar, (triad, bass_root) in enumerate(chords):
    arp = [triad[0], triad[1], triad[2], triad[1], triad[0] + 12, triad[2], triad[1], triad[2]]
    for i, note in enumerate(arp):
        vel = 62 if i % 2 == 0 else 54
        add_note(t3, 2, note, b(bar, i * 0.5), int(TPQ * 0.45), vel)

    fifth = bass_root + 7 if bar not in [7, 15] else bass_root + 6
    bass_line = [
        bass_root,
        fifth,
        bass_root + 12 if bar % 2 == 0 else fifth,
        bass_root + 2 if bar in [7, 15] else fifth
    ]
    for beat, bn in enumerate(bass_line):
        vel = 74 if beat in [0, 2] else 64
        add_note(t4, 3, bn, b(bar, beat), int(TPQ * 0.4), vel)

melody = [
    # Section A
    (0, 0.0, 79, 1.5, 86), (0, 1.5, 81, 0.5, 80), (0, 2.0, 83, 1.0, 88), (0, 3.0, 79, 1.0, 82),
    (1, 0.0, 81, 1.5, 85), (1, 1.5, 78, 0.5, 78), (1, 2.0, 74, 2.0, 80),
    (2, 0.0, 76, 1.5, 84), (2, 1.5, 78, 0.5, 78), (2, 2.0, 79, 1.0, 86), (2, 3.0, 83, 1.0, 84),
    (3, 0.0, 81, 1.0, 82), (3, 1.0, 79, 1.0, 80), (3, 2.0, 78, 2.0, 78),
    (4, 0.0, 84, 1.5, 88), (4, 1.5, 83, 0.5, 82), (4, 2.0, 81, 1.0, 84), (4, 3.0, 79, 1.0, 80),
    (5, 0.0, 83, 1.5, 86), (5, 1.5, 81, 0.5, 80), (5, 2.0, 79, 1.0, 82), (5, 3.0, 76, 1.0, 78),
    (6, 0.0, 81, 1.0, 84), (6, 1.0, 79, 1.0, 80), (6, 2.0, 78, 1.0, 78), (6, 3.0, 76, 1.0, 76),
    (7, 0.0, 78, 2.0, 82), (7, 2.0, 74, 1.5, 76), (7, 3.5, 78, 0.5, 80),
    # Section B
    (8, 0.0, 84, 1.0, 88), (8, 1.0, 86, 1.0, 90), (8, 2.0, 88, 1.5, 92), (8, 3.5, 86, 0.5, 84),
    (9, 0.0, 84, 1.0, 86), (9, 1.0, 83, 1.0, 84), (9, 2.0, 81, 2.0, 82),
    (10, 0.0, 83, 1.0, 86), (10, 1.0, 84, 1.0, 88), (10, 2.0, 86, 1.5, 90), (10, 3.5, 84, 0.5, 82),
    (11, 0.0, 83, 1.0, 84), (11, 1.0, 81, 1.0, 82), (11, 2.0, 79, 2.0, 80),
    (12, 0.0, 81, 1.5, 85), (12, 1.5, 83, 0.5, 80), (12, 2.0, 84, 1.0, 86), (12, 3.0, 81, 1.0, 82),
    (13, 0.0, 86, 1.5, 88), (13, 1.5, 84, 0.5, 82), (13, 2.0, 83, 1.0, 84), (13, 3.0, 81, 1.0, 80),
    (14, 0.0, 79, 2.0, 86), (14, 2.0, 83, 1.0, 84), (14, 3.0, 86, 1.0, 86),
    (15, 0.0, 84, 1.0, 82), (15, 1.0, 81, 1.0, 80), (15, 2.0, 78, 1.5, 78), (15, 3.5, 78, 0.5, 82),
]

for bar, beat, pitch, dur, vel in melody:
    add_note(t1, 0, pitch, b(bar, beat), int(dur * TPQ * 0.95), vel)

strings = [
    (0, 0.0, 71, 4.0, 62), (1, 0.0, 69, 4.0, 60),
    (2, 0.0, 67, 2.0, 60), (2, 2.0, 71, 2.0, 62),
    (3, 0.0, 74, 2.0, 62), (3, 2.0, 71, 2.0, 60),
    (4, 0.0, 72, 2.0, 62), (4, 2.0, 76, 2.0, 64),
    (5, 0.0, 74, 2.0, 62), (5, 2.0, 71, 2.0, 60),
    (6, 0.0, 72, 2.0, 60), (6, 2.0, 69, 2.0, 58),
    (7, 0.0, 69, 2.0, 60), (7, 2.0, 66, 2.0, 58),
    (8, 0.0, 76, 2.0, 66), (8, 2.0, 79, 2.0, 68),
    (9, 0.0, 78, 2.0, 66), (9, 2.0, 74, 2.0, 64),
    (10, 0.0, 74, 2.0, 66), (10, 2.0, 79, 2.0, 68),
    (11, 0.0, 76, 2.0, 64), (11, 2.0, 71, 2.0, 62),
    (12, 0.0, 72, 2.0, 64), (12, 2.0, 76, 2.0, 66),
    (13, 0.0, 78, 2.0, 66), (13, 2.0, 74, 2.0, 64),
    (14, 0.0, 71, 2.0, 64), (14, 2.0, 74, 2.0, 66),
    (15, 0.0, 72, 2.0, 62), (15, 2.0, 69, 2.0, 60),
]

for bar, beat, pitch, dur, vel in strings:
    add_note(t2, 1, pitch, b(bar, beat), int(dur * TPQ * 0.98), vel)

tracks = [create_track(t0), create_track(t1), create_track(t2), create_track(t3), create_track(t4)]
header = b'MThd' + struct.pack('>IHHH', 6, 1, len(tracks), TPQ)

with open('dq_town_pastoral_bgm.mid', 'wb') as f:
    f.write(header)
    for trk in tracks:
        f.write(trk)

print("Saved dq_town_pastoral_bgm.mid")
