"""
PocketDB tester (Python 3.9+).

    python test_pocketdb.py          offline, fake Telegraph
    python test_pocketdb.py --live   real api.telegra.ph (throwaway account)
"""
import asyncio
import re
import sys

import pocketdb
from pocketdb import PocketDB

LIVE = "--live" in sys.argv[1:]
pages = []  # fake server storage, newest first
real_fetch = pocketdb.fetch_api


async def fake_fetch(endpoint, data):
    if endpoint == "createAccount":
        return {"access_token": "fake-token"}
    if endpoint == "createPage":
        # Paths are shared by all Telegraph users, so pretend others took the first 40.
        n = sum(p["title"] == data["title"] for p in pages) + 41
        page = {
            "path": f"{data['title']}-12-30-{n}",
            "title": data["title"],
            "content": data["content"],
        }
        pages.insert(0, page)
        return dict(page)
    if endpoint == "getPageList":
        batch = pages[data["offset"]:data["offset"] + data["limit"]]
        return {
            "total_count": len(pages),
            "pages": [{k: v for k, v in p.items() if k != "content"} for p in batch],
        }
    page = next((p for p in pages if p["path"] == data["path"]), None)
    if page is None:
        raise RuntimeError("PAGE_NOT_FOUND")
    if endpoint == "editPage":
        page.update(title=data["title"], content=data["content"])
    return dict(page)


async def patient_fetch(endpoint, data):
    """Wait and retry when Telegraph rate-limits us."""
    for attempt in range(4):
        try:
            return await real_fetch(endpoint, data)
        except RuntimeError as err:
            wait = re.search(r"FLOOD_WAIT_(\d+)", str(err))
            if not wait or attempt == 3 or int(wait[1]) > 60:
                raise
            print(f"      rate limited, waiting {wait[1]}s")
            await asyncio.sleep(int(wait[1]))


pocketdb.fetch_api = patient_fetch if LIVE else fake_fetch

TESTS = []


def test(name, offline=False):
    def register(fn):
        TESTS.append((name, fn, offline))
        return fn
    return register


async def raises(awaitable, error, text):
    try:
        await awaitable
    except error as err:
        assert text in str(err), f"unexpected message: {err}"
    else:
        raise AssertionError(f"expected {error.__name__}")


def equal(actual, expected):
    assert actual == expected, f"expected {expected!r}, got {actual!r}"[:300]


@test("missing key returns the fallback")
async def _(db):
    equal(await db.get("ghost"), None)
    equal(await db.get("ghost", fallback_value=7), 7)


@test("values survive a round trip")
async def _(db):
    value = {
        "text": 'plain "quoted" \\ \n', "accents": "ñé" * 20, "emoji": "😀👍",
        "cjk": "中文。" * 50, "rare": "𠀋" * 130,
        "list": [0, -5, 1.5, True, False, None], "empty": {},
    }
    await db.post("roundtrip", value)
    equal(await db.get("roundtrip"), value)
    equal(await db.get("roundtrip", from_cache=True), value)


@test("set creates, then updates in place")
async def _(db):
    await db.set("counter", 1)
    await db.set("counter", 2)
    equal(await db.get("counter"), 2)
    equal(sum(r.key == "counter" for r in db.records), 1)


@test("keys ending in a digit get a suffix")
async def _(db):
    await db.set("user1", "a")
    equal(await db.get("user1"), "a")
    assert any(r.key == "user1I" for r in db.records), "no user1I record"


@test("update on a missing key raises")
async def _(db):
    await raises(db.update("nobody", 1), LookupError, "PAGE_NOT_FOUND")


@test("versions, then purge outdated")
async def _(db):
    await db.post("doc", "old")
    await db.post("doc", "new")
    equal(await db.get("doc"), "new")
    # Version numbers come from Telegraph and need not start at 1.
    old = [r for r in db.records if r.key == "doc"][1].version
    equal(await db.get("doc", target_version=old), "old")
    await db.records_purge_outdated()
    equal(await db.get("doc", target_version=old), None)
    equal(await db.get("doc"), "new")


@test("delete nulls a value")
async def _(db):
    await db.set("temp", "x")
    await db.delete("temp")
    await db.delete("never-existed")
    equal(await db.get("temp"), None)
    equal(await db.get("temp", fallback_value="gone"), "gone")


@test("tidy drops nulled records")
async def _(db):
    await db.set("keep", 1)
    await db.set("drop", 1)
    await db.delete("drop")
    await db.records_tidy()
    keys = [r.key for r in db.records]
    assert "keep" in keys and "drop" not in keys, keys


@test("a second connection sees the same data")
async def _(db):
    await db.set("shared", "hello")
    other = await PocketDB.open(db.access_token)
    equal(await other.get("shared"), "hello")


@test("record list paginates past 200", offline=True)
async def _(db):
    for i in range(205):
        await db.post(f"bulk{i}", i)
    await db.records_update()
    equal(len(db.records), len(pages))
    await db.records_update(iterate=1)
    equal(len(db.records), 200)
    await db.records_update()


@test("damaged data is rejected", offline=True)
async def _(db):
    await db.post("broken", "fine")
    pages[0]["content"] = [pages[0]["content"][0] + "x"]
    await raises(db.get("broken"), ValueError, "MALFORMED_DATA")
    pages.pop(0)


# Keep last: wipes everything.
@test("clear nulls all data")
async def _(db):
    await db.set("last", 1)
    await db.clear()
    await db.records_update()
    for item in db.records:
        equal(await db.get(item.key, target_version=item.version), None)


async def main():
    print(f"PocketDB tester ({'LIVE' if LIVE else 'offline'})")
    try:
        db = await PocketDB.create()
    except Exception as err:
        print("Could not start:", err)
        return 1
    passed = failed = skipped = 0
    for name, fn, offline in TESTS:
        if LIVE and offline:
            print("SKIP ", name)
            skipped += 1
            continue
        try:
            await fn(db)
            print("PASS ", name)
            passed += 1
        except Exception as err:
            print("FAIL ", name, f"\n      {type(err).__name__}: {err}")
            failed += 1
    print(f"\n{passed} passed, {failed} failed, {skipped} skipped")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))