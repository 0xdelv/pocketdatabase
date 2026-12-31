# Errors and limits

| Error | When it happens |
|---|---|
| `Error` with a Telegraph code | Telegraph rejected the request |
| `Error("PAGE_NOT_FOUND")` | `update` found nothing to edit |
| `Error("MALFORMED_DATA: ...")` | Stored data is damaged |
| `TypeError` | Network trouble, or a value that can't become JSON (like a `BigInt` or a function) |

There's no built-in request timeout, so add your own if a hanging request would be a problem.

## Rate limits

If you write too fast, Telegraph replies with `FLOOD_WAIT_<seconds>`. You can wait and retry:

```js
async function setWithRetry(db, key, value) {
    try {
        await db.set(key, value);
    } catch (err) {
        if (!err.message.startsWith("FLOOD_WAIT_")) throw err;
        const seconds = Number(err.message.split("_").pop());
        await new Promise(resolve => setTimeout(resolve, seconds * 1000));
        await db.set(key, value);
    }
}
```

## Size

Telegraph limits a page to 64 KB and a title to 256 characters. The 64 KB applies to the compressed content as sent, and non-English characters take more than one byte each, so leave some room.

## Several programs at once

There's no locking or transactions. If two programs write the same key, the last write wins, or you end up with duplicate records.
