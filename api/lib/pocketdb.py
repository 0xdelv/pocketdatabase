"""
Pocket Database (Python SDK)
by Delve Delos Santos Jr.
12-30-2026 | under MIT license
https://github.com/0xdelv/pocketdatabase

Requires Python 3.9+. No third-party packages.
"""

import asyncio
import json
import secrets
import string
import urllib.request

# Import fix
from . import cantor_compr

__version__ = "1.0.0"
__all__ = ["PocketDB", "Record"]

API_URL = "https://api.telegra.ph/"
PAGE_LIMIT = 200


def _request(endpoint, payload):
    req = urllib.request.Request(
        API_URL + endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as res:
        return json.load(res)


async def fetch_api(endpoint, payload):
    res = await asyncio.to_thread(_request, endpoint, payload)
    if not res["ok"]:
        raise RuntimeError(res["error"])
    return res["result"]


def random_chars():
    alphabet = string.digits + string.ascii_lowercase
    return "".join(secrets.choice(alphabet) for _ in range(12))


def get_latest_record(records, key):
    """Get the latest version of a data."""
    title = Record.key_of(key)
    return next((item for item in records if item.key == title), None)


def _is_number(segment):
    return segment.isascii() and segment.isdigit()


class Record:
    @staticmethod
    def key_of(u_key):
        """
        Prevents recognizing user-input segments as an id-segment (i.e. month,
        day, version) by making the last segment non-numeric.
        """
        last = u_key[-1:]
        # Like the JS version, empty and whitespace endings count as numeric.
        if last == "" or last.isspace() or _is_number(last):
            return u_key + "I"
        return u_key

    @staticmethod
    def compress(data):
        return cantor_compr.compress(data)

    @staticmethod
    def decompress(raw):
        return cantor_compr.decompress("".join(raw) if isinstance(raw, list) else raw)

    def __init__(self, data):
        self.id = data["path"]
        self.key = data["title"]
        self.value = data.get("content")

        # Telegraph auto generates the id/path and disallows its mutation.
        # It generates the following format:
        #   1. <key>-<month>-<day>
        #   2. <key>-<month>-<day>-<version>
        mon, day, ver = self.id.split("-")[-3:]
        if not _is_number(mon):
            self.date = f"{day}-{ver}"
            self.version = 1
        else:
            self.date = f"{mon}-{day}"
            self.version = int(ver)


class PocketDB:
    def __init__(self, access_token=None):
        self.access_token = access_token
        self.records = []

    @classmethod
    async def open(cls, access_token):
        """Establish a database connection."""
        db = cls(access_token)
        await db.records_update()
        return db

    @classmethod
    async def create(cls):
        """Creates a new database and establish a connection."""
        name = "pdb-" + random_chars()
        req = await fetch_api("createAccount", {
            "short_name": name,
            "author_name": name,
        })
        return cls(req["access_token"])

    async def post(self, key, value):
        """Post new data."""
        req = await fetch_api("createPage", {
            "access_token": self.access_token,
            "title": Record.key_of(key),
            "content": [Record.compress(value)],
            "return_content": True,
        })
        self.records.insert(0, Record(req))

    async def update(self, key, value, *, target_id=None, target_key=None):
        """
        Update an existing data.

        target_id  -- update a specific data.
        target_key -- title to use for that data.

        Raises LookupError("PAGE_NOT_FOUND") if there is nothing to update.
        """
        has_target = target_id is not None and target_key is not None
        e_rec = None
        if not has_target:
            e_rec = get_latest_record(self.records, key)
            # If missing, attempt to update the records.
            if not e_rec:
                await self.records_update()
                e_rec = get_latest_record(self.records, key)
            if not e_rec and target_id is None:
                raise LookupError("PAGE_NOT_FOUND")

        path = target_id if target_id is not None else e_rec.id
        if target_key is not None:
            title = target_key
        else:
            title = e_rec.key if e_rec else Record.key_of(key)

        req = await fetch_api("editPage", {
            "access_token": self.access_token,
            "path": path,
            "title": title,
            "content": [Record.compress(value)],
            "return_content": True,
        })

        for item in self.records:
            if item.id == path:
                item.value = req["content"]

    async def _fetch_content(self, record):
        req = await fetch_api("getPage", {
            "access_token": self.access_token,
            "path": record.id,
            "return_content": True,
        })
        record.value = req["content"]
        return record.value

    async def get(self, key, *, target_version=None, fallback_value=None, from_cache=False):
        """
        Fetch a data.

        target_version -- fetch a specific version of data.
        fallback_value -- returned when the data does not exist.
        from_cache     -- fetch the cached data when available.
        """
        if target_version is not None:
            title = Record.key_of(key)
            e_rec = next((item for item in self.records
                          if item.key == title and item.version == target_version), None)
        else:
            e_rec = get_latest_record(self.records, key)
        if not e_rec:
            return fallback_value

        content = e_rec.value
        if not from_cache or content is None:
            content = await self._fetch_content(e_rec)

        data = Record.decompress(content)
        return fallback_value if data is None else data

    async def set(self, key, value, **opts):
        """Update a data, or post it if it does not exist."""
        try:
            await self.update(key, value, **opts)
        except LookupError as err:
            if str(err) != "PAGE_NOT_FOUND":
                raise
            await self.post(key, value)

    async def delete(self, key):
        """Nulls out a data."""
        try:
            await self.update(key, None)
        except LookupError as err:
            if str(err) != "PAGE_NOT_FOUND":
                raise

    async def clear(self):
        """Nulls out all the data."""
        await self.records_update()
        for item in self.records:
            await self.update(item.key, None, target_id=item.id, target_key=item.key)

    async def records_update(self, *, iterate=None):
        """
        Syncs the local list of records.
        Regular updates are needed to keep in sync with new data updates
        and prevent using outdated values when getting a cached data.

        iterate -- maximum number of batches of 200 records to fetch.
        """
        pages = []
        batch = 0
        while not iterate or batch < iterate:
            res = await fetch_api("getPageList", {
                "access_token": self.access_token,
                "offset": batch * PAGE_LIMIT,
                "limit": PAGE_LIMIT,
            })
            pages.extend(res["pages"])
            if not res["pages"] or len(pages) >= res["total_count"]:
                break
            batch += 1
        self.records = [Record(page) for page in pages]

    async def records_purge_outdated(self):
        """Null out all the outdated versions of a version-conflicting data."""
        seen = set()
        outdated = []
        for item in self.records:
            if item.key in seen:
                outdated.append(item)
            seen.add(item.key)

        for out in outdated:
            await self.update(out.key, None, target_key=out.key, target_id=out.id)

    async def records_tidy(self):
        """
        Tidy up the cached list of records by filtering out
        inexisting or nulled-out data.
        """
        seen = set()
        tidied = []
        for item in self.records:
            if item.key in seen:
                continue
            seen.add(item.key)

            if item.value is None:
                await self._fetch_content(item)
            if Record.decompress(item.value) is not None:
                tidied.append(item)
        self.records = tidied