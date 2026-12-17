"""Sukoonlune daily run. Decides if a video is due, makes it (music + visuals + thumbnail + SEO), uploads it,
and keeps the ledger (data/state.json) so nothing ever repeats. Self-tunes weekly from YouTube Analytics.
Safety: pauses itself on a rejected/removed upload or 2 failed runs in a row (delete "paused" in state to resume)."""
import json, os, random, shutil, sys, time
from datetime import datetime, timedelta, timezone


STATE = os.path.join(os.path.dirname(__file__), "..", "data", "state.json")
TEST, DRY, FORCE = (os.environ.get(k) == "1" for k in ("CALM_TEST", "DRY", "FORCE"))
SCENES = 3 if TEST else 10          # a new scene every 10% of the video
HOURS = [2.0, 2.5, 3.0]
MARATHON_H = 11.0                   # YouTube's hard limit is 12 h; 11 h leaves safe room


def load():
    try:
        with open(STATE, encoding="utf8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"videos": [], "seeds": [], "fails": 0, "paused": None, "tune": {}}


def save(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)


def now():
    return datetime.now(timezone.utc)


def due(st):
    if st.get("paused"):
        return False, f"paused: {st['paused']}"
    if FORCE or TEST:
        return True, "forced"
    if not st["videos"]:
        return True, "first video"
    last = datetime.fromisoformat(st["videos"][-1]["at"])
    return (now() - last) >= timedelta(hours=44), f"last upload {last:%Y-%m-%d %H:%M}"


def health(st):
    """Look at our last uploads; stop everything if YouTube rejected or removed one."""
    from . import yt
    recent = [v for v in st["videos"][-6:] if v.get("id")]
    if not recent:
        return
    got = yt.status([v["id"] for v in recent])
    for v in recent:
        s = got.get(v["id"])
        if s is None:
            st["paused"] = f"video {v['id']} is gone from YouTube (removed?) - check YouTube Studio before resuming"
        elif s.get("uploadStatus") in ("rejected", "failed", "deleted"):
            st["paused"] = f"video {v['id']} {s.get('uploadStatus')}: {s.get('rejectionReason') or s.get('failureReason')}"
        elif s.get("privacyStatus") == "private" and not s.get("publishAt") and v.get("publish_at"):
            st["note"] = "YouTube keeps API uploads private until the API audit is approved (see README)"
    if st.get("paused"):
        print("PAUSED:", st["paused"])


def tune(st):
    """Weekly: more of what people actually watch, never 0% of anything (keeps testing all moods/lengths)."""
    from . import moods
    t = st.setdefault("tune", {})
    if t.get("at") and now() - datetime.fromisoformat(t["at"]) < timedelta(days=7):
        return
    from . import yt
    rows = {r[0]: r for r in yt.analytics()}
    by_mood, by_len = {}, {}
    for v in st["videos"]:
        r = rows.get(v.get("id"))
        if r and not v.get("marathon"):
            by_mood.setdefault(v["mood"], []).append(r[2])
            by_len.setdefault(str(v["hours"]), []).append(r[2])

    def weights(groups, keys):
        avg = {k: sum(groups[k]) / len(groups[k]) for k in keys if len(groups.get(k, [])) >= 2}
        if len(avg) < 2:
            return {k: 1.0 for k in keys}
        top = max(avg.values()) or 1
        return {k: round(0.25 + 0.75 * avg.get(k, top * 0.6) / top, 3) for k in keys}

    t.update(at=now().isoformat(), mood=weights(by_mood, list(moods.MOODS)), hours=weights(by_len, [str(h) for h in HOURS]))
    print("tuned:", t)


def pick(weights, keys):
    return random.choices(keys, [weights.get(str(k), 1.0) for k in keys])[0]


def fresh_seed(used):
    while True:
        s = random.randrange(1, 2 ** 31)
        if s not in used:
            used.add(s)
            return s


def make(st, work):
    from . import audio, moods, video
    month = now().strftime("%Y-%m")
    marathon = not TEST and now().day >= 12 and not any(v.get("marathon") and v["at"][:7] == month for v in st["videos"])
    t = st.get("tune", {})
    mood = os.environ.get("MOOD") or pick(t.get("mood", {}), list(moods.MOODS))
    if marathon and mood in ("cafe", "study") and random.random() < 0.6:
        mood = random.choice(["sleep", "peace"])    # very long videos are mostly listened to at night
    hours = MARATHON_H if marathon else float(pick(t.get("hours", {}), HOURS))
    unit = SCENES * video.L
    total = 3 * unit if TEST else int(hours * 3600 // unit * unit)
    m = moods.MOODS[mood]
    used = set(st["seeds"])
    seeds = [fresh_seed(used) for _ in range(SCENES + 1)]
    rate = "3M" if marathon else "6M"
    print(f"== {mood} {total / 3600:.2f} h marathon={marathon} seeds={seeds}", flush=True)

    parts, names = [], []
    for k in range(SCENES):
        p = os.path.join(work, f"s{k}")
        names.append(video.loop(m["scene"], seeds[k + 1], p + ".mp4", p + ".jpg", rate))
        video.fades(p + ".mp4", p + "_in.mp4", p + "_out.mp4", rate)
        parts.append((p + "_in.mp4", p + ".mp4", p + "_out.mp4", total // SCENES // video.L))
        print(f"scene {k + 1}/{SCENES}: {names[-1]}", flush=True)
    infos = audio.make(m["music"], m["kw"], total, seeds[0], os.path.join(work, "audio.m4a"))
    out = os.path.join(work, "video.mp4")
    video.assemble(parts, os.path.join(work, "audio.m4a"), out, os.path.join(work, "list.txt"))
    thumb = os.path.join(work, "thumb.jpg")
    moods.thumb(os.path.join(work, "s0.jpg"), mood, total, thumb)
    title, desc, tags = moods.seo(mood, total, names, {v["title"] for v in st["videos"]},
                                  1 + sum(v["mood"] == mood for v in st["videos"]))
    rec = {"mood": mood, "hours": hours, "marathon": marathon, "secs": total, "title": title, "scenes": names,
           "seeds": seeds, "music": [list(i.values()) for i in infos], "size_gb": round(os.path.getsize(out) / 1e9, 2)}
    return out, thumb, desc, tags, m["playlist"], rec


def main():
    st = load()
    ok, why = due(st)
    if "--check" in sys.argv:  # cheap first step of the workflow: tells it whether to install and render
        print(why)
        with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as f:
            f.write(f"due={'1' if ok else '0'}\n")
        return
    if not ok:
        print("nothing to do:", why)
        return
    work = os.environ.get("WORK", "work")
    os.makedirs(work, exist_ok=True)
    try:
        if not DRY:
            health(st)
            if st.get("paused"):
                save(st)
                return
            try:
                tune(st)
            except Exception as e:  # noqa: BLE001 - analytics is a bonus, never block a video
                print("tune skipped:", str(e)[:200])
        t0 = time.time()
        out, thumb, desc, tags, playlist, rec = make(st, work)
        print(f"made in {(time.time() - t0) / 60:.0f} min, {rec['size_gb']} GB: {rec['title']}", flush=True)
        if DRY:
            print(desc)
            return
        slot = now().replace(hour=14, minute=30, second=0, microsecond=0)   # 8 PM India time
        if slot - now() < timedelta(minutes=20):   # missed today's 8 PM slot: publish tomorrow 8 PM, never at 3 AM
            slot += timedelta(days=1)
        pub = slot.strftime("%Y-%m-%dT%H:%M:%SZ")
        from . import yt
        vid, privacy = yt.upload(out, rec["title"], desc, tags, thumb, pub, playlist, st)
        rec.update(id=vid, privacy=privacy, publish_at=pub, at=now().isoformat())
        st["videos"].append(rec)
        st["seeds"] += rec["seeds"]
        st["fails"] = 0
        print(f"uploaded https://youtu.be/{vid} ({privacy}, publish {pub})")
    except Exception:
        st["fails"] = st.get("fails", 0) + 1
        if st["fails"] >= 2 and not TEST:
            st["paused"] = "2 failed runs in a row - check the Actions log, then remove 'paused' from data/state.json"
        raise
    finally:
        if not TEST:
            save(st)
        shutil.rmtree(work, ignore_errors=True) if not TEST and "sukoon-work" in work else None


if __name__ == "__main__":
    main()
