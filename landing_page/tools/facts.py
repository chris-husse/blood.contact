"""What the website says in numbers, made from the repository on each build: crates, tests, the feature map, speed, and the linked release.

    python3 -I landing_page/tools/facts.py      writes app/{facts,map,speed}_data.blood, and target/facts.json for test/page.mjs
    python3 -I landing_page/tools/facts.py release   prints the tag that the page links

- The crates are those that a package of Blood imports by their names, in `tests/imports/*/package.blood` and `examples/*/package.blood`.
- The tests are those of the crates in tests/imports, by the stage that `ratchet.tests` has for each.
- The feature map is features.toml: map_data.py.
- The speeds are calculated from landing_page/speed.toml: speed.py.
- The release that the page links is `RELEASE`, which .github/workflows/release.yml sets. Any other build has the tag of landing_page/release.toml.
- The lines of "not yet" are in landing_page/not-yet.toml, each with what bears it out.
"""
import json
import os
import re
import sys
import tomllib
from collections.abc import Iterator
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import map_data  # noqa: E402
import speed  # noqa: E402
from colour import tokens  # noqa: E402
from sections import SiteError  # noqa: E402

RELEASE = "landing_page/release.toml"
TAG = r"v\d+\.\d+\.\d+(?:-[A-Za-z0-9.]+)?"
NOT_YET = "landing_page/not-yet.toml"
OUT = ("app/facts_data.blood", "app/map_data.blood", "app/speed_data.blood", "target/facts.json")


def _toml(root: Path, path: Path) -> dict:
    try:
        return tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, tomllib.TOMLDecodeError) as error:
        raise SiteError(f"{path.relative_to(root)}: {getattr(error, 'strerror', None) or error}") from None


def _text(root: Path, name: str) -> str:
    try:
        return (root / name).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise SiteError(f"{name}: {getattr(error, 'strerror', None) or error}") from None


def _imported(root: Path, path: Path) -> Iterator[str]:
    """The names in `Crate { name: "regex", version: "1" }`, where a package of Blood imports a crate by its name."""
    text = _text(root, str(path.relative_to(root)))
    said = [text[begin:end] for kind, begin, end in tokens(text, "blood") if kind != "comment"]
    found = []
    for at, word in enumerate(said):
        if word == "Crate" and said[at + 1:at + 2] == ["{"]:
            inside = said[at + 2:said.index("}", at)]
            found += [inside[i + 2][1:-1] for i in range(len(inside) - 2) if inside[i:i + 2] == ["name", ":"]]
    if not found:
        raise SiteError(f"{path.relative_to(root)}: this names no crate, as `Crate {{ name: \"regex\", version: \"1\" }}`")
    yield from found


def _literal(text: str) -> str:
    return json.dumps(text, ensure_ascii=False).replace("$", "$$")


def crates(root: Path) -> list[str]:
    found = {name for folder in ("tests/imports", "examples") for path in root.glob(f"{folder}/*/package.blood") if folder != "examples" or "Crate" in _text(root, str(path.relative_to(root)))
             for name in _imported(root, path)}
    if not found:
        raise SiteError("nothing in tests/imports/ or examples/ imports a crate, so the website has no list of crates")
    return sorted(found)


def imported(root: Path) -> tuple[int, int, int]:
    """How many of the crates' own tests pass from Blood, of how many, and in how many crates."""
    stages = []
    files = sorted(root.glob("tests/imports/*/ratchet.tests"))
    for path in files:
        name = str(path.relative_to(root))
        for line in _text(root, name).splitlines():
            if line and not line.startswith("#"):
                stage = (line.split("\t") + [""])[1]
                if stage not in ("missing", "fails", "passes"):
                    raise SiteError(f"{name}: `{line}` has no stage that the website knows")
                stages.append(stage)
    if not stages:
        raise SiteError("tests/imports/*/ratchet.tests: no crate that is imported has tests, and the website says how many pass")
    return stages.count("passes"), len(stages), len(files)


def release(root: Path) -> str:
    """The tag of the release that the website links: `RELEASE`, or that of release.toml. It goes into addresses and into a shell."""
    if given := os.environ.get("RELEASE"):
        if not re.fullmatch(TAG, given):
            raise SiteError(f"RELEASE: `{given}` is no tag of a release")
        return given
    found = _toml(root, root / RELEASE)
    tag = found.get("tag")
    if found.keys() != {"tag"} or not isinstance(tag, str) or not re.fullmatch(TAG, tag):
        raise SiteError(f'{RELEASE}: it has one key, the tag of a release, as `tag = "v0.0.28-rust.1"`')
    return tag


def not_yet_lines(root: Path) -> list[str]:
    """Their texts, whatever bears them out. A site without the file has none."""
    return [str(line.get("text", "")) for line in _listed(root)] if (root / NOT_YET).is_file() else []


def _listed(root: Path) -> list[dict]:
    found = _toml(root, root / NOT_YET)
    lines = found.pop("line", None)
    for name in found:
        raise SiteError(f"{NOT_YET}: `{name}` is not known here")
    if not isinstance(lines, list) or not lines or not all(isinstance(line, dict) for line in lines):
        raise SiteError(f"{NOT_YET}: it has no line, as `[[line]]` with its `text`")
    return lines


def not_yet(root: Path) -> list[str]:
    """What is not there yet. Each line stops the build when a feature it names works now, or a file no longer says what it is taken from."""
    features, lines = _toml(root, root / "features.toml"), _listed(root)
    for line in lines:
        text, names, said = line.get("text"), line.get("features", []), line.get("says", [])
        if not isinstance(text, str) or not text.strip():
            raise SiteError(f"{NOT_YET}: a line has no `text`")
        at = f"{NOT_YET}: `{text}`:"
        fits = (isinstance(names, list) and all(isinstance(name, str) for name in names)
                and isinstance(said, list) and all(isinstance(one, dict) and one.keys() == {"file", "pattern"} and all(isinstance(value, str) for value in one.values()) for one in said))
        if line.keys() - {"text", "features", "says"} or not fits:
            raise SiteError(f"{at} it has `features`, a list of ids of features.toml, and `says`, a list of {{ file = \"..\", pattern = '..' }}, and nothing else")
        if not names and not said:
            raise SiteError(f"{at} nothing bears it out. Name `features` of features.toml, or a file that `says` so")
        for name in names:
            row = features
            for key in name.split("."):
                row = row.get(key) if isinstance(row, dict) else None
            status = row.get("status") if isinstance(row, dict) else None
            if status not in ("no", "never", "unknown"):
                raise SiteError(f"{at} features.toml has " + (f"`{name}` as `yes`, so the line is not true any more. Correct it or take it out" if status == "yes" else f"no feature `{name}` with a status"))
        for one in said:
            try:
                there = re.search(one["pattern"], _text(root, one["file"]), re.M)
            except re.error as error:
                raise SiteError(f"{at} the pattern `{one['pattern']}`: {error}") from None
            if not there:
                raise SiteError(f"{at} {one['file']} does not say any more what the line is taken from, which was `{one['pattern']}`. Read it, and correct the line or the pattern")
    return [line["text"] for line in lines]


def write(root: Path) -> None:
    site = root / "landing_page"
    for name in OUT:
        (site / name).unlink(missing_ok=True)
    names, (passing, all_, translated), tag, speeds = crates(root), imported(root), release(root), speed.made(root)
    missing = not_yet(root)
    table, numbers = map_data.made(root / "features.toml")
    counts = {"crate_count": len(names), "tests_pass": passing, "tests_all": all_, "ported": translated}
    (site / OUT[0]).write_text("\n".join([
        "/// What the website counts: made from the repository by tools/facts.py, on each build.", "namespace bl_app", "",
        f"pub const RELEASE: str = {json.dumps(tag)}", f"pub const CRATES: [str; {len(names)}] = {json.dumps(names)}",
        f"pub const NOT_YET: [str; {len(missing)}] = [{', '.join(map(_literal, missing))}]", *(f"pub const {name.upper()}: u32 = {count}u32" for name, count in counts.items())]) + "\n", encoding="utf-8")
    (site / OUT[1]).write_text(table, encoding="utf-8")
    (site / OUT[2]).write_text(speed.blood(speeds), encoding="utf-8")
    (site / OUT[3]).parent.mkdir(exist_ok=True)
    (site / OUT[3]).write_text(json.dumps({"release": tag, "crates": names, **counts, "not_yet": missing, "map": numbers, "speed": speeds}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        if sys.argv[1:] == ["release"]:
            print(release(Path(__file__).resolve().parents[2]))
        else:
            write(Path(__file__).resolve().parents[2])
    except SiteError as error:
        sys.exit(f"{error}\nThe website says what is in the repository: landing_page/tools/facts.py")
