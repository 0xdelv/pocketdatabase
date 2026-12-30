/**
 * Pocket Database (Javascript SDK)
 * by Delve Delos Santos Jr.
 * 12-30-2026 | under MIT license
 * https://github.com/0xdelv/pocketdatabase
 */

(function () {
const __name__ = "PocketDB";
const __version__ = "1.0.0";

const __this__ = typeof window !== "undefined" ? window
    : (typeof globalThis !== "undefined" ? globalThis : this);
(function (global, factory) {
    if(typeof module === "object" && typeof module.exports === "object") {
        // For Node.js or CommonJS
        module.exports = factory();
    } else if(typeof define === "function" && define.amd) {
        // For AMD (Asynchronous Module Definition) like RequireJS
        define(factory);
    } else {
        // For browser global environment
        global[__name__] = factory();
    }
}(__this__, function() {


/**
 * Data Cantor Compression. v1.0.0
 * Imported in hardcode for web support.
 */
let CantorCompr =
(function() {
    const BASE = 0x3400;  // start of the CJK block; U+3400..U+9FFF is fully assigned
    const ASCII = 96;     // char codes 32..127 become values 0..95
    const SLOTS = 21;     // values 96..116 are used by the lookup
    const PAD = 117;      // fills the last pair of an odd-length run
    const MAX = 117;      // largest value that pairs safely
    
    // Cantor pairing: two values (0..117) <-> one character (U+3400..U+9FDC).
    function pair(a, b) {
        return String.fromCharCode(BASE + (a + b) * (a + b + 1) / 2 + b);
    }
    
    function fail(reason) {
        throw new Error("MALFORMED_DATA: " + reason);
    }
    
    // FNV-1a. Catches accidental damage, not deliberate tampering.
    function checksum(text) {
        let hash = 0x811c9dc5;
        for(let i = 0; i < text.length; i++)
            hash = Math.imul(hash ^ text.charCodeAt(i), 0x01000193);
        return hash >>> 0;
    }
    
    function unpair(char) {
        const z = char.charCodeAt(0) - BASE;
        if(!(z >= 0)) fail("character out of range");
        const w = Math.floor((Math.sqrt(8 * z + 1) - 1) / 2);
        const b = z - w * (w + 1) / 2;
        if(b > MAX || w - b > MAX) fail("character out of range");
        return [w - b, b];
    }
    
    // Stored as-is: CJK ideographs and Chinese punctuation.
    const LITERAL = /^[\u3001-\u303f\u3400-\u9fff\uff01-\uff60\u{20000}-\u{3ffff}]$/u;
    
    /**
     * data -> "#=<checksum>,<key>=<charcode>,...,@=<markers>;<compressed>"
     * Each marker is pair(gap, length): skip "gap" paired characters,
     * then the next "length" characters are stored as-is.
     * data must be JSON-serializable.
     */
    function compress(data) {
        const json = JSON.stringify(data === undefined ? null : data);
        const chars = Array.from(json); // splits by code point, so emojis stay whole
        
        // Count the non-ASCII characters.
        const counts = new Map();
        for(const c of chars) {
            const code = c.codePointAt(0);
            if(code > 127 && !LITERAL.test(c)) counts.set(code, (counts.get(code) || 0) + 1);
        }
        
        // Give a slot only to characters where a lookup entry is shorter than escaping.
        const saving = ([code, n]) =>
            n * ((code > 0xFFFF ? 12 : 6) / 2 - 0.5) - (String(code).length + 4);
        const picked = [...counts]
            .filter(e => saving(e) > 0)
            .sort((a, b) => saving(b) - saving(a))
            .slice(0, SLOTS)
            .map(([code]) => code);
        const slots = new Map(picked.map((code, i) => [code, i]));
        
        let out = "", values = [], literal = "";
        let markers = "", gap = 0; // gap: paired chars since the last as-is run
        
        const pack = () => {
            if(values.length % 2) values.push(PAD);
            for(let i = 0; i < values.length; i += 2) out += pair(values[i], values[i + 1]);
            gap += values.length / 2;
            values = [];
        };
        
        // Writes the current as-is run and its marker. Big numbers take several markers.
        const flush = () => {
            if(!literal) return;
            let g = gap, n = literal.length;
            for(; g > MAX; g -= MAX) markers += pair(MAX, 0);
            for(; n > MAX; n -= MAX, g = 0) markers += pair(g, MAX);
            markers += pair(g, n);
            out += literal;
            literal = "";
            gap = 0;
        };
        
        for(const c of chars) {
            if(LITERAL.test(c)) {
                if(!literal) pack();
                literal += c;
                continue;
            }
            flush();
            
            const code = c.codePointAt(0);
            if(code <= 127) values.push(code - 32);
            else if(slots.has(code)) values.push(ASCII + slots.get(code));
            else {
                for(let i = 0; i < c.length; i++) {
                    const esc = "\\u" + c.charCodeAt(i).toString(16).padStart(4, "0");
                    for(const e of esc) values.push(e.charCodeAt(0) - 32);
                }
            }
        }
        flush();
        pack();
        
        const lookup = picked.map((code, i) => i + "=" + code);
        if(markers) lookup.push("@=" + markers);
        const body = lookup.join(",") + ";" + out;
        return "#=" + checksum(body) + (lookup.length ? "," : "") + body;
    }
    
    function decompress(raw) {
        if(typeof raw !== "string") fail("not a string");
        
        const header = /^#=(\d{1,10})(?:,|(?=;))/.exec(raw);
        if(!header) fail("missing checksum");
        const body = raw.slice(header[0].length);
        if(String(checksum(body)) !== header[1]) fail("checksum mismatch");
        
        const split = body.indexOf(";");
        if(split < 0) fail("missing ';'");
        
        const lookup = new Map();
        let markers = "";
        for(const entry of split ? body.slice(0, split).split(",") : []) {
            if(entry.startsWith("@=") && entry.length > 2 && !markers) {
                markers = entry.slice(2);
                continue;
            }
            const match = /^(\d{1,2})=(\d{3,7})$/.exec(entry);
            if(!match) fail("bad lookup entry");
            const slot = Number(match[1]), code = Number(match[2]);
            if(slot >= SLOTS || lookup.has(slot) || code < 128 || code > 0x10FFFF)
                fail("bad lookup entry");
            lookup.set(slot, code);
        }
        
        const toChar = v => {
            if(v < ASCII) return String.fromCharCode(v + 32);
            if(!lookup.has(v - ASCII)) fail("unknown lookup slot");
            return String.fromCodePoint(lookup.get(v - ASCII));
        };
        
        const data = body.slice(split + 1);
        let json = "", run = "", pos = 0;
        
        const unpack = packed => {
            for(const char of packed) {
                const [a, b] = unpair(char);
                json += toChar(a); // PAD is not valid here, so toChar rejects it
                if(b !== PAD) json += toChar(b);
            }
        };
        
        // Checked as a whole, because a long run may be split inside a surrogate pair.
        const endRun = () => {
            if(!Array.from(run).every(c => LITERAL.test(c))) fail("bad as-is run");
            json += run;
            run = "";
        };
        
        for(const marker of markers) {
            const [skip, length] = unpair(marker);
            if(pos + skip + length > data.length) fail("marker past the end");
            if(skip) {
                endRun();
                unpack(data.slice(pos, pos + skip));
                pos += skip;
            }
            run += data.slice(pos, pos + length);
            pos += length;
        }
        endRun();
        unpack(data.slice(pos));
        
        try {
            return JSON.parse(json);
        } catch {
            fail("invalid JSON");
        }
    }
    
    return { compress, decompress }
})();

async function fetchAPI(endpoint, payload) {
    const req = await fetch("https://api.telegra.ph/" + endpoint, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(payload)
    });
    const res = await req.json();
    if(!res.ok) throw new Error(res.error);
    return res.result;
}

function randomChars() {
    return new Array(12).fill(0)
        .map(_ => Math.floor(Math.random() * 36).toString(36))
        .join("");
}

/**
 * Get the latest version of a data.
 */
function getLatestRecord(records, key) {
    const title = Record.key(key);
    return records.find(item => item.key == title);
}

class Record {
    /**
     * Prevents recognizing user-input segments as an id-segment (i.e. month, day, version)
     * by making the last segment non-numeric.
     */
    static key(u_key) {
        if(isNaN(Number(u_key.slice(-1)))) return u_key;
        return u_key + "I";
    }
    
    static compress(data) {
        return CantorCompr.compress(data === undefined ? null : data);
    }
    
    static decompress(raw) {
        return CantorCompr.decompress(Array.isArray(raw) ? raw.join("") : raw);
    }
    
    constructor(data) {
        this.id = data.path;
        this.key = data.title;
        this.value = data.content;
        
        /**
         * Telegraph auto generates the id/path and disallow its mutation.
         * It generates the following format:
         * 1. <key>-<month>-<day>
         * 2. <key>-<month>-<day>-<version>
         */
        const idsegm = data.path.split("-").slice(-3);
        const [mon, day, ver] = idsegm;
        if(isNaN(Number(mon))) {
            this.date = [day, ver].join("-");
            this.version = 1;
        } else {
            this.date = [mon, day].join("-");
            this.version = Number(ver);
        }
    }
}

class PocketDB {
    /**
     * Establish a database connection.
     * 
     * @param {string} access_token
     */
    static async open(access_token) {
        const db = new PocketDB();
        db.access_token = access_token;
        await db.recordsUpdate();
        return db;
    }
    
    /**
     * Creates a new database and establish a connection.
     */
    static async create() {
        const name = "pdb-" + randomChars();
        const req = await fetchAPI("createAccount", {
            short_name: name,
            author_name: name
        });
        
        const db = new PocketDB();
        db.access_token = req.access_token;
        db.records = [];
        return db;
    }
    
    /**
     * Post new data.
     * 
     * @param {string} key
     * @param {*} value
     */
    async post(key, value) {
        const req = await fetchAPI("createPage", {
            access_token: this.access_token,
            title: Record.key(key),
            content: [Record.compress(value)],
            return_content: true
        });
        
        this.records.unshift(new Record(req));
    }
    
    /**
     * Update an existing data.
     * 
     * @param {string} key
     * @param {string} value
     * @param {Object} opts
     * @param {string} opts.target_id - Update a specific data.
     * @param {string} opts.target_key - Updates a specific data.
     */
    async update(key, value, opts={}) {
        const has_target = opts.target_id != undefined && opts.target_key != undefined;
        let e_rec;
        if(!has_target) {
            e_rec = getLatestRecord(this.records, key);
            // If missing, attempt to update the records.
            if(!e_rec) {
                await this.recordsUpdate();
                e_rec = getLatestRecord(this.records, key);
            }
            if(!e_rec && opts.target_id == undefined) throw new Error("PAGE_NOT_FOUND");
        }
        
        const path = opts.target_id ?? e_rec.id;
        const title = opts.target_key ?? e_rec?.key ?? Record.key(key);
        
        const req = await fetchAPI("editPage", {
            access_token: this.access_token,
            path, title,
            content: [Record.compress(value)],
            return_content: true
        });
        
        this.records = this.records.map(item => {
            if(item.id == path) item.value = req.content;
            return item;
        });
    }
    
    /**
     * Fetch a data.
     * 
     * @param {string} key
     * @param {Object} opts
     * @param {number} opts.target_version - Fetch a specific version of data.
     * @param {*} opts.fallback_value - Returned when the data does not exist.
     * @param {boolean} opts.from_cache - Fetch the cached data when available.
     */
    async get(key, opts={}) {
        const e_rec = opts.target_version != undefined
            ? this.records.find(item => item.key == Record.key(key)
                && item.version == opts.target_version)
            : getLatestRecord(this.records, key);
        if(!e_rec) return opts.fallback_value;
        
        let content = e_rec.value;
        if(!opts.from_cache || content == undefined) {
            const req = await fetchAPI("getPage", {
                access_token: this.access_token,
                path: e_rec.id,
                return_content: true
            });
            content = req.content;
            e_rec.value = content;
        }
        
        const data = Record.decompress(content);
        return data === null && opts.fallback_value !== undefined
            ? opts.fallback_value
            : data;
    }
    
    async set(key, value, opts) {
        try {
            await this.update(key, value, opts);
        } catch(err) {
            if(err.message != "PAGE_NOT_FOUND") throw err;
            await this.post(key, value);
        }
    }
    
    /**
     * Nulls out a data.
     * 
     * @param {string} key
     */
    async delete(key) {
        try {
            await this.update(key, null);
        } catch(err) {
            if(err.message != "PAGE_NOT_FOUND") throw err;
        }
    }
    
    /**
     * Nulls out all the data.
     */
    async clear() {
        await this.recordsUpdate();
        for(const item of this.records) {
            await this.update(item.key, null, {
                target_id: item.id,
                target_key: item.key
            });
        }
    }
    
    /**
     * Syncs the local list of records.
     * Regular updates are needed to keep in sync with new data updates
     * and prevent using outdated values when getting a cached data.
     * 
     * @param {Object} opts
     * @param {number} opts.iterate - Iterate the records by adjusting the offset (limited to 200)
     */
    async recordsUpdate(opts={}) {
        const max_batches = opts.iterate || Infinity;
        const pages = [];
        for(let i = 0; i < max_batches; i++) {
            const res = await fetchAPI("getPageList", {
                access_token: this.access_token,
                offset: i * 200,
                limit: 200
            });
            pages.push(...res.pages);
            if(res.pages.length == 0 || pages.length >= res.total_count) break;
        }
        this.records = pages.map(y => new Record(y));
    }
    
    /**
     * Null out all the outdated versions of a version-conflicting data.
     */
    async recordsPurgeOutdated() {
        const seen = new Set();
        const outdated = this.records.filter(item => {
            if(seen.has(item.key)) return true;
            seen.add(item.key);
            return false;
        });
        
        for(const out of outdated) {
            await this.update(out.key, null, {
                target_key: out.key,
                target_id: out.id
            });
        }
    }
    
    /**
     * Tidy up the cached list of records by filtering out
     * inexisting or nulled-out data.
     */
    async recordsTidy() {
        const seen = new Set();
        const n_records = [];
        for(const item of this.records) {
            if(seen.has(item.key)) continue;
            seen.add(item.key);
            
            if(item.value == undefined) {
                const req = await fetchAPI("getPage", {
                    access_token: this.access_token,
                    path: item.id,
                    return_content: true
                });
                item.value = req.content;
            }
            if(Record.decompress(item.value) !== null) n_records.push(item);
        }
        this.records = n_records;
    }
}

return PocketDB;

}));
})();