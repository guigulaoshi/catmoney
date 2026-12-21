// 游戏钞脚本：照 SKILL.md 的用法真出一份 PDF，页数、面额都对；没有装 reportlab 的 Python 就跳过（写明怎么装）
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, rmSync } from 'node:fs';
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
