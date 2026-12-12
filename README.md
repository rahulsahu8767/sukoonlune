# Sukoonlune 🌙 — calm music, made by code

Fully automatic YouTube channel. Every 2nd day a GitHub Action makes and uploads one **2–3 hour** calm video,
and once a month an **11 hour** marathon (YouTube's limit is 12 h). No AI services, no stock footage, no samples:

- **Music**: composed by code (`calm/music`). A new composition (new seed, key, chords, melody, tempo) every ~6 min,
  cross-faded, so nothing ever repeats. Moods: sleep, peace (ambient piano) and café, study (soft jazz).
- **Visuals**: drawn by code (`calm/scenes`), seamless gentle loops in 4K. The scene changes every 10% of the video.
- **Thumbnail + SEO**: English + Hindi title, description, chapters, tags (`calm/moods.py`).
- **Ledger**: `data/state.json` stores every seed and title used, so no video, title or music repeats.
- **Self-tuning**: every week it reads YouTube Analytics and makes more of the moods and lengths people watch
  (never drops any to 0%, so it keeps testing).

## Safety (automatic)
- Pauses itself if YouTube rejects or removes a video, or after 2 failed runs. To resume: check YouTube Studio,
  then delete the `"paused"` line in `data/state.json`.
- Not made for kids, Music category, honest "100% original" description, no real people, no copyrighted material.
- Secrets live only in GitHub Secrets: `SUKOON_CLIENT_ID`, `SUKOON_CLIENT_SECRET`, `SUKOON_REFRESH_TOKEN`.

## Manual runs
Actions → sukoonlune → Run workflow. `force=1` makes a video now, `dry=1` builds without uploading,
`mood` forces one mood. Local test: `CALM_TEST=1 DRY=1 python -m calm.main` (tiny 36 s video).

## Note
Google keeps videos uploaded through a new, unaudited API project **private**. Either publish them by hand in
YouTube Studio, or apply once for the YouTube API audit (free) so uploads can go public automatically.
