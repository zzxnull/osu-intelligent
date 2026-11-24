import pygame

class AudioManager:

    def __init__(self):
        pygame.mixer.set_num_channels(16)

        # Channel 0: slider loop
        self.slide_channel = pygame.mixer.Channel(0)

        # Channels 1-15: hitsounds
        self.hitsound_channels = [
            pygame.mixer.Channel(i)
            for i in range(1, 16)
        ]

        self.circle_sound = None
        self.slider_sound = None

        self.music_volume = 0.5
        self.hitsound_volume = 0.5

    def load_sounds(self):
        self.circle_sound = pygame.mixer.Sound(
            "assets/audio/hitsounds/normal-hit.wav"
        )

        self.slider_sound = pygame.mixer.Sound(
            "assets/audio/hitsounds/slider-slide.wav"
        )

        self.circle_sound.set_volume(self.hitsound_volume)
        self.slider_sound.set_volume(self.hitsound_volume)

    # --------------------
    # MUSIC
    # --------------------

    def load_music(self, music_name):
        pygame.mixer.music.load(f"assets/audio/music/{music_name}")
        pygame.mixer.music.set_volume(self.music_volume)

    def play_music(self):
        pygame.mixer.music.play()

    def pause_music(self):
        pygame.mixer.music.pause()

    def resume_music(self):
        pygame.mixer.music.unpause()

    def stop_music(self):
        pygame.mixer.music.stop()

    # --------------------
    # HITSOUNDS
    # --------------------

    def play_circle(self):
        if not self.circle_sound:
            return

        for channel in self.hitsound_channels:
            if not channel.get_busy():
                channel.play(self.circle_sound)
                return

        # All channels busy: reuse the oldest channel
        self.hitsound_channels[0].play(self.circle_sound)

    # --------------------
    # SLIDER LOOP
    # --------------------

    def update_slider_audio(self, game_state):
        tracking_slider = any(
            obj["type"] == "slider"
            and obj.get("started", False)
            and obj.get("tracking", False)
            and not obj["hit"]
            and not obj["miss"]
            for obj in game_state.objects
        )

        if tracking_slider:
            if not self.slide_channel.get_busy():
                self.slide_channel.play(
                    self.slider_sound,
                    loops=-1
                )
        else:
            if self.slide_channel.get_busy():
                self.slide_channel.stop()

    def stop_slider_audio(self):
        self.slide_channel.stop()

    # --------------------
    # CLEANUP
    # --------------------

    def stop_all(self):
        self.stop_slider_audio()
        self.stop_music()