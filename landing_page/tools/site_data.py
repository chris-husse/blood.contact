"""Writes app/code_data.blood: what the references in the site's own sources stand for, and target/code.json with the plain texts for test/page.mjs.
build.sh calls it first.

    code_rows("examples/borrowing/src/main.blood#call", "arguments", mut v)  a section, and the parts of it that the panel needs, or ""
    code_part("examples/borrowing/src/main.blood#call", "arguments", mut v)  a part of it
    code_str("examples/serde/expected/herschel.txt", "")                     the words of a file, a section or, by its name, a part
    code_word("rust/bridge/src/geom.rs#area", "result", "from", mut v)       the same in an element for code, which has the class `from`

Sections can be in each file of `examples/` and `rust/` that a job compiles, runs or compares: TESTED. A whole file is one of `examples/<project>/expected/`.
In a shell file `$RELEASE` stands for the release that the website links, and the page has its tag there: landing_page/release.toml.
Each part that a use names has to be there, and each part that is there has to be named by a use of its section. The first arguments are literals, as nobody can see here what anything else would be.
"""
import json
import re
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
from colour import language_of, piece, rows, tokens  # noqa: E402
from facts import release  # noqa: E402
from sections import SiteError, Section, sections  # noqa: E402

# How many literals each takes.
FUNCTIONS = {"code_rows": 2, "code_part": 2, "code_str": 2, "code_word": 2}
SOURCES = ("app", "builder")
OUT = "app/code_data.blood"
PLAIN = "target/code.json"

# What `just example` and the gate of `rust/` compile, run or compare. A reference to anything else would show code that can be wrong with no job red.
TESTED = re.compile(r"""
    (?:examples/[^/]+|rust) / (?: src/.+\.blood | bridge/src/.+\.rs | refused/src/[^/]+\.blood )
  | examples/[^/]+ / (?: expected/.+ | commands\.sh | package\.blood )
  | examples/start/install\.ps1  # the job `install` of release.yml
""", re.X)


@dataclass
class Shown:
    """What a reference stands for, and where the site uses it."""
    code: str
    section: Section | None
    named: set[str] = field(default_factory=set)  # the parts
    uses: list[tuple[str, int, str]] = field(default_factory=list)  # file, line, call


def uses(text: str) -> Iterator[tuple[int, str, list[str] | None]]:
    """The line, the function and its literals, for each use in a Blood source. None: they are no literals."""
    found = tokens(text, "blood")
    said = [text[begin:end] for _, begin, end in found]
    for i, (kind, begin, _) in enumerate(found):
        line = text.count("\n", 0, begin) + 1
        if kind == "string":
            for name in re.findall(rf"\b({'|'.join(FUNCTIONS)})\s*\(", said[i]):
                yield line, name, None
        if kind != "word" or said[i] not in FUNCTIONS or i and said[i - 1] == "fn":
            continue
        # `(`, and then a literal and a sign for each.
        after = said[i + 1:i + 2 + 2 * FUNCTIONS[said[i]]]
        literals, signs = after[1::2], after[::2]
        fits = len(after) == 1 + 2 * FUNCTIONS[said[i]] and signs[0] == "(" and all(sign in (",", ")") for sign in signs[1:])
        plain = all(re.fullmatch(r'"[^"\\$]*"', literal) for literal in literals)
        yield line, said[i], [literal[1:-1] for literal in literals] if fits and plain else None


def source(root: Path, reference: str) -> tuple[Path, str]:
    """The file and the section that a reference names."""
    name, _, section = reference.partition("#")
    path = PurePosixPath(name)
    if str(path) != name or ".." in path.parts or not (TESTED.fullmatch(name) or _beside_package(root, path)):
        raise SiteError(f"no job compiles, runs or compares `{name}`, so its code could be wrong. A reference names a file of `src/`, `bridge/src/` or `refused/src/` in `examples/<project>/` or `rust/`, "
                        "or of an example also `expected/`, `commands.sh` and what Blood reads beside package.blood: TESTED in landing_page/tools/site_data.py")
    if not (root / name).is_file():
        raise SiteError("there is no such file")
    return root / name, section


def _beside_package(root: Path, path: PurePosixPath) -> bool:
    """A source of an example whose package names no folder for its sources, as `blood new` makes it."""
    package = root / path.parent / "package.blood"
    if len(path.parts) != 3 or path.parts[0] != "examples" or path.suffix != ".blood" or not package.is_file():
        return False
    text = package.read_text(encoding="utf-8")
    return ("word", "src") not in [(kind, text[begin:end]) for kind, begin, end in tokens(text, "blood")]


def literal(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("$", "$$").replace("\n", "\\n").replace("\t", "\\t").replace("\r", "\\r") + '"'


def looked_up(root: Path, function: str, reference: str, part: str) -> tuple[str, Section | None]:
    """What the function shows, and from which section."""
    path, name = source(root, reference)
    if not name:
        if function in ("code_rows", "code_part"):
            raise SiteError("the section is missing: `<file>#<section>`")
        if part:
            raise SiteError("only a section has parts")
        if path.relative_to(root).parts[2:3] != ("expected",):
            raise SiteError("only a file of `examples/<project>/expected/` is shown whole. Of others, name a section: `<file>#<section>`")
        return path.read_text(encoding="utf-8").removesuffix("\n"), None
    found = sections(path)
    if name not in found:
        raise SiteError(f"{path}: the file has no section `{name}`. It has: {', '.join(found) or 'none'}")
    section, language = found[name], language_of(path)
    for one in part.split() if function == "code_rows" else [part] if part or function == "code_part" else []:
        if one not in section.parts:
            raise SiteError(f"{path}:{section.first - 1}: the section `{name}` has no part `{one}`. It has: {', '.join(section.parts) or 'none'}")
    if function == "code_rows":
        made = rows(section.lines, language, {one: section.parts[one] for one in part.split()})
        return "".join(f'<span class="source-row"><code class="source-text">{row}</code></span>' for row in made), section
    if not part:
        return "\n".join(section.lines), section
    at, begin, end = section.parts[part]
    return section.lines[at][begin:end] if function in ("code_str", "code_word") else piece(section.lines, language, section.parts[part]), section


def _released(root: Path, reference: str, text: str) -> str:
    """With the tag for `$RELEASE`. Only what the page gets: the lock keeps what the file has, so a new release opens nothing."""
    variable = re.compile(r"\$RELEASE\b")
    if language_of(Path(reference.partition("#")[0])) != "sh" or not variable.search(text):
        return text
    return variable.sub(release(root), text)


def site_files(root: Path) -> list[Path]:
    """The site's own sources, without what this writes and the crate of the live panel."""
    site = root / "landing_page"
    return sorted(path for folder in SOURCES for path in (site / folder).rglob("*.blood")
                  if path != site / OUT and "rust-web" not in path.relative_to(site).parts)


def read(root: Path) -> tuple[dict[str, dict[tuple[str, str], str]], dict[str, Shown]]:
    """What each function answers for its literals, and what each reference stands for. All errors at once."""
    wrong, known = [], {name: {} for name in FUNCTIONS}
    shown: dict[str, Shown] = {}
    for path in site_files(root):
        file = str(path.relative_to(root))
        for line, function, literals in uses(path.read_text(encoding="utf-8")):
            call = f"{function}({', '.join(map(literal, literals or []))})"
            if literals is None:
                wrong.append(f"{file}:{line}: `{function}` takes a literal, as the generator cannot see anything else")
                continue
            reference, part = (literals + [""])[:2]
            try:
                answer, section = looked_up(root, function, reference, part)
                known[function][reference, part] = _released(root, reference, answer)
            except SiteError as error:
                wrong.append(f"{str(error).removeprefix(f'{root}/')}{_used(file, line, call)}")
                continue
            if reference not in shown:
                shown[reference] = Shown(looked_up(root, "code_str", reference, "")[0], section)
            shown[reference].named.update(part.split())
            shown[reference].uses.append((file, line, call))
    for one in shown.values():
        for part in sorted(one.section.parts.keys() - one.named) if one.section else []:
            at = f"{Path(one.section.file).relative_to(root)}:{one.section.first + one.section.parts[part][0]}"
            wrong.append(f"{at}: no use of the section `{one.section.name}` names its part `{part}`{''.join(_used(*use) for use in one.uses)}")
    if wrong:
        raise SiteError("\n".join(wrong))
    return known, shown


def _used(file: str, line: int, call: str) -> str:
    return f"\n    used by {file}:{line}: {call}"


def _plain(root: Path, known: dict[str, dict[tuple[str, str], str]], shown: dict[str, Shown]) -> dict:
    """What the page has to show, without colours: each reference, and the words of each `code_word` in the order of the sources."""
    words = [literals for path in site_files(root) for _, function, literals in uses(path.read_text(encoding="utf-8")) if function == "code_word"]
    return {"shown": {reference: _released(root, reference, one.code) for reference, one in shown.items()}, "words": [known["code_word"][at, part] for at, part in words]}


def write(root: Path) -> None:
    site = root / "landing_page"
    for name in (OUT, PLAIN):
        (site / name).unlink(missing_ok=True)
    known, shown = read(root)
    out = ["/// What the references in the site stand for: made from the tested files by tools/site_data.py, on each build.", "namespace bl_app"]
    for function, answers in known.items():
        out += ["", f"pub fn {function.replace('code_', 'code_data_')}(at: str, part: str) -> str {{"]
        out += [f"    if at == {literal(at)} && part == {literal(part)} {{ return {literal(text)} }}" for (at, part), text in sorted(answers.items())]
        out += ['    ""', "}"]
    (site / OUT).write_text("\n".join(out) + "\n", encoding="utf-8")
    (site / PLAIN).parent.mkdir(exist_ok=True)
    (site / PLAIN).write_text(json.dumps(_plain(root, known, shown), indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        write(Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).parents[2]).resolve())
    except SiteError as error:
        sys.exit(f"{error}\nThe website shows code only from sections of tested files: landing_page/tools/sections.py")
