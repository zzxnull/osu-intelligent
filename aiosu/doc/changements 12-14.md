# What changed and why

## Why the old agent could not learn
1. **Relax mode never started sliders.** `_get_relax_input` skipped them, so with a
   *perfect* cursor every slider was a miss. On "(can you) understand me [easy]" that is
   199/287 objects: max 31% accuracy, constant ~-280 return. Nothing to learn from.
2. **Absolute-position actions + Gaussian noise.** The cursor teleported randomly every
   step, so hits were almost never reached by chance (sparse reward).
3. **Observation** had absolute coordinates only, listed already-hit objects as
   "upcoming", had no cursor velocity and no slider-ball position; time was scaled by 5000
   so the useful range was ~0.2.
4. **One 4-minute map per episode** (~9 episodes in 250k steps), `ent_coef=0.01`
   (pushes continuous-action std *up*), no held-out evaluation.

## What it is now
| Area | Change |
|---|---|
| `environment/osupy_env.py` | Relax presses circles *and* holds sliders (two alternating keys). New `action_mode="delta"`: action = desired cursor velocity, limited by `max_cursor_speed` / `max_acceleration` from the agent config (smooth by construction). `training_mode` relax = 2 action dims, standard = 4. Old defaults kept so test01-03 still run. |
| `environment/osupy_adapter.py` | Cursor-relative observation (52 values): cursor, velocity, keys, active slider ball (+ 100 ms ahead), next N unresolved objects. See docstring for the layout. |
| `environment/map_pool.py` (new) | Loads many maps, filters by name and difficulty (`max_jump_speed`, p95 px/s), **holds out whole songs** for evaluation, samples random N-second windows per episode. |
| `wrappers/reward_wrapper.py` | Moved out of the training script. Dense aim-progress (target = next object, or the slider ball while sliding) + per-step slider-follow reward + episode stats (accuracy, misses, combo). |
| `rewards/` | New objective `slider_follow`, optional `aim_progress_scale` / `slider_follow_scale`, new profile `relax.json`. |
| `environment/factory.py` (new) | One function builds the env from a config; train/play/eval share it. |
| `test07_training.py` | Parallel envs (`n_envs`), held-out eval every N steps (`best_model.zip`), TensorBoard, linear LR decay, `--list-maps`. |
| `test08_play.py`, `test09_evaluation.py` | Rewritten around the run's saved config (the old play script used 120 Hz while training used 60 Hz). |
| `agents/configs/default.json` | `max_cursor_speed` 2500, `max_acceleration` 30000 (these are now real limits, not just metric normalisers). |
| `test_adapter.py`, `test05_rewards.py` | Fixed (new obs size; test05 used the wrong key `quality` instead of `tracking_quality`). |

Dropped: `human_likeness`. `aim_style`, `turn_preference`, `cursor_activity` and the
`tapping` block of the agent config are still unused (as before).

## Usage
```
python test07_training.py --list-maps            # check which maps are train / held-out
python test07_training.py                        # train (training/default.json)
python test07_training.py --n-envs 8 --timesteps 1000000
python test07_training.py --resume runs/<run>/best_model.zip --config training/harder.json
tensorboard --logdir runs
python test09_evaluation.py                      # held-out songs, whole maps
python test09_evaluation.py --map "Bad Apple"    # any map
python test08_play.py --map "Moon-gate"          # watch it
```

## Main knobs (training/default.json)
- `env.training_mode`: `relax` (aim only) or `standard` (agent also clicks; much harder, do relax first).
- `maps.max_jump_speed`: difficulty cap. 700 = easy/normal. Raise it in a second config and `--resume` for a curriculum.
- `maps.include/exclude/eval_songs`: which maps, and which songs are never trained on.
- `env.episode_seconds`: window length (0 = full map). `n_envs`: set to your CPU core count.
- Reward weights in `rewards/relax.json`; physical limits in `agents/configs/*.json`.

## Results from my test run (1 CPU, 2 envs, ~730k steps, ~9 min)
Held-out songs (never trained on), full maps, deterministic: **98.7% mean accuracy**
(`best_model.zip`; sliders 97-99% completed). `final_model.zip` of that run had drifted to
93% before I added LR decay, which is why `best_model.zip` is saved separately.
