"""The website next to index.json: every page is there, every local link has a target, text is escaped."""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import hub  # noqa: E402
import website  # noqa: E402

# Proxer adds these for apps by itself: they have a page and are in no list
HELPERS = {"postgresql-database", "mysql-database"}


@pytest.fixture(scope="module")
def site(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("site")
    old = out / "modules" / "removed-module"
    old.mkdir(parents=True)
    (old / "index.html").write_text("old page")
    (old / "removed-module-1.0.0.tar.gz").write_bytes(b"published")
    hub.build(out)
    return out


class Page(HTMLParser):
    def __init__(self, path: Path):
        super().__init__()
        self.links: list[str] = []
        self.ids: set[str] = set()
        self.feed(path.read_text())

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get("id"):
            self.ids.add(a["id"])
        if tag in ("a", "img", "link", "script") and (a.get("href") or a.get("src")):
            self.links.append(a.get("href") or a["src"])


@pytest.mark.parametrize("area", ["modules", "images", "app-sets"])
def test_everything_has_a_page_and_is_in_its_own_list(site, area):
    index = json.loads((site / "index.json").read_text())
    listed = {link for link in Page(site / area / "index.html").links if re.fullmatch(r"[a-z0-9.-]+/", link)}
    assert listed - {"../"} == {f"{i}/" for i in index[area.replace("-", "_")] if i not in HELPERS}
    assert all((site / area / i / "index.html").is_file() for i in index[area.replace("-", "_")])


def test_the_search_page_finds_everything(site):
    index = json.loads((site / "index.json").read_text())
    links = set(Page(site / "search" / "index.html").links)
    for area in ("modules", "images", "app_sets"):
        assert {f"../{area.replace('_', '-')}/{i}/" for i in index[area] if i not in HELPERS} <= links


def test_only_an_app_with_containers_lists_them(site):
    index = json.loads((site / "index.json").read_text())
    for i, rec in index["app_sets"].items():
        page = (site / "app-sets" / i / "index.html").read_text()
        assert ("<h2>Containers</h2>" in page) == bool(rec["versions"][0]["images"]), i


def test_module_sets_are_in_the_index_only(site):
    """Proxer reads them, people see modules, images and apps. The old address leads on."""
    assert json.loads((site / "index.json").read_text())["sets"]
    for path in site.rglob("*.html"):
        links = [link for link in Page(path).links if not link.endswith("/sets/")]  # the page's own address
        assert not any(re.search(r"(^|/)sets/", link) for link in links), path.relative_to(site)
        if path.relative_to(site).parts[0] != "modules":  # what a module says about itself has its own version
            assert not re.search(r"(app|module) sets?\b", path.read_text(), re.I), path.relative_to(site)
    assert 'content="0; url=../modules/"' in (site / "sets/index.html").read_text()


def test_logos_are_credited_and_belong_to_something():
    brand = json.loads((website.WEB / "logos.json").read_text())
    ids = {d.name for d in hub.module_dirs()}
    assert set(brand["modules"]) <= ids
    assert {*brand["modules"].values(), *brand["os"].values()} == set(brand["logos"])
    files = {p.name for p in (website.WEB / "assets" / "logos").iterdir()}
    assert files == {logo["file"] for logo in brand["logos"].values()}
    assert all(logo["credit"] and logo["licence"] and logo["terms"] for logo in brand["logos"].values())


def test_local_links_have_a_target(site):
    for path in site.rglob("*.html"):
        for link in Page(path).links:
            if link.startswith(website.SITE_URL):
                target = site / re.split(r"[?#]", link.removeprefix(website.SITE_URL))[0]
            elif link.startswith("https://"):
                continue
            else:
                target = path.parent / re.split(r"[?#]", link)[0] if not link.startswith("#") else path
            target = target / "index.html" if target.is_dir() else target
            assert target.is_file(), f"{path.relative_to(site)}: {link}"
            anchor = link.partition("#")[2]
            assert not anchor or anchor in Page(target).ids, f"{path.relative_to(site)}: {link}"


def test_a_removed_module_loses_its_page_but_keeps_its_archives(site):
    old = site / "modules" / "removed-module"
    assert not (old / "index.html").exists()
    assert (old / "removed-module-1.0.0.tar.gz").is_file()


def test_a_second_build_changes_nothing(site):
    before = {p: p.read_bytes() for p in site.rglob("*") if p.is_file()}
    hub.build(site)
    assert before == {p: p.read_bytes() for p in site.rglob("*") if p.is_file()}


def test_notes_are_escaped():
    html = website.notes_html("Uses `<name>` & more\nin one line.\n\n- first\n  goes on\n- <script>")
    assert html == ("<p>Uses <code>&lt;name&gt;</code> &amp; more in one line.</p>\n"
                    "<ul><li>first goes on</li><li>&lt;script&gt;</li></ul>")


def test_modules_proxer_adds_by_itself_are_not_listed(site):
    for page in ("modules/index.html", "search/index.html", "index.html"):
        text = (site / page).read_text()
        assert "postgresql-database" not in text and "mysql-database" not in text, page
    assert "Added by itself" in (site / "modules/mysql-database/index.html").read_text()
    for mid in ("postgresql", "mariadb", "mysql"):
        assert "Databases for apps" in (site / "modules" / mid / "index.html").read_text()
    assert "Databases for apps" not in (site / "modules/docker/index.html").read_text()
