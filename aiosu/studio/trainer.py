"""
Studio trainer process.   python -m studio.trainer --run runs/<run>

Started by the UI (or by hand). Between PPO rollouts it:
  * reads new lines of control.jsonl and applies live parameter edits / commands
  * appends metrics.jsonl, events.jsonl and rewrites status.json
  * publishes live_policy.zip (viewport), takes snapshots, runs held-out evals
"""
import argparse
import sys
import time
import traceback
from pathlib import Path

import numpy as np

AI_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(AI_DIR))

from stable_baselines3 import PPO
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.utils import get_schedule_fn
from stable_baselines3.common.vec_env import DummyVecEnv, SubprocVecEnv, VecMonitor

from environment.factory import build_env, build_pool, make_env_fn
from studio import store
from studio.schema import BY_KEY, LIVE, coerce, read_values
from test07_training import run_episode, warm_start
from wrappers.reward_wrapper import EPISODE_INFO_KEYS


class StudioCallback(BaseCallback):
    def __init__(self, run_dir, cfg, vec, eval_env, pool, start_steps):
        super().__init__()
        self.run = Path(run_dir)
        self.cfg = cfg
        self.vec = vec
        self.eval_env = eval_env
        self.pool = pool
        self.start_steps = start_steps

        reward_cfg = store.read_json(self.run / "configs" / "reward.json", {})
        agent_cfg = store.read_json(self.run / "configs" / "agent.json", {})
        self.values = read_values(cfg, reward_cfg, agent_cfg)
        self.base_lr = self.values["ppo.learning_rate"]

        self.ctl_offset = 0
        prev = store.read_json(self.run / "status.json", {}) or {}
        # Parameter edits are replayed on every start (they rebuild your settings);
        # COMMANDS (stop / pause / snapshot) from an earlier session are not.
        self.cmd_floor = float(prev.get("updated", 0.0)) if prev.get("state") != "starting" else float(prev.get("prev_updated", 0.0))
        self.applied_wall = 0.0     # newest control record applied (UI shows queued edits until then)
        self.cur_eps = []           # training accuracies since the last curriculum raise
        self.done_ids = set()
        self.stop_requested = False
        self.paused = False

        self.eps = []              # finished episodes since last rollout end
        self.last_wall = time.time()
        self.last_steps = start_steps
        self.last_eval_step = start_steps
        self.last_snap_step = start_steps
        self.rollouts = 0
        self.best_score = -1e9
        best = store.read_json(self.run / "snapshots" / "best" / "meta.json", {}) or {}
        if (best.get("eval") or {}).get("score") is not None:
            self.best_score = best["eval"]["score"]
        self.last_eval = None
        self.last_train = None

    # ------------------------------------------------------------ plumbing
    @property
    def target(self):
        return self.start_steps + int(self.values["train.total_timesteps"])

    def event(self, kind, **fields):
        store.append_line(self.run / "events.jsonl",
                          {"t": int(self.num_timesteps), "wall": time.time(), "kind": kind, **fields})

    def write_status(self, state):
        store.write_json(self.run / "status.json", {
            "state": state, "timesteps": int(self.num_timesteps), "target": self.target,
            "updated": time.time(), "values": self.values, "applied_wall": self.applied_wall,
            "last_eval": self.last_eval, "last_train": self.last_train,
            "snapshots": len(list((self.run / "snapshots").glob("*/meta.json"))),
        })

    # ------------------------------------------------------------ live params
    def apply(self, key, value):
        param = BY_KEY.get(key)
        if param is None or not param.live:
            self.event("error", message=f"'{key}' is not a live parameter")
            return
        value = coerce(param, value)
        old = self.values.get(key)
        if value == old:
            return
        group = key.split(".")[0]

        if group == "reward":
            self.vec.env_method("set_reward_params", {".".join(param.parts): value})
        elif group == "agent":
            name = {"max_cursor_speed": "max_cursor_speed", "max_acceleration": "max_acceleration",
                    "limit_kps": "limit_kps"}[param.parts[-1]]
            self.vec.env_method("set_abilities", {name: value})
            # keep the run's agent.json in sync so playback / snapshots use it
            path = self.run / "configs" / "agent.json"
            agent = store.read_json(path, {})
            node = agent
            for part in param.parts[:-1]:
                node = node.setdefault(part, {})
            node[param.parts[-1]] = value
            store.write_json(path, agent)
        elif key.startswith("maps.autoplay."):
            problem = self.autoplay_problem(key, value)
            if problem:
                self.event("error", message=problem)
                return
            self.vec.env_method("set_autoplay", {key.split(".")[-1]: value})
            self.pool.update_autoplay({key.split(".")[-1]: value})
        elif key == "env.episode_seconds":
            self.vec.env_method("set_episode_seconds", value)
        elif key == "ppo.learning_rate":
            self.base_lr = value
        elif key == "ppo.clip_range":
            self.model.clip_range = get_schedule_fn(value)
        elif key == "ppo.ent_coef":
            self.model.ent_coef = value
        elif key == "ppo.n_epochs":
            self.model.n_epochs = value
        elif key == "ppo.gamma":
            self.model.gamma = value
            self.model.rollout_buffer.gamma = value
        elif key == "ppo.gae_lambda":
            self.model.gae_lambda = value
            self.model.rollout_buffer.gae_lambda = value
        # everything else (train.*, viewport.*, snapshots.*, eval.*, curriculum.*)
        # is read from self.values by this callback

        self.values[key] = value
        self.event("param", key=key, old=old, new=value)

    def autoplay_problem(self, key, value):
        """Reject edits that would leave the map sampler with nothing to play."""
        v = {k.split(".")[-1]: x for k, x in self.values.items() if k.startswith("maps.autoplay.")}
        v[key.split(".")[-1]] = value
        if v["min_difficulty"] > v["max_difficulty"]:
            return f"Rejected: min stars {v['min_difficulty']} is above max stars {v['max_difficulty']}"
        if v["min_speed"] > v["max_speed"]:
            return f"Rejected: min speed {v['min_speed']} is above max speed {v['max_speed']}"
        if not (v["allow_ez"] or v["allow_nm"] or v["allow_hr"]):
            return "Rejected: at least one of EZ / NM / HR must stay allowed"
        if not self.pool.feasible({k: x for k, x in v.items()}):
            self.event("warning", message="No map reaches that star range with these mods and speeds: "
                                          "the closest maps will be used. Widen the range or raise the speed.")
        return None

    def poll_control(self):
        records, self.ctl_offset = store.read_lines(self.run / "control.jsonl", self.ctl_offset)
        for rec in records:
            if rec.get("id") in self.done_ids:
                continue
            self.done_ids.add(rec.get("id"))
            self.applied_wall = max(self.applied_wall, rec.get("wall", 0.0))
            if rec["type"] == "set":
                self.apply(rec["key"], rec["value"])
            elif rec["type"] == "cmd" and rec.get("wall", 0.0) > self.cmd_floor:
                self.handle_command(rec)

    def handle_command(self, rec):
        cmd = rec["cmd"]
        if cmd == "snapshot":
            self.snapshot(rec.get("label", ""), rec.get("note", ""), "manual")
        elif cmd == "stop":
            self.stop_requested = True
        elif cmd == "pause":
            self.paused = True
        elif cmd == "resume":
            self.paused = False
        elif cmd == "eval":
            self.evaluate()

    # ------------------------------------------------------------ actions
    def snapshot(self, label="", note="", reason="auto"):
        steps = int(self.num_timesteps)
        snap_id = f"{reason}_{steps}" if reason != "best" else "best"
        store.save_snapshot(
            self.run, self.model, snap_id, label=label, note=note, reason=reason,
            extra={"eval": self.last_eval, "train": self.last_train, "values": dict(self.values)},
        )
        self.event("snapshot", id=snap_id, label=label, reason=reason)
        if reason == "auto":
            self.prune_auto_snapshots()

    def prune_auto_snapshots(self):
        keep = int(self.values["snapshots.keep_last"])
        autos = sorted(
            (m for m in store.list_snapshots(self.run) if m.get("reason") == "auto"),
            key=lambda m: m["timesteps"],
        )
        for meta in autos[:-keep]:
            store.delete_snapshot(meta)

    def evaluate(self):
        results = []
        for _ in range(len(self.eval_env.env.specs)):
            reward, info = run_episode(self.model, self.eval_env)
            results.append((reward, info))
        acc = float(np.mean([i["accuracy"] for _, i in results]))
        ghost = float(np.mean([i["ghost_per_object"] for _, i in results]))
        score = acc - 10.0 * ghost
        self.last_eval = {
            "t": int(self.num_timesteps), "accuracy": acc,
            "misses": float(np.mean([i["misses"] for _, i in results])),
            "ghost": ghost, "reward": float(np.mean([r for r, _ in results])), "score": score,
        }
        store.append_line(self.run / "metrics.jsonl",
                          {"kind": "eval", "wall": time.time(), **self.last_eval})

        if score > self.best_score:
            self.best_score = score
            self.model.save(str(self.run / "best_model"))
            self.snapshot("best so far", f"held-out accuracy {acc:.1f}%", "best")

    def curriculum_step(self):
        """Raise the star cap when the agent is good at the CURRENT difficulty:
        mean training accuracy of the last >= 40 episodes since the previous
        raise. The minimum follows at half speed so easy maps fade out slowly."""
        if not self.values["curriculum.enabled"] or len(self.cur_eps) < 40:
            return
        recent = float(np.mean(self.cur_eps))
        if recent < self.values["curriculum.threshold"]:
            return
        cap, step = self.values["curriculum.cap"], self.values["curriculum.step"]
        old_max = self.values["maps.autoplay.max_difficulty"]
        new_max = min(round(old_max + step, 2), cap)
        if new_max <= old_max:
            return
        old_min = self.values["maps.autoplay.min_difficulty"]
        new_min = max(old_min, min(round(old_min + step / 2, 2), new_max - 1.0))
        self.apply("maps.autoplay.max_difficulty", new_max)
        if new_min != old_min:
            self.apply("maps.autoplay.min_difficulty", new_min)
        self.cur_eps = []
        self.event("curriculum", message=f"train accuracy {recent:.1f}%: stars {old_min}-{old_max} -> {new_min}-{new_max}")

    # ------------------------------------------------------------ SB3 hooks
    def _on_training_start(self):
        self.write_status("running")
        self.event("start", values=dict(self.values))

    def _on_step(self):
        for info in self.locals["infos"]:
            episode = info.get("episode")
            if episode is not None:
                self.eps.append((episode, info.get("breakdown_episode", {})))
                self.cur_eps.append(episode["accuracy"])
        return not self.stop_requested and self.num_timesteps < self.target

    def _on_rollout_end(self):
        self.rollouts += 1
        now = time.time()
        fps = (self.num_timesteps - self.last_steps) / max(now - self.last_wall, 1e-6)
        self.last_wall, self.last_steps = now, self.num_timesteps

        # ---- metrics of this rollout ----
        if self.eps:
            eps = [e for e, _ in self.eps]
            names = {n for _, b in self.eps for n in b}
            breakdown = {n: float(np.mean([b.get(n, 0.0) for _, b in self.eps])) for n in names}
            self.last_train = {
                "t": int(self.num_timesteps), "fps": fps,
                "reward": float(np.mean([e["r"] for e in eps])),
                "accuracy": float(np.mean([e["accuracy"] for e in eps])),
                "misses": float(np.mean([e["misses"] for e in eps])),
                "ghost": float(np.mean([e["ghost_per_object"] for e in eps])),
                "completion": float(np.mean([e["completion"] for e in eps])),
                "breakdown": breakdown,
            }
            store.append_line(self.run / "metrics.jsonl",
                              {"kind": "train", "wall": now, **self.last_train})
            self.eps = []

        # ---- control + housekeeping ----
        self.poll_control()
        while self.paused and not self.stop_requested:
            self.write_status("paused")
            time.sleep(0.4)
            self.poll_control()

        progress = (self.num_timesteps - self.start_steps) / max(self.target - self.start_steps, 1)
        lr = self.base_lr * max(1.0 - progress, 0.05) if self.values["train.lr_decay"] else self.base_lr
        self.model.learning_rate = lr
        self.model.lr_schedule = get_schedule_fn(lr)

        every = int(self.values["viewport.publish_every"])
        if every > 0 and self.rollouts % every == 0:
            self.model.save(str(self.run / "live_policy"))

        auto = int(self.values["snapshots.auto_every"])
        if auto > 0 and self.num_timesteps - self.last_snap_step >= auto:
            self.last_snap_step = self.num_timesteps
            self.snapshot(reason="auto")

        self.curriculum_step()

        freq = int(self.values["eval.frequency"])
        if freq > 0 and self.num_timesteps - self.last_eval_step >= freq:
            self.last_eval_step = self.num_timesteps
            self.evaluate()

        self.write_status("running")


def newest_checkpoint(run_dir):
    """The most recent weights this run saved itself (final model, live
    policy or a snapshot), so Start on a stopped / crashed run continues it."""
    candidates = [run_dir / "final_model.zip", run_dir / "live_policy.zip"]
    candidates += [Path(m["path"]) for m in store.list_snapshots(run_dir) if m.get("reason") != "best"]
    candidates = [c for c in candidates if c.is_file()]
    return max(candidates, key=lambda c: c.stat().st_mtime) if candidates else None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True)
    run_dir = Path(parser.parse_args().run)
    if not run_dir.is_absolute():
        run_dir = AI_DIR / run_dir

    old = store.read_json(run_dir / "status.json", {}) or {}
    store.write_json(run_dir / "status.json", {"state": "starting", "timesteps": old.get("timesteps", 0),
                                               "updated": time.time(),
                                               "prev_updated": old.get("updated", 0.0) if old.get("state") != "starting" else old.get("prev_updated", 0.0)})

    cfg = store.run_cfg(run_dir)
    pool = build_pool(cfg)
    n_envs = int(cfg["n_envs"])

    fns = [make_env_fn(cfg, "train", rank, cfg["seed"]) for rank in range(n_envs)]
    vec = SubprocVecEnv(fns) if n_envs > 1 else DummyVecEnv(fns)
    vec = VecMonitor(vec, filename=str(run_dir / "monitor.csv"), info_keywords=EPISODE_INFO_KEYS)
    eval_env = build_env(cfg, pool, split="eval", seed=cfg["seed"] + 999)

    ppo_kwargs = dict(cfg["ppo"])
    if cfg.get("horizon_seconds"):
        ppo_kwargs["gamma"] = 1.0 - 1.0 / (cfg["horizon_seconds"] * cfg["simulation_rate"])

    model, resumed = None, False
    start = cfg.get("start_from")
    own = newest_checkpoint(run_dir)
    if own:
        print(f"Continuing this run from {own.name}")
        start = str(own)
    if start:
        try:
            model = PPO.load(start, env=vec, device="cpu")
            resumed = True
            print(f"Resumed from {start} ({model.num_timesteps:,} steps)")
        except (ValueError, AssertionError, KeyError) as error:
            print(f"Shapes differ ({error}); warm-starting instead")
    if model is None:
        model = PPO(
            "MlpPolicy", vec, seed=cfg["seed"], device="cpu", verbose=0,
            policy_kwargs={"net_arch": cfg["policy"]["net_arch"],
                           "log_std_init": cfg["policy"]["log_std_init"]},
            **ppo_kwargs,
        )
        if start:
            warm_start(model, start)

    callback = StudioCallback(run_dir, cfg, vec, eval_env, pool, int(model.num_timesteps))
    state = "finished"
    try:
        model.learn(total_timesteps=10**12, callback=callback,
                    reset_num_timesteps=not resumed)
        if callback.stop_requested:
            state = "stopped"
    except KeyboardInterrupt:
        state = "stopped"
    except Exception:
        traceback.print_exc()
        state = "crashed"
    finally:
        model.save(str(run_dir / "final_model"))
        callback.write_status(state)
        callback.event("end", state=state)
        vec.close()
        eval_env.close()
        print(f"Trainer {state} at {model.num_timesteps:,} steps")


if __name__ == "__main__":
    main()
