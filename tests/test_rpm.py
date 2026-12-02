import hashlib
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from rpm_snapshot import collect_section, read_packages
from rpm_results import PAIRS, compare_rpms


def entry(ver, arch, built):
    return (f'<package><name>new-package</name><arch>{arch}</arch><version epoch="1" ver="{ver}" rel="2.el10"/>'
            f'<time build="{built}"/></package>')


class RPMTests(unittest.TestCase):
    def test_collects_latest_matching_build_validates_checksum(self):
        xml = ('<metadata packages="3">'+entry("1.1","x86_64",100)+entry("1.2","x86_64",200)+
               entry("2.0","aarch64",300)+'</metadata>').encode()
        compressed = gzip.compress(xml)
        checksum = hashlib.sha256(compressed).hexdigest()
        href = f'repodata/{checksum}-primary.xml.gz'
        manifest = (f'<repomd><data type="primary"><location href="{href}"/><size>{len(compressed)}</size>'
                    f'<open-size>{len(xml)}</open-size><checksum type="sha256">{checksum}</checksum>'
                    f'<timestamp>400</timestamp></data></repomd>').encode()
        def get(url, _):
            return manifest if url.endswith('repomd.xml') else compressed
        result = collect_section('https://example.org/', 'AppStream', {'new-package'}, get)
        self.assertEqual([r['version'] for r in result['packages']['new-package']], ['1.2', '1.1'])
        self.assertEqual(result['packages']['new-package'][0]['epoch'], '1')
        with self.assertRaisesRegex(ValueError, 'checksum'):
            collect_section('https://example.org/','AppStream',{'new-package'},
                            lambda url,_: manifest if url.endswith('repomd.xml') else compressed[:-1])
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            read_packages(xml.replace(b'packages="3"',b'packages="4"'),{'new-package'})

    def test_all_pair_tables_and_sources(self):
        capture=json.loads((ROOT/'web/data/rpm-packages.json').read_text())
        for path, keys in PAIRS.items():
            title, _, body = compare_rpms(capture,path)
            for key in keys:
                self.assertIn(capture['releases'][key]['label'],title)
                for source in capture['releases'][key]['sections'].values():
                    self.assertIn(source['source'],body)
            self.assertIn('id="rpm-php-fpm"',body)
