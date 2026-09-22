import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

const eslintConfig = defineConfig([
  ...nextVitals,
  ...nextTs,
  // Override default ignores of eslint-config-next.
  globalIgnores([
    // Default ignores of eslint-config-next:
    ".next/**",
    "out/**",
    "build/**",
    "next-env.d.ts",
  ]),
  {
    rules: {
      // Data-fetch-on-mount and mounted-flag patterns (used across pages for
      // SSR-safe rendering) are intentional here; treat as review hints.
      "react-hooks/set-state-in-effect": "warn",
    },
  },
]);

export default eslintConfig;
