"""
PocketDB server API (Flask).

    pip install flask
    python server.py          # http://127.0.0.1:5000

Keep pocketdb.py and cantor_compr.py in the same folder.

    POST /set?access_token=&key=         value is the request body
    GET  /set?access_token=&key=&value=
    GET  /get?access_token=&key=
    GET  /enum?access_token=

Every response is {"ok", "error"?, "result"?}, where result is
{"access_token", "key"?, "value"?, "records"?}.
/set and /get return key and value; /enum returns records.
"""

import asyncio
import json

from flask import Flask, jsonify, request
from werkzeug.exceptions import HTTPException

# Import fix
import sys
from pathlib import Path

API_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(API_DIR))
sys.path.insert(0, str(API_DIR / "lib"))

from lib.pocketdb import PocketDB, Record

app = Flask(__name__)
app.json.sort_keys = False
app.json.ensure_ascii = False
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # Telegraph's page limit is 64 KB

MISSING = object()


class ApiError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def success(access_token, **fields):
    return jsonify(ok=True, result={"access_token": access_token, **fields})


def failure(message, status):
    return jsonify(ok=False, error=message), status


def required(name):
    text = request.args.get(name)
    if not text:
        raise ApiError(f"MISSING_{name.upper()}")
    return text


def reject_constant(name):
    raise ValueError(name)  # NaN and Infinity are not valid JSON


def parse_json(text):
    return json.loads(text, parse_constant=reject_constant)


def value_from_query():
    """JSON when it parses (5, true, {"a":1}), otherwise a plain string."""
    text = request.args.get("value")
    if text is None:
        raise ApiError("MISSING_VALUE")
    try:
        return parse_json(text)
    except ValueError:
        return text


def value_from_body():
    """JSON for application/json requests, otherwise the body as a string."""
    try:
        text = request.get_data().decode("utf-8")
    except UnicodeDecodeError:
        raise ApiError("BODY_NOT_UTF8")
    if not text:
        raise ApiError("MISSING_VALUE")
    if not request.is_json:
        return text
    try:
        return parse_json(text)
    except ValueError:
        raise ApiError("INVALID_JSON")


def public_key(title):
    """Undo the "I" that PocketDB appends to keys such as "user1"."""
    if title.endswith("I") and Record.key_of(title[:-1]) == title:
        return title[:-1]
    return title


async def set_value(access_token, key, value):
    db = PocketDB(access_token) if access_token else await PocketDB.create()
    await db.set(key, value)
    return db.access_token


@app.route("/api/set", methods=["GET", "POST"])
def set_endpoint():
    # Validate first, so a bad request never creates an empty database.
    key = required("key")
    value = value_from_body() if request.method == "POST" else value_from_query()
    token = asyncio.run(set_value(request.args.get("access_token"), key, value))
    return success(token, key=key, value=value)


async def get_value(access_token, key):
    db = await PocketDB.open(access_token)
    return await db.get(key, fallback_value=MISSING)


@app.get("/api/get")
def get_endpoint():
    token = required("access_token")
    key = required("key")
    value = asyncio.run(get_value(token, key))
    if value is MISSING:  # never set, or deleted (null)
        raise ApiError("KEY_NOT_FOUND", 404)
    return success(token, key=key, value=value)


@app.get("/api/enum")
def enum_endpoint():
    token = required("access_token")
    db = asyncio.run(PocketDB.open(token))  # open() runs records_update()
    records = [
        {"id": r.id, "key": public_key(r.key), "date": r.date, "version": r.version}
        for r in db.records
    ]
    return success(token, records=records)


@app.route("/api/")
def main_endpoint():
    raise ApiError("No action. View https://github.com/0xdelv/pocketdatabase for more information.")


@app.errorhandler(Exception)
def handle_error(err):
    if isinstance(err, ApiError):
        return failure(str(err), err.status)
    if isinstance(err, HTTPException):  # unknown route, wrong method, body too big
        return failure(err.name.upper().replace(" ", "_"), err.code)
    if isinstance(err, OSError):  # network failure reaching Telegraph
        app.logger.warning("Telegraph unreachable: %s", err)
        return failure("UPSTREAM_UNREACHABLE", 502)
    if isinstance(err, RuntimeError):  # error reported by Telegraph
        message = str(err)
        return failure(message, 429 if message.startswith("FLOOD_WAIT") else 400)
    app.logger.exception("Unhandled error")
    return failure("INTERNAL_ERROR", 500)