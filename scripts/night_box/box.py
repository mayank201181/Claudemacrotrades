#!/usr/bin/env python3
"""Night box: runs Codex and Antigravity jobs that are dropped into one Drive folder.

The machine holds no key file. It asks Google's metadata server for its own short-lived token and sees only the
folder that was shared with its machine identity. A job is three files in that folder, made by the sender:
  out_<id>.zip     placeholder, any content; replaced by the result (a machine identity cannot own Drive files)
  status_<id>.txt  placeholder; replaced by one line of JSON: waiting, running, done or failed
  job_<id>.json    last, because it starts the job (fields: see README.md)
No job field is ever run as a shell command. Standard library only.
"""
import html, io, json, os, re, subprocess, sys, threading, time, urllib.parse, urllib.request, zipfile

META = "http://169.254.169.254/computeMetadata/v1/instance/"
API = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
SCOPE = "https://www.googleapis.com/auth/drive"
STATE = "/var/lib/nightbox"
WORK = "/home/runner/work"
BUSY = "/run/nightbox-busy"  # keeps the ten-minute refresh away while a job runs
ID = re.compile(r"^[A-Za-z0-9_-]{1,80}$")
NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,120}$")
SLUG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$")
MAX_JOBS = 12
MAX_MIN = 240
OLD = 36 * 3600

_token = {"value": "", "until": 0.0}
_lock = threading.Lock()


def meta(path):
    req = urllib.request.Request(META + path, headers={"Metadata-Flavor": "Google"})
    return urllib.request.urlopen(req, timeout=10).read().decode()


def token():
    with _lock:
        if time.time() > _token["until"]:
            # The machine's own token does not cover Drive, so it asks Google for a one-hour Drive token of itself.
            own = json.loads(meta("service-accounts/default/token"))["access_token"]
            who = meta("service-accounts/default/email").strip()
            req = urllib.request.Request(
                f"https://iamcredentials.googleapis.com/v1/projects/-/serviceAccounts/{who}:generateAccessToken",
                data=json.dumps({"scope": [SCOPE], "lifetime": "3600s"}).encode(), method="POST",
                headers={"Authorization": "Bearer " + own, "Content-Type": "application/json"})
            t = json.loads(urllib.request.urlopen(req, timeout=30).read())
            _token.update(value=t["accessToken"], until=time.time() + 2700)
        return _token["value"]


def call(url, data=None, method="GET", ctype=None, tries=5):
    for n in range(tries):
        try:
            head = {"Authorization": "Bearer " + token()}
            if ctype:
                head["Content-Type"] = ctype
            req = urllib.request.Request(url, data=data, method=method, headers=head)
            return urllib.request.urlopen(req, timeout=180).read()
        except Exception as e:
            if n == tries - 1 or getattr(e, "code", 0) in (400, 404):
                raise
            time.sleep(2 ** n)


def listing(folder):
    out, page = {}, ""
    while True:
        q = urllib.parse.urlencode({
            "q": f"'{folder}' in parents and trashed = false", "pageSize": 1000,
            "orderBy": "createdTime desc", "fields": "nextPageToken,files(id,name,createdTime,size)",
            **({"pageToken": page} if page else {})})
        r = json.loads(call(API + "?" + q))
        for f in r.get("files", []):
            out.setdefault(f["name"], f)  # newest wins
        page = r.get("nextPageToken", "")
        if not page:
            return out


def get(fid):
    return call(f"{API}/{fid}?alt=media")


def put(fid, data, ctype):
    call(f"{UPLOAD}/{fid}?uploadType=media", data=data, method="PATCH", ctype=ctype)


def check(job):
    """Returns a reason to refuse the job, or None."""
    if job.get("engine") not in ("codex", "agy"):
        return "engine must be codex or agy"
    if job.get("op", "run") not in ("run", "usage", "models", "login"):
        return "op must be run, usage, models or login"
    for k in ("model", "effort"):
        if job.get(k) and not SLUG.match(str(job[k])):
            return f"bad {k}"
    if job.get("chat") and not ID.match(str(job["chat"])):
        return "bad chat"
    if "credits" in job and not (job["credits"] is True and job["engine"] == "agy" and job.get("op", "run") == "run"):
        return "credits may only be true, for an agy run"
    files = job.get("files", [])
    if not isinstance(files, list) or not all(isinstance(f, str) and NAME.match(f) for f in files):
        return "bad files"
    if job.get("op", "run") == "run" and not (isinstance(job.get("prompt"), str) and job["prompt"].strip()):
        return "no prompt"
    try:
        m = int(job.get("timeout_min", 60))
    except (TypeError, ValueError):
        return "bad timeout_min"
    if not 1 <= m <= MAX_MIN:
        return f"timeout_min must be 1 to {MAX_MIN}"
    return None


def command(job, chat_id):
    """The program call as a list of words. The prompt is passed as data, never through a shell."""
    op = job.get("op", "run")
    if job["engine"] == "agy":
        if op == "usage":
            return ["agy", "usage", "--json"], None
        if op == "models":
            return ["agy", "models"], None
        c = ["agy", "--output-format", "json", "--mode", "auto"]
        if job.get("model"):
            c += ["--model", job["model"]]
        if job.get("effort"):
            c += ["--effort", job["effort"]]
        if chat_id:
            c += ["--conversation", chat_id]
        if job.get("credits"):  # bought AI credits, for this one run only: the program never saves --settings
            c += ["--settings", '{"useG1Credits": true}']
        return c + ["--print=" + job["prompt"]], None
    if op != "run":
        return ["codex", "login", "status"], None
    c = ["codex", "exec"] + (["resume"] if chat_id else [])
    c += ["--json", "--skip-git-repo-check", "-o", "out/last_message.txt"]
    c += ["-c", "features.apps=false", "-c", "features.plugins=false"]  # see lock_codex
    if job.get("model"):
        c += ["--model", job["model"]]
    if job.get("effort"):
        c += ["-c", f'model_reasoning_effort="{job["effort"]}"']
    if not chat_id:
        c += ["--sandbox", "workspace-write"]
    return c + ([chat_id] if chat_id else []) + ["-"], job["prompt"]


def read_result(engine, text):
    """(ok, id of the conversation, usage, error) from what the program printed."""
    ok, cid, usage, err = False, "", None, ""
    if engine == "agy":
        try:
            r = json.loads(text[text.index("{"):text.rindex("}") + 1])
            return r.get("status") == "SUCCESS", r.get("conversation_id", ""), r.get("usage"), r.get("error", "")
        except ValueError:
            return False, "", None, "no JSON in the answer"
    for line in text.splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        t = e.get("type")
        if t == "thread.started":
            cid = e.get("thread_id", "")
        elif t == "turn.completed":
            ok, usage = True, e.get("usage")
        elif t in ("turn.failed", "error"):
            ok, err = False, json.dumps(e)[:400]
    return ok, cid, usage, err


# env -i: the helper programs see nothing of this service's own surroundings
AS_RUNNER = ["runuser", "-u", "runner", "--", "env", "-i", "HOME=/home/runner", "USER=runner", "LANG=C.UTF-8",
             "PATH=/home/runner/.local/bin:/usr/local/bin:/usr/bin:/bin"]


def as_runner(cmd, cwd, stdin, minutes):
    words = AS_RUNNER + ["timeout", "--kill-after=30", str(int(minutes * 60))] + cmd
    p = subprocess.run(words, cwd=cwd, input=stdin, capture_output=True, text=True, errors="replace",
                       **({} if stdin is not None else {"stdin": subprocess.DEVNULL}))
    return p.returncode, p.stdout, p.stderr


def lock_codex():
    """A ChatGPT sign-in brings along the owner's connected apps (Gmail, Drive, broker). This file belongs to root and
    Codex obeys it above any other setting, so the agents get none of them. Raises, and so stops the runner, if it
    cannot be written."""
    os.makedirs("/etc/codex", mode=0o755, exist_ok=True)
    with open("/etc/codex/requirements.toml", "w") as f:
        f.write("[features]\napps = false\nplugins = false\n\n[mcp_servers]\n")
    os.chmod("/etc/codex/requirements.toml", 0o644)


# Everything in a job's folder is touched only as the agents' own user: they can swap any file or folder there for a
# link, and this service, which is root, would follow it.
HANDS = r"""
import io, os, shutil, sys, zipfile
do, d = sys.argv[1:3]
def files(top):
    for root, dirs, names in os.walk(top):
        for n in names:
            p = os.path.join(root, n)
            if os.path.isfile(p) and not os.path.islink(p):
                yield p
if do == "begin":
    os.makedirs(d + "/in", exist_ok=True)
    out = d + "/out"
    if os.path.islink(out) or os.path.isfile(out):
        os.remove(out)
    shutil.rmtree(out, ignore_errors=True)
    os.makedirs(out)
elif do == "input":
    p = d + "/in/" + sys.argv[3]
    if os.path.lexists(p):
        os.remove(p)
    with open(p, "xb") as f:
        shutil.copyfileobj(sys.stdin.buffer, f)
elif do == "pack":
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files(d + "/out"):
            z.write(p, os.path.relpath(p, d + "/out"))
    sys.stdout.buffer.write(b.getvalue())
elif do == "written":
    names = [(os.path.getmtime(p), os.path.relpath(p, d)) for p in files(d)]
    for t, n in sorted(names):
        if t >= float(sys.argv[3]) and not n.startswith("in/"):
            print(n.encode("utf-8", "replace").decode())
"""


def hands(do, d, *more, data=b""):
    return subprocess.run(AS_RUNNER + ["python3", "-I", "-c", HANDS, do, d, *map(str, more)], input=data, cwd="/",
                          stdout=subprocess.PIPE, check=True, timeout=600).stdout


def free_mb():
    m = re.search(r"MemAvailable:\s+(\d+)", open("/proc/meminfo").read())
    return int(m.group(1)) // 1024 if m else None


def watch(d, tell, out_file, stop):
    """Every two minutes: progress into the status file, and what stands in out/ into the result file, so that a late
    job can be finished elsewhere without doing its finished parts again."""
    began, last = time.time(), None
    while not stop.wait(120):
        try:
            names = hands("written", d, began).decode("utf-8", "replace").splitlines()
            tell(minutes=int((time.time() - began) / 60), written=len(names), newest=names[-12:], free_mb=free_mb())
            now = [n for n in names if n.startswith("out/")]
            if out_file and now and len(now) != last:
                last = len(now)
                put(out_file["id"], hands("pack", d), "application/zip")
        except Exception as e:
            print("progress not written", repr(e)[:200], flush=True)


def show(jid, text):
    """Puts the current address and code on the Google Doc page_<id>, so the owner always finds a working link."""
    try:
        doc = listing(folder()).get(f"page_{jid}")
        link = re.search(r"https://\S+", text)
        code = re.search(r"^\s*([A-Z0-9]{4}-[A-Z0-9]{4,6})\s*$", text, re.M)
        now = time.strftime("%H:%M", time.gmtime(time.time() + 8 * 3600))
        if text and not link:
            return
        body = "<p>You are signed in. Nothing more to do here.</p>" if not text else (
            f'<p>Made at {now} SGT. If it no longer works, reload this page.</p>'
            f'<p><a href="{html.escape(link.group(0))}">Open the sign-in</a></p>'
            + (f"<p>Code to type there:</p><h1>{code.group(1)}</h1>" if code else ""))
        if doc:
            put(doc["id"], f"<html><body>{body}</body></html>".encode(), "text/html")
    except Exception as e:
        print("page not written", jid, repr(e)[:200], flush=True)


def login(job, jid, tell):
    """The owner signs in from any device: the address goes into the status file, and the code that Antigravity asks
    for comes back through a Google Doc named answer_<id>, which only the owner fills in. The code is never logged.
    ChatGPT's code lasts a quarter of an hour, so a fresh one is asked for until he is in or the time is up."""
    codex = job["engine"] == "codex"
    end, used = time.time() + 60 * int(job.get("timeout_min", 60)), ""
    ask = ["codex", "login", "status"] if codex else ["agy", "login", "--status"]
    text = ""
    while time.time() < end:
        if as_runner(ask, "/home/runner", None, 2)[0] == 0:
            show(jid, "")
            return tell(state="done", printed="", error="")
        p = subprocess.Popen(
            AS_RUNNER + ["timeout", "--kill-after=30", str(int(max(end - time.time(), 60)))]
            + (["codex", "login", "--device-auth"] if codex else ["agy", "login", "--no-browser"]),
            cwd="/home/runner", stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        lines = []
        threading.Thread(target=lambda out=p.stdout, to=lines: [to.append(x) for x in out], daemon=True).start()
        shown = 0
        while p.poll() is None:
            time.sleep(5)
            if len(lines) != shown:
                shown = len(lines)
                text = re.sub(r"\x1b\[[0-9;]*m", "", b"".join(lines).decode("utf-8", "replace"))[-3000:]
                tell(state="signin", printed=text)
                show(jid, text)
            if not codex:
                try:
                    doc = listing(folder()).get(f"answer_{jid}")
                    code = call(f"{API}/{doc['id']}/export?mimeType=text/plain").decode("utf-8-sig") if doc else ""
                    code = re.sub(r"\s", "", code)
                except Exception:
                    code = ""
                if code and code != used:
                    used = code
                    p.stdin.write(code.encode() + b"\n")
                    p.stdin.flush()
        time.sleep(5)
    ok = as_runner(ask, "/home/runner", None, 2)[0] == 0
    tell(state="done" if ok else "failed", printed="" if ok else text, error="" if ok else "not signed in")


def run(jid, job, files):
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    status = {"id": jid, "state": "running", "engine": job.get("engine"), "model": job.get("model"),
              "effort": job.get("effort"), "started": started}

    def tell(**kw):
        status.update(kw)
        f = files.get(f"status_{jid}.txt")
        if f:
            try:
                put(f["id"], json.dumps(status).encode(), "text/plain")
            except Exception as e:
                print("status not written", jid, e, flush=True)
    try:
        bad = check(job)
        if bad:
            return tell(state="failed", error=bad)
        if job.get("op") == "login":
            return login(job, jid, tell)
        chat = job.get("chat")
        d = f"{WORK}/{'chat_' + chat if chat else jid}"
        hands("begin", d)
        waited = time.time() + 60 * min(int(job.get("wait_min", 10)), 120)
        for n in job.get("files", []):  # an input may land after the job
            while n not in files and time.time() < waited:
                tell(state="waiting", waiting_for=n)
                time.sleep(20)
                files = {**files, **listing(folder())}
            if n not in files:
                return tell(state="failed", error=f"file never came: {n}")
            hands("input", d, n, data=get(files[n]["id"]))
        status.pop("waiting_for", None)
        tell(state="running")
        memo = f"{STATE}/chat_{job['engine']}_{chat}" if chat else ""
        old = open(memo).read().strip() if memo and os.path.exists(memo) else ""
        cmd, stdin = command(job, old)
        stop = threading.Event()
        eye = threading.Thread(target=watch, args=(d, tell, files.get(f"out_{jid}.zip"), stop), daemon=True)
        eye.start()
        try:
            code, out, err = as_runner(cmd, d, stdin, int(job.get("timeout_min", 60)))
        finally:
            stop.set()
            eye.join(200)  # a half result must never land after the whole one
        if job.get("op", "run") == "run":
            ok, cid, usage, why = read_result(job["engine"], out)
            if memo and ID.match(cid or ""):
                with open(memo, "w") as f:
                    f.write(cid)
        else:
            ok, usage, why = code == 0, None, ""
        data = hands("pack", d)
        b = io.BytesIO(data)
        with zipfile.ZipFile(b, "a", zipfile.ZIP_DEFLATED) as z:
            z.writestr("_printed.txt", out[-3_000_000:])
            z.writestr("_notes.txt", err[-300_000:])
        f = files.get(f"out_{jid}.zip")
        if f:
            put(f["id"], b.getvalue(), "application/zip")
        tell(state="done" if ok and code == 0 else "failed", exit=code, usage=usage, error=why, bytes=len(b.getvalue()),
             finished=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    except Exception as e:
        tell(state="failed", error=repr(e)[:400])


_folder = ""


def folder():
    global _folder
    _folder = _folder or meta("attributes/nightbox-folder").strip()
    return _folder


def age(f):
    import calendar
    return time.time() - calendar.timegm(time.strptime(f["createdTime"][:19], "%Y-%m-%dT%H:%M:%S"))


def main():
    os.makedirs(STATE + "/seen", exist_ok=True)
    os.chmod(STATE, 0o700)
    subprocess.run(AS_RUNNER + ["mkdir", "-p", WORK], cwd="/", check=True)
    lock_codex()
    live, busy = {}, {}
    print("night box up", flush=True)
    while True:
        try:
            files = listing(folder())
            live = {k: t for k, t in live.items() if t.is_alive()}
            if live:
                open(BUSY, "w").close()
            elif os.path.exists(BUSY):
                os.remove(BUSY)
            for name, f in sorted(files.items(), key=lambda x: x[1]["createdTime"]):
                m = re.match(r"^job_(.+)\.json$", name)
                if not m or not ID.match(m.group(1)) or age(f) > OLD:
                    continue
                jid, mark = m.group(1), f"{STATE}/seen/{f['id']}"
                if os.path.exists(mark) or len(live) >= MAX_JOBS:
                    continue
                try:
                    job = json.loads(get(f["id"]))
                    assert isinstance(job, dict)
                except (ValueError, AssertionError):
                    job = {}
                chat = job.get("chat")
                if chat and busy.get(chat) in live:  # one conversation answers one job at a time
                    continue
                open(BUSY, "w").close()
                open(mark, "w").close()
                t = threading.Thread(target=run, args=(jid, job, files), daemon=True)
                live[jid] = t
                if chat:
                    busy[chat] = jid
                t.start()
                print("started", jid, job.get("engine"), flush=True)
        except Exception as e:
            print("round failed", repr(e)[:300], file=sys.stderr, flush=True)
        time.sleep(20)


if __name__ == "__main__":
    main()
