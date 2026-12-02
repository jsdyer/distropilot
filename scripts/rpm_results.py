"""Publish comparable, exact-name RPM observations from vendor repositories."""
from html import escape

PAIRS = {
    "almalinux-9-vs-10-rpm-packages/": ("alma9", "alma10"),
    "rocky-linux-9-vs-10-rpm-packages/": ("rocky9", "rocky10"),
    "almalinux-10-vs-rocky-linux-10-rpm-packages/": ("alma10", "rocky10"),
}


def rpm_cell(section_rows):
    if not section_rows:
        return "No matching RPM"
    parts = []
    for section, rpm in section_rows:
        epoch = rpm["epoch"] + ":" if rpm["epoch"] != "0" else ""
        evr = epoch + rpm["version"] + "-" + rpm["release"]
        parts.append(f'<code>{escape(evr)}</code><br><small>{escape(section)} · {escape(rpm["arch"])}'
                     f' · built {escape(rpm["built"][:10])}</small>')
    if len(parts) == 1:
        return parts[0]
    return (parts[0] + f"<details><summary>{len(parts)-1} additional RPM entries</summary>"
            + "<br>".join(parts[1:]) + "</details>")


def compare_rpms(capture, path):
    pair = [capture["releases"][key] for key in PAIRS[path]]
    first, second = [release["label"] for release in pair]
    title = f"{first} vs {second} RPM package versions"
    desc = f"Compare {first} and {second} x86_64 BaseOS and AppStream packages for web servers, databases and system administration."
    rows = []
    for name in capture["names"]:
        found = [[(section, rpm) for section, values in release["sections"].items()
                  for rpm in values["packages"].get(name, [])] for release in pair]
        if not any(found):
            continue
        versions = [{rpm["version"] for _, rpm in items} for items in found]
        status = "one" if not all(found) else ("same" if versions[0] == versions[1] else "different")
        cells = "".join(f"<td>{rpm_cell(items)}</td>" for items in found)
        rows.append(f'<tr id="rpm-{escape(name)}" data-state="{status}"><th scope="row">'
                    f'<a href="#rpm-{escape(name)}">{escape(name)}</a></th>{cells}</tr>')
    sources = []
    for release in pair:
        for section, data in release["sections"].items():
            sources.append(f'<li><a href="{escape(data["source"])}">{escape(release["label"])} {escape(section)} index</a>'
                           f' · metadata published {escape(data["published"][:10])} UTC</li>')
    checked = escape(capture["checked_at"])
    links = []
    for other, keys in PAIRS.items():
        if other != path:
            label = " vs ".join(capture["releases"][key]["label"] for key in keys)
            links.append(f'<a href="../{other}">{escape(label)}</a>')
    body = f"""<section aria-labelledby="pkg-heading">
    <h2 id="pkg-heading">Server RPMs in the official repositories</h2>
    <p>{len(rows)} exact package names have a match in at least one release. Checked <time datetime="{checked}">{checked[:10]} UTC</time>.
    Each cell lists one RPM per upstream version line and repository section, selected by the most recent build time. Expand a cell to see additional entries, including parallel PHP and database versions. Version lines group the first two dot-separated components.</p>
    <form id="rpm-controls" hidden><label>Find a package <input id="rpm-search" type="search" placeholder="php, mariadb, podman…"></label>
    <label>Show <select id="rpm-filter"><option value="all">All captured packages</option><option value="different">Different upstream versions</option>
    <option value="same">Same upstream version</option><option value="one">Found in one release only</option></select></label></form>
    <p id="rpm-count" aria-live="polite"></p><div class="table-wrap" tabindex="0" role="region" aria-labelledby="pkg-heading">
    <table><thead><tr><th scope="col">Package</th><th scope="col">{escape(first)}</th><th scope="col">{escape(second)}</th></tr></thead>
    <tbody id="rpm-rows">{''.join(rows)}</tbody></table></div></section>
    <section><h2>Reading the comparison</h2><p>The x86_64 repositories can contain x86_64 and architecture-independent noarch builds.
    The upstream-version filter compares sets of captured versions, ignoring distro revisions. DNF can select another build because of an enabled module stream,
    repository priorities or dependencies. Check a specific host with <code>dnf list --showduplicates PACKAGE</code>.</p>
    <p>The capture covers the two named repository sections. EPEL, CRB, third-party repositories, alternate x86-64-v2 builds and other architectures are outside it.</p>
    <h2>Repository metadata</h2><ul>{''.join(sources)}</ul><p>Other comparisons · {' · '.join(links)} · <a href="../">All server comparisons</a></p></section>
    <script type="module" src="../../rpm-filter.mjs"></script>"""
    return title, desc, body
