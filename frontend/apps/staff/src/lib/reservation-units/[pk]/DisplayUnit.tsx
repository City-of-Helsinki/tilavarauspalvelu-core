import React from "react";
import styled from "styled-components";
import {
  ReservationUnitPublishingStatusLabel,
  ReservationUnitReservationStatusLabel,
} from "ui/src/components/statuses";
import { Flex, fontBold, H1, TitleSection } from "ui/src/styled";
import { ReservationUnitReservationState } from "@gql/gql-types";
import type { ReservationUnitPublishingState, UnitSubpageHeadFragment } from "@gql/gql-types";
import { formatAddress } from "@/modules/helpers";

const UnitInformationWrapper = styled.div`
  font-size: var(--fontsize-heading-s);

  > div:first-child {
    ${fontBold};
  }
`;

function ReservationStateTag({
  state,
}: Readonly<{ state?: ReservationUnitReservationState }>): React.ReactElement | null {
  // Don't show the reservable tag when editing
  if (!state || state === ReservationUnitReservationState.Reservable) {
    return null;
  }

  return <ReservationUnitReservationStatusLabel state={state} />;
}

export function DisplayUnit({
  heading,
  unit,
  unitState,
  reservationState,
}: Readonly<{
  heading: string;
  unit?: UnitSubpageHeadFragment | null;
  unitState?: ReservationUnitPublishingState;
  reservationState?: ReservationUnitReservationState;
}>): React.ReactElement {
  return (
    <>
      <TitleSection>
        <H1 $hasNoMargin>{heading}</H1>
        <Flex $direction="row" $gap="xs">
          <ReservationStateTag state={reservationState} />
          {unitState && <ReservationUnitPublishingStatusLabel state={unitState} />}
        </Flex>
      </TitleSection>
      <UnitInformationWrapper>
        <div>{unit?.nameFi ?? "-"}</div>
        <div>{formatAddress(unit)}</div>
      </UnitInformationWrapper>
    </>
  );
}
