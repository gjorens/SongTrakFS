# SongTrakFS: notes for Claude

SongTrakFS is the Firebase version of SongTrak (a single-file web app for guitarists: chord charts, setlists, Play mode, drum backing track, tuner). The original SongTrak is in `gjorens/SongTrak` and keeps running unchanged; the two apps must not share a Firebase project, storage keys or service-worker cache.

## Plan and history
- `docs/STORE-PLAN.md`: the agreed plan (data layout, Store interface, security rules, build order). Read it before changing storage.
- `docs/FIREBASE-CONVERSION.md`: the playbook from LedgerFS (Store seam, rules, sign-in, testing).
- The app code and its CHANGELOG-style history are still SongTrak's (`index.html` is the copied v3.317 app). Much of the old CLAUDE.md does not apply here and has been removed.

## Decisions already made
- Single user. Google sign-in only. Owner-only security rules (`users/{uid}/...`). No sharing, roles or PIN.
- Free Spark plan: no Cloud Storage, so recorded loops stay device-local (IndexedDB) and do not sync.
- Keep the library file format (`{at, j}` text and JSON) for import and export, so no one is locked in.
- Each song, setlist, pattern and fill set is one Firestore document. Song sheets must stay under 900 KB.
- Conflicts: last write wins per document, using server timestamps.
- Offline: the app works offline and syncs later (Firestore offline persistence).
- Remove the old `claude.use("db")` sync and its chunking code when the Store replaces it (done in v0.2).
- From v0.3 the Store (IndexedDB `songtrakfs-store`) is the main copy. At start the newer of the Store and browser storage (`cc2`) is used, and the other is brought up to date. Browser storage is kept as a backup. The profile document holds the save time (`at`).
- From v0.6 the cloud copy (Firestore `users/{uid}/...`, owner-only rules in `firestore.rules`) is written by the Store through `Store.compositeBackend`: IndexedDB first, then the cloud. Firebase loads only after sign-in, or at start when `songtrakfs-account` is set. At sign-in the newer copy (by `at`) wins. A start with the same `at` on both sides reads one profile document, not the whole library (Spark read quota).
- From v0.10 the app listens to the cloud while signed in (`cloudListen`). Only items that differ from this device's copy are applied (`Store.applyRemote`, no write-back). Remote changes are held for 1.5 s before they are applied, so a local save still on its way is not overwritten. Live updates are not tested in a browser here (no Firebase access from the sandbox).
- `GIS_CLIENT_ID` in index.html must hold the Firebase web client ID (Authentication > Sign-in method > Google > Web SDK configuration). Empty means sign-in shows a setup message.
- Rules tests (`tests/firestore-rules/rules.test.mjs`, `npm run test:rules`) need the Firestore emulator and Java on a developer machine.
- Browser tests: `tests/shadow-copy-test.py` and `tests/startup-browser-test.py` (the second needs your own library file, which is never stored in the repo).

## Conventions
- Commit and push straight to `main` (owner's preference). Do not open a pull request for each change.
- Storage keys: prefix every new localStorage key and IndexedDB name with `songtrakfs-`. Do not reuse SongTrak's `songtrak-` or `cc-` keys.
- Service worker cache name: `songtrakfs-vN`. Bump it whenever `index.html` changes.
- Show the version beside the app name (`<small id="ver">`), and bump it on every change.
- Run `./check.sh` and `node --test tests/store.test.js` before every commit.
- Edit `index.html` with small, exact replacements and check that the script still parses.
- After any change that touches the Store, check that a `{at, j}` library file still imports and exports.

## Files
- `index.html`: the whole app (inline CSS and JS, no build step).
- `sw.js`, `manifest.webmanifest`, `icon-*.png`: offline and Home Screen install.
- `songtrak-test-library.json`: test songs for the Load test songs button.
- `DESIGN-STANDARDS.md`: design rules for any screen change.
- `docs/`: the plan and the playbook above.
