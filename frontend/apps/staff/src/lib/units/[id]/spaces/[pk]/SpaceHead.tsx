import React from "react";
import { gql } from "@apollo/client";
import { IconGroup, IconLocation } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import Link from "next/link";
import styled from "styled-components";
import { breakpoints } from "ui/src/modules/const";
import { Flex, fontMedium, H1 } from "ui/src/styled";
import type { Maybe, SpaceHeadFieldsFragment } from "@gql/gql-types";
import { formatAddress } from "@/modules/helpers";
import { getUnitUrl } from "@/modules/urls";

type SpaceHeadProps = Readonly<{
  title: string;
  space?: SpaceHeadFieldsFragment | null;
  maxPersons?: Maybe<number>;
  surfaceArea?: Maybe<number>;
}>;

const Address = styled.div`
  font-size: var(--fontsize-body-s);
`;

const Props = styled.div`
  padding: var(--spacing-xs) 0;
  grid-template-columns: 1fr 1fr;

  @media (min-width: ${breakpoints.s}) {
    display: grid;
    grid-template-columns: 1fr 1fr 1fr;
    gap: var(--spacing-m);
  }
`;

const Value = styled(Flex).attrs({
  $direction: "row",
  $alignItems: "center",
  $gap: "2-xs",
})<{ $disabled: boolean }>`
  ${fontMedium};
  margin-bottom: var(--spacing-xs);

  ${({ $disabled }) => $disabled && "opacity: 0.4;"}
`;

export function SpaceHead({ title, space, surfaceArea, maxPersons }: SpaceHeadProps): React.ReactElement {
  const { unit } = space || {};
  const { t } = useTranslation();

  const unitUrl = getUnitUrl(unit?.pk);

  const address = formatAddress(unit) !== "-" ? formatAddress(unit) : t("spaces:noAddress");

  return (
    <div>
      <H1 $hasNoMargin>{title}</H1>
      <Address>{address}</Address>
      <Props>
        <Value $disabled={!unit}>
          <IconLocation /> {unit ? <Link href={unitUrl}>{unit?.nameFi}</Link> : t("spaces:noUnit")}
        </Value>
        <Value $disabled={!maxPersons}>
          <IconGroup /> {maxPersons || t("spaces:noMaxPersons")}
        </Value>
        <Value $disabled={!surfaceArea}>
          {surfaceArea ? t("spaces:SpaceEditor.area", { surfaceArea }) : t("spaces:noSurfaceArea")}
        </Value>
      </Props>
    </div>
  );
}

export const SPACE_HEAD_FRAGMENT = gql`
  fragment SpaceHeadFields on SpaceNode {
    id
    unit {
      ...UnitSubpageHead
    }
  }
`;
