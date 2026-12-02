"""Collect named binary RPMs from each distribution's own primary metadata."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def download(url, limit):
    with urlopen(Request(url, headers={"User-Agent": "CoolCode Distro Pilot (https://coolcode.ca/distropilot/)"}), timeout=45) as response:
        data = response.read(limit + 1)
    if not data or len(data) > limit:
        raise ValueError("Invalid RPM metadata size for " + url)
    return data


def timestamp(value):
    return datetime.fromtimestamp(int(value), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def read_packages(raw, names):
    events = ET.iterparse(BytesIO(raw), events=("start", "end"))
    _, root = next(events)
    if root.tag.split("}")[-1] != "metadata":
        raise ValueError("Invalid RPM package list")
    expected = int(root.attrib["packages"])
    newest = {}
    seen = 0
    for event, package in events:
        if event != "end" or package.tag.split("}")[-1] != "package":
            continue
        seen += 1
        name, arch = package.findtext("{*}name"), package.findtext("{*}arch")
        if name not in names or arch not in ("x86_64", "noarch"):
            root.clear()
            continue
        build = int(package.find("{*}time").attrib["build"])
        version = package.find("{*}version").attrib
        rpm = {"epoch": version["epoch"], "version": version["ver"], "release": version["rel"],
               "arch": arch, "built": timestamp(build)}
        # A reproducible representative from the repository, not DNF's dependency selection.
        key = (rpm["built"], rpm["release"], arch, rpm["version"], rpm["epoch"])
        # Preserve parallel upstream lines, such as PHP 8.0, 8.2 and 8.4.
        branch = ".".join(rpm["version"].split(".")[:2])
        grouped = newest.setdefault(name, {})
        if branch not in grouped or key > grouped[branch][0]:
            grouped[branch] = (key, rpm)
        root.clear()
    if seen != expected:
        raise ValueError("Incomplete RPM metadata")
    if not newest:
        raise ValueError("No configured names matched repository")
    return {name: [item for _, item in sorted(grouped.values(), reverse=True)]
            for name, grouped in sorted(newest.items())}


def collect_section(base, section, names, fetch=download):
    url = base + section + "/x86_64/os/"
    manifest = ET.fromstring(fetch(url+"repodata/repomd.xml", 1_000_000))
    primary = manifest.find("{*}data[@type='primary']")
    href = primary.find("{*}location").attrib["href"]
    checksum = primary.find("{*}checksum")
    if not re.fullmatch(r"repodata/[0-9a-f]+-primary\.xml\.gz", href) or checksum.attrib["type"] != "sha256":
        raise ValueError("Unknown RPM metadata format at " + url)
    compressed = fetch(url+href, 32_000_000)
    if len(compressed) != int(primary.findtext("{*}size")) or sha256(compressed).hexdigest() != checksum.text:
        raise ValueError("RPM metadata checksum or size mismatch")
    size = int(primary.findtext("{*}open-size"))
    if not 0 < size <= 180_000_000:
        raise ValueError("Uncompressed RPM metadata exceeds limit")
    with gzip.GzipFile(fileobj=BytesIO(compressed)) as gz:
        raw = gz.read(size+1)
    if len(raw) != size:
        raise ValueError("Uncompressed RPM metadata size mismatch")
    return {"source": url+"repodata/repomd.xml", "published": timestamp(primary.findtext("{*}timestamp")),
            "packages": read_packages(raw, names)}


def collect_rpms():
    config = json.loads((ROOT/"config/rpm-packages.json").read_text())
    names = set(config["names"])
    result = {}
    # Bound memory use while parsing BaseOS primary XML.
    with ThreadPoolExecutor(max_workers=2) as pool:
        jobs = [(key, info["label"], section, pool.submit(collect_section, info["base"], section, names))
                for key, info in config["releases"].items() for section in ("BaseOS", "AppStream")]
        for key, label, section, task in jobs:
            result.setdefault(key, {"label": label, "sections": {}})["sections"][section] = task.result()
    return {"checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "names": sorted(names), "releases": result}
