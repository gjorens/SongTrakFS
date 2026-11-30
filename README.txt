SongTrakFS standalone web app
===========================
Files: index.html, manifest.webmanifest, sw.js, icon-180.png, icon-192.png, icon-512.png
Upload ALL files together to the same folder of any HTTPS web host (GitHub Pages, Netlify, Cloudflare Pages, your own site).
Open the address in Safari on iPad, tap Share > Add to Home Screen, then launch SongTrakFS from the new icon. It runs full screen and works offline after the first visit.

Differences from the Claude-hosted version:
- Each person's library is stored in that browser on that device.
- Cloud database sync and "Write with AI" are not available.
- Save as text downloads a file; use Share > Include all song data and the library file buttons (in cloud sync settings) to move songs between devices.
- To publish an update, replace the files; users get the new version on their next online visit (change "songtrak-v2" in sw.js to force it).

Licence: Copyright (c) 2026 Gerry Jorens. All rights reserved. See the LICENSE file.

Trying the app with sample songs: open Backup and restore and tap "Add sample songs". It loads songtrak-test-library.json (276 songs and 66 setlists, all original test songs) from the same place as the app. This replaces all songs in the app, so use it on a trial copy. The file is in this repository next to index.html, so it must be uploaded with the app files.

Icons
-----
The button icons are from Lucide (https://lucide.dev), used under the ISC licence:
Copyright (c) 2026 Lucide Icons and Contributors. Permission to use, copy, modify, and/or distribute this software for any purpose with or without fee is hereby granted, provided that the above copyright notice and this permission notice appear in all copies. The software is provided "as is" without warranty of any kind.
