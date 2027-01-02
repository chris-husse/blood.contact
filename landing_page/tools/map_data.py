"""features.toml as the table of the feature map, and how many features are what. facts.py calls it."""
import collections
import re
import sys
import tomllib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sections import SiteError  # noqa: E402

GROUPS = [
    ("type", "types", "what a parameter, a result or a field can be."), ("std", "types of std", "options, maps, paths and the rest of the standard library."),
    ("generics", "generics", "any type of Blood can go where Rust has a T."), ("closure", "closures", "Rust can call Blood, during a call or long after it."),
    ("trait", "traits", "what a type gets because it implements something."), ("fn", "functions", "plain, const and async."),
    ("method", "methods", "self by value, by reference, and behind a pointer."), ("lifetime", "lifetimes", "a borrow of Rust is a view in Blood."),
    ("impl", "impl trait", "as a parameter and as a result."), ("dyn", "dyn trait", "objects behind a table of functions."),
    ("async", "async", "runtimes, streams and futures."), ("result", "errors", "Result<T, E> is T fails { E }."),
    ("serde", "serde", "structs of Blood in the formats of Rust."), ("operator", "operators", "signs that are methods in Rust."),
    ("alias", "aliases and bounds", "a pub type names what crosses."), ("module", "modules, consts, statics", "the items around the functions."),
    ("macro", "macros", "what is left of them after they expand."), ("panic", "panics", "what happens when Rust gives up."),
    ("thread", "threads", "Send and Sync hold in Blood."), ("crate", "crates", "how a crate is built."), ("target", "targets", "where it has run."),
]
JOIN = {"impl_arg": "impl", "impl_result": "impl", "where": "alias", "const": "module", "static": "module"}
# Notes are written for whoever works on the bridge. A sentence about its files, functions or tests says nothing here.
INSIDE = re.compile(r"\.(md|toml|rs|blood)\b|\bby_hand\b|\b[Gg]aps?\b|\bbug \d|\b[Nn]o arm|\barm\b|\b[a-z_]+\(\)|[A-Z]+_[A-Z_]+|HOLDS|STAYS|COPIED|\b[Nn]o test|\btests?\b|\bRead from code\b|\bseen in the view\b|\bits rows\b|\b[Ss]tream\b.*\bcross|\bno kinds?\b|\bthe table\b|\btable of\b|\bThe owner\b|\bconformance\b|e2e|^As `?[a-z_.]+`?\.$|^See |\bskipped\b|\brenderer\b|^The mark\b.*\bgrammar|nobody has tried|docs/|\bhere needs\b|\bwas not looked at|not looked at|\b[Dd]river\b|\b[Ww]rapper\b|[Mm]arks? (?:takes?|names?|looks?|would)\b|\bNeither mark|\bpicked by\b|^Refused by marks|^It is not even\b|Leave it out|Code for|No code")

# Words of the Rust that was written by hand for a crate before crates were imported. The page knows imports only.
BY_HAND = re.compile(r"blood::|\b[Bb]ridges?\b|\b[Mm]ark(?:s|ed)?\b|\b[Ee]xpose[sd]?\b|\bvisible\b|\b(?:with|traits|methods) = \[|keeps_any|tells_types")
# Features that have such words in features.toml, and are more than that.
NAMED = {
    "generics.bound.any.kept": "Box<dyn Any> with a T", "macro.inside": "macro_rules! that makes items", "panic.in_rust": "panic!() in a function",
    "trait.listed": "any other trait: impl Read for X", "trait.whole": "pub trait Shape",
}


def note(text):
    parts = [p for p in re.split(r"(?<=[.;])\s+(?=[A-Z`])", text) if not INSIDE.search(p) and not BY_HAND.search(p)]
    out = " ".join(parts).strip()
    return out[:1].upper() + out[1:] + ("" if not out or out[-1] in ".!?" else ".") if out else ""


def made(features: Path) -> tuple[str, dict[str, int]]:
    """The source in Blood, and the numbers by the names that the tabs of the map have. `all` is without what is left out."""
    try:
        data = tomllib.loads(features.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise SiteError(f"{features.name}: {getattr(error, 'strerror', None) or error}") from None
    rows = collections.defaultdict(list)

    def walk(path, item):
        if "rust" in item:
            top = path.split(".")[0]
            group = "std" if path.startswith("type.std.") else JOIN.get(top, top)
            status = item.get("status") or ("out" if "out" in item else "head")
            text = note(item.get("why") or item.get("out") or "")
            # A crate is imported, and nobody writes Rust for it: what needs more than that is not there yet, and what is about that is no feature.
            if status == "yes" and (item.get("needs") or item.get("import")):
                status, text = "no", ""
            rust = NAMED.get(path, item["rust"])
            if not BY_HAND.search(rust):
                rows[group].append((path, {"yes": "y", "no": "n", "never": "x", "unknown": "u", "out": "o", "head": "h"}[status], rust, text, ", ".join(item.get("crates", [])), "1" if "part_of" in item else "0"))
        for key, value in item.items():
            if isinstance(value, dict): walk(path + "." + key if path else key, value)

    walk("", data)
    if other := set(rows) ^ {group[0] for group in GROUPS}:
        raise SiteError(f"{features.name}: {', '.join(sorted(other))}: each group of features has a title in GROUPS of landing_page/tools/map_data.py, and each title has features")
    lines = []
    for key, title, says in GROUPS:
        lines.append("¶".join(["g", key, title, says]))
        lines += ["¶".join(r) for r in rows[key]]
    text = "¦".join(lines)
    if "¨" in text or "\n" in text:
        raise SiteError(f"{features.name}: the feature map cannot show a `¨` or a line break, as its table uses them")
    n = collections.Counter(r[1] for g in rows.values() for r in g)
    numbers = {"all": n["y"] + n["n"] + n["x"] + n["u"], "works": n["y"], "not yet": n["n"], "never": n["x"], "not tried": n["u"], "left out": n["o"]}
    return ('/// Every feature of Rust and what Blood can do with it: made from features.toml by tools/map_data.py, on each build.\nnamespace bl_app\n\n'
            'priv const MAP_DATA: str = r"%s"\npub const MAP_WORKS: u32 = %du32\npub const MAP_ALL: u32 = %du32\n' % (text.replace('"', "¨"), numbers["works"], numbers["all"])), numbers
