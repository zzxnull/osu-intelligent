"""
Beatmap Data Augmenter
---------------------
Batch-generates augmented copies of custom beatmaps.

Expected custom format:
    :CS,3.6
    :AR,9.2
    :OD,8.5

    C,x,y,time_ms[,new_combo]
    S,x,y,start_time,end_x,end_y,end_time,new_combo

Coordinates are assumed to use the standard osu! playfield: 512 x 384.
Mutation is applied BEFORE mirroring.
"""

import random
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path


PLAYFIELD_WIDTH = 512.0
PLAYFIELD_HEIGHT = 384.0


def parse_object_line(line):
    """Return a parsed object, or None if this isn't a C/S object line."""
    parts = [part.strip() for part in line.split(",")]
    if not parts:
        return None

    try:
        if parts[0] == "C" and len(parts) >= 4:
            return {
                "type": "C",
                "x": float(parts[1]),
                "y": float(parts[2]),
                "time": float(parts[3]),
                "extra": parts[4:],
            }

        if parts[0] == "S" and len(parts) >= 8:
            return {
                "type": "S",
                "x": float(parts[1]),
                "y": float(parts[2]),
                "time": float(parts[3]),
                "end_x": float(parts[4]),
                "end_y": float(parts[5]),
                "end_time": float(parts[6]),
                "extra": parts[7:],
            }
    except ValueError:
        return None

    return None


def format_number(value):
    """Avoid writing unnecessary .0 decimals."""
    rounded = round(value, 3)
    if rounded.is_integer():
        return str(int(rounded))
    return f"{rounded:g}"


def serialize_object(obj):
    if obj["type"] == "C":
        fields = [
            "C",
            format_number(obj["x"]),
            format_number(obj["y"]),
            format_number(obj["time"]),
            *obj["extra"],
        ]
    else:
        fields = [
            "S",
            format_number(obj["x"]),
            format_number(obj["y"]),
            format_number(obj["time"]),
            format_number(obj["end_x"]),
            format_number(obj["end_y"]),
            format_number(obj["end_time"]),
            *obj["extra"],
        ]

    return ",".join(fields)


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def mutate_objects(objects, noise_sigma, reorder_enabled, rng):
    """
    Apply small coordinate noise, then optionally shuffle positions among
    short consecutive-circle groups. Object timestamps stay unchanged.
    """
    mutated = [dict(obj, extra=list(obj["extra"])) for obj in objects]

    if noise_sigma > 0:
        for obj in mutated:
            obj["x"] = clamp(
                obj["x"] + rng.gauss(0, noise_sigma),
                0,
                PLAYFIELD_WIDTH,
            )
            obj["y"] = clamp(
                obj["y"] + rng.gauss(0, noise_sigma),
                0,
                PLAYFIELD_HEIGHT,
            )

            if obj["type"] == "S":
                obj["end_x"] = clamp(
                    obj["end_x"] + rng.gauss(0, noise_sigma),
                    0,
                    PLAYFIELD_WIDTH,
                )
                obj["end_y"] = clamp(
                    obj["end_y"] + rng.gauss(0, noise_sigma),
                    0,
                    PLAYFIELD_HEIGHT,
                )

    if reorder_enabled and len(mutated) >= 2 and rng.random() < 0.5:
        # Only shuffle positions within consecutive circle runs.
        # Sliders break a run. Timing and object order remain untouched.
        index = 0
        while index < len(mutated):
            if mutated[index]["type"] != "C":
                index += 1
                continue

            run_end = index
            while run_end < len(mutated) and mutated[run_end]["type"] == "C":
                run_end += 1

            run = mutated[index:run_end]
            if len(run) >= 2:
                # Restrict changes to small groups, rather than scrambling a
                # whole section of the map.
                group_size = min(len(run), 4)
                for group_start in range(0, len(run), group_size):
                    group = run[group_start:group_start + group_size]
                    if len(group) >= 2 and rng.random() < 0.5:
                        positions = [(obj["x"], obj["y"]) for obj in group]
                        rng.shuffle(positions)
                        for obj, (x, y) in zip(group, positions):
                            obj["x"], obj["y"] = x, y

            index = run_end

    return mutated


def mirror_objects(objects, horizontal=False, vertical=False):
    """Mirror coordinates around the playfield's horizontal/vertical axes."""
    mirrored = [dict(obj, extra=list(obj["extra"])) for obj in objects]

    for obj in mirrored:
        if horizontal:
            obj["x"] = PLAYFIELD_WIDTH - obj["x"]
            if obj["type"] == "S":
                obj["end_x"] = PLAYFIELD_WIDTH - obj["end_x"]

        if vertical:
            obj["y"] = PLAYFIELD_HEIGHT - obj["y"]
            if obj["type"] == "S":
                obj["end_y"] = PLAYFIELD_HEIGHT - obj["end_y"]

    return mirrored


def augment_file(
    source_path,
    output_folder,
    noise_sigma,
    mutation_variants,
    include_horizontal,
    include_vertical,
    reorder_enabled,
):
    lines = source_path.read_text(encoding="utf-8-sig").splitlines()
    objects = []
    object_line_indices = []

    for index, line in enumerate(lines):
        parsed = parse_object_line(line)
        if parsed is not None:
            objects.append(parsed)
            object_line_indices.append(index)

    if not objects:
        raise ValueError("No valid C/S objects found.")

    # The unmirrored orientation is included as a variant.
    mirror_variants = [(False, False, "normal")]
    if include_horizontal:
        mirror_variants.append((True, False, "horizontal"))
    if include_vertical:
        mirror_variants.append((False, True, "vertical"))
    if include_horizontal and include_vertical:
        mirror_variants.append((True, True, "180"))

    written = 0
    base_name = source_path.stem

    for mutation_index in range(mutation_variants):
        # Separate deterministic random stream for each generated mutation.
        rng = random.Random()

        mutated = mutate_objects(
            objects,
            noise_sigma,
            reorder_enabled,
            rng,
        )

        # Important: mirroring happens AFTER noise/reordering.
        for horizontal, vertical, mirror_name in mirror_variants:
            transformed = mirror_objects(
                mutated,
                horizontal=horizontal,
                vertical=vertical,
            )

            output_lines = list(lines)
            for line_index, obj in zip(object_line_indices, transformed):
                output_lines[line_index] = serialize_object(obj)

            output_name = (
                f"{base_name}_aug{mutation_index + 1:02d}_{mirror_name}.txt"
            )
            output_path = output_folder / output_name

            # Avoid overwriting an existing output.
            suffix = 1
            while output_path.exists():
                output_path = output_folder / (
                    f"{base_name}_aug{mutation_index + 1:02d}_"
                    f"{mirror_name}_{suffix}.txt"
                )
                suffix += 1

            output_path.write_text(
                "\n".join(output_lines) + "\n",
                encoding="utf-8",
            )
            written += 1

    return written


class AugmenterUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Beatmap Data Augmenter")
        self.root.resizable(False, False)

        self.input_folder = tk.StringVar()
        self.output_folder = tk.StringVar()
        self.noise_sigma = tk.DoubleVar(value=3.0)
        self.mutation_variants = tk.IntVar(value=3)
        self.horizontal = tk.BooleanVar(value=True)
        self.vertical = tk.BooleanVar(value=True)
        self.reorder = tk.BooleanVar(value=True)

        self.build_ui()

    def build_ui(self):
        padding = {"padx": 10, "pady": 5}

        folder_frame = ttk.LabelFrame(self.root, text="Folders")
        folder_frame.grid(row=0, column=0, sticky="ew", **padding)

        ttk.Label(folder_frame, text="Input maps").grid(
            row=0, column=0, sticky="w", padx=8, pady=5
        )
        ttk.Entry(
            folder_frame, textvariable=self.input_folder, width=48
        ).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(
            folder_frame, text="Browse...", command=self.pick_input
        ).grid(row=0, column=2, padx=5, pady=5)

        ttk.Label(folder_frame, text="Output folder").grid(
            row=1, column=0, sticky="w", padx=8, pady=5
        )
        ttk.Entry(
            folder_frame, textvariable=self.output_folder, width=48
        ).grid(row=1, column=1, padx=5, pady=5)
        ttk.Button(
            folder_frame, text="Browse...", command=self.pick_output
        ).grid(row=1, column=2, padx=5, pady=5)

        options = ttk.LabelFrame(self.root, text="Augmentation")
        options.grid(row=1, column=0, sticky="ew", **padding)

        ttk.Label(options, text="Position noise (standard deviation)").grid(
            row=0, column=0, sticky="w", padx=8, pady=5
        )
        ttk.Spinbox(
            options,
            from_=0,
            to=20,
            increment=0.5,
            textvariable=self.noise_sigma,
            width=8,
        ).grid(row=0, column=1, sticky="w", padx=5, pady=5)
        ttk.Label(options, text="playfield units").grid(
            row=0, column=2, sticky="w", padx=5, pady=5
        )

        ttk.Label(options, text="Mutation variants per map").grid(
            row=1, column=0, sticky="w", padx=8, pady=5
        )
        ttk.Spinbox(
            options,
            from_=1,
            to=100,
            increment=1,
            textvariable=self.mutation_variants,
            width=8,
        ).grid(row=1, column=1, sticky="w", padx=5, pady=5)

        mirror_frame = ttk.LabelFrame(self.root, text="Mirror variants")
        mirror_frame.grid(row=2, column=0, sticky="ew", **padding)

        ttk.Label(
            mirror_frame,
            text="The normal orientation is always included.",
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=8, pady=4)
        ttk.Checkbutton(
            mirror_frame,
            text="Horizontal mirror",
            variable=self.horizontal,
        ).grid(row=1, column=0, sticky="w", padx=8, pady=4)
        ttk.Checkbutton(
            mirror_frame,
            text="Vertical mirror",
            variable=self.vertical,
        ).grid(row=1, column=1, sticky="w", padx=8, pady=4)
        ttk.Label(
            mirror_frame,
            text="Enabling both also generates the 180° rotation.",
        ).grid(row=2, column=0, columnspan=2, sticky="w", padx=8, pady=4)

        ttk.Checkbutton(
            self.root,
            text="Occasionally shuffle positions among nearby consecutive circles",
            variable=self.reorder,
        ).grid(row=3, column=0, sticky="w", padx=15, pady=5)

        self.preview_label = ttk.Label(self.root, text="")
        self.preview_label.grid(row=4, column=0, sticky="w", padx=15, pady=4)

        ttk.Button(
            self.root,
            text="Generate augmented maps",
            command=self.run_augmentation,
        ).grid(row=5, column=0, pady=12)

        for variable in (
            self.mutation_variants,
            self.horizontal,
            self.vertical,
        ):
            variable.trace_add("write", lambda *_: self.update_preview())

        self.update_preview()

    def pick_input(self):
        folder = filedialog.askdirectory(title="Select input maps folder")
        if folder:
            self.input_folder.set(folder)
            if not self.output_folder.get():
                self.output_folder.set(str(Path(folder) / "augmented"))

    def pick_output(self):
        folder = filedialog.askdirectory(title="Select output folder")
        if folder:
            self.output_folder.set(folder)

    def update_preview(self):
        try:
            mutations = max(1, int(self.mutation_variants.get()))
        except (ValueError, tk.TclError):
            mutations = 1

        mirrors = 1
        if self.horizontal.get():
            mirrors += 1
        if self.vertical.get():
            mirrors += 1
        if self.horizontal.get() and self.vertical.get():
            mirrors += 1

        self.preview_label.config(
            text=f"Output per input map: {mutations * mirrors} variants"
        )

    def run_augmentation(self):
        input_path = Path(self.input_folder.get())
        output_path = Path(self.output_folder.get())

        if not input_path.is_dir():
            messagebox.showerror("Missing input", "Select a valid input folder.")
            return

        if not self.output_folder.get():
            messagebox.showerror("Missing output", "Select an output folder.")
            return

        try:
            noise = float(self.noise_sigma.get())
            mutations = int(self.mutation_variants.get())
            if noise < 0 or mutations < 1:
                raise ValueError
        except (ValueError, tk.TclError):
            messagebox.showerror(
                "Invalid settings",
                "Noise must be >= 0 and mutation variants must be >= 1.",
            )
            return

        files = sorted(
            path for path in input_path.glob("*.txt")
            if path.is_file()
        )
        if not files:
            messagebox.showinfo(
                "No maps found",
                "The input folder contains no .txt maps.",
            )
            return

        output_path.mkdir(parents=True, exist_ok=True)

        total_written = 0
        errors = []

        for source in files:
            try:
                total_written += augment_file(
                    source,
                    output_path,
                    noise,
                    mutations,
                    self.horizontal.get(),
                    self.vertical.get(),
                    self.reorder.get(),
                )
            except Exception as error:
                errors.append(f"{source.name}: {error}")

        summary = (
            f"Processed {len(files)} map(s).\n"
            f"Generated {total_written} augmented map(s).\n"
            f"Output: {output_path}"
        )
        if errors:
            summary += "\n\nSome maps could not be processed:\n"
            summary += "\n".join(errors[:10])
            if len(errors) > 10:
                summary += f"\n...and {len(errors) - 10} more."

        messagebox.showinfo("Augmentation complete", summary)


if __name__ == "__main__":
    root = tk.Tk()
    app = AugmenterUI(root)
    root.mainloop()
