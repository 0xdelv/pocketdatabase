# Reading and writing

## set

Updates the key if it exists, creates it if it doesn't. This is what you'll use most.

```js
await db.set("user", { name: "Ana", tags: ["admin"] });
```

Values can be anything JSON can hold. The usual `JSON.stringify` rules apply: `Date` objects come back as strings, and `undefined`, `NaN` and `Infinity` become `null`.

## get

```js
const user = await db.get("user");
const theme = await db.get("theme", { fallback_value: "dark" });
```

Without a fallback, a key that was never set gives you `undefined`, while a deleted key gives you `null`. With a fallback, you get the fallback in both cases.

`get` fetches the latest content from Telegraph each time. If you're fine with a possibly older copy, skip the request:

```js
const user = await db.get("user", { from_cache: true });
```

If nothing is cached yet, it fetches anyway.

Note that the *list* of records is cached too. If another program adds a new key, call `await db.recordsUpdate()` to see it.

## delete

```js
await db.delete("user");
```

Telegraph has no way to delete a page, so this replaces the value with `null`. The record itself stays in your list. Deleting a missing key does nothing.

## clear

```js
await db.clear(); // nulls every record
```

There's no undo. It sends one request per record, so a big database may hit rate limits.

## post and update

`set` is built from these two. Reach for them when you want to be strict.

```js
await db.post("visits", 1);   // always creates a new record
await db.update("visits", 2); // only edits an existing one
```

`update` throws an `Error` with the message `PAGE_NOT_FOUND` if there's nothing to edit.

To edit one particular record, pass both its id and title:

```js
const record = db.records[0];
await db.update(record.key, "new value", {
    target_id: record.id,
    target_key: record.key
});
```

Pass them together. Giving only `target_key` retitles the latest record for that key.

## About keys

Keys are strings. If a key is empty, or ends in a digit or whitespace, PocketDB adds an `I` to the end before saving it (`user1` becomes `user1I`). This stops Telegraph's page addresses from being misread. You can keep using `user1` in your code, but `user1` and `user1I` are the same key, so avoid using both.
