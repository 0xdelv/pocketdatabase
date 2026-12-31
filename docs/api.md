# PocketDB HTTP API

If you'd rather not use an SDK, you can talk to PocketDB over plain HTTP.

Base URL: `https://usepocketdb.vercel.app`

> **Heads up:** stored data is public on Telegraph, so don't save anything private. Your token also travels in the URL, where it can end up in server logs and browser history.

## Responses

Every response is JSON. Success looks like this:

```json
{"ok": true, "result": {"access_token": "...", "key": "name", "value": "Ana"}}
```

And failure like this:

```json
{"ok": false, "error": "KEY_NOT_FOUND"}
```

## Set a value

`GET` or `POST` `/api/set`

| Parameter | Required | Notes |
|---|---|---|
| `key` | yes | The key to write |
| `access_token` | no | Leave it out to create a new database |
| `value` | for `GET` | With `POST`, the request body is the value |

Your first call can skip the token. **Save the one you get back.** Leaving it out again creates another database.

```bash
curl -G "https://usepocketdb.vercel.app/api/set" \
  --data-urlencode "key=name" \
  --data-urlencode "value=Ana"
```

With `GET`, a value that parses as JSON is stored as JSON (`5`, `true`, `{"a":1}`). Anything else is stored as a string. To save the string `"5"`, include the quotes: `value="5"`.

With `POST`, send `Content-Type: application/json` for JSON. Any other content type stores the body as a string.

```bash
curl -X POST "https://usepocketdb.vercel.app/api/set?access_token=$TOKEN&key=user" \
  -H "Content-Type: application/json" \
  -d '{"name": "Ana", "admin": true}'
```

## Get a value

`GET /api/get`, with `access_token` and `key`.

```bash
curl "https://usepocketdb.vercel.app/api/get?access_token=$TOKEN&key=user"
```

You'll get `KEY_NOT_FOUND` (404) if the key was never set or holds `null`.

There's no delete endpoint. Set the key to `null` instead.

## List records

`GET /api/enum`, with `access_token`.

```bash
curl "https://usepocketdb.vercel.app/api/enum?access_token=$TOKEN"
```

```json
{
  "ok": true,
  "result": {
    "access_token": "...",
    "records": [
      {"id": "user-12-31", "key": "user", "date": "12-31", "version": 1}
    ]
  }
}
```

Values aren't included, so fetch them with `/api/get`. Deleted keys still show up here.

## Errors

| Status | Error | Meaning |
|---|---|---|
| 400 | `MISSING_KEY`, `MISSING_VALUE`, `MISSING_ACCESS_TOKEN` | A required input is missing or empty (an empty `value` in a `GET` is allowed) |
| 400 | `INVALID_JSON` | The body claims to be JSON but isn't |
| 400 | `BODY_NOT_UTF8` | The body isn't valid UTF-8 |
| 400 | Other codes | Telegraph rejected the request |
| 404 | `KEY_NOT_FOUND` | No value for that key |
| 404 | `NOT_FOUND` | No such endpoint |
| 405 | `METHOD_NOT_ALLOWED` | Wrong HTTP method |
| 413 | `REQUEST_ENTITY_TOO_LARGE` | Body is over 64 KB |
| 429 | `FLOOD_WAIT_<seconds>` | Slow down and retry after that many seconds |
| 500 | `INTERNAL_ERROR` | Something broke, such as damaged stored data |
| 502 | `UPSTREAM_UNREACHABLE` | The server couldn't reach Telegraph |
