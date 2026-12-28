import { css } from "styled-components";
import { breakpoints } from "../modules/const";

// The side margins of the page. They copy the HDS --header-margin, which is a local variable that we cannot use here.
export const pageSideMargins = css`
  box-sizing: border-box;
  padding-left: var(--spacing-xs);
  padding-right: var(--spacing-xs);
  @media (min-width: ${breakpoints.s}) {
    padding-left: var(--spacing-s);
    padding-right: var(--spacing-s);
  }
  @media (min-width: ${breakpoints.m}) {
    padding-left: var(--spacing-m);
    padding-right: var(--spacing-m);
  }
`;

export const mainStyles = css`
  box-sizing: border-box;
  max-width: var(--tilavaraus-page-max-width);
  margin: 0 auto;
  width: 100%;

  /* don't add gaps for empty elements */
  & > :not(img):not(hr):empty {
    display: none;
  }

  display: flex;
  flex-direction: column;
  flex-grow: 1;

  gap: var(--spacing-m);
  @media (min-width: ${breakpoints.m}) {
    gap: var(--spacing-l);
  }

  /* Bottom padding, so that the content does not touch the footer Koros. */
  padding-bottom: var(--spacing-xl);

  ${pageSideMargins}
`;
