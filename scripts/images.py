"""Build the independent entry point. Open Seed supplies current images at visit time."""
from html import escape

PATH = "install-images/"
TITLE = "Compare Linux installers, download sizes and packages"
INTRO = "How much do you need to download for Debian, Ubuntu or Arch? Compare two images, then check the packages and support dates for the matching releases."


def body(capture):
    releases = {r['id']: r for r in capture['repositories']}
    cards = []
    for key in ('debian_13', 'ubuntu_26_04', 'arch'):
        if key not in releases:
            continue
        repo = releases[key]
        date = repo.get('lifecycle', {}).get('eol')
        support = f"Standard support ends {date}." if date else "Rolling release." if repo['release_model'] == 'rolling' else "Check the publisher’s dates."
        cards.append(f'<li><a href="../../?releases={key}#comparison-heading">{escape(repo["label"])}</a> · {escape(support)}</li>')
    return f"""
<link rel="stylesheet" href="../../images.css">
<script type="module" src="../../images.mjs"></script>
<p id="loading" role="status">The interactive comparison reads both saved catalogues in this browser.</p>
<div id="compare" hidden>
  <h2>Try a pair</h2>
  <div id="presets"></div>
  <p id="stamp"></p><p id="notice" role="status"></p>
  <div class="choices">
    <label>Image A<select id="a"></select></label><label>Image B<select id="b"></select></label>
    <label>Connection speed<select id="speed"></select></label><label>Package to check<select id="project"></select></label>
  </div>
  <section id="plate" aria-labelledby="difference">
    <p class="eyebrow">Open Seed × Distro Pilot · Torrent payloads</p>
    <h2 id="difference" aria-live="polite"></h2>
    <p>Bars share a zero baseline. The larger file fills its bar. Times assume full speed throughout.</p>
    <div id="pair-chart"></div>
    <p id="context"></p>
  </section>
  <p><a id="packages">Compare packages</a> · <a id="permalink">Link to this comparison</a></p>
  <details><summary>Browse all images from smallest to largest</summary>
    <p>The longest bar is the largest known payload in this edition. Pick any two to compare above.</p>
    <ol id="ranked"></ol>
  </details>
</div>
<section>
<h2>What changes when you pick another image?</h2>
<p><a href="?pair=debian">Debian netinst or GNOME live?</a> A small network installer can fetch more software during setup. A live image lets you try a desktop first. <a href="?pair=ubuntu">Ubuntu desktop or server?</a> These can have different sizes even when they draw packages from the same release.</p>
<p><a href="?pair=rolling">Compare Arch and Debian.</a> Arch is a rolling distribution. Its dated image and the packages available today can differ. Check your processor architecture before choosing an image.</p>
<p>Package catalogue checked {escape(capture['checked_at'][:10])} UTC. Open a release to inspect the package records and any extended maintenance terms.</p>
<ul>{''.join(cards)}</ul>
<h2>How the records connect</h2>
<p>We match Debian’s major version and Ubuntu’s year and month in the Open Seed filename to the corresponding Distro Pilot repository. Ubuntu flavours show base packages only and can have different support windows. The match does not establish availability for a particular architecture. A project can include multiple package variants and revisions. Some entries, such as Ubuntu’s Firefox package, can point to software delivered separately. Open the full comparison for the package names behind each version. A missing match means the two catalogues could not be linked for that image.</p>
<p>Sizes cover the full torrent payload, in decimal GB. Later installation traffic is extra. Real transfers depend on peer availability, overhead and your connection. A successful check means the torrent metadata responded. Verify the downloaded image against the publisher’s signed checksums.</p>
<p>No download starts here. The selectors use saved public records. Only the comparison choices appear in a shared link. <a href="/openseed/linux-torrents/">Browse Open Seed’s Linux files</a> · <a href="../../">Build a migration plan in Distro Pilot</a></p>
</section>"""
