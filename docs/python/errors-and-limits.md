# Errors and limits

| Exception | When it happens |
|---|---|
| `RuntimeError` | Telegraph rejected the request. The message is its error code. |
| `LookupError` | `update` found nothing to edit |
| `ValueError` | Stored data is damaged (`MALFORMED_DATA: ...`), or you saved `NaN` or `Infinity` |
| `TypeError` | The value can't be turned into JSON |
| `OSError` | Network trouble, including timeouts (30 seconds) |

## Rate limits

If you write too fast, Telegraph replies with `FLOOD_WAIT_<seconds>`. You can wait and retry:

```python
async def set_with_retry(db, key, value):
    try:
        await db.set(key, value)
    except RuntimeError as err:
        message = str(err)
        if not message.startswith("FLOOD_WAIT_"):
            raise
        await asyncio.sleep(int(message.rsplit("_", 1)[1]))
        await db.set(key, value)
```

## Size

Telegraph limits a page to 64 KB and a title to 256 characters. The 64 KB applies to the compressed content as sent, and non-English characters take more than one byte each, so leave some room.

## Several programs at once

There's no locking or transactions. If two programs write the same key, the last write wins, or you end up with duplicate records.
