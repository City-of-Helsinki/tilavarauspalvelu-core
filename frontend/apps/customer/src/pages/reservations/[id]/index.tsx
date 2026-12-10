import React from "react";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { isBefore, sub } from "date-fns";
import { IconArrowRight, IconCalendar, IconCross, IconLinkExternal, Notification } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import styled from "styled-components";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { IconButton } from "ui/src/components/IconButton";
import { AccessCodeStatusLabel, OrderStatusLabel, ReservationStatusLabel } from "ui/src/components/statuses";
import { useToastIfQueryParam } from "ui/src/hooks";
import { breakpoints } from "ui/src/modules/const";
import { formatDateTimeRange } from "ui/src/modules/date-utils";
import {
  createNodeId,
  capitalize,
  getLocalizationLang,
  getTranslation,
  ignoreMaybeArray,
  toNumber,
} from "ui/src/modules/helpers";
import { Flex, fontRegular, H1, H4, NoWrap } from "ui/src/styled";
import {
  ApplicationReservationSeriesDocument,
  MunicipalityChoice,
  OrderStatus,
  AccessType,
  ReservationCancelReasonChoice,
  ReservationPageDocument,
  ReservationStateChoice,
  useAccessCodeQuery,
} from "@gql/gql-types";
import type {
  AccessCodeQuery,
  ApplicationReservationSeriesQuery,
  ApplicationReservationSeriesQueryVariables,
  ReservationPageQuery,
  ReservationPageQueryVariables,
} from "@gql/gql-types";
import { AddressSection } from "@/components/AddressSection";
import { Breadcrumb } from "@/components/Breadcrumb";
import { LabelValuePair } from "@/components/LabelValuePair";
import { ReservationInfoCard, SummaryGeneralFields, SummaryReserveeFields } from "@/components/reservation";
import { useEnvContext } from "@/context/EnvContext";
import { usePaymentUrl } from "@/hooks/usePaymentUrl";
import { PaymentNotification, TermsInfoSection, Instructions, NotModifiableReason } from "@/lib/reservation/[id]";
import { createApolloClient } from "@/modules/apolloClient";
import { queryOptions } from "@/modules/queryOptions";
import {
  getNormalizedReservationOrderStatus,
  getWhyReservationCantBeChanged,
  isReservationCancellable,
} from "@/modules/reservation";
import { getGenericTerms } from "@/modules/serverUtils";
import {
  getApplicationPath,
  getFeedbackUrl,
  getLocalizedRedirectPath,
  getReservationPath,
  getReservationUnitPath,
  reservationsPrefix,
} from "@/modules/urls";
import type { ReservationNotifications } from "@/modules/urls";
import { ReservationPageWrapper } from "@/styled/reservation";

type Props = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type PropsNarrowed = Exclude<Props, { notFound: boolean }>;

const SubHeading = styled(H4).attrs({
  as: "p",
  $noMargin: true,
})`
  && {
    ${fontRegular}
  }

  a,
  a:visited {
    color: var(--color-black);
    text-decoration: underline;
    display: block;

    @media (min-width: ${breakpoints.m}) {
      &:after {
        content: "|";
        position: relative;
        right: calc(var(--spacing-xs) * -1);
      }

      display: inline-block;
      margin-right: var(--spacing-m);
      margin-bottom: 0;
    }
  }
`;

/* use empty liberally to remove empty elements that add spacing because of margins */
const Actions = styled(Flex).attrs({
  $direction: "row",
  $wrap: "wrap",
})`
  &:empty {
    display: none;
  }
`;

const SecondaryActions = styled(Flex)`
  &:empty {
    display: none;
  }

  margin-top: var(--spacing-l);
`;

function shouldShowStatusNotification(
  reservation: Pick<PropsNarrowed, "reservation">["reservation"],
  param: ReservationNotifications | null
): boolean {
  switch (param) {
    case "confirmed":
    case "requires_handling":
      return reservation.state === param.toUpperCase();
    case "paid":
      return (
        reservation.state === ReservationStateChoice.Confirmed &&
        (reservation.paymentOrder?.status === OrderStatus.Paid ||
          reservation.paymentOrder?.status === OrderStatus.PaidByInvoice)
      );
    case "polling_timeout":
    case null:
      return false;
  }
}

function shouldShowPaymentNotification(reservation: Pick<PropsNarrowed, "reservation">["reservation"]): boolean {
  return (
    (reservation.state === ReservationStateChoice.Confirmed &&
      reservation.paymentOrder?.status === OrderStatus.Pending) ||
    (reservation.state === ReservationStateChoice.Cancelled &&
      reservation.cancelReason === ReservationCancelReasonChoice.NotPaid)
  );
}

/// Type safe "notify" query param converter
function convertNotify(str: string | null): ReservationNotifications | null {
  if (str == null) {
    return null;
  }

  const allowedNotifications = ["requires_handling", "confirmed", "paid"];
  if (allowedNotifications.includes(str)) {
    return str as ReservationNotifications;
  }

  return null;
}

export default function Reservation({
  termsOfUse,
  reservation,
  options,
}: Readonly<Pick<PropsNarrowed, "termsOfUse" | "reservation" | "options">>): React.ReactElement | null {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);
  const params = useSearchParams();
  const statusNotification = convertNotify(params.get("notify"));
  const shouldShowAccessCode =
    isBefore(sub(new Date(), { days: 1 }), new Date(reservation.endsAt)) &&
    reservation.state === ReservationStateChoice.Confirmed &&
    reservation.accessType === AccessType.AccessCode;

  const { data: accessCodeData } = useAccessCodeQuery({
    skip: !reservation || !shouldShowAccessCode,
    variables: {
      id: createNodeId("ReservationNode", reservation.pk ?? 0),
    },
  });
  const pindoraInfo = accessCodeData?.reservation?.pindoraInfo ?? null;

  const modifyTimeReason = getWhyReservationCantBeChanged(reservation);
  const canTimeBeModified = modifyTimeReason == null;

  const normalizedOrderStatus = getNormalizedReservationOrderStatus(reservation);

  const { env } = useEnvContext();
  useToastIfQueryParam({
    key: "timeUpdated",
    message: t("reservation:saveNewTimeSuccess"),
  });

  useToastIfQueryParam({
    key: "deleted",
    message: t("reservation:reservationCancelledTitle"),
  });

  useToastIfQueryParam({
    key: "polling_timeout",
    title: t("reservation:notifications.polling_timeout.title"),
    message: t("reservation:notifications.polling_timeout.body"),
    type: "alert",
  });

  const isPaid =
    reservation.paymentOrder?.status === OrderStatus.Paid ||
    reservation.paymentOrder?.status === OrderStatus.PaidByInvoice;
  // The backend refuses a second payment of a paid order with this code. Tell the user that the payment is done.
  const isAlreadyPaidError = params.get("error_code") === "RESERVATION_PAYMENT_ORDER_NOT_PENDING" && isPaid;
  useToastIfQueryParam({
    key: "error_code",
    message: isAlreadyPaidError
      ? t("reservation:reservationAlreadyPaid")
      : params.get("error_code") === "RESERVATION_NOT_CONFIRMED" ||
          params.get("error_code") === "RESERVATION_NOT_FOUND" ||
          params.get("error_code") === "CANCELLED" ||
          params.get("error_code") === "RESERVATION_PAYMENT_ORDER_PAST_DUE_BY" ||
          params.get("error_code") === "RESERVATION_PAYMENT_ORDER_NOT_PENDING"
        ? t("reservation:reservationNoLongerPayable")
        : params.get("error_code") === "TAX_LEVEL_HAS_NO_RATE"
          ? t("errors:api.validation.TAX_LEVEL_HAS_NO_RATE")
          : params.get("error_message") || t("error:genericError"),
    type: isAlreadyPaidError ? "success" : "error",
  });

  const { beginsAt, endsAt } = reservation;
  const timeString = capitalize(formatDateTimeRange(new Date(beginsAt), new Date(endsAt), { locale: lang }));

  const isBeingHandled = reservation.state === ReservationStateChoice.RequiresHandling;
  const isCancellable = isReservationCancellable(reservation);

  const paymentUrl = usePaymentUrl(reservation, lang);
  const hasCheckoutUrl = paymentUrl != null;
  const isWaitingForPayment = reservation.state === ReservationStateChoice.WaitingForPayment;

  const routes = [
    {
      slug: reservationsPrefix,
      title: t("breadcrumb:reservations"),
    },
    {
      title: t("reservation:reservationName", { id: reservation.pk }),
    },
  ] as const;

  const hasReceipt =
    reservation.paymentOrder?.receiptUrl &&
    (reservation.paymentOrder?.status === OrderStatus.Paid ||
      reservation.paymentOrder?.status === OrderStatus.Refunded ||
      reservation.paymentOrder?.status === OrderStatus.PaidByInvoice);

  return (
    <>
      <Breadcrumb routes={routes} />
      {shouldShowStatusNotification(reservation, statusNotification) && (
        <Notification
          type={statusNotification === "requires_handling" ? "info" : "success"}
          data-testid="reservation__status-notification"
          label={t(`reservation:notifications.${statusNotification}.title`)}
        >
          {t(`reservation:notifications.${statusNotification}.body`)}
        </Notification>
      )}
      <ReservationPageWrapper data-testid="reservation__content" $nRows={3}>
        <Flex style={{ gridColumn: "1 / span 1", gridRow: "1 / span 1" }}>
          <Flex $direction="row" $alignItems="center" $justifyContent="space-between" $wrap="wrap">
            <H1 $noMargin>{t("reservation:reservationName", { id: reservation.pk })}</H1>
            <Flex $gap="s" $direction="row">
              <ReservationStatusLabel
                testId="reservation__status"
                state={reservation.state ?? ReservationStateChoice.Confirmed}
              />
              {normalizedOrderStatus && (
                <OrderStatusLabel status={normalizedOrderStatus} testId="reservation__payment-status" />
              )}
              {shouldShowAccessCode && <AccessCodeStatusLabel />}
            </Flex>
          </Flex>
          <SubHeading>
            <Link
              data-testid="reservation__reservation-unit"
              href={getReservationUnitPath(reservation.reservationUnit.pk)}
            >
              {getTranslation(reservation.reservationUnit, "name", lang)}
            </Link>
            <NoWrap data-testid="reservation__time">{timeString}</NoWrap>
          </SubHeading>
        </Flex>
        <div style={{ gridRowEnd: "span 3" }}>
          <ReservationInfoCard reservation={reservation} />
          <SecondaryActions>
            {reservation.state === ReservationStateChoice.Confirmed && (
              <ButtonLikeLink
                external
                size="large"
                disabled={!reservation.calendarUrl}
                data-testid="reservation__button--calendar-link"
                href={reservation.calendarUrl ?? ""}
                role="button"
              >
                {t("reservation:saveToCalendar")}
                <IconCalendar />
              </ButtonLikeLink>
            )}
            {hasReceipt && (
              <ButtonLikeLink
                external
                size="large"
                data-testid="reservation__confirmation--button__receipt-link"
                href={`${reservation.paymentOrder?.receiptUrl}&lang=${lang}`}
                target="_blank"
                role="button"
              >
                {t("reservation:downloadReceipt")}
                <IconLinkExternal />
              </ButtonLikeLink>
            )}
          </SecondaryActions>
        </div>
        <div>
          <Actions>
            {isWaitingForPayment && (
              <ButtonLikeLink
                external
                size="large"
                disabled={!hasCheckoutUrl}
                href={paymentUrl ?? ""}
                data-testid="reservation-detail__button--checkout"
                role="button"
              >
                {t("reservation:payReservation")}
                <IconArrowRight />
              </ButtonLikeLink>
            )}
            {canTimeBeModified && (
              <ButtonLikeLink
                size="large"
                href={getReservationPath(reservation.pk, "edit")}
                data-testid="reservation-detail__button--edit"
                role="button"
              >
                {t("reservation:modifyReservationTime")}
                <IconCalendar />
              </ButtonLikeLink>
            )}
            {isCancellable && (
              <ButtonLikeLink
                size="large"
                href={getReservationPath(reservation.pk, "cancel")}
                data-testid="reservation-detail__button--cancel"
                role="button"
              >
                {t(`reservation:cancel.${isBeingHandled ? "application" : "reservation"}`)}
                <IconCross />
              </ButtonLikeLink>
            )}
          </Actions>
          <NotModifiableReason {...reservation} />
        </div>
        <Flex>
          {shouldShowPaymentNotification(reservation) && (
            <PaymentNotification reservation={reservation} paymentOrder={reservation.paymentOrder} />
          )}
          <Instructions reservation={reservation} />
          <SummaryGeneralFields reservation={reservation} options={options} />
          <SummaryReserveeFields reservation={reservation} options={options} />
          {shouldShowAccessCode && <AccessCodeInfo pindoraInfo={pindoraInfo} feedbackUrl={env.feedbackUrl} />}
          <TermsInfoSection reservation={reservation} termsOfUse={termsOfUse} />
          <AddressSection
            title={getTranslation(reservation.reservationUnit, "name", lang)}
            unit={reservation.reservationUnit.unit}
          />
        </Flex>
      </ReservationPageWrapper>
    </>
  );
}

type AccessCodeInfoProps = Pick<NonNullable<AccessCodeQuery["reservation"]>, "pindoraInfo"> & { feedbackUrl: string };
function AccessCodeInfo({ pindoraInfo, feedbackUrl }: Readonly<AccessCodeInfoProps>): React.ReactElement {
  const { t, i18n } = useTranslation();
  return (
    <div>
      <H4 as="h2">{t("reservationUnit:accessType")}</H4>
      {pindoraInfo?.accessCodeIsActive ? (
        <>
          <LabelValuePair
            label={t("reservationUnit:accessTypes.ACCESS_CODE")}
            value={pindoraInfo.accessCode ?? "-"}
            testId="reservation__access-code"
          />
          <LabelValuePair
            label={t("reservation:accessCodeDuration")}
            value={formatDateTimeRange(
              new Date(pindoraInfo.accessCodeBeginsAt),
              new Date(pindoraInfo.accessCodeEndsAt),
              { locale: getLocalizationLang(i18n.language) }
            )}
            testId="reservation__access-code-duration"
          />
        </>
      ) : (
        <IconButton
          href={getFeedbackUrl(feedbackUrl, i18n)}
          label={t("reservation:contactSupport")}
          icon={<IconLinkExternal />}
        />
      )}
    </div>
  );
}

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { locale, params } = ctx;
  const pk = toNumber(ignoreMaybeArray(params?.id));
  const apolloClient = createApolloClient(ctx);

  const notFound = {
    notFound: true,
    props: {
      // have to double up notFound inside the props to get TS types dynamically
      notFound: true,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };

  if (pk != null && pk > 0) {
    const bookingTerms = await getGenericTerms(apolloClient);

    // NOTE errors will fallback to 404
    const { data } = await apolloClient.query<ReservationPageQuery, ReservationPageQueryVariables>({
      query: ReservationPageDocument,
      fetchPolicy: "no-cache",
      variables: { id: createNodeId("ReservationNode", pk) },
    });

    const { reservation } = data ?? {};

    if (reservation?.reservationSeries != null) {
      const recurringId = reservation.reservationSeries.id;
      const { data: recurringData } = await apolloClient.query<
        ApplicationReservationSeriesQuery,
        ApplicationReservationSeriesQueryVariables
      >({
        query: ApplicationReservationSeriesDocument,
        variables: { id: recurringId },
      });
      const applicationPk =
        recurringData?.reservationSeries?.allocatedTimeSlot?.reservationUnitOption?.applicationSection?.application?.pk;
      return {
        redirect: {
          permanent: true,
          destination: getLocalizedRedirectPath(getApplicationPath(applicationPk, "view"), ctx),
        },
        props: {
          notFound: true, // for prop narrowing
        },
      };
    } else if (reservation != null) {
      const options = await queryOptions(apolloClient, locale ?? "");
      return {
        props: {
          ...(await serverSideTranslations(locale ?? "fi")),
          options: {
            ...options,
            municipality: Object.values(MunicipalityChoice).map((value) => ({
              label: value.toString(),
              value: value,
            })),
          },
          reservation,
          termsOfUse: {
            genericTerms: bookingTerms ?? null,
          },
        },
      };
    }
  }

  return notFound;
}

export const GET_APPLICATION_RESERVATION_SERIES_QUERY = gql`
  query ApplicationReservationSeries($id: ID!) {
    reservationSeries(id: $id) {
      id
      allocatedTimeSlot {
        id
        reservationUnitOption {
          id
          applicationSection {
            id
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

export const RESERVATION_PAGE_QUERY = gql`
  query ReservationPage($id: ID!) {
    reservation(id: $id) {
      id
      type
      ...ReservationFormFields
      ...ReservationInfoCard
      ...Instructions
      ...CanReservationBeChanged
      calendarUrl
      ...ReservationPaymentUrl
      paymentOrder {
        id
        receiptUrl
      }
      reservationSeries {
        id
      }
      reservationUnit {
        id
        unit {
          ...AddressFields
        }
        ...PriceSummaryFields
        ...TermsOfUse
      }
    }
  }
`;
