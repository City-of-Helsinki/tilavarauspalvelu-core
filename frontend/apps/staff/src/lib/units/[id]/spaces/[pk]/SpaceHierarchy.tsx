import React from "react";
import { gql } from "@apollo/client";
import styled from "styled-components";
import { fontMedium } from "ui/src/styled";
import type { SpaceHierarchyFieldsFragment } from "@gql/gql-types";

type SpaceHierarchyProps = Readonly<{
  space: SpaceHierarchyFieldsFragment | null | undefined;
}>;

const Tree = styled.div`
  ${fontMedium};
  font-size: var(--fontsize-heading-m);
  margin-bottom: var(--spacing-xs);
`;

type SpaceNode = Pick<SpaceHierarchyFieldsFragment, "pk" | "nameFi" | "parent">;

function getParents(root: SpaceNode | null | undefined, spaces?: SpaceNode[], hierarchy: SpaceNode[] = []) {
  if (root) {
    hierarchy.push(root);
    const nextParentId = root.parent?.pk;
    const nextParent = spaces?.find((s) => s.pk === nextParentId);
    if (nextParentId) {
      getParents(nextParent, spaces, hierarchy);
    }
  }
  return hierarchy;
}

// This doesn't work properly because we can't do a recursive query
export function SpaceHierarchy({ space }: SpaceHierarchyProps): React.ReactElement {
  const unitSpaces = space?.unit?.spaces ?? [];
  // @ts-expect-error -- this wasn't working before either, the tree raversal is broken
  const tree = getParents(space, unitSpaces, []).reverse();

  return <Tree>{tree.map((parent, i) => `${i !== 0 ? " › " : ""} ${parent.nameFi}`)}</Tree>;
}

export const SPACE_HIERARCHY_FRAGMENT = gql`
  fragment SpaceHierarchyFields on SpaceNode {
    id
    pk
    nameFi
    parent {
      id
      pk
    }
    unit {
      id
      spaces {
        id
        pk
        nameFi
      }
    }
  }
`;
