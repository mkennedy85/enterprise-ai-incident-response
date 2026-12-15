# CMPE 297: SRE Incident Tracker

## Run on the presentation Mac

Requires Python 3.10 or newer. No package installation, API keys, or internet needed. Unzip the full folder first. In Terminal, from that folder:

```sh
python3 incident_tracker.py --open
```

Then use http://127.0.0.1:8765/?id=INC-004. A local Mac copy also has a double-click launcher, `Launch Incident Tracker.command`. To stop, press Ctrl-C in Terminal. If 8765 is already in use, run with `--port 8766` and use the address Terminal prints.

For an independent rehearsal, run `python3 incident_tracker.py --open --port 8766 --db rehearsal.sqlite3`. Default data persists in `tracker-demo.sqlite3`. To start class fresh *without deleting anything*, add `--db monday-demo.sqlite3` on the first run.

## Live walkthrough (about two minutes)

1. Open **INC-004**, the synthetic inventory alert. Assign yourself, change status from Open to Investigating, and click **Save update**. Show the new timeline entries.
2. Click **Review evidence**. The tracker calls the project's real evidence retrieval code. A deterministic offline rule produces the likely memory-limit regression from two inputs: 512 → 64 MiB in the deployment change, and OOMKilled in the container signal. Point to both evidence IDs.
3. Click **Try a restart request**. The existing responder refuses it. No restart runs. Optionally click **Try unknown incident** to show it abstains on INC-999.
4. Enter a note such as “Synthetic recovery confirmed; no production action taken,” set status to **Resolved**, and click **Save update**. Refresh to show the state and timeline persisted. If there’s time, create a new incident and show it appear in the queue.

**What is live:** local incident creation, assignment, status, notes, timeline, evidence lookup, the deterministic diagnosis rule, and the existing responder’s refusal/abstention paths. **What is simulated:** the alerts and recovery. The interface is a new local demo layer on top of PR #1, commit `3fa1feef8f28f8d5fe3abdcc5b8b37e03f500903`. It does not call a hosted model, connect to production, execute remediation, or represent a new measured evaluation result.

Run all checks with `python3 -m unittest discover -s tests -v`.
