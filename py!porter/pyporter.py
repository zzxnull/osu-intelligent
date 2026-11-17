import tkinter as tk
import re
from tkinter import filedialog, messagebox
from pathlib import Path


OUTPUT_FOLDER = Path(__file__).parent / "osu!py_maps"
FORMAT_VERSION = 2 # Will write "# V2 Format" at the beginning


def select_file():
    root = tk.Tk()
    root.withdraw()

    filename = filedialog.askopenfilename(
        title="Import Beatmap",
        filetypes=[
            ("Beatmap files", "*.osu *.txt"),
            ("osu! beatmaps", "*.osu"),
            ("Text files", "*.txt"),
            ("All files", "*.*")
        ]
    )

    root.destroy()
    return filename or None


def make_map_name(metadata, fallback):
    artist = metadata.get("ArtistUnicode") or metadata.get("Artist", "")
    title = metadata.get("TitleUnicode") or metadata.get("Title", "")
    version = metadata.get("Version", "")

    if artist and title:
        name = f"{artist} - {title}"
    else:
        name = title or artist or fallback

    if version:
        name += f" [{version}]"

    # Remove characters that aren't valid in filenames.
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "", name)
    name = name.strip(" .")

    return name[:180] or fallback


def parse_osu(filename):
    sections = {}
    current_section = None

    with open(filename, "r", encoding="utf-8-sig") as file:
        for raw_line in file:
            line = raw_line.strip()

            if not line or line.startswith("//"):
                continue

            if line.startswith("[") and line.endswith("]"):
                current_section = line[1:-1]
                sections[current_section] = []
                continue

            if current_section:
                sections[current_section].append(line)

    def get_properties(section):
        result = {}

        for line in sections.get(section, []):
            if ":" not in line:
                continue

            key, value = line.split(":", 1)
            result[key.strip()] = value.strip()

        return result

    difficulty = get_properties("Difficulty")

    metadata = get_properties("Metadata")
    map_name = make_map_name(metadata, Path(filename).stem)

    cs = float(difficulty.get("CircleSize", 5))
    ar = float(difficulty.get(
        "ApproachRate",
        difficulty.get("OverallDifficulty", 5)
    ))
    od = float(difficulty.get("OverallDifficulty", 5))

    slider_multiplier = float(difficulty.get("SliderMultiplier", 1.4))

    # Parse timing points.
    timing_points = []

    for line in sections.get("TimingPoints", []):
        parts = line.split(",")

        if len(parts) < 7:
            continue

        try:
            timing_points.append({
                "time": float(parts[0]),
                "beat_length": float(parts[1]),
                "uninherited": int(parts[6]) == 1
            })
        except ValueError:
            continue

    timing_points.sort(key=lambda point: point["time"])

    def get_slider_timing(start_time):
        beat_length = 500.0
        slider_velocity = 1.0

        for point in timing_points:
            if point["time"] > start_time:
                break

            if point["uninherited"]:
                if point["beat_length"] > 0:
                    beat_length = point["beat_length"]
            elif point["beat_length"] < 0:
                slider_velocity = -100.0 / point["beat_length"]

        return beat_length, slider_velocity

    objects = []

    for line in sections.get("HitObjects", []):
        parts = line.split(",")

        if len(parts) < 5:
            continue

        try:
            x = int(parts[0])
            y = int(parts[1])
            time = int(parts[2])
            object_type = int(parts[3])

            new_combo = bool(object_type & 4)

            # First object always starts a combo.
            if not objects:
                new_combo = True

            # Circle
            if object_type & 1:
                objects.append({
                    "type": "circle",
                    "x": x,
                    "y": y,
                    "time": time,
                    "new_combo": new_combo
                })

            # Slider
            elif object_type & 2:
                if len(parts) < 8:
                    continue

                curve_data = parts[5].split("|")

                # First element is the curve type.
                # Remaining elements are control points.
                control_points = curve_data[1:]

                if not control_points:
                    continue

                # Use the final control point as the endpoint.
                end_x, end_y = map(
                    int,
                    control_points[-1].split(":")
                )

                slides = max(1, int(parts[6]))
                pixel_length = float(parts[7])

                beat_length, slider_velocity = get_slider_timing(time)

                # Calculate slider duration.
                duration = (
                    pixel_length
                    / (slider_multiplier * 100.0 * slider_velocity)
                    * beat_length
                    * slides
                )

                end_time = round(time + duration)

                objects.append({
                    "type": "slider",
                    "x": x,
                    "y": y,
                    "time": time,
                    "end_x": end_x,
                    "end_y": end_y,
                    "end_time": end_time,
                    "new_combo": new_combo,
                    "slides": slides
                })

        except (ValueError, IndexError):
            continue

    return cs, ar, od, objects, map_name


def parse_custom_txt(filename):
    cs = 5
    ar = 5
    od = 5

    objects = []

    with open(filename, "r", encoding="utf-8-sig") as file:
        for raw_line in file:
            line = raw_line.strip()

            if not line or line.startswith("#"):
                continue

            # Parameters
            if line.startswith(":"):
                parts = line[1:].split(",")

                if len(parts) != 2:
                    continue

                key = parts[0].strip().upper()
                value = parts[1].strip()

                if key == "CS":
                    cs = float(value)
                elif key == "AR":
                    ar = float(value)
                elif key == "OD":
                    od = float(value)

                continue

            parts = line.split(",")

            try:
                # New format
                if parts[0].strip().upper() == "C":
                    objects.append({
                        "type": "circle",
                        "x": float(parts[1]),
                        "y": float(parts[2]),
                        "time": int(parts[3]),
                        "new_combo": (
                            len(parts) > 4 and parts[4].strip() == "1"
                        )
                    })

                elif parts[0].strip().upper() == "S":
                    objects.append({
                        "type": "slider",
                        "x": float(parts[1]),
                        "y": float(parts[2]),
                        "time": int(parts[3]),
                        "end_x": float(parts[4]),
                        "end_y": float(parts[5]),
                        "end_time": int(parts[6]),
                        "new_combo": (
                            len(parts) > 7 and parts[7].strip() == "1"
                        ),
                        "slides": 1
                    })

                # Legacy format: x,y,time,new_combo
                else:
                    if len(parts) < 3:
                        continue

                    objects.append({
                        "type": "circle",
                        "x": float(parts[0]),
                        "y": float(parts[1]),
                        "time": int(parts[2]),
                        "new_combo": (
                            len(parts) > 3 and parts[3].strip() == "1"
                        )
                    })

            except (ValueError, IndexError):
                continue

    if objects:
        objects[0]["new_combo"] = True

    return cs, ar, od, objects


def export_beatmap(filename, cs, ar, od, objects, map_name=None):
    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

    if map_name is None:
        map_name = Path(filename).stem

    output_path = OUTPUT_FOLDER / (map_name + ".txt")

    counter = 1

    while output_path.exists():
        output_path = OUTPUT_FOLDER / (
            f"{Path(filename).stem}_{counter}.txt"
        )
        counter += 1

    with open(output_path, "w", encoding="utf-8") as file:
        file.write(f"# V{FORMAT_VERSION} FORMAT\n")
        file.write(f":CS,{cs:g}\n")
        file.write(f":AR,{ar:g}\n")
        file.write(f":OD,{od:g}\n\n")

        file.write("# CIRCLE: C,x,y,time_ms,new_combo\n")
        file.write("# SLIDER: S,x,y,start_time,end_x,end_y,end_time,new_combo\n\n")

        for obj in objects:
            new_combo = 1 if obj["new_combo"] else 0

            if obj["type"] == "circle":
                file.write(
                    f"C,{obj['x']:g},{obj['y']:g},"
                    f"{obj['time']},{new_combo}\n"
                )

            elif obj["type"] == "slider":
                file.write(
                    f"S,{obj['x']:g},{obj['y']:g},"
                    f"{obj['time']},"
                    f"{obj['end_x']:g},{obj['end_y']:g},"
                    f"{obj['end_time']},{new_combo}\n"
                )

    return output_path


def import_beatmap(filename=None):
    map_name = None

    if filename is None:
        filename = select_file()

    if not filename:
        return None

    filename = Path(filename)

    try:

        if filename.suffix.lower() == ".osu":

            cs, ar, od, objects, map_name = parse_osu(filename)

        elif filename.suffix.lower() == ".txt":

            # Detect osu! text exports versus custom-format files.
            with open(filename, "r", encoding="utf-8-sig") as file:
                content = file.read()

            if "osu file format" in content.lower():

                cs, ar, od, objects, map_name = parse_osu(filename)

            else:

                cs, ar, od, objects = parse_custom_txt(filename)

        else:
            raise ValueError("Unsupported file format.")

        output = export_beatmap(
            filename,
            cs,
            ar,
            od,
            objects,
            map_name
        )

        print("Beatmap imported successfully!")
        print(f"Output: {output}")
        print(f"Objects: {len(objects)}")
        print(f"CS: {cs}")
        print(f"AR: {ar}")
        print(f"OD: {od}")

        return output

    except Exception as error:

        messagebox.showerror(
            "Import Error",
            str(error)
        )

        return None


if __name__ == "__main__":
    import_beatmap()