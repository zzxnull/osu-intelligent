"""
Press / don't-press decision quality of a trained agent (own inputs).

Two classes, evaluated on held-out maps:
    Class 1  "press required"   : an object whose hit window is open
                                  (|t - object.time| <= 300-window)
    Class 2  "no press required": every step outside all those windows

    VP (TP)  object that received at least one key press inside its window
    FN       object that received none (missed click)
    FP       key press outside every window, or a 2nd+ press inside the same
             window (ghost click)
    VN (TN)  step outside all windows without a key press

    sensitivity = VP / (VP + FN)        specificity = VN / (VN + FP)

    python test10_click_metrics.py                       # 3 held-out maps
    python test10_click_metrics.py --fiche fiche-4-test.json   # also fills the numbers
"""
import argparse
import base64
import io
import json
import sys
from pathlib import Path

import numpy as np

AI_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(AI_DIR))

from stable_baselines3 import PPO

from playback import (
    add_filter_args, apply_filter_args, build_env, build_pool, load_run, resolve_run,
)


def click_metrics(model, cfg, pool, spec):
    env = build_env(cfg, pool, sequential=[spec], seed=0)
    if env.unwrapped.training_mode != "standard":
        raise SystemExit("This metric needs a 'standard' (own inputs) model.")

    obs, _ = env.reset()
    state = env.unwrapped.game.game_state
    window = state.hit_window[0]
    times = np.array([o["time"] for o in state.objects], dtype=float)

    step_times, edges = [], []
    prev = [False, False]

    while True:
        action, _ = model.predict(obs, deterministic=True)
        keys = [bool(action[2] > 0), bool(action[3] > 0)]
        t = env.unwrapped.current_time
        step_times.append(t)
        if (keys[0] and not prev[0]) or (keys[1] and not prev[1]):
            edges.append(t)
        prev = keys
        obs, _, terminated, truncated, info = env.step(action)
        if terminated or truncated:
            break
    env.close()

    step_times = np.array(step_times)
    edges = np.array(edges, dtype=float)

    def in_zone(values):
        if len(values) == 0:
            return np.zeros(0, dtype=bool)
        return (np.abs(values[:, None] - times[None, :]) <= window).any(axis=1)

    edge_in = in_zone(edges)
    per_object = np.array(
        [int((np.abs(edges - t0) <= window).sum()) for t0 in times]
    )

    tp = int((per_object >= 1).sum())
    fn = int((per_object == 0).sum())
    extra = int(np.maximum(per_object - 1, 0).sum())
    fp = int((~edge_in).sum()) + extra

    steps_outside = int((~in_zone(step_times)).sum())
    tn = steps_outside - int((~edge_in).sum())

    return {
        "map": spec.label(),
        "tp": tp, "fn": fn, "fp": fp, "tn": tn,
        "sensitivity": tp / max(tp + fn, 1),
        "specificity": tn / max(tn + fp, 1),
        "accuracy_game": info["accuracy"],
    }


def pct(x):
    return f"{100 * x:.2f} %"


def make_images(rows, run_dir):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib missing: no images (pip install matplotlib)")
        return None, None

    def to_data_uri(fig):
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=110, bbox_inches="tight")
        plt.close(fig)
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()

    tp = sum(r["tp"] for r in rows); fn = sum(r["fn"] for r in rows)
    fp = sum(r["fp"] for r in rows); tn = sum(r["tn"] for r in rows)
    m = np.array([[tp, fn], [fp, tn]])

    fig, ax = plt.subplots(figsize=(4.6, 3.8))
    ax.imshow(np.log10(m + 1), cmap="Blues")
    labels = ["Appuyer", "Ne pas appuyer"]
    ax.set_xticks([0, 1], [f"{l}\n(prédit)" for l in labels])
    ax.set_yticks([0, 1], [f"{l}\n(réel)" for l in labels])
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f"{m[i, j]:,}".replace(",", " "), ha="center",
                    va="center", fontsize=13, color="black")
    ax.set_title("Matrice de confusion (3 cartes inédites)")
    img1 = to_data_uri(fig)

    img2 = None
    hist = run_dir / "eval_history.csv"
    if hist.is_file():
        data = np.loadtxt(hist, delimiter=",", skiprows=1, ndmin=2)
        fig, ax = plt.subplots(figsize=(5.2, 3.4))
        ax.plot(data[:, 0] / 1000, data[:, 1], marker="o", ms=3)
        ax.set_xlabel("Pas d'entraînement (milliers)")
        ax.set_ylabel("Précision sur cartes inédites (%)")
        ax.set_title("Courbe d'apprentissage")
        ax.grid(alpha=0.3)
        img2 = to_data_uri(fig)
    return img1, img2


def fill_fiche(path, rows, img1, img2):
    with open(path, "r", encoding="utf-8") as f:
        fiche = json.load(f)
    e = fiche["etat"]

    ordinals = ["1er essai", "2ème essai", "3ème essai"]
    for key, (c1, c2, ratio) in {
        "lignesSensibilite": ("tp", "fn", "sensitivity"),
        "lignesSpecificite": ("tn", "fp", "specificity"),
    }.items():
        lines = e[key]
        for i, r in enumerate(rows[:3]):
            lines[i].update(col1=str(r[c1]), col2=str(r[c2]), resultat=pct(r[ratio]))
        lines[3].update(
            col1=str(sum(r[c1] for r in rows)),
            col2=str(sum(r[c2] for r in rows)),
            resultat=pct(float(np.mean([r[ratio] for r in rows]))),
        )

    tp = sum(r["tp"] for r in rows); fn = sum(r["fn"] for r in rows)
    fp = sum(r["fp"] for r in rows); tn = sum(r["tn"] for r in rows)
    e["matriceConfusion"][1][1:] = [str(tp), str(fn)]
    e["matriceConfusion"][2][1:] = [str(fp), str(tn)]

    if img1:
        e["imageVisuel1Data"] = img1
    if img2:
        e["imageVisuel2Data"] = img2

    out = Path(path).with_name(Path(path).stem + "_rempli.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(fiche, f, ensure_ascii=False, indent=2)
    print(f"\nNumbers written to {out}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", default=None)
    parser.add_argument("--model", choices=["best", "final"], default="best")
    parser.add_argument("--trials", type=int, default=3)
    parser.add_argument("--fiche", default=None)
    add_filter_args(parser)
    args = parser.parse_args()

    run_dir = resolve_run(args.run)
    cfg, model_path = load_run(run_dir, args.model)
    apply_filter_args(cfg, args)
    print(f"Run: {run_dir.name} | model: {model_path.name}")

    model = PPO.load(str(model_path), device="cpu")
    pool = build_pool(cfg)
    specs = pool.eval_specs()[: args.trials]

    rows = [click_metrics(model, cfg, pool, s) for s in specs]

    print(f"\n{'trial':5} {'VP':>5} {'FN':>4} {'FP':>4} {'VN':>7} "
          f"{'sens.':>8} {'spec.':>8}  map")
    for i, r in enumerate(rows, 1):
        print(f"{i:<5} {r['tp']:5d} {r['fn']:4d} {r['fp']:4d} {r['tn']:7d} "
              f"{pct(r['sensitivity']):>8} {pct(r['specificity']):>8}  {r['map']}")
    print(f"\nMean sensitivity {pct(np.mean([r['sensitivity'] for r in rows]))} | "
          f"mean specificity {pct(np.mean([r['specificity'] for r in rows]))}")

    if args.fiche:
        img1, img2 = make_images(rows, run_dir)
        fill_fiche(args.fiche, rows, img1, img2)


if __name__ == "__main__":
    main()
