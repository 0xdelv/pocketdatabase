# Records

`db.records` is the local list of what's in your database.

```js
for (const r of db.records) {
    console.log(r.key, r.date, r.version);
}
```

| Attribute | What it is |
|---|---|
| `id` | The Telegraph page path |
| `key` | The stored title (may have the extra `I`) |
| `value` | Compressed content, or `undefined` if not fetched yet |
| `date` | Month and day the page was created, like `12-31` |
| `version` | Number Telegraph gave the page for that title and date |

To read a value, use `get` rather than `record.value`.

## Refreshing the list

```js
await db.recordsUpdate();               // everything
await db.recordsUpdate({ iterate: 1 }); // only the first batch of 200
```

Refreshing also drops cached values. With a partial list, `get` can't find keys outside it.

## Versions

`set` edits a record in place, so versions are **not** an edit history. You only get several records for one key if `post` is used more than once, or two programs create the same key around the same time.

```js
const value = await db.get("visits", { target_version: 2 });
```

Version numbers start over on each date, so if several records match, you get the first one in the list.

## Cleaning up

Null out older duplicates, keeping the first (latest) record for each key:

```js
await db.recordsUpdate();
await db.recordsPurgeOutdated();
```

Hide deleted and duplicate records from your local list:

```js
await db.recordsTidy();
```

`recordsTidy` changes nothing on Telegraph, but it fetches any value that isn't cached, one request per key.
