import test from 'node:test';
import assert from 'node:assert/strict';
import {images,examples,series,supportText,duration,difference,downloadLink} from '../web/images-model.mjs';

test('match release series, guard base-only support and keep unfamiliar images',()=>{
  assert.equal(series('debian-live-15.1.0-amd64-kde.iso').id,'debian_15');
  assert.equal(series('ubuntu-28.04.1-desktop-amd64.iso').id,'ubuntu_28_04');
  assert.equal(series('Arch Linux 2028.01.01 x86_64').id,'arch');
  assert.equal(series('unofficial-debian-13.0.iso'),null);
  const rows=images(['xubuntu-28.04-minimal-amd64.iso','Other ISO'].map(title=>({title,kind:'Linux'})),
    [{id:'ubuntu_28_04',lifecycle:{eol:'2033-05-01'}}]);
  assert.equal(rows.length,2);
  assert.match(supportText(rows[1]),/flavour/);
  assert.match(supportText(rows[0]),/No matching/);
});
test('point releases are selected numerically, never by an old hardcoded ID',()=>{
  const rows=images(['debian-14.9.0-amd64-netinst.iso','debian-14.10.0-amd64-netinst.iso',
    'debian-live-14.10.0-amd64-gnome.iso'].map(title=>({kind:'Linux',title})),[]);
  assert.equal(examples(rows).length,1);
  assert.equal(examples(rows)[0].a.title,rows[1].title);
});
test('use decimal bit rates, preserve unknown and safely carry public record IDs',()=>{
  assert.equal(duration(125000000,1000),'1 second');
  assert.equal(duration(null,25),'Time unknown');
  assert.match(difference(500,1000),/2×/);
  assert.match(difference(null,null),/missing/);
  const url=new URL(downloadLink({id:'one:#&two'},'3000'),'https://coolcode.ca/');
  assert.equal(new URLSearchParams(url.hash.slice(1)).get('item'),'one:#&two');
});
