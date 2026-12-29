import React, { forwardRef } from "react";
import { gql } from "@apollo/client";
import { IconSize } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { ReservationStatusLabel, OrderStatusLabel } from "ui/src/components/statuses";
import { formatDateTime, parseValidDateObject } from "ui/src/modules/date-utils";
import { Flex, TitleSection, H1 } from "ui/src/styled";
import { useReservationApplicationLinkQuery, UserPermissionChoice } from "@gql/gql-types";
import type { ReservationTitleSectionFieldsFragment } from "@gql/gql-types";
import { ExternalLink } from "@/components/ExternalLink";
import { useSession } from "@/hooks";
import { hasPermission } from "@/modules/permissionHelper";
import { getName } from "@/modules/reservation";
import { getApplicationUrl } from "@/modules/urls";

type ReservationTitleSectionProps = Readonly<{
  reservation: ReservationTitleSectionFieldsFragment;
  tagline: string;
  overrideTitle?: string;
  hasNoMargin?: boolean;
}>;

function useApplicationLink({ reservation }: Readonly<{ reservation: ReservationTitleSectionFieldsFragment }>) {
  const { t } = useTranslation();

  // User can view the Reservation without access to the Application
  const { user } = useSession();
  const hasApplicationPermissions = hasPermission(
    user,
    UserPermissionChoice.CanViewApplications,
    reservation.reservationUnit.unit.pk
  );

  const isQueryEnabled = reservation.reservationSeries?.id && hasApplicationPermissions;
  const { data } = useReservationApplicationLinkQuery({
    variables: { id: reservation.reservationSeries?.id ?? "" },
    skip: !isQueryEnabled,
  });

  const applicationPk =
    data?.reservationSeries?.allocatedTimeSlot?.reservationUnitOption?.applicationSection?.application?.pk;
  const sectionPk = data?.reservationSeries?.allocatedTimeSlot?.reservationUnitOption?.applicationSection?.pk;
  const applicationLink = getApplicationUrl(applicationPk, sectionPk);

  return {
    applicationLink,
    applicationLinkLabel:
      applicationLink !== "" ? `${t("reservation:applicationLink")}: ${applicationPk}-${sectionPk}` : "",
  };
}

export const ReservationTitleSection = forwardRef<HTMLDivElement, ReservationTitleSectionProps>(
  ({ reservation, tagline, overrideTitle, hasNoMargin }: ReservationTitleSectionProps, ref) => {
    const { t } = useTranslation();

    const { applicationLink, applicationLinkLabel } = useApplicationLink({ reservation });

    return (
      <div>
        <TitleSection $hasNoMargin={hasNoMargin} ref={ref}>
          <H1 $hasNoMargin>{overrideTitle ?? getName(reservation, t)}</H1>
          <Flex $direction="row" $alignItems="center">
            {reservation.paymentOrder?.status != null && (
              <OrderStatusLabel
                status={reservation.paymentOrder?.status}
                testId="reservation_title_section__order_status"
              />
            )}
            {reservation.state && (
              <ReservationStatusLabel state={reservation.state} testId="reservation_title_section__reservation_state" />
            )}
          </Flex>
        </TitleSection>
        <p data-testid="reservation_title_section__tagline">{tagline}</p>
        <Flex $gap="xs" $direction="row">
          {t("reservation:createdAt")} {formatDateTime(parseValidDateObject(reservation.createdAt), { t })}
          {applicationLink !== "" && (
            <ExternalLink href={applicationLink} size={IconSize.Small} isBold>
              {applicationLinkLabel}
            </ExternalLink>
          )}
        </Flex>
      </div>
    );
  }
);

export const APPLICATION_LINK_QUERY = gql`
  query ReservationApplicationLink($id: ID!) {
    reservationSeries(id: $id) {
      id
      allocatedTimeSlot {
        id
        pk
        reservationUnitOption {
          id
          pk
          applicationSection {
            id
            pk
            application {
              id
              pk
            }
          }
        }
      }
    }
  }
`;

export const RESERVATION_TITLE_SECTION_FRAGMENT = gql`
  fragment ReservationTitleSectionFields on ReservationNode {
    id
    createdAt
    state
    type
    name
    pk
    reserveeName
    reservationUnit {
      id
      unit {
        id
        pk
      }
    }
    reservationSeries {
      id
    }
    paymentOrder {
      id
      status
    }
  }
`;
