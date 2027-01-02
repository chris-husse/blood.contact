"""The lock of the references: each piece of code that the site shows was read by somebody together with the text beside it.

    python3 -I landing_page/tools/lock.py check                       build.sh and `just check`: stops if anything is open
    just site-review                                                  shows all that is open, and the command to accept it
    just site-accept '<reference>' "<why the text fits the code>"     writes one entry of references.lock
    just site-drop '<reference>'                                      takes out an entry that nothing uses any more

The text that stands with a reference is marked in the site's source, in each file that uses it. One text can stand with more than one
reference, and a reference can have more than one text:

    // beside: examples/borrowing/src/main.blood#call
    v.text("the view borrows x without copying its five bytes.")
    // beside: end

The code and the text that were accepted are in the entry, so what has changed can be shown in any clone. An entry is open again when either
is another one than the page has now. The code is compared as it is shown, without its markers, and the text with all white space made equal.

It also looks for code that comes onto the page without a reference: in the site's sources, in its CSS, and in the files that are copied as they
are. What may do so is in ALLOWED and COPIED, with the reason. For typed text this is a guess by what code looks like (READS). It catches what
somebody types without a thought, and not everything: the rule is that no code is typed at all.
"""
import difflib
import hashlib
import json
import re
import shlex
import sys
import tomllib
from collections.abc import Iterator
from dataclasses import asdict, dataclass, replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from colour import tokens  # noqa: E402
from facts import NOT_YET, not_yet_lines  # noqa: E402
from sections import SiteError  # noqa: E402
from site_data import FUNCTIONS, Shown, read, site_files  # noqa: E402

LOCK = "landing_page/references.lock"
HEAD = """# Each piece of code that the website shows, the text beside it, and why the text fits. `just site-accept` writes one entry, after somebody
# has read both, and `just site-drop` takes one out that nothing uses. The build stops when the page has another code or text than this.
"""
PLACE = "<why the text fits the code>"


@dataclass(frozen=True)
class Allowed:
    """Pieces of one file that may put something like code onto the page. White space and comments in them do not matter."""
    file: str
    reason: str
    texts: tuple[str, ...]
    # Constants that the pieces name, each with the hash of its literal: another value needs somebody to look at it again.
    values: tuple[tuple[str, str], ...] = ()


ALLOWED = (
    # For good.
    Allowed("landing_page/app/code.blood", "the two functions that draw code: what they get is cut out of a tested file by site_data.py", (
        r'v.raw_html(web.SafeHtml.raw_trusted(code_data_rows(at, parts)))',
        r'v.raw_html(web.SafeHtml.raw_trusted(code_data_part(at, part)))',
    )),
    Allowed("landing_page/app/code.blood", "the function that draws the words of a reference in a list: they come from a tested file too", (
        r'v.code { v => v.class(class); v.text(code_data_word(at, part)) }',
    )),
    Allowed("landing_page/app/ex_borrowing.blood", "the panels for code: all that is in them comes from references", (
        r"""v.div { v =>
    v.class("home-source")
    if p < 0.08 { v.attr("data-lit", "x") } else if p > 0.92 { v.attr("data-lit", "y") }
    v.style_attr("--ink:translate3d(${borrow_fmt(tx, 2u64)}ch,${borrow_fmt(ty, 2u64)}em,0) scaleY(${borrow_fmt(sy, 3u64)})")
    code_rows("examples/borrowing/bridge/src/lib.rs#longer", "result returns x y", mut v)
}""",
        r"""v.div { v =>
    v.class("rust-example")
    v.style_attr("--arguments:${ink}")
    if p < 0.5 { code_rows("examples/borrowing/src/main.blood#call", "arguments", mut v) }
    else { code_rows("examples/borrowing/src/main.blood#call-swapped", "arguments", mut v) }
}""",
        r"""v.div { v =>
    v.class("home-source")
    v.style_attr("--arguments:${ink}")
    if p < 0.5 { code_rows("examples/borrowing/refused/src/move_too_soon.blood#refused", "arguments mark", mut v) }
    else { code_rows("examples/borrowing/refused/src/move_too_soon_swapped.blood#refused", "arguments mark", mut v) }
}""",
    )),
    Allowed("landing_page/app/ex_derives.blood", "the panel for code: all that is in it comes from a reference", (
        r"""v.div { v =>
    v.class("home-source")
    code_rows("examples/serde/src/main.blood#observation", "mark", mut v)
}""",
    )),
    Allowed("landing_page/app/ex_derives.blood", "the name of one crate, in a sentence", (
        r'v.code { v => v.text("serde_json") }',
    )),
    Allowed("landing_page/app/ex_live.blood", "the name of one crate, in a sentence", (
        r'v.code { v => v.text("regex") }',
    )),
    Allowed("landing_page/app/ex_live.blood", "what the crate regex itself says about a wrong pattern, while the page runs: nobody has typed it", (
        r'v.pre { v => v.class("live-error"); v.text(s.answer[6..].clone()) }',
    )),
    Allowed("landing_page/app/ex_map.blood", "the feature map: its names and notes are those of features.toml, which the gates check, and not of the site", (
        r'if code { v.code { v => v.text(part.clone()) } }',
        r'v.code { v => v.class("rust"); v.text(r.rust.clone()) }',
    )),
    Allowed("landing_page/builder/main.blood", "a picture: the filters that make the edges of the ink rough", (
        r'v.raw_html(web.SafeHtml.raw_trusted(SITE_INK_SVG.clone()))',
    ), (("SITE_INK_SVG", "5f5562af9627b3f67cb2f9d632ac5c7be1d2a79eddb00d025a804a1f7e94c30a"),)),
    Allowed("landing_page/builder/main.blood", "a picture: the name of the site with its drop", (
        r'v.raw_html(web.SafeHtml.raw_trusted(MAP_LOCKUP.clone()))',
    ), (("MAP_LOCKUP", "c4ec23f5c0439017cf944a0c8ad1811f3fc2a5a7162b65594582b8d384b2a84d"),)),
    Allowed("landing_page/builder/main.blood", "the footer: whose work this is, with links, and a script of one line that sees whether there is WebGL", (
        r'v.raw_html(web.SafeHtml.raw_trusted(SITE_FOOTER_HTML.clone()))',
    ), (("SITE_FOOTER_HTML", "9ee8bfad66dc0125d94e2a9c5b4736363d04644bf78f12f2fd6f462385852c51"),)),
    Allowed("landing_page/builder/main.blood", "the names of two files, as tabs that need no script", (
        r'v.raw_html(web.SafeHtml.raw_trusted(FILE_TABS.clone()))',
    ), (("FILE_TABS", "54b4846b8ea0c65b350295be94e68e09a83577a4bcb3ff8123ce9f4806b046f1"),)),
    Allowed("landing_page/builder/main.blood", "the panels for code of a crate that is imported: all that is in them comes from references", (
        r'v.div { v => v.class("home-source"); bl_app.code_rows("examples/crates/package.blood#named", "", mut v) }',
        r'v.div { v => v.class("home-source"); bl_app.code_rows("examples/crates/src/main.blood#used", "", mut v) }',
    )),
    Allowed("landing_page/builder/main.blood", "the crates: facts.py takes their names from the suites that use them", (
        r'v.class("crates"); for name in bl_app.CRATES { v.li { v => v.text(name) } }',
    )),
)

# The files that the build copies to the site as they are, from the folders in COPIES, each with the reason. A picture can have code in it, so it has
# the sha256 of what somebody has looked at too. A font cannot, and its name is enough.
COPIES = ("public", "fonts")
COPIED = {
    "public/favicon.svg": ("a picture: the icon of the site", "f3c07d5f4c2eedd07aa36045e3a1398d02dee798e5f9ecff3469e44408f5ed15"),
    "public/footer-signature.svg": ("a picture: the writing at the end of the page, which the CSS uses as a mask", "853b2719cc83040c948e0169e8bf95c8d295d7c1cbb933bd8f7965d5c7f41411"),
    **dict.fromkeys(("fonts/anton.woff2", "fonts/ibm-plex-mono-400.woff2", "fonts/ibm-plex-mono-500.woff2", "fonts/openmono-bold-latin.woff2", "fonts/openmono-bold-rest.woff2",
                     "fonts/openmono-brand-500.woff2", "fonts/openmono-brand-700.woff2", "fonts/openmono-cond-500.woff2", "fonts/openmono-kinky-400.woff2",
                     "fonts/openmono-kinky-400i.woff2", "fonts/openmono-regular-latin.woff2", "fonts/openmono-regular-rest.woff2"), ("a font", None)),
    **dict.fromkeys(("fonts/OpenMono-OFL.txt", "fonts/anton-OFL.txt", "fonts/ibm-plex-mono-OFL.txt"), ("the licence of a font, which has to be beside it", None)),
}


@dataclass(frozen=True)
class Entry:
    reference: str
    used_in: list[str]
    code: str
    text: str
    why: str


@dataclass(frozen=True)
class Text:
    """What is between `beside: <reference>` and `beside: end`, and the line where it begins."""
    file: str
    first: int
    lines: tuple[str, ...]


# The text beside the code

def besides(file: str, text: str, used: set[str]) -> dict[str, list[Text]]:
    """The texts of each reference in a file of the site. `used`: the references that the file uses."""
    def wrong(line: int, what: str) -> SiteError:
        return SiteError(f"{file}:{line}: {what}")

    lines, found = text.split("\n"), {}
    begun: dict[str, int] = {}
    last = 0
    literals = _read_by_people(text)
    for kind, begin, end in tokens(text, "blood"):
        said = text[begin:end].rstrip()
        if kind != "comment" or not re.match(r"[/*!\s]*beside\s*:", said, re.I):
            continue
        number = text.count("\n", 0, begin) + 1
        marker = re.fullmatch(r"// beside: (\S+)", said)
        if not marker or lines[number - 1].strip() != said:
            raise wrong(number, "the text beside a piece of code begins with `// beside: <reference>` and ends with `// beside: end`, each on a line of its own")
        if marker[1] == "end":
            if not begun:
                raise wrong(number, "`// beside: end` ends nothing")
            if not any(last < line < number for line in literals):
                raise wrong(last, "between this and `// beside: end` there is no text that the page shows")
            for reference in begun:
                found.setdefault(reference, []).append(Text(file, last + 1, tuple(lines[last:number - 1])))
            begun = {}
            continue
        if begun and any(line.strip() for line in lines[last:number - 1]):
            raise wrong(number, f"the text that begins on line {min(begun.values())} has no `// beside: end` yet")
        if marker[1] not in used:
            raise wrong(number, f"this file does not use `{marker[1]}`. Take the comment away, or name the reference that it uses: {', '.join(sorted(used)) or 'there is none'}")
        begun[marker[1]] = last = number
    if begun:
        raise wrong(min(begun.values()), "this has no `// beside: end`")
    return found


# What is in these is not read by anybody.
UNSEEN = {"class", "id", "style_attr", "attr", "bool_attr", "data", "role", "type_attr", "href", "src", "key", "el", "svg_el", *FUNCTIONS}


def _read_by_people(text: str) -> set[int]:
    """The lines with a literal that has letters and is given to something that shows it."""
    lines, calls, before = set(), [], ""
    for kind, begin, end in tokens(text, "blood"):
        said = text[begin:end]
        if said == "(":
            calls.append(before)
        elif said == ")" and calls:
            calls.pop()
        elif kind == "string" and re.search(r"[^\W\d_]", said) and not (calls and calls[-1] in UNSEEN):
            lines.add(text.count("\n", 0, begin) + 1)
        before = said
    return lines


def hash_of(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def accepted_text(texts: list[Text]) -> str:
    """The texts as the entry keeps them."""
    return "\n\n".join("\n".join(_dedented(text.lines)) for text in texts)


def same_text(one: str, other: str) -> bool:
    return one.split() == other.split()


# The file

def entries(root: Path) -> dict[str, Entry]:
    path = root / LOCK
    if not path.is_file():
        return {}
    again = f"`git log -p {LOCK}` shows how it was"
    try:
        loaded = tomllib.loads(path.read_text(encoding="utf-8"))
        made = [Entry(**entry) for entry in loaded.pop("reference", [])]
    except (tomllib.TOMLDecodeError, UnicodeDecodeError, TypeError, KeyError, AttributeError) as error:
        raise SiteError(f"{LOCK}: this is not what `just site-accept` writes: {error}. {again}") from None
    for entry in made:
        if what := _unfit(entry.why) if isinstance(entry.why, str) else "it is no text":
            raise SiteError(f"{LOCK}: the reason of `{entry.reference}` is none: {what}. Read both and accept it again, or see how it was: {again}")
        fits = all(isinstance(value, str) for name, value in asdict(entry).items() if name != "used_in") and isinstance(entry.used_in, list) and all(isinstance(file, str) for file in entry.used_in)
        if not fits:
            raise SiteError(f"{LOCK}: the entry of `{entry.reference}` is not what `just site-accept` writes. {again}")
    names = [entry.reference for entry in made]
    if loaded or names != sorted(set(names)):
        raise SiteError(f"{LOCK}: it has each reference once, sorted, and nothing else. {again}")
    return {entry.reference: replace(entry, code=entry.code.removesuffix("\n"), text=entry.text.removesuffix("\n")) for entry in made}


def _unfit(why: str) -> str | None:
    """Why this is no reason."""
    if "<why" in why.lower():
        return f"`{PLACE}` stands for what you write"
    if len(why.split()) < 3 or not why.isprintable():
        return "it is one sentence on one line, which says why the text fits the code, so that a reader can check it"
    return None


def _toml(value: str) -> str:
    """A text over several lines, as it is where TOML can have it so."""
    if "'''" in value or re.search(r"[\x00-\x08\x0b-\x1f\x7f]", value):
        value = "\n".join(json.dumps(line, ensure_ascii=False)[1:-1].replace("\x7f", "\\u007f") for line in value.split("\n"))
        return f'"""\n{value}\n"""'
    return f"'''\n{value}\n'''"


def write(root: Path, made: dict[str, Entry]) -> None:
    out = [HEAD]
    for _, entry in sorted(made.items()):
        out.append("\n[[reference]]\n" + "".join(f"{name} = {_toml(value) if name in ('code', 'text') else json.dumps(value, ensure_ascii=False)}\n" for name, value in asdict(entry).items()))
    (root / LOCK).write_text("".join(out), encoding="utf-8")


# What is open

def _piece(what: str, now: str, before: str | None) -> list[str]:
    """The code or the text as a person reads it, with what has changed since it was accepted."""
    if before is None:
        return [f"    {what}:", *(f"        {line}".rstrip() for line in now.split("\n"))]
    both = before.split("\n"), now.split("\n")
    changes = list(difflib.unified_diff(*both, lineterm="", n=max(map(len, both))))[3:]
    return [f"    {what}, `-` as it was accepted, `+` as it is now:", *(f"      {line[0]} {line[1:]}".rstrip() for line in changes)]


def _open(root: Path, reference: str, one: Shown, texts: list[Text], entry: Entry | None) -> str | None:
    """What a person has to know to accept this, or None: it is accepted as it is."""
    files = sorted({file for file, _, _ in one.uses})
    now, code, text = accepted_text(texts), False, False
    if entry:
        code, text, moved = entry.code != one.code, not same_text(entry.text, now), entry.used_in != files
        if not (code or text or moved):
            return None
        reasons = [f"it is used in other files than when it was accepted, which were {', '.join(entry.used_in)}"] if moved else []
        if code and text and not moved:
            reasons = ["the code and the text beside it have changed since they were accepted"]
        elif code:
            reasons.insert(0, "the code has changed since it was accepted with the text beside it")
        elif text and not moved:
            reasons = ["the text beside it has changed since it was accepted with the code"]
        reason = ", and ".join(reasons)
    else:
        reason = "nobody has accepted it yet with the text beside it"
    out = [f"{reference}: {reason}.", "", *_piece("The code", one.code, entry.code if code else None)]
    if text:
        places = ", ".join(f"{file}:{','.join(str(one.first) for one in texts if one.file == file)}" for file in files)
        out += ["", *_piece(f"The text beside it, {places}", now, entry.text)]
    else:
        for one_text in texts:
            out += ["", *_piece(f"The text beside it, {one_text.file}:{one_text.first}", "\n".join(_dedented(one_text.lines)), None)]
    if entry:
        out += ["", f"    It was accepted because: {entry.why}"]
    out += ["", "    What to do: read the code and the text. If the text does not fit the code, correct it there. Then accept this one:",
            f"        just site-accept {shlex.quote(reference)} \"{PLACE}\""]
    return "\n".join(out)


def _dedented(lines: tuple[str, ...]) -> list[str]:
    shared = min((len(line) - len(line.lstrip()) for line in lines if line.strip()), default=0)
    return [line[shared:].rstrip() for line in lines]


def locked(root: Path) -> tuple[dict[str, Shown], dict[str, list[Text]], dict[str, str]]:
    """What the site shows, the texts beside it, and what is wrong, by reference or by file of the site."""
    _, shown = read(root)
    texts, wrong = {reference: [] for reference in shown}, {}
    for path in site_files(root):
        file = str(path.relative_to(root))
        here = {reference: next(line for at, line, _ in one.uses if at == file) for reference, one in shown.items() if any(at == file for at, _, _ in one.uses)}
        try:
            found = besides(file, path.read_text(encoding="utf-8"), set(here))
        except SiteError as error:
            wrong[file] = str(error)
            wrong |= {reference: "" for reference in here}
            continue
        for reference, line in here.items():
            texts[reference] += found.get(reference, [])
            if reference not in found:
                wrong[reference] = (f"{file}:{line}: this shows `{reference}`, and no text of this file is marked as the one beside it.\n"
                                    f"    Put these around what the page says about the code, and then `just site-review` shows both:\n"
                                    f"        // beside: {reference}\n        v.text(\"...\")\n        // beside: end")
    return shown, texts, wrong


def problems(root: Path) -> list[str]:
    """All that stops the build, each with what to do."""
    found = list(around(root))
    try:
        shown, texts, wrong = locked(root)
        made = entries(root)
    except SiteError as error:
        return [*found, str(error)]
    found += [what for what in wrong.values() if what]
    found += [what for reference, one in sorted(shown.items()) if reference not in wrong and (what := _open(root, reference, one, texts[reference], made.get(reference)))]
    for reference in sorted(made.keys() - shown.keys()):
        found.append(f"{LOCK}: this is the entry of `{reference}`, and nothing on the site uses it. Take it out:\n"
                     f"        just site-drop {shlex.quote(reference)}\n    If the code has only moved, accept it under its new name.")
    return found


def accept(root: Path, words: list[str]) -> str:
    how = f'just site-accept \'<reference>\' "{PLACE}"'
    if len(words) != 2:
        raise SiteError(f"this takes one reference and one sentence, and there is no way to accept more at once:\n    {how}")
    reference, why = words[0], words[1].strip()
    shown, texts, wrong = locked(root)
    if reference not in shown:
        raise SiteError(f"`{reference}` is not one reference that the site uses. It uses:\n    " + "\n    ".join(sorted(shown)))
    if what := _unfit(why):
        raise SiteError(f"the reason has to be one sentence: {what}.\n    {how}")
    if reference in wrong:
        raise SiteError(wrong[reference] or "\n".join(what for what in wrong.values() if what))
    made = entries(root)
    old = made.pop(reference, None)
    new = Entry(reference, sorted({file for file, _, _ in shown[reference].uses}), shown[reference].code, accepted_text(texts[reference]), why)
    if old and same_text(old.why.casefold(), why.casefold()) and (old.code != new.code or not same_text(old.text, new.text)):
        raise SiteError("this is the reason that it had before, and the code or the text is another one now. Read both again and say why they fit now:\n    just site-review")
    write(root, made | {reference: new})
    return f"{LOCK}: accepted `{reference}`. {_left(root)}"


def drop(root: Path, words: list[str]) -> str:
    made = entries(root)
    if len(words) != 1 or words[0] not in made:
        raise SiteError(f"this takes one reference that {LOCK} has and nothing on the site uses:\n    just site-drop '<reference>'")
    reference = words[0]
    _, shown = read(root)
    if reference in shown:
        raise SiteError(f"`{reference}` stays, as the site uses it: {', '.join(f'{file}:{line}' for file, line, _ in shown[reference].uses)}")
    del made[reference]
    write(root, made)
    return f"{LOCK}: `{reference}` is out. {_left(root)}"


def _left(root: Path) -> str:
    left = len(problems(root))
    return f"{left} more open: just site-review" if left else "Nothing is open."


# Code that comes onto the page without a reference

RAW = {"raw_html", "SafeHtml", "RawHtml", "set_html_trusted"}
ELEMENTS = {"code", "pre", "kbd", "samp"}
# What only code has: signs of Blood and Rust, and commands. `blood` and `just` are English words too, so only with what they can do.
# A condition in brackets and a `return` with more behind its `;` are not in it: the page's shaders have them.
READS = re.compile(r"""
    \blet\ (?:mut\ )?\w+\ ?[:=] | \bfn\ \w+ | \bimpl\ [A-Z] | \b(?:struct|enum|trait)\ [A-Z]\w*\ ?[{<(] | \bassert\b
  | \w\.[a-z_]\w*\((?!\)) | :: | => | -> | \b[A-Z]\w*<[\w&] | \A"\s*&\w | @\w[\w.]*\( | \.\w+\(\)
  | \buse\ [\w.]+(?:\ as\ \w+)?; | \b(?:if|for|while|loop|match)\b(?!\ *\()[^{}"\n]*\{ | \breturn\b[^";]*(?:\}|;"\Z) | \A"\s*return\ [^\s"\\;]+;?"\Z
  | \|\s*(?:sh|bash|iex)\b | \A"\s*\$\ \w | \A"\s*(?:git|npm|sudo)\ [^\s] | \b(?:curl|irm|cargo|rustup)\ (?!of\b)[\w./+-]
  | \bblood\ (?:add|build|check|fmt|init|lsp|new|run|test)\b
  | \bjust\ (?:bench|blood|build|check|coverage|demo|edits|example|features|full|kinds|packages|port|refused|site|test|verify|wasm)\b
""", re.X)
IN_TEXT = [
    (re.compile(rf"\b(?:{'|'.join(RAW)})\b"), "raw HTML"),
    (re.compile(r"\btk-|\b(?:source-(?:text|row)|home-source|rust-example)\b"), "a class that makes text look like code"),
    (re.compile(rf'\A"(?:{"|".join(ELEMENTS)})"\Z|<(?:{"|".join(ELEMENTS)})\b'), "an element for code"),
]


# What can stand behind a constant: the next item of the file.
ITEMS = {"priv", "pub", "const", "fn", "struct", "enum", "linear", "type", "trait", "implement", "extend", "effect", "test", "comptime"}


def _ways(said: list[tuple[str, str]]) -> Iterator[tuple[int, str]]:
    """The place among the tokens, and the way."""
    for i, (kind, word) in enumerate(said):
        if kind == "string":
            yield from ((i, what) for pattern, what in IN_TEXT if pattern.search(word))
            if READS.search(re.sub(r"\$\{(?:[^{}]|\{[^{}]*\})*\}", "", word)):
                yield i, "text that reads like code"
            if word == '"crates"' and i > 1 and said[i - 2][1] == "class":
                yield i, "the list of crates"
        elif kind == "word" and word in RAW:
            yield i, "raw HTML"
        elif kind == "word" and word in ELEMENTS and i and said[i - 1][1] == ".":
            yield i, "an element for code"


def copied(root: Path) -> Iterator[str]:
    """The files that go to the site as they are."""
    site = root / "landing_page"
    files = sorted(path for folder in COPIES for path in (site / folder).rglob("*") if not path.is_dir())
    for path in files:
        file = str(path.relative_to(site))
        if file not in COPIED:
            yield (f"landing_page/{file}: the build copies this to the site, and nobody has said what it is.\n"
                   "    Code comes onto the page by reference only: landing_page/app/code.blood. If it has none, COPIED in landing_page/tools/lock.py takes the file with the reason.")
        elif COPIED[file][1] and (now := hashlib.sha256(path.read_bytes()).hexdigest()) != COPIED[file][1]:
            yield (f"landing_page/{file}: the build copies this to the site, and it is another file than the one that was allowed as {COPIED[file][0]}.\n"
                   f"    Look at it. If there is no code in it, this is its sha256 for COPIED in landing_page/tools/lock.py:\n        {now}")
    for file in sorted(COPIED.keys() - {str(path.relative_to(site)) for path in files}):
        yield f"landing_page/tools/lock.py: COPIED has `{file}`, which is not there any more. Take it out."


TEXT_OF_CSS = re.compile(r"""(?<![\w-])content\s*:\s*((?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|[^;}"'])*)""", re.S)


def in_css(root: Path) -> Iterator[str]:
    """`content:` with letters, or with a text that is somewhere else."""
    for path in sorted((root / "landing_page/css").rglob("*.css")):
        css = re.sub(r"/\*.*?\*/", lambda found: re.sub(r"[^\n]", " ", found[0]), path.read_text(encoding="utf-8"), flags=re.S)
        for found in TEXT_OF_CSS.finditer(css):
            value = re.sub(r"\\([0-9a-fA-F]{1,6})\s?", lambda sign: chr(min(int(sign[1], 16), 0x10FFFF)), found[1])
            if re.search(r"\b(?:attr|var)\(", value) or any(re.search(r"[^\W\d_]", text) for text in re.findall(r"""\"[^"]*"|'[^']*'""", value)):
                yield (f"{path.relative_to(root)}:{css.count(chr(10), 0, found.start()) + 1}: `{_short(found[0])}` writes text onto the page, where nobody looks for it.\n"
                       "    CSS may write signs and numbers. A text belongs into the site's sources, and code comes by reference: landing_page/app/code.blood.")


def around(root: Path) -> Iterator[str]:
    yield from copied(root)
    yield from in_css(root)
    yield from (f"{NOT_YET}: a line of it reads like code, and comes onto the page: `{_short(line)}`\n    Say it in words, or show the code by reference: landing_page/app/code.blood."
                for line in not_yet_lines(root) if READS.search(json.dumps(line, ensure_ascii=False)))
    used: set[tuple[Allowed, str]] = set()
    for path in site_files(root):
        file, text = str(path.relative_to(root)), path.read_text(encoding="utf-8")
        # Made on each build: the feature map from features.toml, and the speeds from speed.toml, where speed.py says which names a row can have.
        if file in ("landing_page/app/map_data.blood", "landing_page/app/speed_data.blood"):
            continue
        found = [token for token in tokens(text, "blood") if token[0] != "comment"]
        said = [(kind, text[begin:end]) for kind, begin, end in found]
        ways, free = list(_ways(said)), set()
        for name, value in (value for allowed in ALLOWED if allowed.file == file for value in allowed.values):
            at = [i for i in range(len(said) - 5) if [word for _, word in said[i:i + 5]] == ["const", name, ":", "str", "="] and said[i + 5][0] == "string"]
            if len(at) != 1:
                yield f"{file}: ALLOWED in landing_page/tools/lock.py has the constant `{name}`, which has to be here once, as `const {name}: str = \"...\"`."
                continue
            free.add(at[0] + 5)
            behind = at[0] + 6
            if behind < len(said) and said[behind][1] not in ITEMS and said[behind][0] != "attribute":
                yield (f"{file}:{text.count(chr(10), 0, found[at[0]][1]) + 1}: the constant `{name}` goes onto the page as raw HTML, and only its first literal is looked at.\n"
                       f"    It is one literal with nothing behind it, and here stands `{_short(said[behind][1])}`.")
            if (now := hash_of(said[at[0] + 5][1])) != value:
                yield (f"{file}:{text.count(chr(10), 0, found[at[0]][1]) + 1}: the constant `{name}` goes onto the page as raw HTML, and its value is not the one that was allowed.\n"
                       f"    Read it. If there is no code in it, this is its hash for ALLOWED in landing_page/tools/lock.py:\n        {now}")
        for allowed in ALLOWED:
            for piece in allowed.texts if allowed.file == file else ():
                words = [(kind, piece[begin:end]) for kind, begin, end in tokens(piece, "blood") if kind != "comment"]
                for at in range(len(said) - len(words) + 1):
                    if said[at:at + len(words)] == words:
                        inside = {i for i, _ in ways if at <= i < at + len(words)}
                        free |= inside
                        used.add((allowed, piece))
                        if not inside:
                            yield f"landing_page/tools/lock.py: ALLOWED has a piece of {file} that needs no permission. Take it out:\n    {piece}"
        seen = set()
        for i, what in ways:
            line = text.count("\n", 0, found[i][1]) + 1
            if i not in free and (line, what) not in seen:
                seen.add((line, what))
                yield (f"{file}:{line}: {what}, without a reference to a tested file: `{_short(said[i][1])}`\n"
                       "    If it is code: mark it as a section in a file of `examples/` or `rust/` that is tested (landing_page/tools/sections.py), and show it with a function of\n"
                       "    landing_page/app/code.blood. If it is none: ALLOWED in landing_page/tools/lock.py takes this piece with the reason.")
    for allowed in ALLOWED:
        for piece in allowed.texts:
            if (allowed, piece) not in used:
                yield (f"landing_page/tools/lock.py: ALLOWED has a piece of {allowed.file} that is not there any more ({allowed.reason}).\n"
                       f"    Take it out, or if it was changed on purpose, read it and write it anew:\n        {_short(piece)}")


def _short(text: str) -> str:
    text = " ".join(text.split())
    return text if len(text) <= 160 else f"{text[:157]}..."


def main(root: Path, words: list[str]) -> None:
    if words[:1] == ["accept"]:
        print(accept(root, words[1:]))
    elif words[:1] == ["drop"]:
        print(drop(root, words[1:]))
    elif words == ["check"]:
        if found := problems(root):
            raise SiteError("\n\n".join([*found, f"The website cannot be built until this is done, {len(found)} in all. landing_page/tools/lock.py says how it works."]))
        print(f"{LOCK}: all code of the website is accepted with its text")
    elif words == ["review"]:
        found = problems(root)
        print("\n\n".join([*found, f"{len(found)} open"]) if found else "nothing is open")
    else:
        raise SiteError("lock.py check | review | accept <reference> <why> | drop <reference>")


if __name__ == "__main__":
    try:
        main(Path(__file__).resolve().parents[2], sys.argv[1:])
    except SiteError as error:
        sys.exit(str(error))
