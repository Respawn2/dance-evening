import js from '@eslint/js';
import pluginVue from 'eslint-plugin-vue';
import prettier from 'eslint-config-prettier';
import globals from 'globals';

export default [
    {
        ignores: [
            'node_modules/',
            'dist/',
            'coverage/',
            'playwright-report/',
            'test-results/',
            'playwright/.auth/',
            'src/api/schemas.js',
        ],
    },
js.configs.recommended,
...pluginVue.configs['flat/recommended'],
{
    languageOptions: {
        ecmaVersion: 'latest',
        sourceType: 'module',
        globals: { ...globals.browser, ...globals.node },
    },
    rules: {
        'no-console': 'error',
        eqeqeq: ['error', 'always'],
        'vue/multi-word-component-names': ['error', { ignores: ['App'] }],
        'vue/no-v-html': 'error',
    },
},
prettier,
];
