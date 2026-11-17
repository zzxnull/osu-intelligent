import tkinter as tk
from tkinter import filedialog, messagebox
from pathlib import Path


OUTPUT_FOLDER = Path(__file__).parent / "imported"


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

    cs = float(difficulty.get("CircleSize", 5))
    ar = float(difficulty.get(
        "ApproachRate",
        difficulty.get("OverallDifficulty", 5)
    ))
    od = float(difficulty.get("OverallDifficulty", 5))

    objects = []

    for line in sections.get("HitObjects", []):

        parts = line.split(",")

        if len(parts) < 5:
            continue

        x = int(parts[0])
        y = int(parts[1])
        time = int(parts[2])
        object_type = int(parts[3])

        is_circle = bool(object_type & 1)

        # Ignore other note types
        if not is_circle:
            continue

        new_combo = bool(object_type & 4)

        # The first object always starts a combo.
        if not objects:
            new_combo = True

        objects.append({
            "x": x,
            "y": y,
            "time": time,
            "new_combo": new_combo
        })

    return cs, ar, od, objects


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

            # Hit objects
            parts = line.split(",")

            if len(parts) < 3:
                continue

            x = int(parts[0])
            y = int(parts[1])
            time = int(parts[2])

            new_combo = (
                len(parts) > 3 and parts[3].strip() == "1"
            )

            if not objects:
                new_combo = True

            objects.append({
                "x": x,
                "y": y,
                "time": time,
                "new_combo": new_combo
            })

    return cs, ar, od, objects


def export_beatmap(filename, cs, ar, od, objects):

    OUTPUT_FOLDER.mkdir(parents=True, exist_ok=True)

    output_path = OUTPUT_FOLDER / (Path(filename).stem + ".txt")

    # Avoid overwriting an existing imported beatmap.
    counter = 1

    while output_path.exists():

        output_path = OUTPUT_FOLDER / (
            f"{Path(filename).stem}_{counter}.txt"
        )

        counter += 1

    with open(output_path, "w", encoding="utf-8") as file:

        file.write(f":CS,{cs:g}\n")
        file.write(f":AR,{ar:g}\n")
        file.write(f":OD,{od:g}\n\n")

        file.write("# x,y,time_ms,new_combo\n")

        for obj in objects:

            x = obj["x"]
            y = obj["y"]
            time = obj["time"]

            new_combo = 1 if obj["new_combo"] else 0

            # Only write the fourth parameter when needed.
            if new_combo:
                file.write(f"{x},{y},{time},1\n")
            else:
                file.write(f"{x},{y},{time}\n")

    return output_path


def import_beatmap(filename=None):

    if filename is None:
        filename = select_file()

    if not filename:
        return None

    filename = Path(filename)

    try:

        if filename.suffix.lower() == ".osu":

            cs, ar, od, objects = parse_osu(filename)

        elif filename.suffix.lower() == ".txt":

            # Detect osu! text exports versus custom-format files.
            with open(filename, "r", encoding="utf-8-sig") as file:
                content = file.read()

            if "osu file format" in content.lower():

                cs, ar, od, objects = parse_osu(filename)

            else:

                cs, ar, od, objects = parse_custom_txt(filename)

        else:
            raise ValueError("Unsupported file format.")

        output = export_beatmap(
            filename,
            cs,
            ar,
            od,
            objects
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