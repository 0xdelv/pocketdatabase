# Getting started with PocketDB (Python)

PocketDB is a small key-value database that lives on [Telegraph](https://telegra.ph). There's no server to set up and no signup form. You create a database, keep its token, and read and write JSON values.

> **Heads up:** don't store anything private. Telegraph pages are public, their addresses are built from your key and the date (so they can be guessed), and the compression PocketDB uses is not encryption.

## Install

You need Python 3.9 or newer, and no third-party packages. Copy these two files into the same folder as your script:

- `pocketdb.py`
- `cantor_compr.py`

## Your first database

Everything is async, so wrap your code in `asyncio.run`.

```python
import asyncio
from pocketdb import PocketDB

async def main():
    db = await PocketDB.create()
    print("Save this token:", db.access_token)

    await db.set("greeting", "hello")
    print(await db.get("greeting"))  # hello

asyncio.run(main())
```

Run `create()` once. After that, reopen the same database with your token:

```python
import asyncio
import os
from pocketdb import PocketDB

async def main():
    db = await PocketDB.open(os.environ["POCKETDB_TOKEN"])
    print(await db.get("greeting"))

asyncio.run(main())
```

The other snippets in these docs assume you already have `db` and are inside an async function.

## Where to next

- [Tokens](tokens.md): creating, opening and protecting your database
- [Reading and writing](reading-and-writing.md): `set`, `get`, `delete` and friends
- [Records](records.md): listing, versions and cleanup
- [Errors and limits](errors-and-limits.md): what can go wrong
