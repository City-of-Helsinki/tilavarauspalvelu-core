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

// Keep this wrapper. HDS renders the action container and the table without a parent div.
// Without it our flex gaps also go between the action buttons and the table.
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

    ${({ $colWidths: $colWidthList }) =>
      $colWidthList && $colWidthList.map((width, idx) => `td:nth-of-type(${idx + 1}) {width: ${width};}`)};
  }
`;

type CustomTableProps = Readonly<
  Omit<TableProps, "onSort"> & {
    setSort?: (col: string) => void;
    isLoading?: boolean;
    enableFrontendSorting?: boolean;
  }
>;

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
        // A backend sort changes the key to remount the table, otherwise the header does not update.
        // A remount on other data changes causes bugs such as automatic scrolling.
        $tableBackground={isLoading ? "var(--color-black-10)" : "transparent"}
        $colWidths={props?.cols ? props.cols.map((col) => get(col, "width", "auto")) : []}
      />
    </Wrapper>
  );
}
