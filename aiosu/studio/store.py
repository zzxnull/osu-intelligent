"""
Everything the trainer process and the UI share, through files in a run dir:

    runs/<run>/
        configs/resolved.json, agent.json, reward.json
        control.jsonl     UI -> trainer   (append-only: param edits + commands)
        status.json       trainer -> UI   (heartbeat, effective param values)
        metrics.jsonl     trainer -> UI   (one line per rollout / eval)
        events.jsonl      trainer -> UI   (param changes, snapshots; chart markers)
        snapshots/<id>/model.zip + meta.json
        live_policy.zip   latest weights for the viewport
"""
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

AI_DIR = Path(__file__).resolve().parents[1]
RUNS_DIR = AI_DIR / "runs"
sys.path.insert(0, str(AI_DIR))

from environment.factory import load_training_config
from studio.schema import set_path


# ------------------------------------------------------------------ io
def write_json(path, data):
    tmp = Path(str(path) + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def read_json(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return default


def append_line(path, record):
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def read_lines(path, offset=0):
    """Incremental jsonl reader -> (records, new_offset)."""
    try:
        with open(path, "rb") as f:
            f.seek(offset)
            data = f.read()
    except OSError:
        return [], offset
    end = data.rfind(b"\n")
    if end < 0:
        return [], offset
    records = []
    for line in data[: end + 1].splitlines():
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return records, offset + end + 1


# ------------------------------------------------------------------ runs
def run_cfg(run_dir, agent_json=None):
    """Training config of a run, pointing at the run's own agent/reward copies.
    agent_json: use these abilities instead (a snapshot keeps the abilities it
    was trained with)."""
    run_dir = Path(run_dir)
    cfg = load_training_config(run_dir / "configs" / "resolved.json")
    agent_path = Path(agent_json) if agent_json and Path(agent_json).is_file() else run_dir / "configs" / "agent.json"
    cfg["agent_config"] = str(agent_path.relative_to(AI_DIR))
    cfg["reward_config"] = str((run_dir / "configs" / "reward.json").relative_to(AI_DIR))
    return cfg


def create_run(name, base_config, overrides=None, start_from=None):
    """New run folder from a training JSON (+ dotted overrides, + optional
    snapshot / model to start from). Returns the run dir."""
    cfg = load_training_config(base_config)
    for key, value in (overrides or {}).items():
        set_path(cfg, tuple(key.split(".")), value)

    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in name) or "run"
    run_dir = RUNS_DIR / f"{safe}_{datetime.now():%Y%m%d_%H%M%S}"
    (run_dir / "configs").mkdir(parents=True)
    (run_dir / "snapshots").mkdir()

    cfg["name"] = name
    cfg["start_from"] = str(start_from) if start_from else None

    shutil.copy2(AI_DIR / cfg["agent_config"], run_dir / "configs" / "agent.json")
    shutil.copy2(AI_DIR / cfg["reward_config"], run_dir / "configs" / "reward.json")
    write_json(run_dir / "configs" / "resolved.json", cfg)
    write_json(run_dir / "metadata.json", {
        "name": name, "created_at": datetime.now().isoformat(),
        "parent": str(start_from) if start_from else None,
    })
    return run_dir


def read_status(run_dir):
    status = read_json(Path(run_dir) / "status.json")
    if status is None:
        return None
    age = time.time() - status.get("updated", 0)
    status["alive"] = status.get("state") in ("running", "paused", "starting") and age < 20
    return status


def list_runs():
    out = []
    for d in sorted(RUNS_DIR.glob("*")):
        if not (d / "configs" / "resolved.json").is_file():
            continue  # old-format run folders
        status = read_status(d) or {}
        out.append({
            "dir": d, "name": d.name,
            "state": status.get("state", "new") if status.get("alive") or status.get("state") in ("finished", "stopped") else (
                "crashed" if status.get("state") in ("running", "paused") else status.get("state", "new")),
            "steps": status.get("timesteps", 0),
        })
    return out


def append_control(run_dir, record):
    record = dict(record, id=uuid.uuid4().hex[:8], wall=time.time())
    append_line(Path(run_dir) / "control.jsonl", record)
    return record


def set_param(run_dir, key, value):
    return append_control(run_dir, {"type": "set", "key": key, "value": value})


def command(run_dir, cmd, **kw):
    return append_control(run_dir, {"type": "cmd", "cmd": cmd, **kw})


def launch_trainer(run_dir):
    env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy",
               PYTHONWARNINGS="ignore", PYTHONUNBUFFERED="1")
    log = open(Path(run_dir) / "trainer.log", "a", encoding="utf-8")
    kwargs = {}
    if os.name == "nt":
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    return subprocess.Popen(
        [sys.executable, "-m", "studio.trainer", "--run", str(run_dir)],
        cwd=str(AI_DIR), env=env, stdout=log, stderr=subprocess.STDOUT, **kwargs,
    )


# ------------------------------------------------------------------ snapshots
def save_snapshot(run_dir, model, snap_id, label="", note="", reason="manual", extra=None):
    snap = Path(run_dir) / "snapshots" / snap_id
    snap.mkdir(parents=True, exist_ok=True)
    model.save(str(snap / "model"))
    meta = {
        "id": snap_id, "run": Path(run_dir).name, "label": label, "note": note,
        "reason": reason, "timesteps": int(model.num_timesteps),
        "created": datetime.now().isoformat(timespec="seconds"),
    }
    meta.update(extra or {})
    write_json(snap / "meta.json", meta)
    agent = Path(run_dir) / "configs" / "agent.json"
    if agent.is_file():
        shutil.copy2(agent, snap / "agent.json")
    return snap


def list_snapshots(run_dir=None):
    dirs = [Path(run_dir)] if run_dir else [r["dir"] for r in list_runs()]
    out = []
    for d in dirs:
        for meta_path in sorted((d / "snapshots").glob("*/meta.json")):
            meta = read_json(meta_path, {})
            meta["path"] = str(meta_path.parent / "model.zip")
            meta["run_dir"] = str(d)
            out.append(meta)
    out.sort(key=lambda m: m.get("created", ""), reverse=True)
    return out


def update_snapshot(snapshot, **fields):
    meta_path = Path(snapshot["path"]).with_name("meta.json")
    meta = read_json(meta_path, {})
    meta.update(fields)
    write_json(meta_path, meta)


def delete_snapshot(snapshot):
    shutil.rmtree(Path(snapshot["path"]).parent, ignore_errors=True)
