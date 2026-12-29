import { css } from "styled-components";

export type FixedDialogProps = {
  $maxWidth?: "m" | "l" | "xl";
  $hasFixedHeight?: boolean;
};

/// Export only the CSS. Exporting styled(Dialog) from common breaks Dialog.Title, the close button and the focus.
export const fixedDialogCss = css<FixedDialogProps>`
  /* A fixed width. The modal fits its content, so an error message would shift the layout. */
  &&& {
    /* stylelint-disable custom-property-pattern */
    width: min(calc(100vw - 2rem), var(--container-width-${(props) => props.$maxWidth ?? "l"}));
    /* stylelint-enable custom-property-pattern */
  }
  & > div:nth-child(2) {
    /* don't layout shift when the modal content changes */
    height: ${(props) => (props.$hasFixedHeight ? "min(80vh, 1024px)" : "auto")};
  }
`;
