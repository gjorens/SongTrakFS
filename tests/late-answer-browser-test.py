# Browser test: the Store answers after the 8-second limit. Usage (serve the folder first):
#   python3 tests/late-answer-browser-test.py http://localhost:8765/index.html path/to/library.json
# Uses your own library file for the test; the file is never stored in the repo.
import json, time
from playwright.sync_api import sync_playwright
import sys
raw=open(sys.argv[2],encoding='utf-8').read()
lib=json.loads(json.loads(raw)['j']); FILE_IDS=[s['id'] for s in lib['songs']]
DELAY="""
(()=>{ if(!localStorage.getItem('songtrakfs-delaytest')) return;
 const orig=indexedDB.open.bind(indexedDB);
 indexedDB.open=function(n,v){ if(n!=='songtrakfs-store'||!localStorage.getItem('songtrakfs-delaytest')) return orig(n,v);
   const fake={result:null};
   setTimeout(()=>{ const real=orig(n,v);
     real.onupgradeneeded=e=>{fake.result=real.result; fake.onupgradeneeded&&fake.onupgradeneeded(e)};
     real.onsuccess=e=>{fake.result=real.result; fake.onsuccess&&fake.onsuccess(e)};
     real.onerror=e=>{fake.onerror&&fake.onerror(e)}; },9000);
   return fake; };
})();
"""
ok=True
def check(l,c):
    global ok; print(("PASS " if c else "FAIL ")+l); ok=ok and c
def ids(page): return page.evaluate("()=>songs.map(s=>s.id)")
def store_titles(page):
    return page.evaluate("""() => new Promise(res=>{const r=indexedDB.open("songtrakfs-store",1);r.onupgradeneeded=()=>r.result.createObjectStore("docs");
      r.onsuccess=()=>{const q=r.result.transaction("docs").objectStore("docs").getAll();q.onsuccess=()=>res(q.result.filter(x=>x.col=="songs").map(x=>JSON.parse(x.json).title))}})""")
with sync_playwright() as p:
    b=p.chromium.launch(executable_path="/usr/bin/google-chrome",headless=True,args=["--no-sandbox"])
    # Case 1: the Store is newer and answers late; the user is asked and chooses to load it
    ctx=b.new_context(); ctx.add_init_script(DELAY)
    page=ctx.new_page(); errs=[]; page.on("pageerror",lambda e: errs.append(str(e)))
    page.goto(sys.argv[1]); page.wait_for_timeout(1000)
    page.evaluate("(r)=>localStorage.setItem('cc2', r)", raw)
    page.reload(); page.wait_for_timeout(3000)        # the Store now holds the real library
    page.evaluate("()=>localStorage.removeItem('cc2')") # the browser copy is empty
    page.evaluate("()=>localStorage.setItem('songtrakfs-delaytest','1')")
    page.reload()
    page.wait_for_timeout(8600)
    check("8 seconds ran out: the boot screen is gone", page.evaluate("()=>!document.getElementById('boot')"))
    page.wait_for_timeout(2000)
    check("late Store answer asks before changing the screen", page.evaluate("()=>document.getElementById('dlg').classList.contains('on')"))
    page.click("#dok"); page.wait_for_timeout(2000)
    check("choosing OK loads the Store library in order", ids(page)==FILE_IDS)
    check("no page errors in case 1", not errs)
    ctx.close()
    # Case 2: the browser copy is newer and the Store answers late; no question, the Store is brought up to date
    ctx=b.new_context(); ctx.add_init_script(DELAY); page=ctx.new_page(); errs=[]
    page.on("pageerror",lambda e: errs.append(str(e)))
    page.goto(sys.argv[1]); page.wait_for_timeout(1000)
    page.evaluate("(r)=>localStorage.setItem('cc2', r)", raw)
    page.reload(); page.wait_for_timeout(3000)          # the Store holds the real library
    newer=json.loads(raw); inner=json.loads(newer['j']); inner['songs'][0]['title']='BROWSER NEWER'
    newer['j']=json.dumps(inner,ensure_ascii=False); newer['at']=int(time.time()*1000)+10**9
    page.evaluate("(r)=>localStorage.setItem('cc2', r)", json.dumps(newer,ensure_ascii=False))
    page.evaluate("()=>localStorage.setItem('songtrakfs-delaytest','1')")
    page.reload(); page.wait_for_timeout(10500)
    check("browser copy shown, no question asked", page.evaluate("()=>!document.getElementById('dlg').classList.contains('on')"))
    page.evaluate("()=>localStorage.removeItem('songtrakfs-delaytest')")
    check("the Store was brought up to date with the browser copy", "BROWSER NEWER" in store_titles(page))
    check("no page errors in case 2", not errs)
    b.close()
print("ALL OK" if ok else "SOME CHECKS FAILED")
