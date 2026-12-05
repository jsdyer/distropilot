"""Publish selected package and support comparisons from the bundled capture."""
import images
from rpm_results import PAIRS, compare_rpms
from html import escape
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

BASE = "https://coolcode.ca/distropilot/records/"
COMPARISONS = {
    "ubuntu-24-04-vs-debian-13/": ("ubuntu_24_04", "debian_13"),
    "ubuntu-24-04-vs-26-04/": ("ubuntu_24_04", "ubuntu_26_04"),
}
PACKAGES = {
    "php": r"php\d+\.\d+",
    "python": r"python3\.\d+",
    "postgresql": r"postgresql-\d+",
    "nginx": r"nginx",
}
EXTENDED = {"eol-esm": "Ubuntu ESM", "eol-lts": "Debian LTS"}


def write_page(directory, path, heading, description, body):
    report = directory / path
    report.mkdir(exist_ok=True)
    root = "../../" if path else "../"
    canonical = BASE + path
    (report / "index.html").write_text(f"""<!doctype html>
<html lang="en-CA">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(heading)} · CoolCode</title>
  <meta name="description" content="{escape(description)}">
  <link rel="canonical" href="{canonical}">
  <link rel="stylesheet" href="{root}style.css">
</head>
<body>
  <header><a href="https://coolcode.ca/">CoolCode</a><a href="{root}">Distro Pilot</a></header>
  <main id="main">
    <div class="hero"><div><h1>{escape(heading)}</h1><p class="intro">{escape(description)}</p></div></div>
    {body}
  </main>
</body>
</html>
""", encoding="utf-8")
    return canonical


def captured_packages(project, repo, pattern):
    return sorted({
        (row["visiblename"], row["origversion"] or row["version"], row["subrepo"])
        for row in project["packages"]
        if row["repo"] == repo and re.fullmatch(pattern, row["visiblename"])
    })


def package_cell(entries):
    if not entries:
        return "No matching entry in this capture"
    rows = "".join(
        f"<li><code>{escape(name)} {escape(version)}</code> <small>{escape(section)}</small></li>"
        for name, version, section in entries
    )
    return f'<ul class="package-entries">{rows}</ul>'


def support_row(release):
    life = release.get("lifecycle", {})
    standard = life.get("eol") or "Unavailable in capture"
    extended = ", ".join(f"{label} through {life[key]}" for key, label in EXTENDED.items() if life.get(key))
    return (
        f'<tr><th scope="row">{escape(release["label"])}</th><td>{escape(standard)}</td>'
        f'<td>{escape(extended or "Unavailable in capture")}</td>'
        f'<td><a href="{escape(release["source"])}">Release support policy</a></td></tr>'
    )


def comparison(capture, releases):
    first, second = releases
    labels = [r["label"] for r in releases]
    headings = "".join(f'<th scope="col">{escape(label)}</th>' for label in labels)
    heading = f"{labels[0]} vs {labels[1]} for a web server"
    description = f"Compare PHP, Python, PostgreSQL and nginx package versions and support dates for {labels[0]} and {labels[1]}."
    checked = capture["checked_at"]
    rows = []
    for key, pattern in PACKAGES.items():
        project = capture["projects"].get(key)
        if project is None:
            continue
        entries = [captured_packages(project, release["id"], pattern) for release in releases]
        if not any(entries):
            continue
        cells = "".join(f"<td>{package_cell(packages)}</td>" for packages in entries)
        link = f'https://repology.org/project/{key}/versions'
        rows.append(f'<tr><th scope="row"><a href="{link}">{escape(project["label"])}</a></th>{cells}</tr>')
    if not rows:
        return None
    support = "".join(support_row(release) for release in releases)
    selection = f'{first["id"]},{second["id"]}'
    body = f"""
    <section aria-labelledby="packages">
      <h2 id="packages">Package versions in the capture</h2>
      <p>Repology package records were checked on <time datetime="{escape(checked)}">{escape(checked[:10])} UTC</time>. Base and update repositories are shown with their package revisions. Use the release’s package manager to check which one your system would install.</p>
      <div class="table-wrap" tabindex="0" role="region" aria-labelledby="packages">
        <table><thead><tr><th scope="col">Package</th>{headings}</tr></thead><tbody>{"".join(rows)}</tbody></table>
      </div>
      <p>Upstream version numbers alone cannot show which fixes a distribution has backported. Check the distribution’s advisories when planning a security update.</p>
    </section>
    <section aria-labelledby="support">
      <h2 id="support">Distribution support dates</h2>
      <div class="table-wrap" tabindex="0" role="region" aria-labelledby="support">
        <table><thead><tr><th scope="col">Release</th><th scope="col">Standard support ends</th><th scope="col">Other published maintenance</th><th scope="col">Official policy</th></tr></thead>
        <tbody>{support}</tbody></table>
      </div>
      <p>The dates come from <a href="https://salsa.debian.org/debian/distro-info-data">Debian’s distro-info-data</a>. Extended maintenance can have different package and architecture coverage. Ubuntu ESM requires an eligible subscription.</p>
      <p><a href="../../?releases={selection}#comparison-heading">Open this release pair in Distro Pilot</a> · <a href="../">See more package comparisons</a></p>
    </section>
    <section><h2>Test the migration</h2><p><a href="../install-images/?release={first["id"]}&amp;other={second["id"]}">Look for installer images in Open Seed</a></p>
      <p>Capture the packages and versions your application actually depends on, then test the migration using a copy of the application and data. If you deploy with containers, use <a href="/composediff/">Compose Diff</a> to review the configuration changes.</p>
    </section>"""
    return heading, description, body


def build_results(output: Path):
    capture = json.loads((output / "data/catalogue.json").read_text(encoding="utf-8"))
    repositories = {r["id"]: r for r in capture["repositories"]}
    directory = output / "records"
    directory.mkdir()
    urls = [write_page(directory, images.PATH, images.TITLE, images.INTRO, images.body(capture))]
    links = [f'<li><a href="{images.PATH}">{images.TITLE}</a></li>']
    for path, keys in COMPARISONS.items():
        if not all(key in repositories for key in keys):
            continue
        result = comparison(capture, [repositories[key] for key in keys])
        if result is not None:
            urls.append(write_page(directory, path, *result))
            links.append(f'<li><a href="{path}">{escape(result[0])}</a></li>')
    rpm_capture = json.loads((output / "data/rpm-packages.json").read_text())
    for path in PAIRS:
        result = compare_rpms(rpm_capture, path)
        urls.append(write_page(directory, path, *result))
        links.append(f'<li><a href="{path}">{escape(result[0])}</a></li>')
    description = "Compare AlmaLinux and Rocky Linux RPMs from official repositories alongside web server package versions and release support dates across common Ubuntu LTS and Debian releases."
    body = f'<section><ul>{"".join(links)}</ul><p><a href="../">Compare other releases and packages in Distro Pilot</a>.</p></section>'
    urls.insert(0, write_page(directory, "", "Linux server package and support comparisons", description, body))
    if links:
        sitemap = ET.Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
        for url in urls:
            ET.SubElement(ET.SubElement(sitemap, "url"), "loc").text = url
        ET.ElementTree(sitemap).write(output / "sitemap.xml", encoding="utf-8", xml_declaration=True)
