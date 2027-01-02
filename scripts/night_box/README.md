# Night box

One small Linux machine in the owner's Google Cloud that runs Codex and Antigravity jobs, so no laptop is needed.
Built from the owner's yes of 30 Dec 2026 (17:14 and 17:17 SGT). Being tested; nothing live depends on it yet.

- `setup.sh`: startup script. Installs both programs and the runner. Machine setting `nightbox-ref` picks the branch or
  commit it loads from (`main` when unset); `nightbox-folder` is the id of the one shared Drive folder.
- `box.py`: the runner. Looks into the folder every 20 seconds, runs what it finds, writes the result back.

A job is three files put into the folder, the job file last: `out_ID.zip` and `status_ID.txt` (placeholders the
machine overwrites, because it cannot own Drive files) and `job_ID.json`:

| Field | Meaning |
| --- | --- |
| `engine` | `codex` or `agy` |
| `op` | `run` (default), `usage`, `models`, `login` |
| `model`, `effort` | names as the program lists them |
| `prompt` | the order. Inputs lie in `in/`, results go to `out/` |
| `files` | names of input files in the same folder |
| `chat` | a name; jobs with the same name continue one conversation, one at a time |
| `credits` | `true`: an Antigravity run may spend bought AI credits once its free limit is empty. Each use needs the owner's yes; without the field no credits are spent |
| `timeout_min`, `wait_min` | longest run (up to 240) and how long to wait for a late input |

While a job runs, its status file shows every two minutes how many files it has written, the newest names and the free
memory, and `out_ID.zip` holds what stands in `out/` so far. Tell the agents to write finished parts straight into `out/`.

Signing in (`login`): the address appears in the status file and the owner opens it on any device. For Antigravity he
pastes the code he gets into a Google Doc `answer_ID` in the folder. Nobody else handles a password or code.

A ChatGPT sign-in brings along the owner's connected apps. `box.py` switches them off for Codex in
`/etc/codex/requirements.toml` (root's file; Codex lets nothing override it), so mails and documents a job needs must be
sent along as files. This binds Codex, not somebody who breaks in and takes the sign-in itself.

The machine takes no connection except the owner's own sign-in window through Google. The agents run as a user
without rights and cannot reach the machine's Google identity. No job, input or result belongs in this public repo.

Made by hand in the Google Cloud console on 30 Dec 2026 (Cloud Shell needs a pop-up only the owner can open):
network `night-net` with one rule (port 22 from Google's sign-in range 35.235.240.0/20), machine identity `night-box`
whose only right is to issue tokens for itself, machine `night-box` (e2-standard-2, Debian 13, us-central1-c), scope
cloud-platform, the two settings above, `setup.sh` as startup script. APIs on: Drive, IAM Credentials, IAP.
