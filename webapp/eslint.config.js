/**
 * Copyright (c) 2026, RTE (https://www.rte-france.com)
 *
 * See AUTHORS.txt
 *
 * This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/.
 *
 * SPDX-License-Identifier: MPL-2.0
 *
 * This file is part of the Antares project.
 */

import eslint from "@eslint/js";
import queryPlugin from "@tanstack/eslint-plugin-query";
import routerPlugin from "@tanstack/eslint-plugin-router";
import vitestPlugin from "@vitest/eslint-plugin";
import jsdocPlugin from "eslint-plugin-jsdoc";
import licenseHeaderPlugin from "eslint-plugin-license-header";
import prettierPluginRecommended from "eslint-plugin-prettier/recommended";
import reactPlugin from "eslint-plugin-react";
import reactHookPlugin from "eslint-plugin-react-hooks";
import reactRefreshPlugin from "eslint-plugin-react-refresh";
import globals from "globals";
import tseslint from "typescript-eslint";

const E2E_FILES = ["playwright.config.ts", "e2e/**/*.ts"];

export default [
  // Must be defined here to be applied to all configurations.
  // cf. https://github.com/eslint/eslint/discussions/18304
  {
    ignores: [
      "dist/*",
      "license-header.js",
      "**/routeTree.gen.ts",
      "playwright-report/**",
      "test-results/**",
    ],
  },
  eslint.configs.recommended,
  ...tseslint.configs.recommended,
  ...tseslint.configs.stylistic,
  {
    ...reactPlugin.configs.flat.recommended,
    settings: {
      react: {
        version: "detect",
      },
    },
  },
  reactPlugin.configs.flat["jsx-runtime"],
  jsdocPlugin.configs["flat/recommended-typescript"],
  ...queryPlugin.configs["flat/recommended"],
  ...routerPlugin.configs["flat/recommended"],
  { ...vitestPlugin.configs.recommended, ignores: E2E_FILES },
  prettierPluginRecommended, // Must be the last one
  {
    languageOptions: {
      ecmaVersion: 2022,
      sourceType: "module",
      globals: {
        ...globals.browser,
        ...globals.es2022,
      },
    },
    plugins: {
      "license-header": licenseHeaderPlugin,
      "react-hooks": reactHookPlugin,
      "react-refresh": reactRefreshPlugin,
    },
    rules: {
      ...reactHookPlugin.configs.recommended.rules,
      "@typescript-eslint/array-type": ["error", { default: "array-simple" }],
      "@typescript-eslint/no-non-null-assertion": "error",
      "@typescript-eslint/no-restricted-imports": [
        "error",
        {
          paths: [
            {
              name: "lodash",
              message:
                'Import method directly `import [METHOD] from "lodash/[METHOD]"` (safest for bundle size).',
              allowTypeImports: true,
            },
            {
              name: "i18next",
              message: 'Use `import i18n from "@/i18n"` instead.',
              allowTypeImports: true,
            },
          ],
          patterns: [
            {
              group: ["@mui/material/*"],
              message: 'Import from "@mui/material"',
            },
            {
              group: ["@mui/x-tree-view/*"],
              message: 'Import from "@mui/x-tree-view"',
            },
            {
              group: ["react"],
              // Targets TYPE imports (PascalCase). Hooks (`use*`) are excluded so named
              // imports like `useEffectEvent` are allowed.
              importNamePattern:
                "^(?!use)(React|Function|Ref|Mutable|CSS|Component|Props|Form|Element)|^(?!use).*(Event|Handler|Attributes)$",
              message:
                'Use `React.[TYPE]` (e.g. `React.ReactNode`) instead of importing it directly from "react".',
            },
          ],
        },
      ],
      "@typescript-eslint/no-unused-expressions": ["error", { allowTernary: true }],
      "@typescript-eslint/no-unused-vars": ["error", { args: "none", ignoreRestSiblings: true }],
      camelcase: [
        "error",
        {
          properties: "never", // TODO: remove when server responses are camel case
          allow: [
            "MRT_", // For material-react-table
          ],
        },
      ],
      "array-callback-return": ["error", { checkForEach: true }],
      curly: "error",
      eqeqeq: "error",
      "guard-for-in": "error",
      "jsdoc/no-defaults": "off",
      "jsdoc/require-jsdoc": "off",
      "jsdoc/require-hyphen-before-param-description": "warn",
      "jsdoc/tag-lines": ["warn", "any", { startLines: 1 }], // Expected 1 line after block description
      "license-header/header": ["error", "license-header.js"],
      "no-console": "warn",
      "no-duplicate-imports": "error",
      "no-param-reassign": [
        "error",
        {
          props: true,
          ignorePropertyModificationsForRegex: [
            // For immer
            "^draft",
            // For `Array.prototype.reduce()`
            "acc",
            "Acc$",
            "accumulator",
          ],
        },
      ],
      "no-restricted-syntax": [
        "error",
        // https://github.com/mui/material-ui/issues/31096#issuecomment-2950173248
        {
          selector:
            ":not(MemberExpression[property.name=mode]) > MemberExpression[property.name=palette] > Identifier[name=theme]",
          message: "Don't use the palette directly. Use the CSS variable from `theme.vars.palette`",
        },
        {
          selector:
            "MemberExpression[property.name=mode] > MemberExpression[property.name=palette] > Identifier[name=theme]",
          message: "Don't use the palette mode directly. Use the hook `useThemeColorScheme`",
        },
        {
          selector: "Literal[value=/var\\(--mui-/]",
          message: "Don't use css vars directly. Import from `theme.vars`",
        },
        {
          selector: "TemplateElement[value.cooked=/var\\(--mui-/]",
          message: "Don't use css vars directly. Import from `theme.vars`",
        },
      ],
      "no-use-before-define": [
        "error",
        {
          // Function declarations are hoisted, so it’s safe.
          functions: false,
        },
      ],
      "react-refresh/only-export-components": ["warn", { allowConstantExport: true }],
      "react/hook-use-state": "error",
      "react/prop-types": "off",
      "react/self-closing-comp": "error",
      "react-hooks/exhaustive-deps": [
        "warn",
        {
          // Includes hooks from 'react-use'
          additionalHooks:
            "(useSafeMemo|useUpdateEffect|useUpdateEffectOnce|useDeepCompareEffect|useShallowCompareEffect|useCustomCompareEffect|useAsync)",
        },
      ],
      "require-await": "warn", // TODO: switch to "error" when the quantity of warning will be low
      "vitest/consistent-test-it": ["error", { fn: "test" }],
      "vitest/expect-expect": ["error", { assertFunctionNames: ["expect", "assert*"] }],
    },
  },
  {
    files: E2E_FILES,
    languageOptions: {
      globals: globals.node,
    },
    rules: {
      "vitest/consistent-test-it": "off",
      "vitest/expect-expect": "off",
      // Playwright fixtures call `use()`, which is not a React hook
      "react-hooks/rules-of-hooks": "off",
    },
  },
];
