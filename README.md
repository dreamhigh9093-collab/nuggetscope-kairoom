# Kai's Room — NuggetScope v5 renderer

Turns a daily job file (script + shots, see `JOB_FORMAT.md`) into a 9:16 YouTube Short of Kai, a 3D presenter in his room:
Kokoro voice, Rhubarb lip sync, Blender EEVEE render, captions, synthesized music/SFX, under 4.9 MB (best quality that fits Make Free's 5 MB limit). Everything is free.

## Daily flow (no laptop needed)
| IST | where | what |
|---|---|---|
| 08:17 | cloud task (morning) | writes `nuggetscope_job_<date>.json` to the Drive folder `nuggetscope_jobs` |
| 08:30 (+ 12:00 retry) | GitHub Actions `render.yml` | pulls the job, renders, uploads `nuggetscope_v5_<date>.mp4`, `_sheet.jpg`, `.status.json` |
| backup | laptop Task Scheduler `run_job.py` | renders only if no status yet, or if GitHub failed (`retry: yes`) |
| 18:43 | cloud task (evening) | publishes the mp4 to YouTube (Make) + Instagram; v4 backup video if nothing rendered |

## Files
- `run_job.py` — runner (picks a job, runs every step, writes status)
- `engine/` — `validate.py`, `anchors.py`, `cards.py`, `scene.py` (Blender), `subs.py`
- `tools/` — `voice.py` (Kokoro), `timing_prep.py` (words, loudness, Rhubarb), `mix.py` (music + SFX)
- `cloud/drive_sync.py` — Drive pull/push for GitHub; `cloud/get_drive_token.py` — one-time Drive key
- `.github/workflows/render.yml` — the cloud render

## Secrets
GitHub secret `GDRIVE_TOKEN` = `{"client_id","client_secret","refresh_token"}` from `get_drive_token.py`. Never commit it.

## Test by hand
Actions → Render Kai's Room → Run workflow → job `examples/sample_job_hum.json` (renders, does not touch Drive; result is the run's artifact).
