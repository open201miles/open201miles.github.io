import datetime as dt
import importlib.util
import json
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "_tools" / "pages_maintainer.py"
SPEC = importlib.util.spec_from_file_location("pages_maintainer", SCRIPT)
maintainer = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(maintainer)


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _repo(tmp_path: Path) -> Path:
    repo = tmp_path / "site"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "test@example.invalid")
    _git(repo, "config", "user.name", "Test")
    for name in maintainer.CONTENT_FILES:
        (repo / name).write_text(name, encoding="utf-8")
    _git(repo, "add", ".")
    _git(repo, "commit", "-m", "initial")
    return repo


def test_check_uses_marker_for_successful_no_diff_run(tmp_path):
    repo = _repo(tmp_path)
    now = dt.datetime(2026, 8, 30, 12, tzinfo=dt.timezone.utc)
    marker = tmp_path / "marker.json"
    marker.write_text(json.dumps({"last_success_utc": now.isoformat()}), encoding="utf-8")

    result = maintainer.check_status(repo, marker, now=now)

    assert result["status"] == "fresh"
    assert result["marker_utc"] == now.isoformat()


def test_check_is_due_when_all_evidence_precedes_window(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    marker = tmp_path / "marker.json"
    marker.write_text(
        json.dumps({"last_success_utc": "2026-08-01T00:00:00+00:00"}), encoding="utf-8"
    )
    monkeypatch.setattr(
        maintainer,
        "latest_site_commit_time",
        lambda _repo: dt.datetime(2026, 8, 2, tzinfo=dt.timezone.utc),
    )

    result = maintainer.check_status(
        repo, marker, now=dt.datetime(2026, 8, 30, 12, tzinfo=dt.timezone.utc)
    )

    assert result["status"] == "due"


def test_commit_only_when_site_content_changed(tmp_path):
    repo = _repo(tmp_path)
    before = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo, text=True).strip()

    changed, same = maintainer._commit_if_changed(repo)
    assert changed is False
    assert same == before

    (repo / "index.html").write_text("neu", encoding="utf-8")
    changed, after = maintainer._commit_if_changed(repo)
    assert changed is True
    assert after != before


def test_verify_generator_inputs_rejects_stale_skill_clone(tmp_path):
    ai = tmp_path / "ai"
    canonical = ai / ".SKILLS" / "registry"
    canonical.mkdir(parents=True)
    canonical.joinpath("components.json").write_text(
        json.dumps({"components": [{}, {}]}), encoding="utf-8"
    )
    clone = tmp_path / "skills"
    (clone / "registry").mkdir(parents=True)
    (clone / "registry" / "components.json").write_text(
        json.dumps({"components": [{}]}), encoding="utf-8"
    )
    generator = tmp_path / "gen.py"
    generator.write_text(f'SKILLS_REPO = r"{clone}"\n', encoding="utf-8")

    try:
        maintainer.verify_generator_inputs(ai, generator)
    except maintainer.MaintainerError as exc:
        assert "Generator=1" in str(exc)
        assert ".AI/.SKILLS=2" in str(exc)
    else:
        raise AssertionError("veraltete Generatorquelle wurde nicht abgewiesen")


def test_verify_generator_inputs_accepts_explicit_canonical_skill_root(tmp_path):
    ai = tmp_path / "ai"
    canonical = ai / ".SKILLS" / "registry"
    canonical.mkdir(parents=True)
    canonical.joinpath("components.json").write_text(
        json.dumps({"components": [{}, {}]}), encoding="utf-8"
    )
    generator = tmp_path / "gen.py"
    generator.write_text('SKILLS_REPO = r"C:\\stale"\n', encoding="utf-8")

    maintainer.verify_generator_inputs(ai, generator, ai / ".SKILLS")


def test_default_paths_uses_host_system_and_actor(monkeypatch, tmp_path):
    monkeypatch.setenv("USERPROFILE", str(tmp_path))
    monkeypatch.delenv("ELLMOS_SYSTEM", raising=False)
    monkeypatch.delenv("SYNC_SLOT", raising=False)
    monkeypatch.delenv("ELLMOS_ACTOR", raising=False)
    monkeypatch.delenv("AUTOMATION_PROVIDER", raising=False)
    monkeypatch.setenv("TASKPLAN_PROVIDER", "claude-code")
    monkeypatch.setattr(maintainer.socket, "gethostname", lambda: "ASUS-GEI")

    day_log = maintainer._default_paths()[-1]

    assert day_log.name == "pages-maintainer.laptop.claude-code.log"
    assert day_log.parent.name == ".state"
    assert "24-automation-logging" not in str(day_log)


def test_default_paths_separates_host_and_actor_combinations(monkeypatch):
    monkeypatch.setenv("ELLMOS_SYSTEM", "workstation")
    monkeypatch.setenv("ELLMOS_ACTOR", "codex")
    first = maintainer._default_paths()[-1]

    monkeypatch.setenv("ELLMOS_SYSTEM", "surface")
    monkeypatch.setenv("ELLMOS_ACTOR", "gemini")
    second = maintainer._default_paths()[-1]

    assert first.name == "pages-maintainer.workstation.codex.log"
    assert second.name == "pages-maintainer.surface.gemini.log"
    assert first != second


def test_build_parser_uses_open201miles_defaults():
    args = maintainer.build_parser().parse_args(["--check"])

    assert args.org == "open201miles"
    assert args.product == "mile201"
    assert args.site_url == "https://open201miles.github.io"


def test_append_day_log_records_open201miles_site(tmp_path):
    log_path = tmp_path / "_tools" / ".state" / "pages-maintainer.laptop.gemini.log"
    marker = {
        "run_id": "20261206T120000Z",
        "content_changed": False,
        "site_commit": "abc1234",
    }

    maintainer.append_day_log(log_path, marker)
    content = log_path.read_text(encoding="utf-8")

    assert "open201miles.github.io [20261206T120000Z]" in content
    assert "ellmos-ai.github.io" not in content


def _leak_fixture(tmp_path, monkeypatch, public, policy=None):
    ai = tmp_path / "ai"
    module = {"id": "fixture-hidden", "visibility": "private"}
    if policy:
        module["visibility_policy"] = policy
    (ai / ".MODULES").mkdir(parents=True)
    (ai / ".MODULES" / "modules.catalog.json").write_text(json.dumps({"modules": [module]}), encoding="utf-8")
    (ai / ".SKILLS" / "registry").mkdir(parents=True)
    (ai / ".SKILLS" / "registry" / "components.json").write_text('{"components": []}', encoding="utf-8")
    (ai / "_scripts").mkdir()
    (ai / "_scripts" / "build_pages_site.py").write_text('PRIVATE_GH_REPOS = ["Fixture-Listed"]\n', encoding="utf-8")
    site = tmp_path / "out"
    site.mkdir()
    for name in maintainer.CONTENT_FILES:
        (site / name).write_text("x", encoding="utf-8")
    (site / "ecosystem.html").write_text('const REPOS=[]; "name": "fixture-hidden"', encoding="utf-8")
    (site / "skills.html").write_text("const SKILLS=[];", encoding="utf-8")
    monkeypatch.setattr(maintainer, "_public_repo_names", lambda _orgs: {"open201miles": set(public)})
    return site, ai


def test_leak_gate_allows_public_repo_that_catalog_calls_private(tmp_path, monkeypatch):
    site, ai = _leak_fixture(tmp_path, monkeypatch, {"fixture-hidden"})

    assert maintainer.verify_leak_gates(site, ai)["private_module_ids_checked"] == 1


def test_leak_gate_rejects_name_that_is_not_public(tmp_path, monkeypatch):
    site, ai = _leak_fixture(tmp_path, monkeypatch, {"something-else", "hidden"})

    with pytest.raises(maintainer.MaintainerError, match="fixture-hidden"):
        maintainer.verify_leak_gates(site, ai)


def test_leak_gate_rejects_public_permanent_private_module(tmp_path, monkeypatch):
    site, ai = _leak_fixture(tmp_path, monkeypatch, {"fixture-hidden"}, "permanent-private")

    with pytest.raises(maintainer.MaintainerError, match="DAUERHAFT PRIVATE"):
        maintainer.verify_leak_gates(site, ai)


def test_leak_gate_fails_without_public_list(monkeypatch):
    monkeypatch.setattr(maintainer.shutil, "which", lambda _name: None)

    with pytest.raises(maintainer.MaintainerError, match="gh"):
        maintainer._public_repo_names(("fixture-org",))


PAGES = ("index.html", "ecosystem.html", "skills.html", "bundles.html", "stack-composer.html")


def _append(path, text):
    path.write_text(path.read_text(encoding="utf-8") + text, encoding="utf-8")


@pytest.mark.parametrize("page", PAGES)
def test_leak_gate_checks_every_page_ignoring_case(tmp_path, monkeypatch, page):
    site, ai = _leak_fixture(tmp_path, monkeypatch, {"something-else"})
    (site / "ecosystem.html").write_text("const REPOS=[];", encoding="utf-8")
    assert maintainer.verify_leak_gates(site, ai)

    _append(site / page, "<p>Fixture-Hidden</p>")

    with pytest.raises(maintainer.MaintainerError, match=page):
        maintainer.verify_leak_gates(site, ai)


def test_leak_gate_checks_display_name(tmp_path, monkeypatch):
    site, ai = _leak_fixture(tmp_path, monkeypatch, {"fixture-hidden"})
    catalog = ai / ".MODULES" / "modules.catalog.json"
    module = {"id": "other-hidden", "display_name": "Other Hidden Thing", "visibility": "private"}
    catalog.write_text(json.dumps({"modules": [module]}), encoding="utf-8")
    _append(site / "stack-composer.html", " other hidden thing")

    with pytest.raises(maintainer.MaintainerError, match="other hidden thing"):
        maintainer.verify_leak_gates(site, ai)


def test_leak_gate_stops_on_names_in_skill_texts(tmp_path, monkeypatch):
    site, ai = _leak_fixture(tmp_path, monkeypatch, {"something-else"})
    (site / "ecosystem.html").write_text("const REPOS=[];", encoding="utf-8")
    (ai / ".SKILLS" / "registry" / "components.json").write_text('{"components": [{}]}', encoding="utf-8")
    (site / "skills.html").write_text('const SKILLS=[{"name":"demo","text":"uses fixture-hidden"}];', encoding="utf-8")

    with pytest.raises(maintainer.MaintainerError, match="Skill demo nennt fixture-hidden: uses fixture-hidden"):
        maintainer.verify_leak_gates(site, ai)


@pytest.mark.parametrize("skill, page, allowed", [
    ("backup", None, True), ("other", None, False), ("Backup", None, False),
    *(("backup", page, False) for page in PAGES),
])
def test_the_exception_holds_only_in_its_own_skill(tmp_path, monkeypatch, skill, page, allowed):
    site, ai = _leak_fixture(tmp_path, monkeypatch, {"something-else"})
    (site / "ecosystem.html").write_text("const REPOS=[];", encoding="utf-8")
    monkeypatch.setattr(maintainer, "_generator_blocklist", lambda _builder: {"mac-backup"})
    (ai / ".SKILLS" / "registry" / "components.json").write_text('{"components": [{}]}', encoding="utf-8")
    skills = json.dumps([{"name": skill, "text": "calls mac-backup"}])
    (site / "skills.html").write_text(f"const SKILLS={skills};", encoding="utf-8")
    if page:
        _append(site / page, "<p>mac-backup</p>")
    if allowed:
        assert maintainer.verify_leak_gates(site, ai)
        return
    with pytest.raises(maintainer.MaintainerError, match="mac-backup"):
        maintainer.verify_leak_gates(site, ai)


def test_leak_gate_allows_names_of_published_skills_in_skill_texts(tmp_path, monkeypatch):
    site, ai = _leak_fixture(tmp_path, monkeypatch, {"something-else"})
    (site / "ecosystem.html").write_text("const REPOS=[];", encoding="utf-8")
    monkeypatch.setattr(maintainer, "_generator_blocklist", lambda _builder: {"always-hidden"})
    names = ["Fixture-Hidden", "always-hidden"]
    (ai / ".SKILLS" / "registry" / "components.json").write_text('{"components": [{}, {}]}', encoding="utf-8")
    skills = json.dumps([{"name": name, "text": f"uses {name}"} for name in names])
    (site / "skills.html").write_text(f"const SKILLS={skills};", encoding="utf-8")

    with pytest.raises(maintainer.MaintainerError, match="nennt always-hidden") as error:
        maintainer.verify_leak_gates(site, ai)
    assert "nennt fixture-hidden" not in str(error.value)

    _append(site / "skills.html", "<p>fixture-hidden</p>")
    with pytest.raises(maintainer.MaintainerError, match="fixture-hidden"):
        maintainer.verify_leak_gates(site, ai)


def test_leak_gate_rejects_excluded_id_list(tmp_path, monkeypatch):
    site, ai = _leak_fixture(tmp_path, monkeypatch, {"fixture-hidden"})
    _append(site / "stack-composer.html", '"filtered_out_ids": []')

    with pytest.raises(maintainer.MaintainerError, match="filtered_out_ids"):
        maintainer.verify_leak_gates(site, ai)


def test_leak_gate_rejects_list_entry_under_foreign_url(tmp_path, monkeypatch):
    site, ai = _leak_fixture(tmp_path, monkeypatch, {"open-thing"})
    entry = {"name": "fixture-hidden", "url": "https://github.com/x/open-thing"}
    (site / "ecosystem.html").write_text(f"const REPOS={json.dumps([entry])};", encoding="utf-8")

    with pytest.raises(maintainer.MaintainerError, match="Listeneintrag"):
        maintainer.verify_leak_gates(site, ai)


@pytest.mark.parametrize("policy, allowed", [(None, True), ("permanent-private", False)])
def test_leak_gate_name_public_only_in_tools_org(tmp_path, monkeypatch, policy, allowed):
    site, ai = _leak_fixture(tmp_path, monkeypatch, set(), policy)
    (site / "ecosystem.html").write_text("const REPOS=[];", encoding="utf-8")
    _append(site / "stack-composer.html", " fixture-hidden")
    monkeypatch.setattr(maintainer, "_public_repo_names",
                        lambda orgs: {org: {"fixture-hidden"} if org == "13upto200" else {"other"} for org in orgs})

    if allowed:
        assert maintainer.verify_leak_gates(site, ai)
    else:
        with pytest.raises(maintainer.MaintainerError, match="DAUERHAFT PRIVATE"):
            maintainer.verify_leak_gates(site, ai)


HIDDEN_FORMS = (
    "<!--fixture-hidden-->", '"text": "a\\nfixture-hidden b"', "github.com%2Ffixture-hidden", "x%252Ffixture-hidden",
    "Fixture hidden", "fixture_hidden", "fixture%20hidden", "fixture&#45;hidden", "fixture\\u002dhidden",
    "fix\u00adture-hidden", "fixture_hidden_private", "C:\\\\fixture-hidden",
)
OTHER_WORDS = ("fixture-hidden-tool", "my-fixture-hidden", "fixturehidden", "fixture, hidden", "prefixture hidden")


def _clean_site(tmp_path, monkeypatch, public=("something-else",)):
    site, ai = _leak_fixture(tmp_path, monkeypatch, set(public))
    (site / "ecosystem.html").write_text("const REPOS=[];", encoding="utf-8")
    return site, ai


@pytest.mark.parametrize("text", HIDDEN_FORMS)
def test_leak_gate_finds_disguised_names(tmp_path, monkeypatch, text):
    site, ai = _clean_site(tmp_path, monkeypatch)
    _append(site / "index.html", f"<p>{text}</p>")

    with pytest.raises(maintainer.MaintainerError, match="fixture-hidden"):
        maintainer.verify_leak_gates(site, ai)


def _with_skill_text(site, ai, text):
    (ai / ".SKILLS" / "registry" / "components.json").write_text('{"components": [{}]}', encoding="utf-8")
    skills = json.dumps([{"name": "demo", "text": text}])
    (site / "skills.html").write_text(f"const SKILLS={skills};", encoding="utf-8")


@pytest.mark.parametrize("text", [t for t in HIDDEN_FORMS if "%20" not in t and "e hidden" not in t])
def test_joined_names_in_skill_texts_stop_the_run(tmp_path, monkeypatch, text):
    site, ai = _clean_site(tmp_path, monkeypatch)
    _with_skill_text(site, ai, text)

    with pytest.raises(maintainer.MaintainerError, match="Skill demo nennt fixture-hidden"):
        maintainer.verify_leak_gates(site, ai)


@pytest.mark.parametrize("text", ["Fixture hidden", "a fixture\nhidden b", "fixture%20hidden", *OTHER_WORDS])
def test_ordinary_words_in_skill_texts_do_not_stop_the_run(tmp_path, monkeypatch, text):
    site, ai = _clean_site(tmp_path, monkeypatch)
    _with_skill_text(site, ai, text)

    assert maintainer.verify_leak_gates(site, ai)


@pytest.mark.parametrize("text", ["Other Hidden Thing", "other-hidden-thing"])
def test_names_with_a_space_stop_the_run_in_any_spelling(tmp_path, monkeypatch, text):
    site, ai = _clean_site(tmp_path, monkeypatch)
    monkeypatch.setattr(maintainer, "_generator_blocklist", lambda _builder: {"other hidden thing"})
    _with_skill_text(site, ai, text)

    with pytest.raises(maintainer.MaintainerError, match="other hidden thing"):
        maintainer.verify_leak_gates(site, ai)


@pytest.mark.parametrize("text", OTHER_WORDS)
def test_leak_gate_leaves_other_words_alone(tmp_path, monkeypatch, text):
    site, ai = _clean_site(tmp_path, monkeypatch)
    _append(site / "index.html", f"<p>{text}</p>")

    assert maintainer.verify_leak_gates(site, ai)


@pytest.mark.parametrize("url, allowed", [
    ("https://github.com/open201miles/open-thing", True),
    ("https://github.com/someone-else/open-thing", False),
    ("https://github.com/13upto200/open-thing", False),  # eigene Org, dort aber nicht oeffentlich
    ("https://github.com.example.org/open201miles/open-thing", False),
    ("https://example.org/?x=https://github.com/open201miles/open-thing", False),
])
def test_leak_gate_checks_account_of_list_entry(tmp_path, monkeypatch, url, allowed):
    site, ai = _clean_site(tmp_path, monkeypatch, ("open-thing",))
    entry = {"name": "open-thing", "url": url}
    (site / "ecosystem.html").write_text(f"const REPOS={json.dumps([entry])};", encoding="utf-8")

    if allowed:
        assert maintainer.verify_leak_gates(site, ai)
    else:
        with pytest.raises(maintainer.MaintainerError, match="Listeneintrag"):
            maintainer.verify_leak_gates(site, ai)


def test_leak_gate_uses_blocklist_of_the_generator(tmp_path, monkeypatch):
    # Auch dann gesperrt, wenn das Repo oeffentlich ist: Die Liste ist ausdruecklich.
    site, ai = _clean_site(tmp_path, monkeypatch, ("fixture-listed",))
    _append(site / "bundles.html", " fixture-listed")

    with pytest.raises(maintainer.MaintainerError, match="fixture-listed"):
        maintainer.verify_leak_gates(site, ai)


@pytest.mark.parametrize("source", [None, "", "PRIVATE_GH_REPOS = []", "PRIVATE_GH_REPOS = load()", "PRIVATE_GH_REPOS = ["])
def test_leak_gate_stops_without_blocklist(tmp_path, monkeypatch, source):
    site, ai = _clean_site(tmp_path, monkeypatch)
    builder = ai / "_scripts" / "build_pages_site.py"
    builder.unlink() if source is None else builder.write_text(source, encoding="utf-8")

    with pytest.raises(maintainer.MaintainerError, match="Leak-Gate"):
        maintainer.verify_leak_gates(site, ai)
