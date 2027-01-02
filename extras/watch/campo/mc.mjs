// Pasa Monkey C sencillo a JS para probarlo sin simulador: quita tipos e imports y pone this. a los campos (todos empiezan por _)
import fs from 'fs';
const def = (o, f) => { for (const k in f) Object.defineProperty(o.prototype, k, { value: f[k], configurable: true }); };
def(Number, { toNumber() { return Math.trunc(this); }, toFloat() { return +this; }, abs() { return Math.abs(this); }, format(f) { const z = f.match(/%0(\d)d/), q = f.match(/%\.(\d)f/); return q ? (+this).toFixed(+q[1]) : String(Math.trunc(this)).padStart(z ? +z[1] : 0, '0'); } });
def(Array, { size() { return this.length; }, add(x) { this.push(x); return this; } }); def(String, { equals(x) { return String(this) === x; } });
export const mc = (names, env = {}) => {
  let js = names.map(n => fs.readFileSync(new URL(`source/${n}.mc`, import.meta.url), 'utf8')).join('\n');
  js = js.replace(/^import .*$/gm, '').replace(/\(:\w+\)\s*$/gm, '').replace(/\s+as\s+(\[[^\]]*\]|[\w.]+(<[^<>]*(<[^<>]*>)?[^<>]*>)?)\??/g, '');
  const out = [], K = {};
  js = js.replace(/enum \{([^}]*)\}/g, (_, l) => { l.split(',').forEach((x, i) => { K[x.trim()] = i; }); return ''; }).replace(/^ {4}const (\w+) = (.*?);.*$/gm, (_, n, v) => { out.push(`const ${n} = ${v};`); return ''; });
  js = js.replace(/^ {4}(?:private )?var (\w+)/gm, '    $1').replace(/^ {4}(?:private )?function initialize/gm, '    constructor').replace(/^ {4}(?:private )?function /gm, '    ');
  const meth = new Set([...js.matchAll(/^ {4}(\w+)\(.*\) \{$/gm)].map(m => m[1])).add('showAlert');
  js = js.replace(/^class (\w+)( extends [\w.]+)?/gm, 'class $1$2').replace(/\w+\.constructor\(\);/g, '').replace(/(\w+\.)?\b(DataField|DataFieldAlert)\.initialize\(\);/g, 'super();');
  js = js.split('\n').map(l => /^ {4}\w+( = .*)?;/.test(l) ? l : l.replace(/"[^"]*"|(?<![\w.])_(\w+)/g, (q, n) => n ? 'this._' + n : q).replace(/(?<![\w.])(\w+)(?=\()/g, (m, n) => meth.has(n) && !/^ {4}\w+\(.*\{$/.test(l) ? 'this.' + n : m)).join('\n');
  js = js.replace(/= \{\};/g, '= new Dict();').replace(/\{ :(\w+) => (\w+), :(\w+) => (\w+) \}/g, '{ $1: $2, $3: $4 }').replace(/(\w+) has :(\w+)/g, "'$2' in $1").replace(/^ {4}(\w+) = \{\}/gm, '    $1 = new Dict()');
  js = js.replace(/\.length\(\)/g, '.length');
  js = js.replace(/\.slice\((\w+), null\)/g, '.slice($1)');
  js = js.replace(/([\w.]+) instanceof String/g, "typeof $1 === 'string'");
  js = js.replace(/this\._arte\.([A-Z]+)/g, '$1');
  const M = { round: Math.round, rand: () => 7, PI: Math.PI, sin: Math.sin, cos: Math.cos, toRadians: x => x * Math.PI / 180 };
  const cls = [...js.matchAll(/^class (\w+)/gm)].map(m => m[1]), e = { ...K, Math: M, ...env };
  return new Function(...Object.keys(e), `${out.join('\n')}\n${js}\nreturn {${cls.join(',')}};`)(...Object.values(e));
};
