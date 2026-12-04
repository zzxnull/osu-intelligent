# Import this function to get important game data.
def get_game_context(game_state, current_time, cursor_position):
    objects = game_state.objects

    upcoming = []
    previous = None

    for obj in objects:
        end_time = (
            obj["end_time"]
            if obj["type"] == "slider"
            else obj["time"]
        )

        if end_time < current_time:
            previous = obj
            continue

        upcoming.append(obj)

        if len(upcoming) >= 5:
            break

    return {
        "time": current_time,
        "cursor": cursor_position,
        "previous_object": previous,
        "upcoming_objects": upcoming,
        "combo": game_state.combo,
        "accuracy": game_state.accuracy,
        "misses": game_state.misses,
    }