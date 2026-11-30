# Browser test for the SongTrakFS shadow copy. Serve the folder first: python3 -m http.server 8765
# Then: python3 tests/shadow-copy-test.py http://localhost:8765/index.html  (needs Playwright and Chromium)
from playwright.sync_api import sync_playwright
import json
import sys
URL=sys.argv[1] if len(sys.argv)>1 else "http://localhost:8765/index.html"
COUNT_JS="""() => new Promise((res,rej)=>{
  const r=indexedDB.open("songtrakfs-store",1);
  r.onupgradeneeded=()=>{r.result.createObjectStore("docs")};
  r.onsuccess=()=>{const d=r.result;const q=d.transaction("docs","readonly").objectStore("docs").getAll();
    q.onsuccess=()=>{const docs=q.result;const by={};docs.forEach(x=>{by[x.col]=(by[x.col]||0)+1});
      const songsDoc=docs.filter(x=>x.col=="songs").map(x=>JSON.parse(x.json));
      res({by:by,songs:songsDoc.length,titles:songsDoc.map(s=>s.title).sort()});d.close()};
    q.onerror=()=>rej(String(q.error))};
  r.onerror=()=>rej(String(r.error))})"""
def state(page):
    return page.evaluate("""() => ({songs: songs.length, lists: lists.length, pats: pats.length, fsets: fsets.length,
        titles: songs.map(s=>s.title).sort()})""")
ok=True
def check(label,cond):
    global ok
    print(("PASS " if cond else "FAIL ")+label)
    ok = ok and cond
with sync_playwright() as p:
    b=p.chromium.launch(headless=True,args=["--no-sandbox"])
    ctx=b.new_context()
    page=ctx.new_page()
    errors=[]
    page.on("pageerror",lambda e: errors.append("pageerror: "+str(e)))
    page.on("console",lambda m: errors.append("console: "+m.text) if m.type=="error" else None)
    page.goto(URL)
    page.wait_for_timeout(2500)
    app=state(page); idb=page.evaluate(COUNT_JS)
    check("app loaded with songs", app["songs"]>0)
    check("store copy has every song", idb["songs"]==app["songs"] and idb["titles"]==app["titles"])
    check("store copy has the profile document", idb["by"].get("meta")==1)
    # change a song title, save, check the copy follows
    page.evaluate("""() => { songs[0].title = songs[0].title + ' EDITED'; save(); }""")
    page.wait_for_timeout(2000)
    idb=page.evaluate(COUNT_JS); app=state(page)
    check("edited title reaches the store copy", idb["titles"]==app["titles"] and any("EDITED" in t for t in idb["titles"]))
    # delete a song
    page.evaluate("""() => { songs.splice(1,1); save(); }""")
    page.wait_for_timeout(2000)
    idb=page.evaluate(COUNT_JS); app=state(page)
    check("deleted song is removed from the store copy", idb["songs"]==app["songs"] and idb["titles"]==app["titles"])
    # reload: the store copy survives and still matches the library the app loads
    page.reload(); page.wait_for_timeout(2500)
    idb=page.evaluate(COUNT_JS); app=state(page)
    check("after reload the store copy still matches", idb["songs"]==app["songs"] and idb["titles"]==app["titles"])
    print("errors:", errors if errors else "none")
    check("no page errors", not any(e.startswith("pageerror") for e in errors))
    b.close()
print("ALL OK" if ok else "SOME CHECKS FAILED")
