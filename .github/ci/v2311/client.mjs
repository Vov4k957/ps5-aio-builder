// Only receives normalized Windows names. Resolve a named path before looking
// for an implicit assignment in a directory. An explicit path cannot degrade
// to a match on just the leaf.
import {win32 as win} from 'node:path';
const esc = x => x.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const boundary = '[^\\p{L}\\p{N}_.-]';
function word(text, part) {
  return !!part && new RegExp('(?:^|'+boundary+')'+esc(part)+'(?=$|'+boundary+')','u').test(text);
}
export function assignment(t, file) {
  if (!t?.active || !file) return false;
  const g = t.goal.toLowerCase().replaceAll('/', '\\');
  if (!/(задан|задач|услови|инструкци|требован|выполн|реши|сделай|поруч|проч(ти|итай)|читай|task|assignment|instructions?|implement|follow|requirements?|\bread\b|\bsolve\b)/iu.test(g)) return false;
  const name = win.basename(file);
  if (!name) return false;
  const paths = [];
  for (const m of g.matchAll(/"([^"\n]+)"|‘([^’\n]+)’|«([^»\n]+)»|`([^`\n]+)`|([^\s"'«»`<>()\[\],;]+)/gu)) {
    const spec = win.normalize((m[1] || m[2] || m[3] || m[4] || m[5]).replace(/[.!?]+$/, ''));
    if (win.basename(spec) === name && spec.includes('\\')) paths.push(spec);
  }
  if (paths.length) return paths.some(spec => file === spec ||
      (!win.isAbsolute(spec) && file.endsWith('\\'+spec)));
  if (word(g,name)) return true;
  const dir = win.basename(win.dirname(file));
  return word(g,dir) && /^(?:message|readme|tasks?|instructions?|assignment|задани[ея]|услови[ея]|тз|requirements?)(?:[._ -]|$)/iu.test(name);
}

// Only a periodically identical suffix across the three *complete* windows
// may corroborate loop21. Do not normalize digits, punctuation or whitespace.
// Work is linear and bounded, even on long runs of a single character.
const N=3*4096;
export function confirm(s,text,run) {
  s.tail2311=((s.tail2311||'')+text).slice(-N);
  if (run<3 || s.tail2311.length<N) return false;
  const x=s.tail2311, prefix=new Uint16Array(N);
  for (let i=1,j=0;i<N;i++) {
    while (j && x[i]!==x[j]) j=prefix[j-1];
    if (x[i]===x[j]) ++j;
    prefix[i]=j;
  }
  return N-prefix[N-1]<=N/4;
}

// Aggregate only. Never store argument text, generated text or task IDs in logs.
export function outcome(s,c) {
  const d=c.delta || {};
  s.visible2311 ||= !!d.content;
  s.tools2311 ||= !!(d.tool_calls?.length||d.function_call);
  if (!c.finish_reason) return;
  return {seq:s.seq,visible:!!s.visible2311,tool:!!s.tools2311,finish:c.finish_reason};
}
