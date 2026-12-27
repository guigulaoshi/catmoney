// 游戏钞脚本：照 SKILL.md 的用法真出一份 PDF，页数、面额都对；没有装 reportlab 的 Python 就跳过（写明怎么装）
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import path from 'node:path';

const script = path.join(import.meta.dirname, '..', 'scripts', 'play_money.py');
// 照 SKILL.md：机器上有几个 Python 时挨个试，用装好了 reportlab 的那个；都没有、有 uv 的临时带上
// Windows 上装的 Python 叫 python 或 py（没有 python3）
const candidates = [['python3'], ['/usr/bin/python3'], ['python'], ['py', '-3'], ['uv', 'run', '-q', '--no-project', '--with', 'reportlab', 'python']];
const python = candidates.find(c => spawnSync(c[0], [...c.slice(1), '-c', 'import reportlab'], { stdio: 'ignore' }).status === 0);
const run = (args, cwd) => spawnSync(python[0], [...python.slice(1), script, ...args], { cwd, encoding: 'utf8' });
const pages = file => (readFileSync(file).toString('latin1').match(/\/Type \/Page\b/g) || []).length;

test('按面额出一张纸：正反两页，打印出的张数跟要的一样', { skip: !python && '没有装了 reportlab 的 Python（pip install reportlab）' }, () => {
  const dir = mkdtempSync(path.join(tmpdir(), 'play-money-'));
  try {
    const r = run(['out.pdf', '--mix', '1:4,5:3,10:2,20:1', '--bank', 'TEST BANK'], dir);
    assert.equal(r.status, 0, r.stderr);
    assert.match(r.stdout, /\$1×4, \$5×3, \$10×2, \$20×1/);
    assert.equal(readFileSync(path.join(dir, 'out.pdf')).subarray(0, 5).toString(), '%PDF-');
    assert.equal(pages(path.join(dir, 'out.pdf')), 2, '一张纸正反两页');
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

test('超过一张纸的张数分成几张纸；校准纸只出一张', { skip: !python && '没有装了 reportlab 的 Python（pip install reportlab）' }, () => {
  const dir = mkdtempSync(path.join(tmpdir(), 'play-money-'));
  try {
    assert.equal(run(['two.pdf', '--mix', '1:15'], dir).status, 0);
    assert.equal(pages(path.join(dir, 'two.pdf')), 4, '15 张要两张纸');
    assert.equal(run(['cal.pdf', '--calibrate'], dir).status, 0);
    assert.equal(pages(path.join(dir, 'cal.pdf')), 2);
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

test('套系清单写坏了：停下报错，原文件不动；没有清单当空的', { skip: !python && '没有装了 reportlab 的 Python（pip install reportlab）' }, () => {
  const dir = mkdtempSync(path.join(tmpdir(), 'play-money-'));
  try {
    const load = () => spawnSync(python[0], [...python.slice(1), '-B', '-c', 'import sys; sys.path.insert(0, sys.argv[1]); import play_money as p; print(p.load_sets(sys.argv[2]))', path.dirname(script), dir], { encoding: 'utf8' });
    assert.equal(load().stdout.trim(), '[]');
    const file = path.join(dir, 'sets.json');
    writeFileSync(file, '[{"id": "a"');
    const r = load();
    assert.notEqual(r.status, 0);
    assert.match(r.stderr, /sets\.json/);
    assert.doesNotMatch(r.stderr, /Traceback/);
    writeFileSync(file, '[{"id": "a"}]');
    assert.match(load().stdout, /'id': 'a'/);
  } finally { rmSync(dir, { recursive: true, force: true }); }
});

const skip = !python && '没有装了 reportlab 的 Python（pip install reportlab）';
const inDir = fn => { const dir = mkdtempSync(path.join(tmpdir(), 'play-money-')); try { return fn(dir); } finally { rmSync(dir, { recursive: true, force: true }); } };
const plain = candidates.slice(0, -1).find(c => spawnSync(c[0], [...c.slice(1), '-c', ''], { stdio: 'ignore' }).status === 0);

test('没装 reportlab：说清装什么、怎么装，不抛原始报错；--help 照样看得到用法', { skip: !plain && '没有 Python' }, () => inDir(dir => {
  // 用假的 reportlab 包演「没装」：导入就报找不到，装没装的机器上都测得到
  const fake = path.join(dir, 'fake');
  mkdirSync(path.join(fake, 'reportlab'), { recursive: true });
  writeFileSync(path.join(fake, 'reportlab', '__init__.py'), "raise ModuleNotFoundError(\"No module named 'reportlab'\", name='reportlab')");
  const go = args => spawnSync(plain[0], [...plain.slice(1), script, ...args], { cwd: dir, encoding: 'utf8', env: { ...process.env, PYTHONPATH: fake, PYTHONDONTWRITEBYTECODE: '1' } });
  const r = go(['out.pdf']);
  assert.notEqual(r.status, 0);
  assert.doesNotMatch(r.stderr, /Traceback/);
  assert.match(r.stderr, /pip install reportlab pymupdf/);
  assert.match(r.stderr, /venv/);
  const h = go(['--help']);
  assert.equal(h.status, 0);
  assert.match(h.stdout, /--mix[\s\S]*pip install reportlab/);
}));

test('写错的面额、张数和套系编号：一句话说清，不抛原始报错，也不留半截 PDF；全角标点照认', { skip }, () => inDir(dir => {
  for (const args of [['--mix', 'abc'], ['--mix', '1:1.5'], ['--mix', '7:3'], ['--mix', '1:0'], ['--mix', '1:9999999999'], ['--sheets', ';'], ['--sheets', '1:5;5:x'], ['--mix', '1:501'], ['--bank', '\u{1F431}']]) {
    const r = run(['bad.pdf', ...args], dir);
    assert.notEqual(r.status, 0, args.join(' '));
    assert.doesNotMatch(r.stderr, /Traceback/, args.join(' '));
    assert.ok(r.stderr.trim(), args.join(' '));
    assert.equal(existsSync(path.join(dir, 'bad.pdf')), false, args.join(' '));
  }
  const r = run(['ok.pdf', '--mix', '1：4，5：6'], dir);
  assert.equal(r.status, 0, r.stderr);
  assert.match(r.stdout, /\$1×4, \$5×6/);
}));

test('银行名：每个字都有能印的字体，印不出来的去掉并说一声；再长也不出横幅', { skip }, () => inDir(dir => {
  const code = `
import sys; sys.path.insert(0, sys.argv[1])
import play_money as p
from reportlab.pdfgen import canvas
for name in ["快乐银行 É", "Müller ñ é", "Банк Müller", "BANK <b>&'"]:
    text, dropped = p.clean_bank(name)
    assert text == " ".join(name.upper().split()) and not dropped, (name, text, dropped)
    assert all(p.has_glyph(f, ch) for ch, f in zip(text, p.char_fonts(text))), name
assert p.clean_bank("快乐银行 \\U0001F431") == ("快乐银行", "\\U0001F431")
assert set(p.char_fonts("BANK OF PLAY")) == {"Times-Bold"}
assert p.char_fonts("快É")[1] == "Times-Bold"
seen = []
real = p.arc_text
def spy(c, cx, cy, r, text, fonts, fs, color, tracking=0.0):
    seen.append(p.arc_width(c, text, fonts, fs, tracking)); real(c, cx, cy, r, text, fonts, fs, color, tracking)
p.arc_text = spy
c = canvas.Canvas(sys.argv[2])
p.draw_front(c, 0, 0, p.BILL_W, p.BILL_H, 5, "LONG BANK NAME " * 8, "PM 1")
print(max(seen) / p.BILL_W)
`;
  const r = spawnSync(python[0], [...python.slice(1), '-B', '-c', code, path.dirname(script), path.join(dir, 'x.pdf')], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr);
  assert.ok(Number(r.stdout) < 0.56, `横幅约占票面宽的 0.54，字占了 ${r.stdout}`);
}));

test('输出给了文件夹、底图文件夹不存在或图坏了、偏移量离谱：一句话说清，不留半截文件', { skip }, () => inDir(dir => {
  writeFileSync(path.join(dir, 'file.txt'), 'x');
  mkdirSync(path.join(dir, 'art'));
  writeFileSync(path.join(dir, 'art', 'front_1.png'), 'junk');
  const preview = run(['bad.pdf', '--gallery', 'file.txt'], dir);
  for (const r of [preview, ...[['.'], ['bad.pdf', '--art-dir', 'nothere'], ['bad.pdf', '--art-dir', 'art'], ['bad.pdf', '--dx', '500'], ['bad.pdf', '--dy', 'nan']].map(a => run(a, dir))]) {
    assert.notEqual(r.status, 0, r.stdout);
    assert.doesNotMatch(r.stderr, /Traceback/);
    assert.equal(existsSync(path.join(dir, 'bad.pdf')), false, r.stderr);
  }
  mkdirSync(path.join(dir, 'empty'));
  assert.match(run(['ok.pdf', '--art-dir', 'empty'], dir).stdout, /用内置图案/);
}));
