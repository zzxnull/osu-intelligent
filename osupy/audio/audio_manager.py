import pygame
import soundfile as sf
from pathlib import Path
import numpy as np
import tempfile
import os

class AudioManager:

    def __init__(self, enabled=True):
        self.enabled = enabled

        # Music state
        self.music_loaded = False
        self.music_data = None
        self.music_sample_rate = None
        self.music_speed = 1.0
        self.music_temp_path = None

        # Sounds
        self.circle_sound = None
        self.slider_sound = None

        # Volumes
        self.music_volume = 0.5
        self.hitsound_volume = 0.5

        # No audio initialization needed for AI
        if not self.enabled:
            return

        # Initialize mixer if necessary
        if not pygame.mixer.get_init():
            pygame.mixer.init(
                frequency=44100,
                size=-16,
                channels=2,
                buffer=1024
            )

        pygame.mixer.set_num_channels(16)

        # Channel 0: slider loop
        self.slide_channel = pygame.mixer.Channel(0)

        # Channels 1-15: hitsounds
        self.hitsound_channels = [
            pygame.mixer.Channel(i)
            for i in range(1, 16)
        ]

    def load_sounds(self):
        if not self.enabled:
            return False

        self.circle_sound = pygame.mixer.Sound(
            "assets/audio/hitsounds/normal-hit.wav"
        )

        self.slider_sound = pygame.mixer.Sound(
            "assets/audio/hitsounds/slider-slide.wav"
        )

        self.circle_sound.set_volume(self.hitsound_volume)
        self.slider_sound.set_volume(self.hitsound_volume)

        return True

    # --------------------
    # MUSIC
    # --------------------

    def resample_audio(self, audio, speed):
        """
        Change audio playback speed using NumPy.
        1.0 = normal
        0.8 = slower
        1.2 = faster

        Pitch changes along with speed.
        """

        if speed <= 0:
            raise ValueError("Speed must be greater than 0")

        if speed == 1.0:
            return audio.copy()

        original_length = len(audio)
        new_length = max(1, round(original_length / speed))

        old_positions = np.arange(original_length)
        new_positions = np.arange(new_length) * speed

        # Resample each channel independently
        resampled = np.column_stack([
            np.interp(
                new_positions,
                old_positions,
                audio[:, channel]
            )
            for channel in range(audio.shape[1])
        ])

        return resampled.astype(np.float32)


    def set_music_speed(self, speed):
        """
        Change music playback speed.

        Reloads the music at the requested speed.
        Music playback remains compatible with pygame.mixer.music.
        """

        if self.music_data is None or not self.enabled:
            return False

        try:
            was_playing = pygame.mixer.music.get_busy()

            pygame.mixer.music.stop()

            # Resample original audio (never resample an already
            # resampled version, to avoid quality degradation).
            modified_audio = self.resample_audio(
                self.music_data,
                speed
            )

            # Create temporary WAV
            temp_file = tempfile.NamedTemporaryFile(
                suffix=".wav",
                delete=False
            )

            temp_path = temp_file.name
            temp_file.close()

            sf.write(
                temp_path,
                modified_audio,
                self.music_sample_rate,
                subtype="PCM_16"
            )

            # Load the new music
            pygame.mixer.music.load(temp_path)

            # Keep the old temporary file until the new one is loaded.
            old_temp = self.music_temp_path

            self.music_temp_path = temp_path
            self.music_speed = speed

            pygame.mixer.music.set_volume(self.music_volume)

            if old_temp and os.path.exists(old_temp):
                os.remove(old_temp)

            if was_playing:
                pygame.mixer.music.play()

            return True

        except (pygame.error, OSError, ValueError) as e:
            print(f"[Audio] Could not change music speed: {e}")
            return False


    def load_music(self, music_name, speed=1.0):
        if not music_name or not self.enabled:
            self.music_loaded = False
            return False

        music_path = Path("assets/audio/music") / music_name

        if not music_path.is_file():
            print(f"[Audio] Music file not found: {music_path}")
            self.music_loaded = False
            return False

        try:
            self.music_data, self.music_sample_rate = sf.read(
                str(music_path),
                dtype="float32",
                always_2d=True
            )

            if len(self.music_data) == 0:
                raise ValueError("Music file contains no audio data")

            if not pygame.mixer.get_init():
                raise pygame.error("Pygame mixer is not initialized")

            success = self.set_music_speed(speed)

            self.music_loaded = success

            if not success:
                self.music_data = None

            return success

        except (pygame.error, OSError, ValueError) as e:

            print(f"[Audio] Could not load music: {e}")

            self.music_loaded = False
            self.music_data = None

            return False


    def play_music(self):
        if not getattr(self, "music_loaded", False) or not self.enabled:
            return

        try:
            pygame.mixer.music.play()
        except pygame.error as e:
            print(f"[Audio] Could not play music: {e}")


    def pause_music(self):
        if not getattr(self, "music_loaded", False) or not self.enabled:
            return

        try:
            pygame.mixer.music.pause()
        except pygame.error as e:
            print(f"[Audio] Could not pause music: {e}")


    def resume_music(self):
        if not getattr(self, "music_loaded", False) or not self.enabled:
            return

        try:
            pygame.mixer.music.unpause()
        except pygame.error as e:
            print(f"[Audio] Could not resume music: {e}")


    def stop_music(self):
        if not getattr(self, "music_loaded", False) or not self.enabled:
            return

        try:
            pygame.mixer.music.stop()
        except pygame.error as e:
            print(f"[Audio] Could not stop music: {e}")

    # --------------------
    # HITSOUNDS
    # --------------------

    def play_circle(self):
        if not self.circle_sound or not self.enabled:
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
        if not self.enabled:
            return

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
        if not self.enabled:
            return
        self.slide_channel.stop()

    # --------------------
    # CLEANUP
    # --------------------

    def stop_all(self):
        if not self.enabled:
            return
        
        self.stop_slider_audio()
        self.stop_music()

        if self.music_temp_path:
            if os.path.exists(self.music_temp_path):
                os.remove(self.music_temp_path)

            self.music_temp_path = None