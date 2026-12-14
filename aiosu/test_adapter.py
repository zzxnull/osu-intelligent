import numpy as np

from environment.osupy_adapter import OsuPyAdapter

# Initialize adapter
adapter = OsuPyAdapter()

# Simulate the output of get_game_context()
fake_context = {
    "time": 5000,

    "cursor": (256, 192),

    "combo": 42,
    "accuracy": 0.97,
    "misses": 2,

    "previous_object": {
        "type": "circle",
        "x": 100,
        "y": 150,
        "time": 4500,
    },

    "upcoming_objects": [
        {
            "type": "circle",
            "x": 300,
            "y": 200,
            "time": 5500,
        },
        {
            "type": "slider",
            "x": 100,
            "y": 100,
            "time": 6000,
            "end_x": 300,
            "end_y": 200,
            "end_time": 7000,
        },
    ],
}

# Encode context
observation = adapter.encode(fake_context)

# Display results
print("Observation:", observation)
print("Shape:", observation.shape)
print("Data type:", observation.dtype)

# Basic validation
assert observation.shape == (adapter.observation_size,)  # 52 with defaults
assert observation.dtype == np.float32
assert np.all(np.isfinite(observation))

print("\nAdapter test successful!")