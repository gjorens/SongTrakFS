# Browser test for startup from the Store. Usage (serve the folder first with python3 -m http.server 8765):
#   python3 tests/startup-browser-test.py http://localhost:8765/index.html path/to/library.json
# The library file is your own data: it is read locally and never stored in the repo.
import json, sys
from playwright.sync_api import sync_playwright
URL=sys.argv[1]
import sys
raw=open(sys.argv[2],encoding="utf-8").read()
lib=json.loads(json.loads(raw)['j'])
FILE_TITLES=[s['title'] for s in lib['songs']]
FILE_IDS=[s['id'] for s in lib['songs']]
ok=True
def check(label,cond):
    global ok
    print(("PASS " if cond else "FAIL ")+label); ok = ok and cond
def app_state(page):
    return page.evaluate("() => ({n: songs.length, ids: songs.map(s=>s.id), titles: songs.map(s=>s.title), lists: lists.length, boot: !!document.getElementById('boot')})")
def store_count(page):
    return page.evaluate("""() => new Promise((res,rej)=>{const r=indexedDB.open("songtrakfs-store",1);
      r.onupgradeneeded=()=>r.result.createObjectStore("docs");
      r.onsuccess=()=>{const q=r.result.transaction("docs").objectStore("docs").getAll();q.onsuccess=()=>{const d=q.result;res({n:d.length,songs:d.filter(x=>x.col=="songs").length})}};r.onerror=()=>rej(String(r.error))})""")
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",headless=True,args=["--no-sandbox"])
    ctx=b.new_context(); page=ctx.new_page()
    errs=[]; page.on("pageerror",lambda e: errs.append(str(e)))
    page.goto(URL)
    # 1. first run with the real library in browser storage: it moves into the Store
    page.evaluate("(r)=>localStorage.setItem('cc2', r)", raw)
    page.reload(); page.wait_for_timeout(3000)
    st=app_state(page); sc=store_count(page)
    check("boot screen is gone", st["boot"] is False)
    check("all songs loaded", st["n"]==len(FILE_TITLES))
    check("song order matches the file", st["ids"]==FILE_IDS)
    check("titles match the file", st["titles"]==FILE_TITLES)
    check("setlists loaded", st["lists"]==len(lib["lists"]))
    check("Store holds every song", sc["songs"]==len(FILE_TITLES))
    # 2. browser storage removed: the Store alone must bring the library back
    page.evaluate("()=>localStorage.removeItem('cc2')")
    page.reload(); page.wait_for_timeout(3000)
    st=app_state(page)
    check("Store alone restores the library, same order", st["ids"]==FILE_IDS and st["titles"]==FILE_TITLES)
    # 3. an edit persists through reload (Store is the main copy)
    page.evaluate("()=>{songs[0].title=songs[0].title+' ZZTEST'; save();}")
    page.wait_for_timeout(2000)
    page.reload(); page.wait_for_timeout(3000)
    st=app_state(page)
    check("edit survives a reload", st["titles"][0].endswith(" ZZTEST"))
    # 4. a newer browser copy wins over an older Store copy
    newer=json.loads(raw); inner=json.loads(newer['j']); inner['songs'][1]['title']='NEWER BROWSER COPY'
    newer['j']=json.dumps(inner,ensure_ascii=False); newer['at']=int(__import__('time').time()*1000)+10**9
    page.evaluate("(r)=>localStorage.setItem('cc2', r)", json.dumps(newer,ensure_ascii=False))
    page.reload(); page.wait_for_timeout(3000)
    st=app_state(page)
    check("newer browser copy is used", st["titles"][1]=="NEWER BROWSER COPY")
    page.reload(); page.wait_for_timeout(3000)
    st=app_state(page)
    check("and it reached the Store", st["titles"][1]=="NEWER BROWSER COPY")
    check("no page errors", not errs)
    if errs: print("errors:", errs[:5])
    b.close()
print("ALL OK" if ok else "SOME CHECKS FAILED")
