import styled from "styled-components";

export const Editor = styled.div`
  max-width: var(--prose-width);
`;

export const EditorColumns = styled.div`
  display: grid;
  grid-template-columns: 1fr;
  align-items: baseline;
  gap: 1em;
  margin-top: var(--spacing-s);
  padding-bottom: var(--spacing-m);
`;
