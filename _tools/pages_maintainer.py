#!/usr/bin/env python3
"""Idempotenter 7-Tage-Maintainer für die öffentliche open201miles-Pages-Site (mile201)."""

from __future__ import annotations

import argparse
import ast
import contextlib
import datetime as dt
import html
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import urllib.parse
from pathlib import Path

# Aeltere Projekte liegen weiter hier.
LEGACY_ORG = "ellmos-ai"
TOOLS_ORG = "13upto200"
WINDOW_DAYS = 7
WINDOW_ANCHOR = dt.datetime(2026, 1, 5, tzinfo=dt.timezone.utc)
SITE_FILES = (".nojekyll", "index.html", "ecosystem.html", "skills.html", "bundles.html", "stack-composer.html")
CONTENT_FILES = ("index.html", "ecosystem.html", "skills.html", "bundles.html", "stack-composer.html")
# Skill -> Namen, die nur in dessen Text erlaubt sind: "backup" ruft dieses Werkzeug auf und muss es nennen.
SKILL_NAME_EXCEPTIONS = {"backup": {"mac-backup"}}
# Nur auf der Composer-Seite erlaubt: oeffentliche Projekte, die der Katalog unter anderem Namen fuehrt.
COMPOSER_NAME_EXCEPTIONS = (
    # Katalog-ID und Anzeigename; das Repo laut Katalog leitet auf 13upto200/automizer-for-claude-desktop.
    "claude-desktop-automizer",
    "claude desktop automizer",
    "ellmos-unified-gui",  # leitet auf open201miles/201miles-operator-console
)


class MaintainerError(RuntimeError):
    """Fail-closed Fehler eines Maintainer-Laufs."""


def _utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def _parse_time(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt.timezone.utc)


def window_bounds(moment: dt.datetime) -> tuple[dt.datetime, dt.datetime]:
    moment = moment.astimezone(dt.timezone.utc)
    width = dt.timedelta(days=WINDOW_DAYS)
    index = (moment - WINDOW_ANCHOR) // width
    start = WINDOW_ANCHOR + index * width
    return start, start + width


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", *args],
        cwd=repo,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
        check=check,
    )


def latest_site_commit_time(repo: Path) -> dt.datetime | None:
    result = _git(
        repo,
        "log",
        "-1",
        "--format=%cI",
        "--",
        *CONTENT_FILES,
        check=False,
    )
    return _parse_time(result.stdout.strip()) if result.returncode == 0 else None


def read_marker(marker: Path) -> dict:
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        return {"invalid": exc.__class__.__name__}
    return data if isinstance(data, dict) else {"invalid": "not-an-object"}


def check_status(repo: Path, marker: Path, now: dt.datetime | None = None) -> dict:
    now = now or _utcnow()
    start, end = window_bounds(now)
    marker_data = read_marker(marker)
    marker_time = _parse_time(marker_data.get("last_success_utc"))
    commit_time = latest_site_commit_time(repo)
    evidence = [value for value in (marker_time, commit_time) if value is not None]
    latest = max(evidence) if evidence else None
    due = latest is None or latest < start
    reasons: list[str] = []
    if marker_data.get("invalid"):
        reasons.append(f"Marker ungültig: {marker_data['invalid']}")
    if latest is None:
        reasons.append("weder erfolgreicher Marker noch Site-Inhaltscommit gefunden")
    elif due:
        reasons.append("letzter belegter Lauf liegt vor dem aktuellen 7-Tage-Fenster")
    else:
        reasons.append("Marker oder Site-Inhaltscommit liegt im aktuellen 7-Tage-Fenster")
    return {
        "status": "due" if due else "fresh",
        "due": due,
        "window_start": start.isoformat(),
        "window_end": end.isoformat(),
        "latest_evidence_utc": latest.isoformat() if latest else None,
        "marker_utc": marker_time.isoformat() if marker_time else None,
        "site_commit_utc": commit_time.isoformat() if commit_time else None,
        "reason": "; ".join(reasons),
    }


def _status_paths(repo: Path) -> list[str]:
    result = _git(repo, "status", "--porcelain=v1")
    return [line[3:].strip() for line in result.stdout.splitlines() if line.strip()]


def _assert_clean(repo: Path) -> None:
    dirty = _status_paths(repo)
    if dirty:
        raise MaintainerError(f"Pages-Worktree nicht sauber: {dirty}")


@contextlib.contextmanager
def run_lock(repo: Path):
    foreign = [path for path in repo.glob("LOCK*.txt") if path.name != "LOCK.pages-maintainer.txt"]
    if foreign:
        raise MaintainerError(f"aktiver Projektlock: {[path.name for path in foreign]}")
    lock = repo / "LOCK.pages-maintainer.txt"
    try:
        with lock.open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(
                "owner: pages-maintainer\n"
                f"created: {_utcnow().isoformat()}\n"
                "expires_after: 6h\n"
                "mode: hard\n"
                "purpose: idempotenter Pages-Bau\n"
            )
    except FileExistsError as exc:
        raise MaintainerError("LOCK.pages-maintainer.txt existiert bereits") from exc
    try:
        yield
    finally:
        with contextlib.suppress(FileNotFoundError):
            lock.unlink()


def _json_array_after(text: str, prefix: str) -> list:
    start = text.find(prefix)
    if start < 0:
        raise MaintainerError(f"Datenblock fehlt: {prefix}")
    start += len(prefix)
    try:
        value, _ = json.JSONDecoder().raw_decode(text[start:].lstrip())
    except json.JSONDecodeError as exc:
        raise MaintainerError(f"Datenblock ungültig: {prefix}") from exc
    if not isinstance(value, list):
        raise MaintainerError(f"Datenblock ist keine Liste: {prefix}")
    return value


def _canonical_skill_count(ai_root: Path) -> int:
    path = ai_root / ".SKILLS" / "registry" / "components.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    components = data.get("components")
    if not isinstance(components, list):
        raise MaintainerError(f"Skill-Registry ohne components[]: {path}")
    return len(components)


def _generator_skill_count(generator: Path, skills_repo: Path | None = None) -> int:
    if skills_repo is not None:
        registry = skills_repo / "registry" / "components.json"
        data = json.loads(registry.read_text(encoding="utf-8"))
        components = data.get("components")
        if not isinstance(components, list):
            raise MaintainerError(f"Generator-Registry ohne components[]: {registry}")
        return len(components)
    source = generator.read_text(encoding="utf-8")
    match = re.search(r'^SKILLS_REPO\s*=\s*r?["\']([^"\']+)["\']', source, re.MULTILINE)
    if not match:
        raise MaintainerError("SKILLS_REPO im Generator nicht auflösbar")
    registry = Path(match.group(1)) / "registry" / "components.json"
    data = json.loads(registry.read_text(encoding="utf-8"))
    components = data.get("components")
    if not isinstance(components, list):
        raise MaintainerError(f"Generator-Registry ohne components[]: {registry}")
    return len(components)


def verify_generator_inputs(
    ai_root: Path, generator: Path, skills_repo: Path | None = None
) -> None:
    canonical = _canonical_skill_count(ai_root)
    generator_count = _generator_skill_count(generator, skills_repo)
    if generator_count != canonical:
        raise MaintainerError(
            "Skill-Quelle des Generators ist nicht kataloggleich: "
            f"Generator={generator_count}, .AI/.SKILLS={canonical}. "
            "Kein Seitenbau mit veraltetem Klon."
        )


def _run_python(script: Path, *, cwd: Path, env: dict[str, str], args: tuple[str, ...] = ()) -> str:
    result = subprocess.run(
        [sys.executable, str(script), *args],
        cwd=cwd,
        env=env,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )
    combined = "\n".join(part.strip() for part in (result.stdout, result.stderr) if part.strip())
    if result.returncode != 0:
        raise MaintainerError(f"{script.name} fehlgeschlagen ({result.returncode}):\n{combined}")
    return combined


def _public_repo_names(orgs: tuple[str, ...]) -> dict[str, set[str]]:
    """{Organisation: Namen ihrer oeffentlichen Repos}, alles kleingeschrieben. Ohne Antwort Abbruch."""
    gh = shutil.which("gh")
    if not gh:
        raise MaintainerError("Leak-Gate: gh nicht gefunden, oeffentliche Repos nicht pruefbar")
    names: dict[str, set[str]] = {}
    for org in orgs:
        try:
            result = subprocess.run(
                [gh, "repo", "list", org, "--visibility", "public", "--limit", "1000", "--json", "name"],
                capture_output=True, text=True, encoding="utf-8", timeout=120, check=True,
            )
            found = {entry["name"].lower() for entry in json.loads(result.stdout)}
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, TypeError) as exc:
            raise MaintainerError(f"Leak-Gate: gh repo list {org} fehlgeschlagen: {exc}") from exc
        if not found:
            raise MaintainerError(f"Leak-Gate: keine oeffentlichen Repos fuer {org} gemeldet")
        names[org.lower()] = found
    return names


def _generator_blocklist(builder: Path) -> set[str]:
    """Feste Sperrliste des Erzeugers (PRIVATE_GH_REPOS). Sie steht nur dort, dieses Repo ist oeffentlich."""
    try:
        tree = ast.parse(builder.read_text(encoding="utf-8"))
    except (OSError, SyntaxError, ValueError) as exc:
        raise MaintainerError(f"Leak-Gate: Erzeuger nicht lesbar: {exc.__class__.__name__}") from exc
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "PRIVATE_GH_REPOS" for t in node.targets):
            with contextlib.suppress(ValueError):
                names = ast.literal_eval(node.value)
                if names and all(isinstance(name, str) and name for name in names):
                    return {name.lower() for name in names}
    raise MaintainerError("Leak-Gate: Sperrliste PRIVATE_GH_REPOS im Erzeuger nicht gefunden")


def _is_own_repo_url(url: str, name: str, public: dict[str, set[str]]) -> bool:
    """True nur fuer https://github.com/<eigene Org>/<name>, wenn das Repo dort oeffentlich ist."""
    match = re.fullmatch(r"https://github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+?)/?", url)
    return bool(match) and match[2].lower() == name.lower() and name.lower() in public.get(match[1].lower(), ())


def _repo_names(module: dict) -> set[str]:
    """Namen, unter denen das Repo eines Moduls auftauchen kann (auch nach der Umbenennung)."""
    short = re.sub(r"^(ellmos|ocean)-", "", module["id"])
    url = (module.get("source_of_truth") or {}).get("repository") or ""
    names = {module["id"], f"201miles-{short}", url.rstrip("/").split("/")[-1].removesuffix(".git")}
    return {name.lower() for name in names if name}


def _blocked_names(modules: list[dict], public: set[str]) -> set[str]:
    """Kleingeschriebene Namen, die auf keiner Seite stehen duerfen (alle Schreibweisen
    nicht oeffentlicher Module). Was GitHub als oeffentlich meldet, ist erlaubt."""
    names: set[str] = set()
    never: set[str] = set()
    for module in modules:
        if module.get("visibility") == "public" and not (
            {"visibility_policy", "visibility_policy_reason"} & module.keys()
        ):
            continue
        spellings = _repo_names(module) | {(module.get("display_name") or "").lower()}
        names |= spellings
        if module.get("visibility_policy") == "permanent-private":
            never |= spellings
    return (names - public - {""}) | (never - {""})


def _search_views(text: str) -> list[str]:
    """Der Text und seine entschluesselten Fassungen; ein Name zaehlt, wenn er in einer davon steht.

    Entschluesselt werden HTML-Zeichen (&#45;), URL-Zeichen (%2F, %20) und Escapes in eingebetteten Daten (\\n).
    Der Originaltext bleibt dabei, weil in "C:\\\\name" das "\\n" zum Namen gehoert."""
    plain = text
    for _ in range(3):  # auch doppelt verschluesselt
        decoded = html.unescape(urllib.parse.unquote(plain))
        if decoded == plain:
            break
        plain = decoded
    plain = re.sub("[\u00ad\u200b-\u200d\u2060\ufeff]", "", plain)  # unsichtbare Zeichen
    plain = re.sub(r"<!-+|-+>", " ", plain)
    data = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), plain)
    return list(dict.fromkeys((text, plain, re.sub(r"\\[nrtbf/]", " ", data))))


def _name_pattern(name: str, prose: bool = False) -> re.Pattern[str]:
    """Name mit beliebigem Trennzeichen: "foo-bar" findet auch "foo bar", "foo_bar" und "foo%20bar".

    prose=True ist fuer Fliesstext: "foo-bar" findet "foo bar" dort nicht, das koennen gewoehnliche Woerter sein.
    Ein Name, der selbst ein Leerzeichen hat, wird weiter mit jedem Trennzeichen gefunden."""
    sep = "[\\s_\u2010\u2011-]+"
    joined = "[_\u2010\u2011-]+" if prose else sep
    pieces = re.split(f"({sep})", name.strip())
    body = "".join((sep if re.search(r"\s", piece) else joined) if i % 2 else re.escape(piece)
                   for i, piece in enumerate(pieces))
    return re.compile(r"(?<![\w-])" + body + f"(?:{joined}private)?" + r"(?![\w-])", re.I)


def verify_leak_gates(
    repo: Path, ai_root: Path, org: str = "open201miles", builder: Path | None = None
) -> dict:
    modules = json.loads(
        (ai_root / ".MODULES" / "modules.catalog.json").read_text(encoding="utf-8")
    )["modules"]
    blocklist = _generator_blocklist(builder or ai_root / "_scripts" / "build_pages_site.py")
    public_by_org = _public_repo_names((org, LEGACY_ORG, TOOLS_ORG))
    public = set().union(*public_by_org.values())
    exposed = sorted(
        module["id"] for module in modules
        if module.get("visibility_policy") == "permanent-private" and _repo_names(module) & public
    )
    if exposed:
        raise MaintainerError(
            f"Leak-Gate: DAUERHAFT PRIVATE Module sind auf GitHub oeffentlich sichtbar: {exposed}. "
            "Sofort die Sichtbarkeit pruefen."
        )
    for name in CONTENT_FILES:
        path = repo / name
        if not path.is_file() or path.stat().st_size == 0:
            raise MaintainerError(f"Build-Artefakt fehlt oder ist leer: {name}")
    pages = {name: (repo / name).read_text(encoding="utf-8") for name in CONTENT_FILES}

    # Skilltexte nennen auch Fremdes und Historisches: hart geprueft wird dort nur das Geruest.
    sk = pages["skills.html"]
    skill_list = _json_array_after(sk, "const SKILLS=")
    start = sk.index("const SKILLS=") + len("const SKILLS=")
    _, length = json.JSONDecoder().raw_decode(sk[start:].lstrip())
    end = len(sk) - len(sk[start:].lstrip()) + length
    checked = {**pages, "skills.html": sk[:start] + sk[end:]}

    fields = [name for name, text in checked.items() if "filtered_out_ids" in text]
    if fields:
        raise MaintainerError(f"Leak-Gate: Feld filtered_out_ids in {fields}")
    for entry in _json_array_after(pages["ecosystem.html"], "const REPOS="):
        if not _is_own_repo_url(entry["url"], entry["name"], public_by_org):
            raise MaintainerError(
                f"Leak-Gate: Listeneintrag {entry['name']} ist kein oeffentliches Repo dieses Namens"
            )
    blocked = _blocked_names(modules, public) | blocklist
    leaks = {}
    for page, text in checked.items():
        allowed = COMPOSER_NAME_EXCEPTIONS if page == "stack-composer.html" else ()
        views = _search_views(text)
        found = sorted(n for n in blocked - set(allowed) if any(map(_name_pattern(n).search, views)))
        if found:
            leaks[page] = found
    if leaks:
        raise MaintainerError(f"Leak-Gate: nichtöffentliche Namen: {leaks}")
    # Der Name eines veroeffentlichten Skills ist in Skilltexten kein Geheimnis, auch wenn ein privates Modul so heisst.
    published = {(skill.get("name") or "").lower() for skill in skill_list}
    blocked_in_skills = blocked - (published - blocklist)
    mentions = []
    for skill in skill_list:
        text = "\n".join(v for v in skill.values() if isinstance(v, str))
        views = _search_views(text)
        for name in sorted(blocked_in_skills - SKILL_NAME_EXCEPTIONS.get(skill.get("name"), set())):
            # Nur mit Leerzeichen statt Bindestrich geschrieben: vielleicht gewoehnliche Woerter, den Hinweis gibt der Bau.
            hit = next(filter(None, map(_name_pattern(name, prose=True).search, views)), None)
            if hit:
                line = hit.string[hit.string.rfind("\n", 0, hit.start()) + 1:].split("\n", 1)[0].strip()
                mentions.append(f"Skill {skill.get('name')} nennt {name}: {line[:200]}")
    if mentions:
        raise MaintainerError("Leak-Gate: nichtöffentliche Namen in Skilltexten:\n" + "\n".join(mentions))
    forbidden = [token for token in ('vis:"priv"', 'vis:"cand"') if token in pages["index.html"]]
    if forbidden:
        raise MaintainerError(f"Leak-Gate: private Sichtbarkeitsmarker in index.html: {forbidden}")
    expected_skills = _canonical_skill_count(ai_root)
    if len(skill_list) != expected_skills:
        raise MaintainerError(
            f"Skill-Zahl nach Build driftet: Site={len(skill_list)}, Registry={expected_skills}"
        )
    return {
        "private_module_ids_checked": sum(m.get("visibility") != "public" for m in modules),
        "skill_count": len(skill_list),
        "artifacts": list(CONTENT_FILES),
    }


def _atomic_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(temp, path)


def append_day_log(path: Path, marker: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    run_id = marker["run_id"]
    existing = path.read_text(encoding="utf-8") if path.exists() else ""
    if run_id in existing:
        return
    verb = "Inhaltsänderung committet" if marker["content_changed"] else "kein Inhaltsdiff"
    line = (
        f"✓ open201miles.github.io [{run_id}]: Generatoren + Leak-Gates grün; "
        f"{verb}; Site-Commit {marker['site_commit']}.\n"
    )
    with path.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(line)


def _commit_if_changed(repo: Path) -> tuple[bool, str]:
    changed = _status_paths(repo)
    unexpected = sorted(set(changed) - set(SITE_FILES))
    if unexpected:
        raise MaintainerError(f"Builder änderte unerwartete Dateien: {unexpected}")
    if not changed:
        return False, _git(repo, "rev-parse", "HEAD").stdout.strip()
    _git(repo, "add", "--", *changed)
    _git(repo, "commit", "-m", "build: refresh public site maps (maintainer)")
    return True, _git(repo, "rev-parse", "HEAD").stdout.strip()


def run_maintainer(
    repo: Path,
    ai_root: Path,
    marker: Path,
    day_log: Path,
    *,
    push: bool,
    org: str = "open201miles",
    product: str = "mile201",
    site_url: str | None = "https://open201miles.github.io",
    name_map: Path | None = None,
    maps_dir: Path | None = None,
    generator_dir: Path | None = None,
) -> dict:
    scripts_dir = generator_dir or (ai_root / "_scripts")
    generator = scripts_dir / "gen_ellmos_maps.py"
    builder = scripts_dir / "build_pages_site.py"
    if not generator.is_file() or not builder.is_file():
        raise MaintainerError("Generator oder Pages-Builder fehlt")
    skills_repo = ai_root / ".SKILLS"
    verify_generator_inputs(ai_root, generator, skills_repo)
    gen_args: list[str] = ["--org", org, "--product", product]
    if site_url:
        gen_args.extend(["--site-url", site_url])
    if name_map is not None:
        gen_args.extend(["--name-map", str(name_map)])
    if maps_dir is not None:
        gen_args.extend(["--maps-dir", str(maps_dir)])
    build_args = list(gen_args)
    build_args.extend(["--site-dir", str(repo)])
    with run_lock(repo):
        _assert_clean(repo)
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["ELLMOS_AI_ROOT"] = str(ai_root)
        env["ELLMOS_SKILLS_REPO"] = str(skills_repo)
        env["ELLMOS_PAGES_SITE"] = str(repo)
        generator_output = _run_python(generator, cwd=ai_root, env=env, args=tuple(gen_args))
        builder_output = _run_python(builder, cwd=ai_root, env=env, args=tuple(build_args))
        gates = verify_leak_gates(repo, ai_root, org, builder)
        changed, commit = _commit_if_changed(repo)
        if push and changed:
            _git(repo, "push", "origin", "HEAD")
        run_id = _utcnow().strftime("%Y%m%dT%H%M%SZ")
        payload = {
            "schema": "ellmos.pages-maintainer-marker.v1",
            "run_id": run_id,
            "last_success_utc": _utcnow().isoformat(),
            "window_days": WINDOW_DAYS,
            "site_commit": commit,
            "content_changed": changed,
            "pushed": bool(push and changed),
            "gates": gates,
        }
        _atomic_json(marker, payload)
        append_day_log(day_log, payload)
    return {
        **payload,
        "generator": generator_output,
        "builder": builder_output,
    }


_HOST_SYSTEM_ALIASES = {
    "asus-gei": "laptop",
    "workstation-lg": "workstation",
    "mac-studio": "macstudio",
    "macstudvonlukas": "macstudio",
    "surface-laptop": "surface",
}


def _log_token(value: str | None, fallback: str = "unknown") -> str:
    """Return one portable, lower-case component for the logging filename."""
    token = re.sub(r"[^a-z0-9]+", "-", (value or "").strip().lower()).strip("-")
    return token or fallback


def _log_system(explicit: str | None = None) -> str:
    configured = explicit or os.environ.get("ELLMOS_SYSTEM") or os.environ.get("SYNC_SLOT")
    if configured:
        normalized = _log_token(configured)
    else:
        try:
            hostname = socket.gethostname().strip()
        except OSError:
            hostname = ""
        hostname = hostname or os.environ.get("COMPUTERNAME") or os.environ.get("HOSTNAME", "")
        normalized = _log_token(hostname)
    return _HOST_SYSTEM_ALIASES.get(normalized, normalized)


def _log_actor(explicit: str | None = None) -> str:
    if explicit:
        return _log_token(explicit)
    for name in ("ELLMOS_ACTOR", "TASKPLAN_PROVIDER", "AUTOMATION_PROVIDER"):
        value = os.environ.get(name, "").strip()
        if value:
            return _log_token(value)
    if (
        os.environ.get("CLAUDE_CODE")
        or os.environ.get("CLAUDE_CODE_ENTRYPOINT")
        or os.environ.get("CLAUDECODE")
    ):
        return "claude-code"
    if os.environ.get("CLAUDE_DESKTOP"):
        return "claude"
    if os.environ.get("GEMINI_CLI") or os.environ.get("GEMINI_VERSION"):
        return "gemini"
    if (
        os.environ.get("CODEX_SESSION_ID")
        or os.environ.get("CODEX_VERSION")
        or os.environ.get("CODEX_CI")
    ):
        return "codex"
    return "unknown"


def _default_paths(*, system: str | None = None, actor: str | None = None) -> tuple[Path, Path, Path, Path]:
    repo = Path(__file__).resolve().parents[1]
    user = Path(os.environ.get("USERPROFILE", str(Path.home())))
    ai_root = Path(os.environ.get("ELLMOS_AI_ROOT", user / "OneDrive" / ".TOPICS" / ".AI"))
    marker = repo / "_tools" / ".state" / "pages-maintainer.json"
    day_log = repo / "_tools" / ".state" / (
        f"pages-maintainer.{_log_system(system)}.{_log_actor(actor)}.log"
    )
    return repo, ai_root, marker, day_log


def build_parser() -> argparse.ArgumentParser:
    repo, ai_root, marker, day_log = _default_paths()
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="Fälligkeit im 7-Tage-Fenster prüfen")
    mode.add_argument("--run", action="store_true", help="Generatoren, Gates und Commit ausführen")
    mode.add_argument(
        "--fallback",
        action="store_true",
        help="prüfen und nur bei Fälligkeit den Maintainer-Lauf ausführen",
    )
    parser.add_argument("--push", action="store_true", help="neuen Commit zusätzlich pushen")
    parser.add_argument("--repo", type=Path, default=repo)
    parser.add_argument("--ai-root", type=Path, default=ai_root)
    parser.add_argument("--marker", type=Path, default=marker)
    parser.add_argument("--day-log", type=Path, default=day_log)
    parser.add_argument("--org", default="open201miles")
    parser.add_argument("--product", default="mile201")
    parser.add_argument("--site-url", default="https://open201miles.github.io")
    parser.add_argument("--name-map", type=Path, default=None)
    parser.add_argument("--maps-dir", type=Path, default=None)
    parser.add_argument("--generator-dir", type=Path, default=None)
    parser.add_argument("--json", action="store_true")
    return parser


def _print(payload: dict, as_json: bool) -> None:
    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return
    for key, value in payload.items():
        if key in {"generator", "builder"}:
            lines = str(value).splitlines()
            value = " | ".join(lines[-6:])
        print(f"{key}: {value}")


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        status = check_status(args.repo, args.marker)
        if args.check:
            _print(status, args.json)
            return 0
        if args.fallback and not status["due"]:
            _print({**status, "action": "skip"}, args.json)
            return 0
        result = run_maintainer(
            args.repo,
            args.ai_root,
            args.marker,
            args.day_log,
            push=args.push,
            org=args.org,
            product=args.product,
            site_url=args.site_url,
            name_map=args.name_map,
            maps_dir=args.maps_dir,
            generator_dir=args.generator_dir,
        )
        _print({**status, "action": "run", **result}, args.json)
        return 0
    except (MaintainerError, OSError, json.JSONDecodeError, subprocess.SubprocessError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
