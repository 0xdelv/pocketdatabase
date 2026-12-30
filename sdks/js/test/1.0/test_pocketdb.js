/**
 * PocketDB tester (Node.js 18+).
 *
 *   node test_pocketdb.js                 offline, fake Telegraph
 *   node test_pocketdb.js --live          real api.telegra.ph (throwaway account)
 *   node test_pocketdb.js path/to/sdk.js  default: ./pocketdb.js
 */
const assert = require("node:assert/strict");
const path = require("node:path");

const args = process.argv.slice(2);
const LIVE = args.includes("--live");
const PocketDB = require(path.resolve(args.find(a => !a.startsWith("--")) || "pocketdb.js"));

const pages = []; // fake server storage, newest first

function fakeApi(endpoint, data) {
    if(endpoint == "createAccount") return { access_token: "fake-token" };
    if(endpoint == "createPage") {
        // Paths are shared by all Telegraph users, so pretend others took the first 40.
        const n = pages.filter(p => p.title == data.title).length + 41;
        const page = {
            path: `${data.title}-12-30-${n}`,
            title: data.title,
            content: data.content
        };
        pages.unshift(page);
        return { ...page };
    }
    if(endpoint == "getPageList") {
        return {
            total_count: pages.length,
            pages: pages.slice(data.offset, data.offset + data.limit)
                .map(({ content, ...rest }) => rest)
        };
    }
    const page = pages.find(p => p.path == data.path);
    if(!page) throw new Error("PAGE_NOT_FOUND");
    if(endpoint == "editPage") Object.assign(page, { title: data.title, content: data.content });
    return { ...page };
}

const realFetch = globalThis.fetch;
globalThis.fetch = LIVE
    // Wait and retry when Telegraph rate-limits us.
    ? async (url, init) => {
        for(let attempt = 0; ; attempt++) {
            const res = await realFetch(url, init);
            const wait = /FLOOD_WAIT_(\d+)/.exec((await res.clone().json()).error);
            if(!wait || attempt >= 3 || Number(wait[1]) > 60) return res;
            console.log(`      rate limited, waiting ${wait[1]}s`);
            await new Promise(r => setTimeout(r, Number(wait[1]) * 1000));
        }
    }
    : async (url, init) => {
        let body;
        try {
            body = { ok: true, result: fakeApi(url.split("/").pop(), JSON.parse(init.body)) };
        } catch(err) {
            body = { ok: false, error: err.message };
        }
        return { json: async () => body };
    };

const tests = [];
const test = (name, fn, opts={}) => tests.push({ name, fn, ...opts });

test("missing key returns the fallback", async db => {
    assert.equal(await db.get("ghost"), undefined);
    assert.equal(await db.get("ghost", { fallback_value: 7 }), 7);
});

test("values survive a round trip", async db => {
    const value = {
        text: 'plain "quoted" \\ \n', accents: "ñé".repeat(20), emoji: "😀👍",
        cjk: "中文。".repeat(50), rare: "𠀋".repeat(130),
        list: [0, -5, 1.5, true, false, null], empty: {}
    };
    await db.post("roundtrip", value);
    assert.deepEqual(await db.get("roundtrip"), value);
    assert.deepEqual(await db.get("roundtrip", { from_cache: true }), value);
});

test("set creates, then updates in place", async db => {
    await db.set("counter", 1);
    await db.set("counter", 2);
    assert.equal(await db.get("counter"), 2);
    assert.equal(db.records.filter(r => r.key == "counter").length, 1);
});

test("keys ending in a digit get a suffix", async db => {
    await db.set("user1", "a");
    assert.equal(await db.get("user1"), "a");
    assert.ok(db.records.some(r => r.key == "user1I"));
});

test("update on a missing key throws", async db => {
    await assert.rejects(db.update("nobody", 1), /PAGE_NOT_FOUND/);
});

test("versions, then purge outdated", async db => {
    await db.post("doc", "old");
    await db.post("doc", "new");
    assert.equal(await db.get("doc"), "new");
    // Version numbers come from Telegraph and need not start at 1.
    const old = db.records.filter(r => r.key == "doc")[1].version;
    assert.equal(await db.get("doc", { target_version: old }), "old");
    await db.recordsPurgeOutdated();
    assert.equal(await db.get("doc", { target_version: old }), null);
    assert.equal(await db.get("doc"), "new");
});

test("delete nulls a value", async db => {
    await db.set("temp", "x");
    await db.delete("temp");
    await db.delete("never-existed");
    assert.equal(await db.get("temp"), null);
    assert.equal(await db.get("temp", { fallback_value: "gone" }), "gone");
});

test("tidy drops nulled records", async db => {
    await db.set("keep", 1);
    await db.set("drop", 1);
    await db.delete("drop");
    await db.recordsTidy();
    const keys = db.records.map(r => r.key);
    assert.ok(keys.includes("keep"));
    assert.ok(!keys.includes("drop"));
});

test("a second connection sees the same data", async db => {
    await db.set("shared", "hello");
    const other = await PocketDB.open(db.access_token);
    assert.equal(await other.get("shared"), "hello");
});

test("record list paginates past 200", async db => {
    for(let i = 0; i < 205; i++) await db.post(`bulk${i}`, i);
    await db.recordsUpdate();
    assert.equal(db.records.length, pages.length);
    await db.recordsUpdate({ iterate: 1 });
    assert.equal(db.records.length, 200);
    await db.recordsUpdate();
}, { offline: true });

test("damaged data is rejected", async db => {
    await db.post("broken", "fine");
    pages[0].content = [pages[0].content[0] + "x"];
    await assert.rejects(db.get("broken"), /MALFORMED_DATA/);
    pages.shift();
}, { offline: true });

// Keep last: wipes everything.
test("clear nulls all data", async db => {
    await db.set("last", 1);
    await db.clear();
    await db.recordsUpdate();
    for(const item of db.records)
        assert.equal(await db.get(item.key, { target_version: item.version }), null);
});

(async () => {
    console.log(`PocketDB tester (${LIVE ? "LIVE" : "offline"})`);
    const db = await PocketDB.create();
    let passed = 0, failed = 0, skipped = 0;
    for(const t of tests) {
        if(LIVE && t.offline) {
            console.log("SKIP ", t.name);
            skipped++;
            continue;
        }
        try {
            await t.fn(db);
            console.log("PASS ", t.name);
            passed++;
        } catch(err) {
            console.log("FAIL ", t.name, "\n     ", err.message);
            failed++;
        }
    }
    console.log(`\n${passed} passed, ${failed} failed, ${skipped} skipped`);
    process.exitCode = failed ? 1 : 0;
})().catch(err => {
    console.error("Could not start:", err.message);
    process.exitCode = 1;
});