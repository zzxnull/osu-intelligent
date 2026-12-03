# Comment ouvrir

(Dans /osu!py)

source venv/bin/activate

python3 main.py
python3 main.py PARAM

### PARAM:
--settings NAME // Load certain settings preset (/config/settings_presets -> "name")

---
--playlist NAME // Start a specific playlist (/config/playlists -> "name")

---
--autoplay // Enable autoplay
--autoplay-min-od VALUE // Minimum OD
--autoplay-max-od VALUE	// Maximum OD
--autoplay-min-stars VALUE // Minimum difficulty
--autoplay-max-stars VALUE // Maximum difficulty
--autoplay-min-length VALUE	// Minimum duration
--autoplay-max-length VALUE	// Maximum duration
--autoplay-min-speed VALUE // Minimum speed
--autoplay-max-speed VALUE // Maximum speed