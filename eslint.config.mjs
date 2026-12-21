import { readFileSync } from 'node:fs';
import { isAbsolute } from 'node:path';

const policy = JSON.parse(readFileSync(new URL('./policy.json', import.meta.url), 'utf8'));

// Supply the target project's plugins so its installed versions and parser are used.
export function agentLinter({ tseslint, reactHooks, tsconfigRootDir }) {
  if (typeof tsconfigRootDir !== 'string' || !isAbsolute(tsconfigRootDir)) {
    throw new Error('agentLinter requires an absolute tsconfigRootDir');
  }
  return [
    {
      name: 'agent-linter/typescript',
      files: ['**/*.{ts,tsx,mts,cts}'],
      languageOptions: {
        parser: tseslint.parser,
        parserOptions: { projectService: true, tsconfigRootDir },
      },
      plugins: { '@typescript-eslint': tseslint.plugin },
      rules: policy.typescript_rules,
    },
    {
      name: 'agent-linter/react',
      files: ['**/*.{js,jsx,ts,tsx,mts,cts}'],
      languageOptions: { parserOptions: { ecmaFeatures: { jsx: true } } },
      plugins: { 'react-hooks': reactHooks },
      rules: policy.react_rules,
    },
  ];
}
