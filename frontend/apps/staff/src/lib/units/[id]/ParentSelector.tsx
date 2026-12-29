import React from "react";
import { gql } from "@apollo/client";
import { Select } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import type { TFunction } from "next-i18next/pages";
import { createNodeId, convertOptionToHDS, filterNonNullable, toNumber } from "ui/src/modules/helpers";
import { useUnitSpacesQuery } from "@gql/gql-types";
import type { UnitSpacesQuery } from "@gql/gql-types";

type AllSpaces = NonNullable<UnitSpacesQuery["unit"]>["spaces"];
type SpaceNode = AllSpaces[0];

function recurse(parent: SpaceNode, spaceList: SpaceNode[], depth: number, pad: string): SpaceNode[] {
  const newParent = {
    ...parent,
    nameFi: "".padStart(depth, pad) + (parent.nameFi ?? "-"),
  };

  const children = spaceList.filter((e) => e.parent?.pk === parent.pk);

  if (children.length === 0) {
    return [newParent];
  }
  const descendantList = children.flatMap((space) => recurse(space, spaceList, depth + 1, pad));
  return [newParent, ...descendantList];
}

function spacesAsHierarchy(unit: UnitSpacesQuery["unit"] | undefined, paddingChar: string) {
  const allSpaceList = filterNonNullable(unit?.spaces);

  const rootList = allSpaceList.filter((e) => e.parent == null);
  return rootList.flatMap((rootSpace) => recurse(rootSpace, allSpaceList, 0, paddingChar));
}

type ParentSelectorProps = Readonly<{
  unitPk: number;
  value: number | null;
  label: string;
  placeholder?: string;
  helperText?: string;
  hasNoParentless?: boolean;
  errorText?: string;
  selfPk?: number;
  onChange: (value: number | null, name?: string) => void;
}>;

function parentLessOption(t: TFunction) {
  return {
    label: t("spaces:noParent"),
    value: 0,
  };
}

export function ParentSelector({
  unitPk,
  onChange,
  value,
  label,
  placeholder,
  hasNoParentless = false,
  selfPk,
  helperText,
  errorText,
}: ParentSelectorProps): React.ReactElement {
  const { data } = useUnitSpacesQuery({
    fetchPolicy: "no-cache",
    variables: { id: createNodeId("UnitNode", unitPk) },
    skip: !unitPk,
  });

  const { t } = useTranslation();

  const unitSpaceList = spacesAsHierarchy(data?.unit, "\u2007");

  // This only removes the direct children. A deeper hierarchy is not handled.
  const optionList = unitSpaceList
    .filter((space) => selfPk == null || (space.pk !== selfPk && space.parent?.pk !== selfPk))
    .map((space) => ({
      label: space.nameFi != null && space.nameFi.length > 0 ? space.nameFi : "-",
      value: space.pk ?? 0,
    }));

  const options = hasNoParentless ? optionList : [...optionList, parentLessOption(t)];

  const hdsOptionList = options.map((option) => convertOptionToHDS(option));
  return (
    <Select
      id="parentSelector"
      texts={{
        label,
        placeholder,
        error: errorText,
        assistive: helperText,
      }}
      disabled={options.length === 0}
      clearable={false}
      options={hdsOptionList}
      value={hdsOptionList.find((po) => toNumber(po.value) === value)?.value}
      onChange={(selection) => {
        const selected = selection.find(() => true);
        if (selected) {
          onChange(toNumber(selected.value), selected.label);
        }
      }}
      invalid={!!errorText}
    />
  );
}

export const SPACE_HIERARCHY_QUERY = gql`
  query UnitSpaces($id: ID!) {
    unit(id: $id) {
      id
      spaces {
        id
        pk
        nameFi
        parent {
          id
          pk
        }
      }
    }
  }
`;
