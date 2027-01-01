"""Shared helpers for the repo index tests: loading the extensionless scripts,
building a fake index remote, and writing entries. Example names only."""

import base64
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

SKILLS = Path(__file__).parent.parent / "skills"
FINDER = SKILLS / "repo-finder" / "scripts" / "repo-finder"
INDEX_URL = "https://github.com/example-org/repo-index.git"


def load_script(path: Path):
    name = path.name.replace("-", "_")
    loader = importlib.machinery.SourceFileLoader(name, str(path))
    module = importlib.util.module_from_spec(
        importlib.util.spec_from_loader(name, loader))
    before, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = before
    return module


def git(*args, cwd) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    assert r.returncode == 0, f"git {args}: {r.stderr}"
    return r.stdout.strip()


def entry(full_name: str, repo_id: int, **over) -> dict:
    github = {"id": repo_id, "full_name": full_name,
              "url": f"https://github.com/{full_name}", "visibility": "public",
              "archived": False, "fork": False, "default_branch": "main",
              "description": None, "topics": [], "languages": {"Python": 100}}
    curated = {"summary": f"Summary of {full_name}.", "topics": ["example"],
               "kind": "active", "status": "draft", "readme_sha": None}
    for key, value in over.items():
        if key.startswith("curated_"):
            curated[key.removeprefix("curated_")] = value
        elif key in curated and key != "topics":
            curated[key] = value
        else:
            github[key] = value
    return {"github": github, "curated": curated}


def write_entry(root: Path, item: dict) -> Path:
    path = root / "repos" / f"{item['github']['full_name']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(item, indent=2) + "\n")
    return path


def build_index(tmp: Path, monkeypatch, entries=()) -> dict:
    """A bare origin, a clone of it, and a second clone acting as another
    machine. `insteadOf` sends the configured GitHub URL to the bare repo."""
    bare = tmp / "remote" / "repo-index.git"
    bare.parent.mkdir()
    git("init", "-q", "--bare", "-b", "main", str(bare), cwd=tmp)
    gitconfig = tmp / "gitconfig"
    gitconfig.write_text(
        "[user]\n\tname = t\n\temail = t@example.com\n"
        f'[url "{bare}"]\n\tinsteadOf = {INDEX_URL}\n')
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(gitconfig))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    other = tmp / "other-machine"
    git("clone", "-q", INDEX_URL, str(other), cwd=tmp)
    git("checkout", "-q", "-B", "main", cwd=other)
    (other / "index.json").write_text('{"schema_version": 1}\n')
    for item in entries:
        write_entry(other, item)
    git("add", ".", cwd=other)
    git("commit", "-q", "-m", "init", cwd=other)
    git("push", "-q", "origin", "main", cwd=other)
    clone = tmp / "repo-index"
    git("clone", "-q", INDEX_URL, str(clone), cwd=tmp)
    return {"tmp": tmp, "bare": bare, "other": other, "clone": clone,
            "settings": {"path": clone, "repo": INDEX_URL,
                         "auto_add_owners": ["example-org"]}}


def push_entry(index: dict, item: dict):
    write_entry(index["other"], item)
    git("add", ".", cwd=index["other"])
    git("commit", "-q", "-m", "add", cwd=index["other"])
    git("push", "-q", "origin", "main", cwd=index["other"])


GH_STUB = """#!{python}
import json, os, sys
here = os.path.dirname(os.path.abspath(__file__))
call = " ".join(sys.argv[1:])
with open(os.path.join(here, "gh.log"), "a") as f:
    f.write(call + "\\n")
for part, code, out, err in json.load(open(os.path.join(here, "routes.json"))):
    if part in call:
        sys.stdout.write(out if isinstance(out, str) else json.dumps(out))
        sys.stderr.write(err)
        sys.exit(code)
sys.stderr.write("gh: Not Found (HTTP 404)")
sys.exit(1)
"""


class FakeGitHub:
    """A `gh` on PATH that answers the first route whose text is in the call,
    and records every call. Unrouted calls get HTTP 404."""

    def __init__(self, tmp: Path, monkeypatch):
        self.dir = tmp / "gh-bin"
        self.dir.mkdir()
        gh = self.dir / "gh"
        gh.write_text(GH_STUB.replace("{python}", sys.executable))
        gh.chmod(0o755)
        monkeypatch.setenv("PATH", str(self.dir), prepend=":")
        self.routes = []
        self.add("auth status")
        self.add("rate_limit", out="9999")

    def add(self, part: str, out="", code: int = 0, err: str = ""):
        """Later routes win, so a test can override a default."""
        self.routes.insert(0, [part, code, out, err])
        (self.dir / "routes.json").write_text(json.dumps(self.routes))

    def fail_all(self, err="gh: Server Error (HTTP 500)"):
        self.add("", code=1, err=err)

    def calls(self) -> list[str]:
        log = self.dir / "gh.log"
        return log.read_text().splitlines() if log.exists() else []


def api_repo(full_name: str, repo_id: int, **over) -> dict:
    """The fields of GitHub's REST repository object that the scripts read."""
    return {"id": repo_id, "name": full_name.split("/")[1], "full_name": full_name,
            "html_url": f"https://github.com/{full_name}", "visibility": "public",
            "private": False, "archived": False, "fork": False,
            "default_branch": "main", "description": None, "topics": [], **over}


def run_script(script: Path, config: Path, *args) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(script), "--config", str(config), *args],
                          capture_output=True, text=True)


UPDATER = SKILLS / "repo-index-update" / "scripts" / "repo-index-update"


def add_github_repo(gh: FakeGitHub, full_name: str, repo_id: int,
                    readme: str | None = "# Readme\n", sha: str = "sha-1",
                    languages=None, **over):
    """Answer every call the scripts make about one repo."""
    raw = api_repo(full_name, repo_id, **over)
    gh.add(f"repos/{full_name}", raw)
    gh.add(f"repositories/{repo_id}", raw)
    gh.add(f"repos/{full_name}/languages", languages or {"Python": 10})
    if readme is None:
        gh.add(f"repos/{full_name}/readme", code=1, err="gh: Not Found (HTTP 404)")
    else:
        gh.add(f"repos/{full_name}/readme", {
            "sha": sha, "content": base64.encodebytes(readme.encode()).decode()})
