import pygame.midi
import time

# 1. Initialize the MIDI module
pygame.midi.init()

# 2. Get the default output device (usually your OS built-in synthesizer)
output_id = pygame.midi.get_default_output_id()
player = pygame.midi.Output(output_id)

try:
    # 3. Set an instrument (0 = Acoustic Grand Piano, 0-127 available)
    player.set_instrument(0)

    # 4. Play a C Major arpeggio dynamically (MIDI notes: C4=60, E4=64, G4=67)
    notes = [60, 64, 67, 72]

    for i in range(10):
        for note in notes:
            player.note_on(note, velocity=100)  # Start note (velocity 0-127)
            time.sleep(0.4)                      # Hold note
            player.note_off(note, velocity=100) # Stop note

finally:
    # 5. Clean up properly to avoid PortMidi errors
    del player
    pygame.midi.quit()
