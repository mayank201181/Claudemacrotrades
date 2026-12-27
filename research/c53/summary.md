# Four ways ingest can offer the wrong write

**An empty replay can replace a complete edition.** With the same valid subject and message ID, the handler offers an empty replacement and clears related rows. This is the first case I would block before trusting a replay.

- **Two cards can become one.** Add one extra heading mark to the second card. The first ID reaches the write with the second instrument and its levels.
- **An older message can win within a minute.** A copy sent 58 seconds earlier takes the current-book update path because the comparison has lost the seconds.
- **A separator changes the level basis.** Move the forward label behind a vertical bar. The parser still records the spot reference but passes through unshifted entry, stop and target levels.

[Draft tests #1185](https://github.com/mayank201181/Claudemacrotrades/pull/1185) pair today's behaviour with executable expected failures. The tests exercise the real handler with invented inputs and a recording driver. They show what it asks to write. The [risk and mutation checks](completeness.md) caught 20 of 20 deliberate breaks, including 14 the old offline checks missed. No SQL was executed, no private rows were inspected and no actual loss is established.

## Cleanup decision

Leave the tracked dependency tree alone pending a clean-install review. It accounts for 1,534 paths and there are tests outside the folder with its own lockfile. [The inventory](dead.md) also explains why a stylesheet fragment with no page import still matters.

[Draft README #1187](https://github.com/mayank201181/Claudemacrotrades/pull/1187) separates the daily operating guide from the technical reference. All proposals here use `42c1062` as their baseline. No deletions, production changes, workflow dispatches or merges.
