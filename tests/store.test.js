// Store tests. They read the Store block straight out of index.html, so they test the shipped code.
// Run: node --test tests/
const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");

const html=fs.readFileSync(path.join(__dirname,"..","index.html"),"utf8");
const m=html.match(/\/\/ STORE-BEGIN([\s\S]*?)\/\/ STORE-END/);
if(!m)throw new Error("STORE-BEGIN/STORE-END block not found in index.html");
function freshStore(){return new Function(m[1]+"\nreturn Store;")()}

const song=(id,title)=>({id:id,title:title||("Song "+id),artist:"A",body:"[G]hello"});
function lib(extra){return Object.assign({songs:[song("s1"),song("s2"),song("s3")],lists:[{id:"l1",name:"Gig",ids:["s1","s2"]}],pats:[],fsets:[],uname:"Gerry"},extra||{})}
const ops=(calls)=>calls.flat();

test("first commit writes every item and the profile", async()=>{
  const S=freshStore();const b=S.memoryBackend();
  await S.open(b);
  const r=await S.commit(lib());
  assert.equal(r.set,5);            // 3 songs + 1 setlist + profile
  assert.equal(r.del,0);
  assert.equal(Object.keys(b._map).length,5);
});

test("commit with no change writes nothing", async()=>{
  const S=freshStore();const calls=[];const b=S.memoryBackend();
  const w=b.write;b.write=(ops)=>{calls.push(ops);return w(ops)};
  await S.open(b);await S.commit(lib());calls.length=0;
  const r=await S.commit(lib());
  assert.equal(r.total,0);assert.equal(calls.length,0);
});

test("changing one song writes one document", async()=>{
  const S=freshStore();const b=S.memoryBackend();
  await S.open(b);await S.commit(lib());
  const L=lib();L.songs[1]=song("s2","Changed");
  const r=await S.commit(L);
  assert.equal(r.set,1);assert.equal(r.del,0);
});

test("deleting one song deletes one document and rewrites nothing else", async()=>{
  const S=freshStore();const b=S.memoryBackend();
  await S.open(b);await S.commit(lib());
  const L=lib();L.songs.splice(0,1);
  const r=await S.commit(L);
  assert.equal(r.del,1);assert.equal(r.set,0);
});

test("adding a song in the middle writes only that song (seq fits between neighbours)", async()=>{
  const S=freshStore();const b=S.memoryBackend();
  await S.open(b);await S.commit(lib());
  const L=lib();L.songs.splice(1,0,song("new"));
  const r=await S.commit(L);
  assert.equal(r.set,1);assert.equal(r.del,0);
  const back=S._libOf(S._last());
  assert.deepEqual(back.songs.map(s=>s.id),["s1","new","s2","s3"]);
});

test("reordering songs keeps the order after reload", async()=>{
  const S=freshStore();const b=S.memoryBackend();
  await S.open(b);await S.commit(lib());
  const L=lib();L.songs=[song("s3"),song("s1"),song("s2")];
  await S.commit(L);
  const S2=freshStore();const loaded=await S2.open(b);
  assert.deepEqual(loaded.songs.map(s=>s.id),["s3","s1","s2"]);
});

test("round trip: what is committed is what is opened", async()=>{
  const S=freshStore();const b=S.memoryBackend();
  const L=lib({pats:[{id:"p1",name:"Shuffle",p:"bluesh",n:2,e:{k:"x-"}}],fsets:[{id:"f1",name:"Fill",L:4,f:[{},{},{}]}]});
  await S.open(b);await S.commit(L);
  const S2=freshStore();const back=await S2.open(b);
  assert.deepEqual(back,L);
});

test("importAll makes the backend equal to the library (removes extra items)", async()=>{
  const S=freshStore();const b=S.memoryBackend();
  await S.open(b);await S.commit(lib());
  const r=await S.importAll(lib({songs:[song("only")],lists:[]}));
  assert.equal(r.del,4);             // s1,s2,s3 and the setlist
  const back=await freshStore().open(b);
  assert.deepEqual(back.songs.map(s=>s.id),["only"]);
  assert.deepEqual(back.lists,[]);
});

test("applyRemote updates the local copy without writing back", async()=>{
  const S=freshStore();const calls=[];const b=S.memoryBackend();
  const w=b.write;b.write=(ops)=>{calls.push(ops);return w(ops)};
  await S.open(b);await S.commit(lib());calls.length=0;
  const remote=[{op:"set",col:"songs",id:"s2",seq:S._last()[JSON.stringify(["songs","s2"])].seq,json:JSON.stringify(song("s2","From cloud"))},
                {op:"del",col:"songs",id:"s3"}];
  const got=S.applyRemote(remote);
  assert.equal(calls.length,0);
  assert.deepEqual(got.songs.map(s=>s.title),["Song s1","From cloud"]);
});

test("a commit after applyRemote does not send the remote change back", async()=>{
  const S=freshStore();const b=S.memoryBackend();
  await S.open(b);await S.commit(lib());
  const seq=S._last()[JSON.stringify(["songs","s2"])].seq;
  S.applyRemote([{op:"set",col:"songs",id:"s2",seq:seq,json:JSON.stringify(song("s2","From cloud"))}]);
  const got=S._libOf(S._last());
  const r=await S.commit(got);
  assert.equal(r.total,0);
});

test("items over the document limit are refused", async()=>{
  const S=freshStore();const b=S.memoryBackend();
  await S.open(b);
  const big={id:"big",title:"Big",body:"x".repeat(950000)};
  await assert.rejects(S.commit(lib({songs:[big]})),/too large/);
});

test("large commits are sent in batches of 500", async()=>{
  const S=freshStore();const sizes=[];const b=S.memoryBackend();
  const w=b.write;b.write=(ops)=>{sizes.push(ops.length);return w(ops)};
  await S.open(b);
  const songs=[];for(let i=0;i<1200;i++)songs.push(song("s"+i));
  await S.commit(lib({songs:songs,lists:[]}));
  assert.deepEqual(sizes,[500,500,201]);   // 1200 songs + profile = 1201 writes
});

test("the save time (at) survives a round trip and is absent when not given", async()=>{
  const S=freshStore();const b=S.memoryBackend();
  await S.open(b);
  await S.commit(lib({at:1795841068511}));
  const back=await freshStore().open(b);
  assert.equal(back.at,1795841068511);
  const S2=freshStore();const b2=S2.memoryBackend();
  await S2.open(b2);await S2.commit(lib());
  const back2=await freshStore().open(b2);
  assert.equal("at" in back2,false);
});

test("composite backend: writes reach both copies, reads come from the first", async()=>{
  const S=freshStore();const a=S.memoryBackend(),c=S.memoryBackend();const errs=[];
  await S.open(S.compositeBackend(a,c,e=>errs.push(e)));
  await S.commit(lib());
  assert.equal(Object.keys(a._map).length,5);
  assert.equal(Object.keys(c._map).length,5);
  assert.deepEqual(errs,[]);
});

test("composite backend: a failing second copy does not stop the first", async()=>{
  const S=freshStore();const a=S.memoryBackend();
  const bad={readAll:()=>[],write:()=>Promise.reject(new Error("denied"))};
  const errs=[];
  await S.open(S.compositeBackend(a,bad,e=>errs.push(e.message)));
  await S.commit(lib());
  assert.equal(Object.keys(a._map).length,5);
  assert.deepEqual(errs,["denied"]);
});

test("size limit counts bytes: 500,000 two-byte characters are refused, 850,000 ASCII are accepted", async()=>{
  const S=freshStore();const b=S.memoryBackend();await S.open(b);
  const big=song("big");big.body="я".repeat(500000);       // 1,000,000 bytes
  await assert.rejects(S.commit(lib({songs:[big]})),/bytes/);
  const ok=song("ok");ok.body="a".repeat(850000);           // 850,000 bytes
  await S.commit(lib({songs:[ok]}));
  assert.equal(Object.keys(b._map).length,3);               // ok song + setlist + profile
});
