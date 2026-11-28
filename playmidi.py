import pygame
import time

pygame.mixer.init()
pygame.mixer.music.load("dq_town_inn_field_bgm.mid")
pygame.mixer.music.play(loops=-1)

try:
    while True:  # pygame.mixer.music.get_busy():
        time.sleep(0.1)
except KeyboardInterrupt:
    pygame.mixer.music.stop()