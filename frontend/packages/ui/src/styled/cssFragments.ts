import { css } from "styled-components";

export const truncatedText = css`
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
`;

// CSS cannot override a local variable, so this cannot set a default visited color.
export const visitedStyles = css`
  &:visited {
    color: var(--link-visited-color);
  }
`;

// An anchor without href is a disabled link, so it gets the gray default.
export const anchorStyles = css`
  color: var(--color-black-30);
  cursor: default;

  &:link {
    color: var(--color-black);
    cursor: pointer;
  }
`;

// Not a global style, because old components depend on the default box sizing.
export const borderBoxSizing = css`
  -webkit-box-sizing: border-box;
  -moz-box-sizing: border-box;
  box-sizing: border-box;
`;

export const removeButtonStyles = css`
  ${borderBoxSizing};
  /* Without flex, the button gets extra padding. */
  display: flex;
  background-color: transparent;
  border-width: 0;
  font-family: inherit;
  font-size: inherit;
  font-style: inherit;
  font-weight: inherit;
  line-height: inherit;
  padding: 0;
`;

// A z-index above 0 draws the focus shadow over other elements.
export const focusStyles = css`
  --background-color-focus: transparent;
  --color-focus: var(--color-black);
  --focus-outline-color: var(--color-focus-outline);
  --outline-width: 3px;
  --z-index-focus: 1;

  z-index: var(--z-index-focus);

  &:focus-within,
  &:focus-visible {
    transition-property: background-color, border-color, color;
    transition-duration: 85ms;
    transition-timing-function: ease-out;
    background-color: var(--background-color-focus, transparent);
    color: var(--color-focus);
    outline: none;
    box-shadow: 0 0 2px var(--outline-width) var(--focus-outline-color);
  }
`;
