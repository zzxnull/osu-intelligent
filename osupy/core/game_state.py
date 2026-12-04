from collections import deque
from config.settings import BEATMAP_FOLDER

class GameState:
    def __init__(self):
        self.state = "menu"
        self.beatmaps = [] # file, name, difficulty
        self.selected_map = 0
        self.scroll_offset = 0

        # Playlist
        self.playlist = None
        self.playlist_maps = []
        self.playlist_index = 0

        # Settings
        self.settings = {
            "speed_modifier": 1,
            "difficulty_modifier": 0,
            "hidden_modifier": 0,
            "show_rating": True,
            "circle_color": True,
            "circle_numbers": True,
            "follow_points": True,
            "pre_song_delay": 1000, # 1 second
            "human_input": True
        }
        self.selected_setting = 0
        self.last_calculated_speed_modifier = None
        self.last_calculated_difficulty_modifier = None
        self.last_calculated_hidden_modifier = None

        # configuration for autoplay
        self.autoplay_config = {
            "enabled": True,
            "min_length": 1,
            "max_length": 999999,
            "min_od": 0,
            "max_od": 999,
            "min_difficulty": 0,
            "max_difficulty": 999,
            "min_speed": 1,
            "max_speed": 1,
            "random_order": True,
            "loop": False,
            "allow_ez": True,
            "allow_nm": True,
            "allow_hr": True,
            "allow_hd": True
        }

        # Gameplay stats & judgments
        self.score = 0
        self.combo = 0
        self.max_combo = 0
        self.misses = 0
        self.count_300 = 0
        self.count_100 = 0
        self.count_50 = 0
        self.performance_points = 0
        
        # UR Bar & Timing error tracking (stores tuples of [signed_error, hit_time])
        self.hit_errors = deque(maxlen=40)

        self.paused = False
        self.music_started = False
        self.pause_time = 0
        self.start_time = 0
        self.results_start_time = 0

        self.pp_estimates = []
        self.pp_cache_key = None

        self.current_map_audio = None
        self.current_map_CS = None
        self.current_map_AR = None
        self.current_map_OD = None
        self.current_map_difficulty = None
        self.current_map_name = ""
        self.objects = []
        self.circle_radius = 32
        self.approach_time = 1000
        self.hit_window = [49.5, 99.5, 149.5]

    def reset_game(self, map_data, map_name):
        self.objects = map_data["objects"]
        self.circle_radius = map_data["circle_radius"]
        self.approach_time = map_data["approach_time"]
        self.hit_window = map_data["hit_window"]
        self.current_map_name = map_name
        
        self.score = 0
        self.combo = 0
        self.max_combo = 0
        self.misses = 0
        self.count_300 = 0
        self.count_100 = 0
        self.count_50 = 0
        self.hit_errors.clear()
        self.paused = False
        self.pause_time = 0

    @property
    def accuracy(self):
        total_objects = self.count_300 + self.count_100 + self.count_50 + self.misses
        if total_objects == 0:
            return 100.0
        
        max_possible = total_objects * 300
        total_earned = (self.count_300 * 300) + (self.count_100 * 100) + (self.count_50 * 50)
        
        return (total_earned / max_possible) * 100.0