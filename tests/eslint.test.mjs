import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { ESLint } from 'eslint';
import tseslint from 'typescript-eslint';
import reactHooks from 'eslint-plugin-react-hooks';
import { agentLinter } from '../eslint.config.mjs';

async function messages(source, extension = '.ts') {
  const root = mkdtempSync(join(tmpdir(), 'agent-lint-eslint-'));
  try {
    const file = join(root, 'example' + extension);
    writeFileSync(file, source);
    writeFileSync(join(root, 'tsconfig.json'), JSON.stringify({
      compilerOptions: { strict: true, target: 'ES2022', jsx: 'react-jsx' },
      include: ['*.ts', '*.tsx'],
    }));
    const eslint = new ESLint({
      cwd: root,
      overrideConfigFile: true,
      overrideConfig: agentLinter({ tseslint, reactHooks, tsconfigRootDir: root }),
    });
    const [result] = await eslint.lintFiles([file]);
    assert.equal(result.fatalErrorCount, 0, JSON.stringify(result.messages));
    return result.messages.map(message => message.ruleId);
  } finally {
    rmSync(root, { recursive: true, force: true });
  }
}

test('reports a floating Promise, including one prefixed with void', async () => {
  for (const statement of ['save();', 'void save();']) {
    assert.ok((await messages(`async function save() {}\n${statement}`))
      .includes('@typescript-eslint/no-floating-promises'));
  }
});

test('accepts a handled Promise', async () => {
  assert.deepEqual(await messages('async function save() {}\nawait save();\nexport {};'), []);
});

test('checks dependencies in React components and TypeScript custom hooks', async () => {
  const component = "import { useEffect } from 'react';\n" +
    'export function Card({value}: {value: number}) {\n' +
    'useEffect(() => { console.log(value); }, []); return null; }';
  assert.ok((await messages(component, '.tsx')).includes('react-hooks/exhaustive-deps'));
  const hook = "import { useEffect } from 'react';\n" +
    'export function useValue(value: number) { useEffect(() => { console.log(value); }, []); }';
  assert.ok((await messages(hook)).includes('react-hooks/exhaustive-deps'));
});

test('accepts complete effect dependencies', async () => {
  assert.deepEqual(await messages("import { useEffect } from 'react';\n" +
    'export function useValue(value: number) { useEffect(() => { console.log(value); }, [value]); }'), []);
});

test('reports conditional React hooks', async () => {
  assert.ok((await messages("import { useState } from 'react';\n" +
    'export function Card({show}: {show: boolean}) { if (show) useState(0); return null; }', '.tsx'))
    .includes('react-hooks/rules-of-hooks'));
});

test('reports bug-prone patterns from the shared rule subset', async () => {
  const ids = await messages('declare const items: number[];\n' +
    'for (const i in items) { items[i]; }\n' +
    'delete items[0];\n' +
    'if (items.length === NaN) { throw "bad"; }\n' +
    'export {};');
  for (const id of ['@typescript-eslint/no-for-in-array', '@typescript-eslint/no-array-delete',
    '@typescript-eslint/only-throw-error', 'use-isnan']) {
    assert.ok(ids.includes(id), id);
  }
});
