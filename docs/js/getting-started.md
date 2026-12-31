# Getting started with PocketDB (JavaScript)

PocketDB is a small key-value database that lives on [Telegraph](https://telegra.ph). There's no server to set up and no signup form. You create a database, keep its token, and read and write JSON values.

> **Heads up:** don't store anything private. Telegraph pages are public, their addresses are built from your key and the date (so they can be guessed), and the compression PocketDB uses is not encryption.

## Install

It's a single file, `pocketdb.js`, with no dependencies. You need Node 18+ or a modern browser.

In Node (CommonJS):

```js
const PocketDB = require("./pocketdb.js");
```

In the browser, it becomes a global:

```html
<script src="pocketdb.js"></script>
```

Never put a real token in front-end code. Anyone visiting the page can read it.

## Your first database

```js
const PocketDB = require("./pocketdb.js");

async function main() {
    const db = await PocketDB.create();
    console.log("Save this token:", db.access_token);

    await db.set("greeting", "hello");
    console.log(await db.get("greeting")); // hello
}

main();
```

Run `create()` once. After that, reopen the same database with your token:

```js
const db = await PocketDB.open(process.env.POCKETDB_TOKEN);
console.log(await db.get("greeting"));
```

The other snippets in these docs assume you already have `db` and are inside an async function.

## Where to next

- [Tokens](tokens.md): creating, opening and protecting your database
- [Reading and writing](reading-and-writing.md): `set`, `get`, `delete` and friends
- [Records](records.md): listing, versions and cleanup
- [Errors and limits](errors-and-limits.md): what can go wrong
