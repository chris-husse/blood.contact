"""The scripts of the pipeline, each in a temporary folder with small stand-ins for what it calls.

Run from the root: python3 -I .github/ci/test_ci.py. It builds nothing.
"""
import json
import os
import re
import shutil
import socket
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CI = ROOT / ".github/ci"
# Nothing of this machine: no pair of a compiler, no settings of git. Git takes a submodule from a folder only if asked.
ENV = {name: value for name, value in os.environ.items() if not name.startswith(("BLOOD_", "GIT_"))} | {
    "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
    "GIT_CONFIG_COUNT": "3", "GIT_CONFIG_KEY_0": "protocol.file.allow", "GIT_CONFIG_VALUE_0": "always",
    "GIT_CONFIG_KEY_1": "user.name", "GIT_CONFIG_VALUE_1": "test", "GIT_CONFIG_KEY_2": "user.email", "GIT_CONFIG_VALUE_2": "test@localhost",
}


class Case(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.root)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.env = ENV | {"PATH": f"{self.root / 'path'}:{ENV['PATH']}", "HOME": str(self.root / "home"), "LOG": str(self.root / "log")}

    def file(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        path.chmod(0o755)

    def run_in(self, folder, *command, **more):
        return subprocess.run(command, cwd=folder, env=self.env, capture_output=True, text=True, **more)

    def git(self, folder, *words):
        ran = self.run_in(folder, "git", *words)
        self.assertEqual(ran.returncode, 0, ran.stderr)
        return ran.stdout.strip()

    def commit(self, folder):
        self.git(folder, "init", "-q", "-b", "main")
        self.git(folder, "add", "-A")
        self.git(folder, "commit", "-qm", "test")


class Jobs(Case):
    def jobs(self, ports="lru\nweb\n", parts="kinds 0/8\nwasm\n"):
        self.file("path/just", f"#!/bin/sh\ncase $* in ports) printf '{ports}' ;; examples) ls examples ;; _tested*) ;; *) exit 1 ;; esac\n")
        self.file("repo/examples/one/src/main.blood", 'test "a" {}\n')
        self.file("repo/omc/bin/verify", f"#!/bin/sh\n[ \"$*\" = --list ] && printf '{parts}'\n")
        return self.run_in(self.repo, "python3", "-I", CI / "jobs.py")

    def test_jobs_of_this_repository(self):
        ran = self.run_in(ROOT, "python3", "-I", CI / "jobs.py")
        self.assertEqual(ran.returncode, 0, ran.stderr)
        self.assertEqual(len(ran.stdout.splitlines()), 1)
        jobs = json.loads(ran.stdout)
        parts = self.run_in(ROOT, "omc/bin/verify", "--list").stdout.splitlines()
        ports = self.run_in(ROOT, "just", "ports").stdout.splitlines()
        imports = [path.name for path in ROOT.glob("tests/imports/*") if path.is_dir()]
        examples = self.run_in(ROOT, "just", "examples").stdout.splitlines()
        self.assertTrue(parts and ports and examples)
        want = [("check", "just check")]
        want += [(f"verify: {part}", f"omc/bin/verify --part {part}") for part in parts]
        want += [(f"crate: {name}", f"just port {name}") for name in ports]
        want += [(f"crate: {name}", f"just import {name}") for name in imports]
        want += [(f"example: {name}", f"just example {name}") for name in examples]
        want += [("site", "just site")]
        self.assertEqual(sorted((job["name"], job["command"]) for job in jobs), sorted(want))
        # Only the website is kept, and only its job has packages of its own.
        self.assertEqual({tuple(job) for job in jobs if job["name"] != "site"}, {("name", "command")})
        site = next(job for job in jobs if job["name"] == "site")
        self.assertEqual(site, {"name": "site", "command": "just site", "packages": "xvfb libgl1-mesa-dri", "keeps": "landing_page/dist"})
        self.assertEqual(len({job["name"] for job in jobs}), len(jobs))
        # A matrix has no more.
        self.assertLess(len(jobs), 256)

    def test_what_publishes(self):
        """Nothing before the approval, nothing of a pull request, and only what has passed its test."""
        text = (ROOT / ".github/workflows/release.yml").read_text()
        jobs = dict(re.findall(r"(?ms)^  ([\w-]+):\n(.*?)(?=^  \S|\Z)", text.split("\njobs:\n")[1]))
        self.assertEqual(re.search(r"(?m)^  push:\n(.*)\n", text)[1], "    branches: [main]")
        self.assertIn("    needs: [plan, linux-x86_64, windows-x86_64, rust-tools]\n", jobs["test"])
        self.assertIn(".github/ci/run.sh .github/ci/release.sh logs/release", scripts(jobs["test"]))
        self.assertIn("    needs: [plan, test]\n    if: github.event_name == 'push'\n", jobs["approve"])
        self.assertIn("    environment: release\n", jobs["approve"])
        for name, needs in [("publish", "approve"), ("install", "publish"), ("site", "install")]:
            self.assertIn(f"    needs: [plan, {needs}]\n", jobs[name])
            self.assertNotIn("    if: a", jobs[name])
        self.assertLess(jobs["publish"].index("may-publish.sh"), jobs["publish"].index("gh release create"))
        self.assertEqual({name for name, job in jobs.items() if ": write" in job}, {"publish", "site"})
        self.assertEqual({name for name, job in jobs.items() if "gh release" in job or "deploy-pages" in job}, {"publish", "site"})

    def may_publish(self, reviewers="1", last="v1.2.3-rust.3", now="ahead", green="success"):
        self.file("path/gh", f"""#!/bin/sh
case $2 in
    */environments/release) echo {reviewers} ;;
    */releases*) echo {last} ;;
    */compare/{last}...new) echo {now} ;;
    */check-runs*) if [ -e "$HOME" ]; then echo {green}; fi; mkdir -p "$HOME" ;;
    *) exit 1 ;;
esac
""")
        self.env |= {"GITHUB_REPOSITORY": "a/b", "GITHUB_SHA": "new", "WAIT": "0"}
        return self.run_in(self.root, ROOT / ".github/release/may-publish.sh")

    def test_what_may_be_published(self):
        """It waits for `all green`, which has no result at first."""
        ran = self.may_publish()
        self.assertEqual((ran.returncode, ran.stdout), (0, "waiting for `all green`\n"), ran.stderr)
        self.assertEqual(self.may_publish(last="").returncode, 0)
        for more, says in [({"reviewers": "0"}, "nobody has to approve"), ({"now": "behind"}, "is not newer"), ({"now": "identical"}, "is not newer"), ({"green": "failure"}, "is: failure")]:
            with self.subTest(more):
                ran = self.may_publish(**more)
                self.assertEqual(ran.returncode, 1)
                self.assertIn(says, ran.stderr)

    def test_pack(self):
        for name in ["pack.sh", "install.sh", "install.ps1", "notes.md"]:
            self.file(f"repo/.github/release/{name}", (ROOT / ".github/release" / name).read_text())
        for name in ["sh", "ps1"]:
            self.file(f"repo/blood-fork/tools/install/install.{name}", "blood's own")
        made = ["blood-1.2.3-linux-x86_64.tar.gz", "blood-1.2.3-windows-x86_64.zip", "rust-tools-linux-x86_64.tar.gz"]
        for name in made:
            self.file(f"dist/{name}", name)
        pack = lambda tag: self.run_in(self.repo, ".github/release/pack.sh", tag, self.root / "dist")
        # A second time it gives the same.
        for _ in range(2):
            self.assertEqual(pack("v1.2.3-rust.4").returncode, 0)
            files = {path.name: path.read_text() for path in (self.root / "dist").iterdir()}
            self.assertEqual(set(files), {*made, "install.sh", "install.ps1", "notes.md", "blood-install.sh", "blood-install.ps1", "SHA256SUMS.txt"})
            self.assertEqual({line.split()[1] for line in files["SHA256SUMS.txt"].splitlines()}, set(files) - {"SHA256SUMS.txt"})
        self.assertIn("tag=v1.2.3-rust.4\n", files["install.sh"])
        self.assertIn("$tag = 'v1.2.3-rust.4'\n", files["install.ps1"])
        self.assertNotRegex(files["install.sh"] + files["install.ps1"] + files["notes.md"], "@[A-Z]+@")
        self.assertEqual(pack("v1.2.3").returncode, 1)
        self.assertEqual(pack("v1.2.4-rust.4").returncode, 1)
        (self.root / "dist" / made[2]).unlink()
        self.assertIn("there is no rust-tools", pack("v1.2.3-rust.4").stderr)

    def test_release_is_what_all_is_tested_with(self):
        """By the command on the page, whose files come from the folder, as nothing is published yet."""
        address = "https://github.com/chris-husse-official/blood.contact/releases/download/v1/install.sh"
        self.assertIn(address.replace("/v1/", "/$RELEASE/"), (ROOT / "examples/start/commands.sh").read_text())
        self.file("repo/.github/ci/release.sh", (CI / "release.sh").read_text())
        self.file("repo/examples/start/commands.sh", f"curl -fsSL --proto '=https' {address} | sh\n")
        self.file("repo/examples/crates/expected/main.txt", "a word\n")
        self.file("dist/install.sh", 'at=$HOME/.blood-rust; mkdir -p "$at/bin" "$at/v1/default/std-store"; [ -n "${NO_STORE:-}" ] || touch "$at/v1/default/std-store/sysroot.k2"\n'
                  'printf \'#!/bin/sh\\n[ "$1" = run ] || { echo the release; exit; }\\n[ -z "$BLOOD_RUST_TOOLS$BLOOD_STD_STORE" ] && echo "$SAYS"\\n\' > "$at/bin/blood"; chmod +x "$at/bin/blood"\n')
        self.file("path/just", '#!/usr/bin/env bash\nif [[ $1 == examples ]]; then echo one; echo two; exit; fi\necho "$* with $("$BLOOD_COMPILER")"; [[ -e $BLOOD_STD_STORE/sysroot.k2 && $BLOOD_RUST_TOOLS == */v1/default && "$*" != "$FAILS" ]]\n')
        self.commit(self.repo)
        # What the action `setup` has set.
        self.env |= {"BLOOD_COMPILER": "/bin/false", "BLOOD_STD_STORE": "/nowhere", "BLOOD_RUST_TOOLS": "/nowhere", "FAILS": "", "SAYS": "a word", "RELEASE": "v1"}
        run = lambda: self.run_in(self.repo, "bash", ".github/ci/release.sh", self.root / "dist")
        ran = run()
        self.assertEqual((ran.returncode, ran.stdout.splitlines()), (0, ["release: a crate works", "example one with the release", "example two with the release", "site with the release", "release: v1 has passed"]), ran.stderr)
        for more in [{"FAILS": "example one"}, {"FAILS": "site"}, {"SAYS": "another"}, {"NO_STORE": "1"}, {"RELEASE": ""}]:
            with self.subTest(more):
                before = self.env
                self.env = before | more
                self.assertNotEqual(run().returncode, 0)
                self.env = before

    def test_no_crates_is_an_error(self):
        ran = self.jobs(ports="")
        self.assertEqual((ran.returncode, ran.stdout), (1, ""))
        self.assertIn("`just ports` lists nothing", ran.stderr)

    def test_no_examples_is_an_error(self):
        self.jobs()
        shutil.rmtree(self.repo / "examples/one")
        ran = self.run_in(self.repo, "python3", "-I", CI / "jobs.py")
        self.assertEqual((ran.returncode, ran.stdout), (1, ""))
        self.assertIn("`just examples` lists nothing", ran.stderr)

    def test_no_parts_is_an_error(self):
        ran = self.jobs(parts="")
        self.assertEqual((ran.returncode, ran.stdout), (1, ""))
        self.assertIn("`omc/bin/verify --list` lists nothing", ran.stderr)

    def test_imported_crates_have_jobs(self):
        self.file("repo/tests/imports/jiff/package.blood", "")
        self.file("repo/tests/imports/README.md", "")
        ran = self.jobs()
        self.assertEqual(ran.returncode, 0, ran.stderr)
        self.assertIn({"name": "crate: jiff", "command": "just import jiff"}, json.loads(ran.stdout))
        self.file("repo/tests/imports/lru/package.blood", "")
        ran = self.jobs()
        self.assertEqual((ran.returncode, ran.stdout), (1, ""))
        self.assertIn("`lru`", ran.stderr)

    def test_other_names_are_refused(self):
        for name in ["a b", "a;b", "$(a)", "ä"]:
            with self.subTest(name):
                ran = self.jobs(ports=f"lru\n{name}\n")
                self.assertEqual((ran.returncode, ran.stdout), (1, ""))
                self.assertIn(f"`{name}`", ran.stderr)
        self.file("repo/tests/imports/a b/package.blood", "")
        self.assertIn("`a b`", self.jobs().stderr)


class Run(Case):
    def setUp(self):
        super().setUp()
        self.file("fork/a", "a\n")
        self.commit(self.root / "fork")
        self.file("repo/ratchet.tests", "one\n")
        self.file("repo/.gitignore", "logs/\n")
        self.git(self.repo, "init", "-q")
        self.git(self.repo, "submodule", "--quiet", "add", self.root / "fork", "blood-fork")
        self.commit(self.repo)

    def ran(self, text):
        self.file("command", "#!/usr/bin/env bash\n" + text)
        return self.run_in(self.repo, CI / "run.sh", f"{self.root / 'command'} more words")

    def test_unchanged_tree(self):
        ran = self.ran('echo "$# $*"')
        self.assertEqual((ran.returncode, ran.stdout), (0, "2 more words\n"), ran.stderr)

    def test_changed_tree_is_refused(self):
        ran = self.ran("echo two >> ratchet.tests")
        self.assertEqual(ran.returncode, 1)
        self.assertIn(" M ratchet.tests", ran.stdout)
        self.assertIn("\n+two\n", ran.stdout)

    def test_new_file_is_refused(self):
        ran = self.ran("echo > new.tests")
        self.assertEqual(ran.returncode, 1)
        self.assertIn("?? new.tests", ran.stdout)

    def test_submodule_and_ignored_files_do_not_count(self):
        ran = self.ran("mkdir logs; echo > logs/a; echo b >> blood-fork/a; echo > blood-fork/b; git -C blood-fork commit -qam b")
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)

    def test_failed_command_keeps_its_exit(self):
        ran = self.ran("echo two >> ratchet.tests; exit 7")
        self.assertEqual(ran.returncode, 7)
        self.assertEqual(ran.stdout.splitlines()[-1], f"To repeat it: {self.root / 'command'} more words")


class Compiler(Case):
    """`compiler.sh` with a fork whose installer and whose `just blood` are stand-ins."""

    def setUp(self):
        super().setUp()
        self.file("fork/tools/install/install.sh", 'echo "install $*" >> "$LOG"\n')
        self.commit(self.root / "fork")
        self.file("repo/omc/bin/blood.sh", (ROOT / "omc/bin/blood.sh").read_text())
        self.git(self.repo, "init", "-q")
        self.git(self.repo, "submodule", "--quiet", "add", f"file://{self.root / 'fork'}", "blood-fork")
        self.commit(self.repo)
        self.made = self.root / "clone/logs/compiler.tar.zst"

    def compiler(self, just):
        """Runs it in a fresh clone, as on GitHub."""
        self.file("path/just", '#!/bin/sh\necho "just $*" >> "$LOG"\n' + just)
        self.git(self.root, "clone", "-q", self.repo, "clone")
        return self.run_in(self.root / "clone", CI / "compiler.sh")

    def test_pair_is_packed(self):
        ran = self.compiler("""
printf '#!/bin/sh\\necho "the compiler: $*"\\n' > "$BLOOD_COMPILER"; chmod +x "$BLOOD_COMPILER"
mkdir "$BLOOD_STD_STORE"; echo > "$BLOOD_STD_STORE/sysroot.k2"; touch -d 2026-01-01T00:00:00.123456789Z "$BLOOD_STD_STORE/sysroot.k2"
""")
        self.assertEqual(ran.returncode, 0, ran.stderr)
        self.assertIn("the compiler: --version", ran.stdout)
        version = re.search(r"install\.sh --version (\S+)", (ROOT / "omc/bin/blood.sh").read_text())[1]
        self.assertEqual((self.root / "log").read_text(), f"install --version {version}\njust blood\n")
        self.assertEqual([path.name for path in self.made.parent.glob("compiler*")], [self.made.name])
        out = self.root / "out"
        out.mkdir()
        self.assertEqual(self.run_in(out, "tar", "--zstd", "-xf", self.made).returncode, 0)
        self.assertTrue(os.access(out / "blood-ci", os.X_OK))
        self.assertEqual((out / "std-ci/sysroot.k2").stat().st_mtime_ns % 10**9, 123456789)

    def test_half_a_pair_is_not_packed(self):
        for just in ['echo > "$BLOOD_COMPILER"; exit 1', 'echo "exit 0" > "$BLOOD_COMPILER"; chmod +x "$BLOOD_COMPILER"']:
            with self.subTest(just):
                self.assertNotEqual(self.compiler(just).returncode, 0)
                self.assertFalse(self.made.exists())
                shutil.rmtree(self.root / "clone")

    def test_commit_that_nobody_has_pushed(self):
        self.git(self.repo / "blood-fork", "commit", "-q", "--allow-empty", "-m", "here only")
        commit = self.git(self.repo / "blood-fork", "rev-parse", "HEAD")
        self.git(self.repo, "commit", "-qam", "fork")
        ran = self.compiler("exit 1")
        self.assertEqual(ran.returncode, 1)
        self.assertIn(f"blood-fork is at {commit}, which is not on GitHub. Push it to blood-rustc first.", ran.stderr)
        self.assertFalse((self.root / "log").exists())

    def test_another_failure_to_fetch_is_not_called_that(self):
        (self.root / "fork").rename(self.root / "gone")
        ran = self.compiler("exit 1")
        self.assertNotEqual(ran.returncode, 0)
        self.assertNotIn("not on GitHub", ran.stderr)


class Key(Case):
    """The key of the cached pair: all that it is made from, and nothing else."""

    JUST = "blood := 'x'\n\n# Builds it\nblood:\n    #!/bin/sh\n    build\n\n    store\n\n# Another\nother:\n    echo\n"

    def setUp(self):
        super().setUp()
        self.git(self.repo, "init", "-q")
        self.file("repo/.github/ci/compiler.sh", "a\n")
        self.file("repo/omc/bin/blood.sh", "b\n")
        self.file("repo/justfile", self.JUST)
        self.fork("1")

    def fork(self, digit):
        self.git(self.repo, "update-index", "--add", "--cacheinfo", f"160000,{digit * 40},blood-fork")
        self.git(self.repo, "commit", "-qm", "fork")

    def key(self):
        ran = self.run_in(self.repo, "python3", "-I", CI / "key.py")
        self.assertEqual(ran.returncode, 0, ran.stderr)
        return ran.stdout

    def test_what_changes_the_key(self):
        first = self.key()
        self.assertRegex(first, rf"^compiler-{'1' * 40}-[0-9a-f]{{64}}\n$")
        seen = {first}
        for name, text in [
            (".github/ci/compiler.sh", "b\n"), ("omc/bin/blood.sh", "c\n"),
            ("justfile", self.JUST.replace("    build", "    build -O")), ("justfile", self.JUST.replace("    store", "    store 2")),
        ]:
            with self.subTest(name=name, text=text):
                before = (self.repo / name).read_text()
                self.file(f"repo/{name}", text)
                self.assertNotIn(self.key(), seen)
                seen.add(self.key())
                self.file(f"repo/{name}", before)
                self.assertEqual(self.key(), first)
        self.fork("2")
        self.assertIn(f"compiler-{'2' * 40}-", self.key())

    def test_what_does_not(self):
        first = self.key()
        self.file("repo/justfile", self.JUST.replace("    echo", "    echo 2").replace("'x'", "'y'") + "\nmore:\n    true\n")
        self.assertEqual(self.key(), first)

    def test_line_of_spaces_ends_no_recipe(self):
        spaces = self.JUST.replace("    build\n\n", "    build\n   \n")
        keys = []
        for text in [spaces, spaces.replace("    store", "    store 2")]:
            self.file("repo/justfile", text)
            keys.append(self.key())
        self.assertNotEqual(*keys)

    def test_no_recipe_is_an_error(self):
        for text in ["", self.JUST.replace("\nblood:", "\nblood2:"), "blood:\n\nother:\n    echo\n", self.JUST.replace("\nblood:", "\nblood: other")]:
            with self.subTest(text):
                self.file("repo/justfile", text)
                ran = self.run_in(self.repo, "python3", "-I", CI / "key.py")
                self.assertEqual((ran.returncode, ran.stdout), (1, ""))
                self.assertIn("recipe `blood`", ran.stderr)

    def test_recipe_of_this_repository(self):
        ran = self.run_in(ROOT, "python3", "-I", CI / "key.py")
        self.assertEqual(ran.returncode, 0, ran.stderr)


class Site(Case):
    """`just site` with a build and a test that are stand-ins."""

    def setUp(self):
        super().setUp()
        for name in ["justfile", "omc/omc.just"]:
            self.file(f"repo/{name}", (ROOT / name).read_text())
        self.file("repo/.gitignore", "dist/\n")
        self.file("repo/omc/bin/blood.sh", "")
        self.file("repo/landing_page/page", "page\n")
        self.file("repo/landing_page/test.sh", '#!/bin/sh\necho "test $(cat "$(dirname "$0")/dist/page")" >> "$LOG"\n')
        self.git(self.repo, "init", "-q")

    def site(self, more=""):
        """Runs it: what it gives back, and what the stand-ins wrote down."""
        self.file("repo/landing_page/build.sh", f"""#!/usr/bin/env bash
cd "$(dirname "$0")"; echo "build $PWD $BLOOD_CACHE_DIR [$RUSTC_WRAPPER$BLOOD_RUSTC_CACHE]" >> "$LOG"
mkdir -p dist; cp page dist/
{more}
""")
        (self.root / "log").write_text("")
        self.env |= {"RUSTC_WRAPPER": "a-cache", "BLOOD_RUSTC_CACHE": "a-cache"}
        ran = self.run_in(self.repo, "just", "site")
        log = (self.root / "log").read_text().splitlines()
        return ran, [line.split() for line in log if line.startswith("build")], [line for line in log if line.startswith("test")]

    def test_two_builds_share_nothing(self):
        ran, builds, tests = self.site()
        self.assertEqual((ran.returncode, tests), (0, ["test page"]), ran.stdout + ran.stderr)
        self.assertEqual(len(builds), 2)
        self.assertIn(str(self.repo.resolve() / "landing_page"), [build[1] for build in builds])
        for at in [1, 2]:
            self.assertEqual(len({build[at] for build in builds}), 2)
        self.assertEqual([build[3] for build in builds], ["[]", "[]"])

    def test_another_second_build_is_refused(self):
        for more in ['echo "$PWD" > dist/page', '[[ $PWD == */repo/* ]] || touch dist/more', '[[ $PWD == */repo/* ]] || rm dist/page']:
            with self.subTest(more):
                ran, _, tests = self.site(more)
                self.assertNotEqual(ran.returncode, 0)
                self.assertIn("two builds of the same files differ", ran.stdout)
                if more.startswith("echo"):
                    self.assertRegex(ran.stdout, r"site: \./page differs from byte \d+ on:\n\d+ bytes, sha256 [0-9a-f]{64}  -\n0")
                self.assertEqual(tests, [])
                shutil.rmtree(Path(re.search(r"The second is in (.*)/copy/", ran.stdout)[1]))

    def test_failed_build_or_test_fails(self):
        for more in ['echo why; exit 1', '[[ $PWD == */repo/* ]] || { echo why; exit 1; }']:
            with self.subTest(more):
                ran, _, tests = self.site(more)
                self.assertNotEqual(ran.returncode, 0)
                self.assertIn("\nwhy\n", ran.stdout)
                self.assertEqual(tests, [])
        self.file("repo/landing_page/test.sh", "#!/bin/sh\nexit 1\n")
        self.assertNotEqual(self.site()[0].returncode, 0)


class SiteTest(Case):
    """landing_page/test.sh with a `node` that is a stand-in: $PARTS are all, $PART is one that does $DOES, and $WEBGL is what WebGL2 needs."""

    NODE = """#!/usr/bin/env bash
if [[ $2 == parts ]]; then printf '%s\n' $PARTS; exit; fi
echo "$2" >> "$LOG"
if [[ $2 == webgl2 ]]; then eval "$WEBGL"; exit; fi
if [[ $2 == "$PART" ]]; then eval "$DOES"; fi
echo "all passed"
"""

    def setUp(self):
        super().setUp()
        self.file("repo/test.sh", (ROOT / "landing_page/test.sh").read_text())
        self.file("repo/test/page.mjs", (ROOT / "landing_page/test/page.mjs").read_text())
        self.file("repo/dist/index.html", "")
        self.file("path/node", self.NODE)
        self.file("path/Xvfb", '#!/bin/sh\necho "Xvfb" >> "$LOG"\necho 77 >&3\nexec sleep 60\n')
        self.env = {name: value for name, value in self.env.items() if name not in ("DISPLAY", "GITHUB_ACTIONS", "LIBGL_ALWAYS_SOFTWARE")}
        with socket.socket() as free:
            free.bind(("127.0.0.1", 0))
            self.env |= {"PORT": str(free.getsockname()[1]), "PART": "", "DOES": "", "WEBGL": "true", "PARTS": "live art wide phone nogl map"}

    def ran(self, **more):
        (self.root / "log").write_text("")
        self.env |= more
        ran = self.run_in(self.repo, "./test.sh")
        return ran, (self.root / "log").read_text().splitlines()

    def test_all_parts_run(self):
        ran, calls = self.ran()
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertEqual(sorted(calls), ["art", "live", "map", "nogl", "phone", "webgl2", "wide"])
        self.assertIn("\n6 of 6 parts passed\n", ran.stdout)

    def test_part_that_did_not_pass(self):
        for does in ["echo 1 failed; exit 1", "exit 1", "exit 0", "echo all passed; exit 1"]:
            with self.subTest(does):
                ran, _ = self.ran(PART="wide", DOES=does)
                self.assertEqual(ran.returncode, 1)
                self.assertIn("FAILED: wide\n", ran.stdout)
                self.assertIn("\n5 of 6 parts passed\n", ran.stdout)

    def test_list_of_the_parts(self):
        """page.mjs has it, and refuses another name."""
        page = ROOT / "landing_page/test/page.mjs"
        node = lambda *words: self.run_in(self.root, shutil.which("node", path=ENV["PATH"]), page, *words)
        self.assertEqual(node("parts").stdout.split(), ["live", "art", "wide", "phone", "nogl", "map"])
        ran = node("more", "about:blank")
        self.assertEqual((ran.returncode, ran.stdout), (1, "there is no part `more`\n"))
        ran, calls = self.ran(PARTS="live more")
        self.assertEqual((ran.returncode, sorted(calls)), (0, ["live", "more", "webgl2"]), ran.stdout)
        ran, calls = self.ran(PARTS="")
        self.assertEqual((ran.returncode, calls), (1, []))
        self.assertIn("names no parts", ran.stdout)

    def test_log_of_a_part_that_hangs(self):
        """What it waits for is there before it ends."""
        self.env |= {"PART": "wide", "DOES": 'echo "wait for more"; read -r < "$GO"', "GO": str(self.root / "go")}
        os.mkfifo(self.root / "go")
        with subprocess.Popen(["./test.sh"], cwd=self.repo, env=self.env, stdout=subprocess.PIPE, text=True) as ran:
            for line in ran.stdout:
                if line == "wide: wait for more\n":
                    break
            else:
                self.fail("it is not in the log")
            (self.root / "go").write_text("\n")
            self.assertIn("6 of 6 parts passed\n", ran.stdout.read())
        self.assertEqual(ran.returncode, 0)

    def test_firefox_that_ends_early(self):
        (self.repo / "target").mkdir()
        (self.repo / "target/facts.json").write_text('{"map": {}}')
        (self.repo / "target/code.json").write_text("{}")
        node = shutil.which("node", path=ENV["PATH"])
        self.file("firefox", "#!/bin/sh\necho why >&2\nexit 3\n")
        for firefox, says in [("firefox", "has ended by itself: exit 3\nwhy\n"), ("none", "does not start: ")]:
            with self.subTest(firefox):
                self.env["FIREFOX_GL"] = str(self.root / firefox)
                ran = self.run_in(self.repo, node, "test/page.mjs", "live", "about:blank")
                self.assertEqual(ran.returncode, 1)
                self.assertIn(f"FAIL Firefox {says}", ran.stdout)

    def test_webgl_from_the_software_renderer(self):
        ran, calls = self.ran(WEBGL="[[ ${LIBGL_ALWAYS_SOFTWARE:-} ]]")
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        self.assertNotIn("Xvfb", calls)
        # Only on GitHub it starts a display.
        ran, calls = self.ran(WEBGL="[[ ${DISPLAY:-} == :77 ]]", GITHUB_ACTIONS="true")
        self.assertEqual((ran.returncode, calls[:3]), (0, ["webgl2", "Xvfb", "webgl2"]), ran.stdout + ran.stderr)

    def test_no_webgl_is_a_failure(self):
        ran, calls = self.ran(WEBGL="echo why; false")
        self.assertEqual((ran.returncode, calls), (1, ["webgl2", "webgl2"]))
        self.assertIn("\nwhy\nFAILED: Firefox draws no WebGL2.", ran.stdout)
        (self.root / "path/Xvfb").write_text("#!/bin/sh\necho no screen >&2\nexit 1\n")
        ran, calls = self.ran(GITHUB_ACTIONS="true")
        self.assertEqual((ran.returncode, calls), (1, ["webgl2"]))
        self.assertIn("FAILED: Xvfb gives no X display:\nno screen\n", ran.stdout)


class AllGreen(Case):
    def green(self, needs):
        return self.run_in(self.root, "python3", "-I", CI / "all-green.py", input=json.dumps(needs))

    def test_all_green(self):
        good = {"list": {"result": "success", "outputs": {"jobs": "[]"}}, "run": {"result": "success", "outputs": {}}}
        ran = self.green(good)
        self.assertEqual(ran.returncode, 0, ran.stdout + ran.stderr)
        for result in ["failure", "cancelled", "skipped", "", "other"]:
            with self.subTest(result):
                ran = self.green(good | {"run": {"result": result}})
                self.assertEqual((ran.returncode, ran.stdout), (1, f"run: {result}\n"))
        ran = self.green(good | {"run": {}})
        self.assertEqual((ran.returncode, ran.stdout), (1, "run: no result\n"))
        ran = self.green({})
        self.assertEqual((ran.returncode, ran.stdout), (1, "no job has run\n"))


def scripts(text):
    """What each `run:` of a workflow or an action gives to the shell. A job or a default of that name has no text beside it."""
    found, lines = [], text.splitlines()
    for at, line in enumerate(lines):
        if step := re.match(r"( *(?:- )?)run: (\S.*)", line):
            more = []
            for next_line in lines[at + 1:]:
                if next_line.strip() and len(next_line) - len(next_line.lstrip()) <= len(step[1]):
                    break
                more.append(next_line.strip())
            found.append("\n".join([step[2], *more] if step[2] != "|" else more))
    return found


class Workflow(Case):
    def test_workflow_has_no_rights(self):
        self.assertEqual(scripts("  run:\n    a: ${{ b }}\n    - run: c ${{ d }}\n      e: f\n    - run: |\n        g\n\n        h\n    - i"), ["c ${{ d }}", "g\n\nh"])
        for path in (ROOT / ".github").rglob("*.y*ml"):
            if path.name == "dependabot.yml":
                continue
            with self.subTest(path.name):
                text = path.read_text()
                self.assertNotRegex(text, r"\bsecrets\b")
                self.assertTrue(scripts(text))
                for script in scripts(text):
                    self.assertNotIn("${{", script)
                if path.parent.name == "workflows":
                    self.assertRegex(text, r"(?m)^permissions:\n  contents: read\n(?! )")
                for step in re.split(r"(?m)^ +- ", text):
                    if "uses: actions/checkout@" in step:
                        self.assertRegex(step, r"(?m)^ +persist-credentials: false$")

    def test_each_job_of_the_matrix_runs_by_itself(self):
        text = (ROOT / ".github/workflows/pull-request.yml").read_text()
        job = re.search(r"(?ms)^  run:\n.*?(?=^  \S)", text.split("\njobs:\n")[1])[0]
        self.assertIn("\n      fail-fast: false\n", job)
        # No job has rights of its own.
        self.assertEqual(text.count("permissions:"), 1)
        self.assertIn("\n          COMMAND: ${{ matrix.job.command }}\n", job)
        self.assertEqual(scripts(job), ['.github/ci/run.sh "$COMMAND"'])
        self.assertIn("\n          packages: ${{ matrix.job.packages }}\n", job)
        # Only the step that keeps what a job has made has a condition, and it comes after the command.
        self.assertEqual(re.findall(r"\bif: (.*)", job), ["always() && matrix.job.keeps"])
        keep = job.split('run.sh "$COMMAND"')[1]
        for line in ["- if: always() && matrix.job.keeps", "path: ${{ matrix.job.keeps }}", "if-no-files-found: warn", "retention-days: 7"]:
            self.assertIn(f" {line}\n", keep)

    def test_missing_tool_ends_the_setup(self):
        step = next(script for script in scripts((ROOT / ".github/actions/setup/action.yml").read_text()) if "for tool in" in script)
        tools = re.search(r"for tool in (.*?);", step)[1].split()
        bash = shutil.which("bash")
        self.env["PATH"] = str(self.root / "path")
        said = {"awk": "GNU Awk"}
        for tool in tools:
            self.file(f"path/{tool}", f"#!{bash}\necho '{said.get(tool, tool)} 1'; echo more\n")
        run = [bash, "--noprofile", "--norc", "-eo", "pipefail", "-c", step]
        ran = self.run_in(self.root, *run)
        self.assertEqual((ran.returncode, ran.stdout.splitlines()), (0, [f"{tool}: {said.get(tool, tool)} 1" for tool in tools]), ran.stderr)
        self.file("path/awk", f"#!{bash}\necho 'mawk 1.3.4'\n")
        ran = self.run_in(self.root, *run)
        self.assertNotEqual(ran.returncode, 0)
        self.assertIn("awk is not gawk", ran.stderr)
        self.file("path/awk", f"#!{bash}\necho 'GNU Awk 5'\n")
        (self.root / "path" / tools[0]).unlink()
        self.assertNotEqual(self.run_in(self.root, *run).returncode, 0)

    def test_workflow_is_safe(self):
        files = [path for folder in ["workflows", "actions"] for path in (ROOT / ".github" / folder).rglob("*.y*ml")]
        names = {path.relative_to(ROOT / ".github").as_posix() for path in files}
        self.assertLessEqual({"workflows/pull-request.yml", "actions/setup/action.yml"}, names)
        for path in files:
            with self.subTest(path.name):
                text = path.read_text()
                for used in re.findall(r"\buses:\s*(\S+)", text):
                    if not used.startswith("./"):
                        self.assertRegex(used, r"^[\w./-]+@[0-9a-f]{40}$")
                self.assertNotIn("pull_request_target", text)
                self.assertNotIn("continue-on-error", text)

    def test_all_green_needs_every_job(self):
        text = (ROOT / ".github/workflows/pull-request.yml").read_text()
        jobs = re.findall(r"^  ([\w-]+):$", text.split("\njobs:\n")[1], re.M)
        last = text.split("\n  all-green:\n")[1]
        self.assertIn("    name: all green\n", last)
        self.assertIn("    if: always()\n", last)
        needs = re.search(r"^    needs: \[(.*)\]$", last, re.M)[1].split(", ")
        self.assertEqual(sorted([*needs, "all-green"]), sorted(jobs))


if __name__ == "__main__":
    unittest.main()
