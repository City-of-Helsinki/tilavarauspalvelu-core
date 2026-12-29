import React from "react";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { Button, ButtonVariant, IconPlusCircleFill, Notification, NotificationSize } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import Link from "next/link";
import { useRouter } from "next/router";
import styled from "styled-components";
import { createNodeId, filterNonNullable, ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { CenterSpinner, Flex, fontMedium, H1, H2, H3 } from "ui/src/styled";
import { UserPermissionChoice, useUnitPageQuery } from "@gql/gql-types";
import { AuthorizationChecker } from "@/components/AuthorizationChecker";
import { Error404 } from "@/components/Error404";
import { ExternalLink } from "@/components/ExternalLink";
import { PUBLIC_URL, NOT_FOUND_SSR_VALUE } from "@/modules/const";
import { formatAddress } from "@/modules/helpers";
import { getReservationUnitUrl, getSpacesResourcesUrl } from "@/modules/urls";
import { ReservationUnitList } from "@lib/units/[id]/ReservationUnitList";

const Image = styled.img`
  clip-path: circle(50% at 50% 50%);
  width: 9rem;
  height: 9rem;
`;
const Heading = styled.div`
  flex-grow: 1;
`;

const Address = styled.div<{ $disabled?: boolean }>`
  font-size: var(--fontsize-body-s);
  line-height: 26px;
  ${fontMedium};

  ${({ $disabled }) => $disabled && "opacity: 0.4;"}
`;

const ResourceUnitCount = styled.div`
  ${fontMedium};
  padding: var(--spacing-s) 0;
  font-size: var(--fontsize-heading-xs);
`;

const StyledBoldButton = styled(Button)`
  && {
    ${fontMedium};
  }
  span {
    color: var(--color-black);
  }
`;

const EmptyContainer = styled(Flex).attrs({
  $alignItems: "center",
  $justifyContent: "center",
})`
  background-color: var(--color-silver-medium-light);
  min-height: 20rem;
`;

function Unit({ unitPk }: Readonly<{ unitPk: number }>): React.ReactElement {
  const { t } = useTranslation();
  const router = useRouter();

  const { data, loading: isLoading } = useUnitPageQuery({
    variables: { id: createNodeId("UnitNode", unitPk) },
    fetchPolicy: "network-only",
  });

  const { unit } = data ?? {};
  const hasSpacesResources = !!unit?.spaces?.length;

  if (isLoading) {
    return <CenterSpinner />;
  }

  if (!unit) {
    return <Error404 />;
  }

  const reservationUnitList = filterNonNullable(unit.reservationUnits);

  const UNIT_REGISTRY_LINK = `https://asiointi.hel.fi/tprperhe/TPR/UI/ServicePoint/ServicePointEdit/`;
  const address = formatAddress(unit, "");

  return (
    <>
      <Flex $direction="row" $alignItems="center">
        <Image src={`${PUBLIC_URL}/images/unit-placeholder.jpg`} alt="" />
        <Heading>
          <H1 $hasNoMargin>{unit?.nameFi}</H1>
          {address !== "" ? <Address>{address}</Address> : <Address $disabled>{t("unit:noAddress")}</Address>}
        </Heading>
        <Link href={getSpacesResourcesUrl(unitPk)}>{t("unit:showSpacesAndResources")}</Link>
      </Flex>
      {!hasSpacesResources ? (
        <Notification type="alert" label={t("unit:noSpacesResourcesTitle")} size={NotificationSize.Large}>
          {t("unit:noSpacesResources")} <Link href={getSpacesResourcesUrl(unitPk)}>{t("unit:createSpaces")}</Link>
        </Notification>
      ) : null}
      <ExternalLink href={`${UNIT_REGISTRY_LINK}${unit.tprekId}`}>{t("unit:maintainOpeningHours")}</ExternalLink>
      <H2 $hasNoMargin>{t("unit:reservationUnitTitle")}</H2>
      <Flex $direction="row" $justifyContent="space-between">
        {reservationUnitList.length > 0 ? (
          <ResourceUnitCount>
            {t("unit:reservationUnits", {
              count: reservationUnitList.length,
            })}
          </ResourceUnitCount>
        ) : (
          <div />
        )}
        <StyledBoldButton
          disabled={!hasSpacesResources}
          variant={ButtonVariant.Supplementary}
          iconStart={<IconPlusCircleFill />}
          onClick={async () => {
            await router.push(getReservationUnitUrl(unitPk));
          }}
        >
          {t("unit:reservationUnitCreate")}
        </StyledBoldButton>
      </Flex>
      {reservationUnitList.length > 0 ? (
        <ReservationUnitList reservationUnits={reservationUnitList} unitPk={unitPk ?? 0} />
      ) : (
        <EmptyContainer>
          <H3 as="p">{t("unit:noReservationUnitsTitle")}</H3>
        </EmptyContainer>
      )}
    </>
  );
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type PageProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;
export default function Page({ pk }: PageProps): React.ReactElement {
  return (
    <AuthorizationChecker permission={UserPermissionChoice.CanManageReservationUnits}>
      <Unit unitPk={pk} />
    </AuthorizationChecker>
  );
}

export async function getServerSideProps({ locale, query }: GetServerSidePropsContext) {
  const pk = toNumber(ignoreMaybeArray(query.id));

  if (pk == null || pk <= 0) {
    return NOT_FOUND_SSR_VALUE;
  }

  return {
    props: {
      pk,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

export const UNIT_PAGE_QUERY = gql`
  query UnitPage($id: ID!) {
    unit(id: $id) {
      id
      pk
      nameFi
      tprekId
      shortDescriptionFi
      reservationUnits {
        ...ReservationUnitCard
      }
      ...NewResourceUnitFields
    }
  }
`;
