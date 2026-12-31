# Tokens

Your access token *is* your database. Anyone who has it can read, change or wipe your data, and if you lose it you can't write to that database anymore.

Keep it in an environment variable or a secrets manager, not in your code, your git history or your front end.

## Create a new database

```js
const db = await PocketDB.create();
const token = db.access_token;
```

## Open an existing one

```js
const db = await PocketDB.open(token);
```

`open()` also downloads your list of records, so you can read right away.

## A common gotcha

Always use `create()` or `open()`. The constructor takes no arguments, so `new PocketDB(token)` silently ignores your token and gives you an object that isn't connected to anything.
