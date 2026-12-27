// The browsers that Next.js builds for. Next.js adds no polyfills for CSS.
const browsers = require("next/dist/shared/lib/modern-browserslist-target");

module.exports = {
  extends: ["stylelint-config-standard"],
  customSyntax: "postcss-styled-syntax",
  plugins: ["stylelint-no-unsupported-browser-features"],
  rules: {
    // styled-components compiles the nesting into plain selectors.
    "plugin/no-unsupported-browser-features": [true, { browsers, ignore: ["css-nesting"], ignorePartialSupport: true }],
    "media-feature-range-notation": "prefix",
    "color-function-notation": ["modern"],
    // temp rules after upgrade
    "nesting-selector-no-missing-scoping-root": null,
    "no-empty-source": null,
    "media-query-no-invalid": null,
    "selector-pseudo-element-colon-notation": null,
    "alpha-value-notation": "number",
    "declaration-empty-line-before": null,
    "rule-empty-line-before": null,
    "at-rule-empty-line-before": null,
    "selector-class-pattern": null,

    // end temp rules after upgrade
    /*
    "csstools/value-no-unknown-custom-properties": [
      true,
      {
        importFrom: [
          path.resolve(__dirname, "./node_modules/hds-core/lib/base.css"),
          path.resolve(__dirname, "./src/variables.css"),
        ],
      },
    ],
    "no-descending-specificity": null,
  */
  },
};
