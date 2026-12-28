import React, { useState } from "react";
import { Table } from "hds-react";
import { get } from "lodash-es";
import styled from "styled-components";
import type { TableProps } from "hds-react";
import { fontBold } from "ui/src/styled";

type TableWrapperProps = {
  $tableBackground?: string;
  $colWidths?: string[];
};

// NOTE: do not remove the wrapper because HDS spreads action container and table without a parent div
// -> our flex gaps will affect the gap between action buttons and the table
const Wrapper = styled.div`
  [class*="Table-module_actionContainer"] [class*="actionButtonContainer"] {
    width: 100%;
  }
`;

const StyledTable = styled(Table)<TableWrapperProps>`
  &&& {
    width: 100%;
    white-space: nowrap;
    border-collapse: collapse;
    thead {
      background: var(--color-black-10);
    }
    th {
      text-align: left;
      ${fontBold};
      padding: var(--spacing-xs);
      position: sticky;
      top: 0;
      box-shadow: 0 2px 2px -1px rgb(0 0 0 / 0.4);
    }
    td {
      padding: var(--spacing-xs);
      background: ${({ $tableBackground = "transparent" }) => $tableBackground};
    }

    ${({ $colWidths }) =>
      $colWidths && $colWidths.map((width, idx) => `td:nth-of-type(${idx + 1}) {width: ${width};}`)};
  }
`;

// Custom sort callback for backwards compatibility (can be refactored out)
type CustomTableProps = Readonly<
  Omit<TableProps, "onSort"> & {
    setSort?: (col: string) => void;
    isLoading?: boolean;
    enableFrontendSorting?: boolean;
  }
>;

// @param isLoading - if true, table is rendered with a loading overlay
export function CustomTable({
  isLoading,
  setSort,
  enableFrontendSorting,
  ...props
}: CustomTableProps): React.ReactElement {
  const [keyOverride, setKeyOverride] = useState<number>(0);
  const onSort = (order: "asc" | "desc", colKey: string) => {
    const field = order === "asc" ? colKey : `-${colKey}`;
    if (setSort) {
      setKeyOverride((prev) => prev + 1);
      setSort(field);
    }
  };

  return (
    <Wrapper>
      <StyledTable
        key={`custom-table-${keyOverride}`}
        {...props}
        variant="light"
        onSort={!enableFrontendSorting ? onSort : undefined}
        // NOTE when using backend sorting we need to unmount the table
        // otherwise the table header is not updated
        // unmounting on other data changes is not necessary and causes other bugs like automatic scrolling.
        $tableBackground={isLoading ? "var(--color-black-10)" : "transparent"}
        $colWidths={props?.cols ? props.cols.map((col) => get(col, "width", "auto")) : []}
      />
    </Wrapper>
  );
}
