# Tokens

Your access token *is* your database. Anyone who has it can read, change or wipe your data, and if you lose it you can't write to that database anymore.

Keep it in an environment variable or a secrets manager, not in your code or your git history.

## Create a new database

```python
db = await PocketDB.create()
token = db.access_token
```

## Open an existing one

```python
db = await PocketDB.open(token)
```

`open()` also downloads your list of records, so you can read right away.

## A common gotcha

`PocketDB(token)` makes the object without contacting Telegraph, so its record list is empty. Calling `get` on it returns your fallback value even if the key exists. Use `open()`, or load the list yourself:

```python
db = PocketDB(token)
await db.records_update()
```
