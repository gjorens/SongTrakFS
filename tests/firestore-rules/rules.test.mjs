// Firestore rules tests for SongTrakFS (single owner). Run on a developer machine, not in the browser:
//   npm install
//   npm run test:rules        (starts the Firestore emulator, runs this file, stops it)
import { initializeTestEnvironment, assertSucceeds, assertFails } from "@firebase/rules-unit-testing";
import { readFileSync } from "node:fs";
import { doc, getDoc, setDoc } from "firebase/firestore";

const env = await initializeTestEnvironment({
  projectId: "demo-songtrakfs",
  firestore: { rules: readFileSync("firestore.rules", "utf8") },
});
const OWNER = "owner-uid";
const song = { col: "songs", id: "s1", seq: 1, json: "{}" };
let failed = 0;
async function check(name, p) {
  try { await p; console.log("PASS " + name); }
  catch (e) { failed++; console.log("FAIL " + name + ": " + e.message); }
}

await env.clearFirestore();
const owner = env.authenticatedContext(OWNER).firestore();
const other = env.authenticatedContext("other-uid").firestore();
const anon = env.unauthenticatedContext().firestore();

await check("owner writes own song", assertSucceeds(setDoc(doc(owner, "users", OWNER, "songs", "s1"), song)));
await check("owner reads own song", assertSucceeds(getDoc(doc(owner, "users", OWNER, "songs", "s1"))));
await check("other signed-in user cannot read it", assertFails(getDoc(doc(other, "users", OWNER, "songs", "s1"))));
await check("other signed-in user cannot write it", assertFails(setDoc(doc(other, "users", OWNER, "songs", "s2"), song)));
await check("signed-out user cannot read it", assertFails(getDoc(doc(anon, "users", OWNER, "songs", "s1"))));
await check("path outside users/{uid} is refused", assertFails(setDoc(doc(owner, "songs", "s1"), song)));

await env.cleanup();
if (failed) { console.log(failed + " rule test(s) failed"); process.exitCode = 1; }
else console.log("all rule tests passed");
