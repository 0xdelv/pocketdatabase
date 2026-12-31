# PocketDB

A tiny key-value database that lives on [Telegraph](https://telegra.ph). No server, no signup, no dependencies. Create a database, keep the token, and read and write JSON.

There are SDKs for Python and JavaScript, and they share the same data format, so what one writes the other can read.

> **Don't store anything private.** Telegraph pages are public, their addresses are guessable, and the compression here is not encryption.

## Install

Grab the files straight from this repo.

| Language | Needs | Copy |
|---|---|---|
| Python | 3.9+ | `pocketdb.py` and `cantor_compr.py` from `sdks/py/dist/1.0/` |
| JavaScript | Node 18+ or a modern browser | `pocketdb.js` from `sdks/js/dist/1.0/` |

## Quick start

**Python**

```python
import asyncio
from pocketdb import PocketDB

async def main():
    db = await PocketDB.create()
    print("Save this token:", db.access_token)

    await db.set("user", {"name": "Ana"})
    print(await db.get("user"))

asyncio.run(main())
```

**JavaScript**

```js
const PocketDB = require("./pocketdb.js");

async function main() {
    const db = await PocketDB.create();
    console.log("Save this token:", db.access_token);

    await db.set("user", { name: "Ana" });
    console.log(await db.get("user"));
}

main();
```

## Sharing one database

Take the token from either script and open it from the other:

```python
db = await PocketDB.open(token)
```

```js
const db = await PocketDB.open(token);
```

Stick to plain JSON values and both sides will see the same thing.

## Docs

- [Python](docs/python/getting-started.md)
- [JavaScript](docs/js/getting-started.md)
- [HTTP API](docs/api.md)

## License

MIT License

Copyright (c) 2026 Delve Delos Santos Jr.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
