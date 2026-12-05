// Only match known filename conventions. A point release uses its series repository.
export function series(title) {
  let m = title.match(/^debian(?:-edu|-live|-mac)?-(\d+)\.\d+(?:\.\d+)?-/i);
  if (m) return {id:'debian_'+m[1], note:'Debian series'};
  m = title.match(/^(ubuntu(?:-budgie)?|kubuntu|lubuntu|ubuntustudio|xubuntu)-(\d+)\.(\d\d)(?:\.\d+)?-/i);
  if (m) return {id:'ubuntu_'+m[2]+'_'+m[3], note:m[1].toLowerCase()==='ubuntu'?'Ubuntu series':'Ubuntu base only', flavour:m[1].toLowerCase()!=='ubuntu'};
  if (/^Arch Linux \d{4}\.\d\d\.\d\d x86_64$/i.test(title)) return {id:'arch',note:'Rolling repository'};
  return null;
}

export function images(items, repositories) {
  const byId = new Map(repositories.map(r=>[r.id,r]));
  return items.filter(i=>i.kind==='Linux').map(item=>{
    const match = series(item.title);
    return {...item,match,repo:byId.get(match?.id),bytes:Number.isSafeInteger(item.size_bytes)&&item.size_bytes>0?item.size_bytes:null};
  }).sort((a,b)=>a.title.localeCompare(b.title,'en',{numeric:true}));
}

export const speeds = [['0.056','56 kbps dial-up'],['5','5 Mbps'],['25','25 Mbps'],['100','100 Mbps'],['1000','1 Gbps'],['3000','3 Gbps fibre']];
export const presets = [
  ['servers','Debian vs Ubuntu servers',/^debian-\d.*-amd64-netinst\./,/^ubuntu-\d.*-live-server-amd64\./,'php'],
  ['debian','Debian netinst vs GNOME',/^debian-\d.*-amd64-netinst\./,/^debian-live-\d.*-amd64-gnome\./,'vlc'],
  ['ubuntu','Ubuntu desktop vs server',/^ubuntu-\d.*-desktop-amd64\./,/^ubuntu-\d.*-live-server-amd64\./,'python'],
  ['desktops','KDE vs Xfce live',/^debian-live-\d.*-amd64-kde\./,/^debian-live-\d.*-amd64-xfce\./,'git'],
  ['rolling','Arch vs Debian',/^Arch Linux /,/^debian-\d.*-amd64-netinst\./,'podman']
];

export function examples(rows) {
  const newest = pattern => rows.filter(r=>pattern.test(r.title)).at(-1);
  return presets.map(([id,label,a,b,project])=>({id,label,a:newest(a),b:newest(b),project}))
    .filter(p=>p.a && p.b);
}

export const gb = bytes => bytes===null?'Size unknown':(bytes/1e9).toLocaleString('en-CA',{maximumSignificantDigits:3})+' GB';
export function duration(bytes,speed) {
  if (bytes===null || !(speed>0)) return 'Time unknown';
  const seconds = bytes*8/(speed*1e6);
  if (seconds<1) return 'under 1 second';
  const [scale,unit] = seconds>=86400?[86400,'day']:seconds>=3600?[3600,'hour']:seconds>=60?[60,'minute']:[1,'second'];
  const n = Number((seconds/scale).toPrecision(2));
  return n.toLocaleString('en-CA')+' '+unit+(n===1?'':'s');
}
export function difference(a,b) {
  if (a===b) return a===null?'A file size is missing.':'Both payloads have the same size.';
  if (a===null || b===null) return 'A file size is missing.';
  const ratio = Math.max(a,b)/Math.min(a,b);
  const delta = Math.abs(a-b);
  const [larger,smaller]=a>b?['A','B']:['B','A'];
  const extra=delta<1e6?delta.toLocaleString('en-CA')+' bytes':gb(delta);
  return larger+' is '+extra+' larger than '+smaller+(ratio>=1.01?' and '+Number(ratio.toPrecision(3))+'× its size.':'.');
}
export function supportText(row) {
  if (!row.repo) return 'No matching repository in this capture.';
  if (row.match.flavour) return 'Check the flavour’s own support policy.';
  if (row.repo.release_model==='rolling') return 'Rolling release. No fixed end date here.';
  return row.repo.lifecycle?.eol?'Standard support ends '+row.repo.lifecycle.eol+'.':'No standard end date recorded.';
}
export function downloadLink(row,speed) {
  return '/openseed/#'+new URLSearchParams({item:row.id,speed});
}
