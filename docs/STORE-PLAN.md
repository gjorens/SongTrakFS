# SongTrakFS: Store plan (draft 1)

Status: planning only. No code has been changed. Based on a read of `index.html` (v3.317) and `CLAUDE.md`, and on the LedgerFS playbook in `docs/FIREBASE-CONVERSION.md` (sections 1, 3, 4, 11 and 14).

Constraints agreed so far:
- Single user. Google sign-in only, owner-only security rules. No sharing, roles, invitations or PIN.
- Free Spark plan. No Cloud Storage, so no audio files in the cloud.
- Keep the existing library file format as the import and export format (`SONGTRAK-LIBRARY` text and the `{at, j}` JSON file).
- Recorded loops stay on each device (IndexedDB) and do not sync in version 1.
- Local music file links stay out of the data model until designed separately (browser support is limited on iPhone and iPad).
- Each song sheet must stay under Firestore's 1 MiB document limit, and no document should hold the whole library.

## 1. What the app stores today

The whole library is one JSON string, built by `snap()` (index.html line 2118):

```
{ songs, lists, hist (last 50), hp, uname, pats, fsets }
```

It is saved to `localStorage["cc2"]` as `{at, j}` by `putMain()`. Anything that does not fit goes to IndexedDB (`songtrak-idb`, backups in `songtrak-draft`).

Cloud sync already exists, but it is inert on GitHub Pages. `initSync()` (line 2166) uses `window.claude.use("db")`, which exists only inside the Claude artifact runtime. It splits the library into 100,000-character chunks (`dbSplit`, `dbRead`, `_p1`, `_p2`, ...) to get around a document size limit. Version 1 replaces this completely with the Store. The chunking code is not needed once each song is its own document.

## 2. Where each piece of data goes

### Library (synced, one place per user)

| Today | SongTrakFS location | Notes |
|---|---|---|
| `songs[]` | `users/{uid}/songs/{songId}` | One document per song, `{seq, json}` as in LedgerFS. The song's JSON holds the chord text, metadata, `drums`, `fx`, `dl`, `mkr`, and so on. |
| Song sheet text (large) | Same document, unless over about 900 KB | Check the size when saving. If a song is too large, see the open question in section 5. |
| `lists[]` (setlists) | `users/{uid}/setlists/{id}` | Each setlist keeps its ordered song IDs. A song change does not rewrite setlists. |
| `pats[]` (saved drum patterns) | `users/{uid}/patterns/{id}` | |
| `fsets[]` (saved fill sets) | `users/{uid}/fillsets/{id}` | |
| `uname` | `users/{uid}/meta/profile` | Display name. |
| `hist[]`, `hp` (navigation history) | Device-local | See section 2.3. |
| `songs` deleted ("trash", `songtrak-trash`) | `users/{uid}/trash/{id}` | Kept for 50 deletions, so it should sync with the library. |

### Global settings (synced, same on every device)

Stored in `users/{uid}/settings/global` as one document, written only when changed.

- Theme and display: `cc-theme`, `cc-lf`, `cc-fs`, `cc-cs`, `cc-flats`, `cc-ind`, `cc-mkm`, `cc-lc`/`cc-cc`, and the four colour keys `songtrak-lcl`, `songtrak-lcd`, `songtrak-ccl`, `songtrak-ccd`.
- Play and tabs: `songtrak-tabs`, `songtrak-taborder`, `songtrak-opentab`, `songtrak-chsort`.
- Things the user has built: `songtrak-cchords` (own chords, newest first), `songtrak-expmeta`, `songtrak-fx` `p` (saved pedal chains "My chains"), `songtrak-playfx` (play options), `cc-shmeta`, `cc-ytmode`, `cc-dev`, `songtrak-pedal`.

### Per-device settings (device-local; a copy per device)

Stored in `users/{uid}/devices/{deviceId}`, and also kept in `localStorage` so the app works offline before sign-in.

- Screen and layout: `songtrak-ui` (text size), `songtrak-lw` (left panel width), `songtrak-mgcols`, `songtrak-tabfold`.
- Audio hardware: `songtrak-inch`, `songtrak-loopin0..3`, `songtrak-loopout`, `songtrak-mix`, `songtrak-fx` `c` (the four chains on this device), `songtrak-drumvol`, `songtrak-drumlv`, `songtrak-tapin`, `songtrak-looplat`, `songtrak-nolooper`.
- Tuner: `songtrak-tnin`, `songtrak-tnsens`, `cc-a4`.
- App behaviour: `songtrak-noresume`, `songtrak-awake`, `songtrak-dbl` (check name), `songtrak-jam` (check name).
- Device identity: `songtrak-devname` (the name you give the device, such as "iPad").

Each device has a random device ID, created once and kept in `localStorage`. The device list is shown in Settings, and a device can be renamed or removed.

### Streaming links (synced, in the song)

Stored inside each song's JSON as `links: [{provider, url, label}]`, with `provider` one of `youtube`, `apple`, `spotify`, `other`. Plain URLs only. The app does not need an SDK to store them.

### Recorded loops (future; device-local)

Stay in IndexedDB (`songtrak-loops`). The records (`{sr, pcm, vol, mute, bpm}`) are not part of the library file, as now. They are not synced in version 1. Later, short loops could be stored in Firestore documents, if they fit. Otherwise they need a paid plan or another service.

### Local music file links (future)

Not designed. Would store a per-device mapping only, and needs browser support that the iPad lacks.

### Keys that are not data

Caches and one-off state: `songtrak-nav` (replaced by `hist`), `songtrak-bak` (backups, moved to IndexedDB by the app already), `songtrak-corrupt`, `songtrak-health`, `songtrak-log` (activity log, IndexedDB), `songtrak-filemode`, `songtrak-lastfile`, `songtrak-draft`. These stay device-local and are not synced.

## 3. The Store interface

Keep the LedgerFS shape, so the screens still read and write the in-memory `songs`, `lists`, `pats`, `fsets` and `uname`:

- `Store.open(local)` and `Store.attach(uid, backend)`: choose the local or cloud backend.
- `Store.importAll(lib)`: write a whole library (first import, restore from file). Removes documents no longer in the library.
- `Store.commit(lib)`: compare with the last copy seen and write only the changed documents, in batches of 500.
- `Store.applyRemote(changes)`: apply changes from the cloud without writing them back (avoids echo).
- `Store.isCloud`, `Store.docs()`.

Each document is `{seq, json}`. Song order and setlist order use stable sequence numbers, so deleting one item does not rewrite the rest.

Test the Store first, as in LedgerFS (section 3). `node --test` reads the Store block from `index.html` and runs against a `fakeCloud` backend. The file-format tests (import and export of the `SONGTRAK-LIBRARY` text and the zip and ChordPro exports) also stay.

## 4. Security rules (single user)

```
match /users/{uid}/{document=**} {
  allow read, write: if request.auth != null && request.auth.uid == uid;
}
match /{document=**} { allow read, write: if false; }
```

Test cases to run in the emulator: owner reads and writes own data (allowed); a different signed-in user reads or writes it (denied); a signed-out user (denied); a write to an unknown path (denied). A handful of cases, not 37.

## 5. Decisions

1. **Large song sheets.** Decided: a single song under 900 KB is enough, so one document per song. Check the size when saving and show a clear message if a song is too large.
2. **Device-local versus global.** Go with the lists in section 2. Still to confirm during the Store work: the exact names of the keys marked "check name".
3. **Offline.** Decided: the app works fully offline and syncs later. Enable Firestore offline persistence. Offline use is expected to be rare, so keep the conflict handling simple.
4. **Conflicts and migration.** Accepted risk (decided by the owner, 30 Nov): if the same song is changed on two devices within seconds, the later save overwrites the earlier one. Protecting an open editor or checking before saving are options if this happens often. Use timestamps, per document, last writer wins. Each document stores a server timestamp (Firestore's `serverTimestamp()`), not the device clock, because device clocks can be wrong. Because each song, setlist and pattern is its own document, a conflict only affects one item, not the whole library. On first sign-in, the device's library is imported, and documents already in the cloud with a newer timestamp are kept.
5. **Old sync.** Remove the `claude.use("db")` sync. It is dead code outside the Claude runtime, and it is replaced by the Store.

## 6. Build order (proposed)

1. Store with the local backend and tests (no Firebase). Keep the file import and export working.
2. Firebase project on the Spark plan (new project, not LedgerFS's). Google sign-in with the token-client route (`FIREBASE-CONVERSION.md` section 6). Authorised domains for the GitHub Pages address.
3. Cloud backend behind the Store. One-time import of the device's library.
4. Signed-out gate and gate test. Security rules and the short emulator test set.
5. Per-device settings and device names. Global settings.
6. Remove the old sync code and the chunking code.
7. Two-device test: iPad and Mac.
