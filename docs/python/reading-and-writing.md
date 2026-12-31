# Reading and writing

## set

Updates the key if it exists, creates it if it doesn't. This is what you'll use most.

```python
await db.set("user", {"name": "Ana", "tags": ["admin"]})
```

Values can be anything JSON can hold: strings, numbers, booleans, lists, dicts and `None`. Keep in mind that tuples come back as lists, and non-string dict keys come back as strings.

## get

```python
user = await db.get("user")                        # None if missing
theme = await db.get("theme", fallback_value="dark")
```

You get the fallback when the key was never set, was deleted, or holds `None`.

`get` fetches the latest content from Telegraph each time. If you're fine with a possibly older copy, skip the request:

```python
user = await db.get("user", from_cache=True)
```

If nothing is cached yet, it fetches anyway.

Note that the *list* of records is cached too. If another program adds a new key, call `await db.records_update()` to see it.

## delete

```python
await db.delete("user")
```

Telegraph has no way to delete a page, so this replaces the value with `null`. The record itself stays in your list. Deleting a missing key does nothing.

## clear

```python
await db.clear()  # nulls every record
```

There's no undo. It sends one request per record, so a big database may hit rate limits.

## post and update

`set` is built from these two. Reach for them when you want to be strict.

```python
await db.post("visits", 1)    # always creates a new record
await db.update("visits", 2)  # only edits an existing one
```

`update` raises `LookupError("PAGE_NOT_FOUND")` if there's nothing to edit.

To edit one particular record, pass both its id and title:

```python
record = db.records[0]
await db.update(record.key, "new value",
                target_id=record.id, target_key=record.key)
```

Pass them together. Giving only `target_key` retitles the latest record for that key.

## About keys

If a key is empty, or ends in a digit or whitespace, PocketDB adds an `I` to the end before saving it (`user1` becomes `user1I`). This stops Telegraph's page addresses from being misread. You can keep using `user1` in your code, but `user1` and `user1I` are the same key, so avoid using both.
