"""The lists that the pipeline takes from the repository: the parts of `verify`, the names of `just ports` and the examples.

Run from the root: python3 -I .github/ci/test_lists.py. It builds nothing: `verify` and `just example` run in a copy, where
the build and the compiler are stand-ins that only write down that they were called.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFY = ROOT / "omc/bin/verify"

# `kinds` ends only when `wasm` has begun, as it runs beside the others. The limit only ends a run that would hang.
JUST = """#!/usr/bin/env bash
echo "just $*" >> "$LOG"
if [[ $* == kinds ]]; then for ((i = 0; i < 600; i++)); do grep -qx 'just wasm' "$LOG" && break; sleep 0.05; done; fi
echo "end $*" >> "$LOG"
[[ $* != "$FAILS" ]]
"""

# A compiler for `just example`: its package has $TESTS tests, its program says hello, and what is in `refused/` is refused.
BLOOD = """#!/usr/bin/env bash
echo "blood $1 ${PWD#"$ROOT/"}" >> "$LOG"
case $1 in
    check) if [[ $PWD == */refused ]]; then echo "[access] rejected live_view: $SAYS at src/too_soon.blood:1:1 (expr 9)"; exit 1; fi ;;
    test)
        echo "ok executed=$TESTS passed=$TESTS"
        echo "backend=x64 companion=0 direct_roots=$TESTS roots=$TESTS strict=$BLOOD_DEV_STRICT" > "$BLOOD_DEV_STATS.images" ;;
    build)
        while [[ $1 != -o ]]; do shift; done
        printf '#!/bin/sh\\necho main >> "$LOG"\\necho hello\\n' > "$2"; chmod +x "$2" ;;
esac
"""


def unlisted(root, own, others, ports):
    """The folders of suites that no job would run, found by what is in them and not by the lists."""
    own = {Path(package).name for line in own.splitlines() for package in line.split()[1:] if package.startswith("e2e/")}
    lines = [line.split() for line in others.splitlines() if line.strip()]
    run = {words[1] for words in lines} | {package for words in lines for package in words[2:] if package.startswith("refused-")}
    # Of a crate at the root that has no line in `others`, `just port` also runs the refused uses.
    alone = {path.parent.name for path in root.glob("*/bridge")} - {"rust"} - {words[1] for words in lines}
    run |= {f"refused-{name}" for name in alone}
    # `just port indexmap` runs these two.
    suites = {path.name for path in (root / "e2e").iterdir() if path.is_dir()} - {"maps", "refused-maps"}
    crates = {path.parent.name for path in root.glob("*/ratchet.tests")} - {"rust"}
    return sorted([f"e2e/{name}" for name in suites - own - run] + list(crates - set(ports)))


class Verify(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.log = self.root / "log"
        self.file("omc/bin/verify", VERIFY.read_text())
        self.file("omc/bin/build", '#!/usr/bin/env bash\necho build >> "$LOG"\n[[ $FAILS != build ]]\n')
        self.file("omc/bin/requirements.sh", 'requirements() { echo requirements >> "$LOG"; }\n')
        self.file("omc/bin/blood.sh", 'echo blood.sh >> "$LOG"\n')
        self.file("path/just", JUST)
        # The lock of the gates is beside the repository's `.git`.
        subprocess.run(["git", "init", "-q", self.root], check=True)

    def file(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(0o755)

    def verify(self, *words, fails="", **more):
        """Runs it: what it gives back, and the calls of the stand-ins."""
        self.log.write_text("")
        env = os.environ | {"PATH": f"{self.root / 'path'}:{os.environ['PATH']}", "LOG": str(self.log), "FAILS": fails} | more
        ran = subprocess.run([self.root / "omc/bin/verify", *words], env=env, capture_output=True, text=True)
        return ran, self.log.read_text().splitlines()

    def recipes(self, calls):
        return [call.removeprefix("just ") for call in calls if call.startswith("just ")]

    def test_parts_are_the_whole(self):
        ran, calls = self.verify("--list")
        self.assertEqual((ran.returncode, calls), (0, []))
        lines = ran.stdout.splitlines()
        arrays = re.findall(r"^parts=\((.*)\)$", VERIFY.read_text(), re.M)
        self.assertEqual(len(arrays), 1)
        parts = arrays[0].split()
        self.assertEqual(list(dict.fromkeys(line.split()[0] for line in lines)), parts)
        self.assertEqual([line for line in lines if line.startswith("kinds")], [f"kinds {n}/8" for n in range(8)])
        self.assertEqual(len(lines), len(set(lines)))
        ran, calls = self.verify()
        self.assertEqual(ran.returncode, 0, ran.stderr)
        self.assertEqual(sorted(self.recipes(calls)), sorted([*parts, "_ratchet"]))

    def test_order_of_the_whole(self):
        ran, calls = self.verify()
        self.assertEqual(calls[:3], ["requirements", "blood.sh", "build"])
        self.assertEqual([name for name in self.recipes(calls) if name not in ("kinds", "fork-tests")], ["driver-tests", "full", "_ratchet", "wasm", "edits"])
        for beside in ["kinds", "fork-tests"]:
            self.assertLess(calls.index(f"just {beside}"), calls.index("just edits"))
            self.assertLess(calls.index(f"end {beside}"), calls.index("just edits"))
        self.assertLess(calls.index("just kinds"), calls.index("just wasm"))
        self.assertLess(calls.index("just wasm"), calls.index("end kinds"))
        self.assertEqual(calls[-2:], ["just edits", "end edits"])
        # The time of `full` is without the ratchet. `kinds` ends at any time after `wasm` has begun.
        said = re.sub(r"\d+ s", "N s", ran.stdout).splitlines()
        want = [f"verify: `just {name}` took N s, exit 0" for name in ["driver-tests", "fork-tests", "full", "wasm", "kinds", "edits"]]
        self.assertEqual(sorted(said), sorted([*want, "verify: N s after the build"]))

    def test_a_failure_stops_no_other_part(self):
        for fails in ["kinds", "fork-tests", "driver-tests", "full", "_ratchet", "wasm", "edits"]:
            with self.subTest(fails):
                ran, calls = self.verify(fails=fails)
                self.assertEqual(ran.returncode, 1)
                # Only the ratchet needs what was before it.
                want = {"kinds", "fork-tests", "driver-tests", "full", "_ratchet", "wasm", "edits"} - ({"_ratchet"} if fails == "full" else set())
                self.assertEqual(set(self.recipes(calls)), want)

    def test_a_failed_build_ends_it(self):
        for words in [[], ["--part", "full"]]:
            with self.subTest(words):
                ran, calls = self.verify(*words, fails="build")
                self.assertNotEqual(ran.returncode, 0)
                self.assertEqual(calls, ["requirements", "blood.sh", "build"])

    def test_the_environment_names_no_part(self):
        self.assertEqual(set(self.recipes(self.verify(one="edits")[1])), {"kinds", "fork-tests", "driver-tests", "full", "_ratchet", "wasm", "edits"})

    def test_each_part_by_itself(self):
        lines = self.verify("--list")[0].stdout.splitlines()
        self.assertTrue(lines)
        for line in lines:
            name, *shard = line.split()
            want = {"kinds": [f"kinds 2 {''.join(shard)}"], "full": ["full", "_ratchet"]}.get(name, [name])
            with self.subTest(line):
                ran, calls = self.verify("--part", *line.split())
                self.assertEqual((ran.returncode, self.recipes(calls)), (0, want), ran.stderr)
                self.assertEqual("build" in calls, name != "kinds")
                for recipe in want:
                    self.assertNotEqual(self.verify("--part", *line.split(), fails=recipe)[0].returncode, 0)

    def test_unknown_part_is_refused(self):
        for words in [["nothing"], ["kinds"], ["kinds", "8/8"], ["full", "nothing"], []]:
            with self.subTest(words):
                ran, calls = self.verify("--part", *words)
                self.assertEqual((ran.returncode, calls), (2, []))
                self.assertIn(f"`{' '.join(words)}`", ran.stderr)

    def test_check_makes_the_folder_of_the_lock(self):
        """`blood.sh` makes it only where it builds a compiler."""
        self.file("omc/bin/check", (ROOT / "omc/bin/check").read_text())
        env = os.environ | {"PATH": f"{self.root / 'path'}:{os.environ['PATH']}", "LOG": str(self.log), "FAILS": ""}
        ran = subprocess.run([self.root / "omc/bin/check"], env=env, capture_output=True, text=True)
        self.assertEqual(ran.returncode, 0, ran.stderr)
        self.assertEqual(sorted(self.recipes(self.log.read_text().splitlines())), ["_ratchet", "driver-tests", "site-check", "test"])

    def test_a_recipe_as_before(self):
        ran, calls = self.verify("kinds", "2", "0/8")
        self.assertEqual((ran.returncode, calls), (0, ["requirements", "blood.sh", "just kinds 2 0/8", "end kinds 2 0/8"]))


class Examples(unittest.TestCase):
    """`just examples`, its jobs, and `just example` in a copy with one example that has all an example can have."""

    def setUp(self):
        self.root = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.root)
        self.log = self.root / "logs/log"
        for name in ["justfile", "omc/omc.just", "omc/bin/verify", ".github/ci/jobs.py", *(f"landing_page/tools/{name}.py" for name in ["facts", "speed", "map_data", "colour", "sections"])]:
            self.file(name, (ROOT / name).read_text())
        self.file("landing_page/release.toml", 'tag = "v1.2.3-rust.4"\n')
        self.file(".gitignore", "logs/\ntarget/\n__pycache__/\n")
        self.file("lru/bridge/Cargo.toml", "")
        self.file("logs/path/cargo", "#!/bin/sh\n")
        self.file("logs/blood", BLOOD)
        self.file("target/release/cargo-blood", '#!/bin/sh\necho "bridge ${PWD#"$ROOT/"}" >> "$LOG"\n')
        self.file("examples/one/src/main.blood", 'test "a" {}\n')
        self.file("examples/one/bridge/Cargo.toml", "")
        self.file("examples/one/refused/src/too_soon.blood", "too soon // refused: live_view\n")
        self.file("examples/one/expected/too-soon.txt", "rejected live_view: it is borrowed\n")
        self.file("examples/one/expected/main.txt", "hello\n")
        self.file("examples/one/commands.sh", 'echo "commands $(ls -A "$HOME" | wc -l)" >> "$LOG"; echo > "$HOME/a"\n')
        subprocess.run(["git", "init", "-q", self.root], check=True)
        subprocess.run(["git", "-C", self.root, "add", "-A"], check=True)

    def file(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(0o755)

    def ran(self, *command, **more):
        self.log.write_text("")
        env = os.environ | {
            "PATH": f"{self.root / 'logs/path'}:{os.environ['PATH']}", "ROOT": str(self.root), "LOG": str(self.log),
            "BLOOD_COMPILER": str(self.root / "logs/blood"), "TESTS": "1", "SAYS": self.says("it is borrowed"),
        } | more
        return subprocess.run(command, cwd=self.root, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True)

    def says(self, sentence):
        return f"{sentence} (borrowed at expr 4) — finish using `a` first or `.clone()` it (refused_one:refused_one.too_soon)"

    def refused(self, says, *words, **more):
        ran = self.ran("just", "example", *(words or ["one"]), **more)
        self.assertNotEqual(ran.returncode, 0, ran.stdout)
        self.assertIn(says, ran.stdout)

    def test_each_folder_has_one_job(self):
        folders = sorted(path.name for path in (ROOT / "examples").iterdir() if path.is_dir())
        self.assertTrue(folders)
        listed = subprocess.run(["just", "examples"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.splitlines()
        self.assertEqual(sorted(listed), folders)
        ran = subprocess.run(["python3", "-I", ".github/ci/jobs.py"], cwd=ROOT, check=True, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        jobs = [(job["name"], job["command"]) for job in json.loads(ran.stdout) if "example" in job["name"] + job["command"]]
        self.assertEqual(sorted(jobs), [(f"example: {name}", f"just example {name}") for name in folders])

    def test_other_names_have_no_job(self):
        self.assertEqual(self.ran("python3", "-I", ".github/ci/jobs.py").returncode, 0)
        for name in ["a b", "a;b", "$(a)", "ä"]:
            with self.subTest(name):
                self.file(f"examples/{name}/src/main.blood", 'test "a" {}\n')
                ran = self.ran("python3", "-I", ".github/ci/jobs.py")
                self.assertEqual((ran.returncode, ran.stdout), (1, ""))
                self.assertIn(f"`{name}`", ran.stderr)
                shutil.rmtree(self.root / "examples" / name)

    def test_an_example_without_a_test_is_an_error(self):
        self.file("examples/two/src/main.blood", 'pub fn main() {}\n// test "no"\n')
        self.file("examples/two/refused/src/a.blood", 'test "elsewhere" {}\n')
        ran = self.ran("python3", "-I", ".github/ci/jobs.py")
        self.assertEqual((ran.returncode, ran.stdout), (1, ""))
        self.assertIn("examples/two/src/ has no test", ran.stderr)
        self.refused("examples/two/src/ has no test", "two")
        shutil.rmtree(self.root / "examples/two/src")
        self.refused("examples/two/src/ has no test", "two")

    def test_order_of_an_example(self):
        ran = self.ran("just", "example", "one")
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        calls = self.log.read_text().splitlines()
        want = ["bridge examples/one/bridge", "blood check examples/one", "blood test examples/one", "blood build examples/one", "main",
                "blood check examples/one/refused", "commands 0"]
        self.assertEqual(list(dict.fromkeys(calls)), want)
        self.assertEqual([path.name for path in self.root.rglob("*.images") if "strict=1" in path.read_text()], ["port-one-x64.stats.images"])

    def test_what_its_commands_find(self):
        """`blood` is the compiler under test, and `$RELEASE` the one that the website links."""
        self.file("logs/path/blood", "#!/bin/sh\nexit 1\n")
        self.file("examples/one/commands.sh", 'blood new a\necho "$RELEASE" >> "$LOG"\n')
        ran = self.ran("just", "example", "one")
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        new, tag = self.log.read_text().splitlines()[-2:]
        self.assertRegex(new, "^blood new /")
        self.assertEqual(tag, "v1.2.3-rust.4")

    def test_an_example_as_blood_new_makes_it(self):
        """Its sources are beside package.blood. What is refused does not count."""
        self.file("examples/two/package.blood", "")
        self.file("examples/two/refused/a.blood", 'test "elsewhere" {}\n')
        self.refused("examples/two/src/ has no test", "two")
        shutil.rmtree(self.root / "examples/two/refused")
        self.file("examples/two/main.blood", 'test "a" {}\n')
        ran = self.ran("just", "example", "two")
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)

    def test_what_an_example_can_leave_out(self):
        self.file("examples/two/src/main.blood", 'test "a" {}\n')
        ran = self.ran("just", "example", "two")
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertEqual(self.log.read_text().splitlines(), ["blood check examples/two", "blood test examples/two", "blood build examples/two", "main"])

    def test_what_fails(self):
        self.refused("no test has run", TESTS="0")
        self.refused("expected/too-soon.txt", SAYS=self.says("it is lent"))
        # Only what is known to stand behind the sentence is cut off.
        for says in ["it is borrowed (twice)", "it is borrowed — or not"]:
            self.refused("too_soon.blood: it is not known where the sentence ends", SAYS=self.says(says))
            self.refused("too_soon.blood: it is not known where the sentence ends", "one", "accept", SAYS=self.says(says))
        self.file("examples/one/refused/src/p;d.blood", "")
        self.refused("`p;d.blood`")
        (self.root / "examples/one/refused/src/p;d.blood").unlink()
        self.refused("`three`", "three")
        self.refused("`../lru`", "../lru")
        self.refused("`accpet`", "one", "accpet")
        self.file("examples/one/expected/main.txt", "goodbye\n")
        self.refused("expected/main.txt")
        self.file("examples/one/expected/main.txt", "hello\n")
        (self.root / "examples/one/expected/too-soon.txt").unlink()
        self.refused("expected/too-soon.txt")
        self.file("examples/one/expected/too-soon.txt", "rejected live_view: it is borrowed\n")
        self.file("examples/one/commands.sh", "false\ntrue\n")
        self.refused("commands.sh")
        self.file("examples/one/commands.sh", 'echo >> "$ROOT/examples/one/bridge/Cargo.toml"\n')
        self.refused("examples/one/bridge/Cargo.toml")

    def test_each_expected_file_is_compared(self):
        self.file("examples/one/expected/left.txt", "")
        for how in ["test", "accept"]:
            self.refused("nothing compares expected/left.txt", "one", how)
        self.file("examples/one/src/main.blood", 'test "a" { read("expected/left.txt") }\n')
        self.assertEqual(self.ran("just", "example", "one").returncode, 0)
        ran = self.ran("just", "example", "one", "accept")
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertIn("expected/left.txt is not written", ran.stdout)
        self.assertNotIn("expected/main.txt is not written", ran.stdout)

    def test_no_examples_is_an_error(self):
        shutil.rmtree(self.root / "examples")
        ran = self.ran("python3", "-I", ".github/ci/jobs.py")
        self.assertEqual((ran.returncode, ran.stdout), (1, ""))
        self.assertIn("`just examples` lists nothing", ran.stderr)

    def test_accept_writes_what_is_said_now(self):
        self.file("examples/one/expected/main.txt", "goodbye\n")
        (self.root / "examples/one/expected/too-soon.txt").unlink()
        ran = self.ran("just", "example", "one", "accept", SAYS=self.says("it is lent"))
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertEqual((self.root / "examples/one/expected/main.txt").read_text(), "hello\n")
        self.assertEqual((self.root / "examples/one/expected/too-soon.txt").read_text(), "rejected live_view: it is lent\n")


class Lists(unittest.TestCase):
    def just(self, *words):
        return subprocess.run(["just", *words], cwd=ROOT, check=True, capture_output=True, text=True).stdout

    def test_recipes_run_in_bash(self):
        """Some without a shebang have `<<<`, and `sh` is dash on Ubuntu."""
        settings = json.loads(self.just("--dump", "--dump-format", "json"))["settings"]
        self.assertEqual(settings["shell"], {"command": "bash", "arguments": ["-cu"]})

    def test_the_website_is_built_and_tested(self):
        recipe = self.just("--show", "site")
        self.assertRegex(recipe, r"(?m)^ *landing_page/test\.sh$")
        self.assertIn("landing_page/build.sh", recipe)

    def test_ports_are_the_folders(self):
        folders = {path.parent.parent.name for path in ROOT.glob("*/bridge/Cargo.toml")} - {"rust"}
        others = {line.split()[1] for line in self.just("--evaluate", "others").splitlines() if line.strip()}
        ports = self.just("ports").splitlines()
        self.assertEqual(sorted(ports), sorted(folders | others))
        self.assertNotIn("landing_page", ports)

    def test_no_suite_is_unlisted(self):
        lists = [self.just("--evaluate", "own"), self.just("--evaluate", "others"), self.just("ports").splitlines()]
        self.assertEqual(unlisted(ROOT, *lists), [])
        port = self.just("--show", "port")
        for runs in ["dirs+=(e2e/maps); for mode in $modes; do just _suite maps", "refused+=(refused-maps)"]:
            self.assertRegex(port, rf"(?m)^ *if \[\[ \$1 == indexmap \]\]; then .*{re.escape(runs)}")
        # A line that is gone from the lists, and folders that nobody has listed.
        own, others, ports = lists
        less = "".join(line for line in others.splitlines(True) if not line.startswith("net "))
        self.assertEqual(unlisted(ROOT, own, less, [name for name in ports if name != "net"]), ["e2e/net", "e2e/refused-net"])
        self.assertEqual(unlisted(ROOT, own, others, [name for name in ports if name != "lru"]), ["lru"])
        with tempfile.TemporaryDirectory() as copy:
            for name in ["rust", "lru", "new", "e2e/net", "e2e/maps", "e2e/refused-net", "e2e/kept", "e2e/new", "e2e/refused-new"]:
                (Path(copy) / name).mkdir(parents=True)
                (Path(copy) / name / "ratchet.tests").touch()
            self.assertEqual(unlisted(Path(copy), *lists), ["e2e/new", "e2e/refused-new", "new"])
            # A crate at the root has its refused uses in `e2e/`, but a suite there needs a line.
            for name in ["lru/bridge", "regex/bridge", "e2e/lru", "e2e/refused-lru", "e2e/refused-regex"]:
                (Path(copy) / name).mkdir(parents=True)
            self.assertEqual(unlisted(Path(copy), own, others.replace("refused-regex", ""), ports), ["e2e/lru", "e2e/new", "e2e/refused-new", "e2e/refused-regex", "new"])

    def test_a_shard_of_kinds_has_the_depth_of_all(self):
        whole = re.findall(r'^kinds depth="(\d+)"', (ROOT / "justfile").read_text(), re.M)
        shard = re.findall(r"just kinds \$\{2:\+(\d+) ", VERIFY.read_text())
        self.assertEqual(len(whole), 1)
        self.assertEqual(whole, shard)

    def test_the_page_names_no_release_itself(self):
        """The workflow `release` gives it its tag."""
        made = {"code_data.blood", "facts_data.blood", "map_data.blood", "speed_data.blood"}
        for path in [path for folder in ["app", "builder"] for path in (ROOT / "landing_page" / folder).glob("*.blood") if path.name not in made]:
            self.assertNotRegex(path.read_text(), r"v\d+\.\d+\.\d+-", path.name)


if __name__ == "__main__":
    unittest.main()
