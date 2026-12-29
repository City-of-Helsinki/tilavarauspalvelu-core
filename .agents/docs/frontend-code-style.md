# Frontend code style

> Also read the [frontend architecture](./frontend-architecture.md).

## General

- Never use prettier, since this project uses `oxfmt` instead.
- `oxlint` with type checks is the linter. Use it via `just fe lint-fix`. Its rules are in `.oxlintrc.json`.
- CSS is linted separately with `stylelint`. Use it via `just fe lint-css`. Its rules are in `stylelint.config.cjs` per
  app.
- `oxfmt` is the formatter. Use it via `just fe format`. Its rules are in `.oxfmtrc.json`.
- Do not restate the above-mentioned rules in code review.
- Accept what the formatter and linter want. If a formatter rewrites imports or other code, keep the rewrite. Do not
  revert an autofix for any reason.
- Use helpers in `ui/src/modules/` for common tasks, such as date parsing and formatting, instead of writing your own.
- Never use classes except to extend a library or built-in class. Examples are `Error`, the Next.js `Document` and a
  React error boundary.
- Use only browser features that the default browserslist of Next.js supports.

## Readability

- Use unabbreviated names for classes, functions, and variables. In a lambda, name captured variables as usual and give
  uncaptured parameters short abbreviations. Common short names are fine outside lambdas too: `t`, `i`, `e`, `err` in
  a catch, and `ctx`, `req` and `res` in Next.js functions.
- Extract a lambda to a regular function when it's long or defines multiple local variables.
- Name a thing for the work it does, so a reader who knows the module can guess the body from the name.
- Check the names already in the module before adding one. Make sure the reader can tell two similar names apart.
- Extract a helper for one self-contained job that a reader understands from its name alone.
- Never add positional boolean args to functions, except when the boolean is the value that the function stores, such
  as a setter.
- Write out each prop by name at the call site. Do not build an object only to spread it into props.
  Spreads are fine where a library gives the object, such as `{...register("name")}`,
  and in a wrapper that passes `{...rest}` to the component it wraps.
- Read and write each property by its name. Do not build a property name from a string.
  The exception is a translation key that the type is checked for, such as an enum value.
- Use `== null` and `!= null` to check for `null`.
- Use `isVariableName`, `hasVariableName`, or `canVariableName` for boolean props and state, and functions which return
  a boolean unless they map directly to standard html attributes or React conventions. `should`, `does` and `are` are
  fine where they read better. Prefer positive names, unless that makes the code less readable. A negative name still
  starts with a verb, such as `noMargin` to `hasNoMargin`. A prop that a component passes on to a library prop can keep
  the library name. Use `variableName` for other types.
- Don't use variable names in plural. Use a postfix to signify that it's a container e.g. `variableNameList` for an
  array.
- When declaring a props type, append `Props` to the component or hook name.

## Code comments

These rules are strict. They cover every comment you write, including comments in JSX and in tests.

- Never comment what the code clearly says. If a reader gets it from the code in a few seconds, delete the comment.
- Only add one when the code is complex or surprising without context. Say why, not what.
- Comment on the current state of the code, and only on facts you can point at.
- Never write about how the code used to work or what it replaced.
- Never write about what the code might become, unless that really matters, like future proofing work that is going to
  happen.
- Never claim that something will never happen or never change.
- Never praise or defend the code. Do not explain that a choice is clever, careful, or better than another one.
- Keep a comment to one or two plain sentences. If it needs a paragraph, change the code instead.
- State a thing once. Two copies of one note drift apart, and then one of them is a lie.
- A comment that implies something the code no longer does is worse than no comment at all.

Before you call the work done, read every comment you added again and delete the ones these rules do not allow.

## Components

- Write function components. Use named exports. Only a page file has a default export.
- Type props as `Readonly<{...}>`.
- Prefer to export only one component from a file, except for re-exports. Small components that only this file uses can
  stay in the same file.
- Move data logic out of a large component into a `use<Thing>` hook in the same file.
  Move the hook to `hooks/` when another file needs it.
- Use the generated fragment type for a prop that holds GraphQL data, such as `ReservationTitleSectionFieldsFragment`.
  Do not write the type by hand. A component in the same file as the page query can use a type taken from that query.
- Prefer to use HDS components unless the functionality or styling is completely different.
- Never use HDS Link.

## Styling

- Use `styled-components`. Put the styled components for one component at the top of its file,
  or in a `styles.tsx` next to it when there are many. In a file with several components, the styled components that
  only a later component uses can go right above that component. Never declare a styled component below its first use.
- Prefix a prop that only styling reads with `$`, such as `$isSummary`, so it does not reach the DOM.
- Use HDS tokens and the CSS variables in `styles/variables.css`. Do not hard-code colours and sizes except for a few
  pixel transformations that are highly case specific. Border, outline and shadow widths can be in px, because HDS has
  no tokens for them.
- Precise per pixel offsetting should be the last tool. When needed it should use translate or transform not padding.
- Use the shared styled components in `ui/src/styled` before you write a new one.

## Forms

- If the form requires validation use `react-hook-form` with a Zod schema through `zodResolver`.
- Put the schema in the `schemas/` directory of the app, or in `ui/src/schemas` when both apps use it.

## Text and dates

- Every text that a user reads comes from a translation key. Use `useTranslation` from `next-i18next/pages`.
  Write keys as `namespace:key`.
- Use the helpers in `ui/src/modules/date-utils` to parse and format dates.
- The UI shows and edits calendar days and wall-clock times in the local zone of the browser.
  `TimeZoneNotification` warns a user outside Helsinki. The backend checks all days and times in Helsinki.
- Parse an API date (`yyyy-MM-dd`) with `parseApiDate` to local midnight. Send it back with `formatApiDate`.
- Send a date and a time to the API as strings when the mutation accepts them. Do not build an exact time
  from them in the browser.
- To compare an API date with an exact time, such as a slot, use `parseApiDateAsHelsinkiStartOfDay`
  or `parseApiDateAsHelsinkiEndOfDay`. Do not use `startOfDay` or `endOfDay` on the result.
- To get the calendar day of an exact time, such as `beginsAt`, use `formatApiDateInHelsinki`.
- Test zone-dependent code in other zones too, with `withTimeZone` in `date-utils/__test__/mocks.ts`.

## Accessibility

- Every interactive element works with a keyboard and has an accessible name.
- Prefer a native element or an HDS component to a `div` with a `role`.

## Error handling

- Show mutation errors to the user with the helpers in `ui/src/hooks/useDisplayError.ts` and
  `ui/src/components/toast.tsx`.
- Never show the raw message of a caught error to the user. Show a translated message instead.
