import React, { useEffect, useMemo, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import type { UseFormReturn } from "react-hook-form";
import type { GetServerSidePropsContext } from "next";
import { gql } from "@apollo/client";
import { zodResolver } from "@hookform/resolvers/zod";
import { addYears } from "date-fns";
import { ButtonVariant, LoadingSpinner } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useRouter } from "next/router";
import styled from "styled-components";
import { NETWORK_ERROR_TOAST_ID, getApiErrors, logGraphQLQuery } from "@ui/modules/apollo/helpers";
import type { ApiError } from "@ui/modules/apollo/helpers";
import { breakpoints, NOT_FOUND_SSR_VALUE } from "@ui/modules/const";
import { Sanitize } from "ui/src/components/Sanitize";
import { TimeZoneNotification } from "ui/src/components/TimeZoneNotification";
import { errorToast } from "ui/src/components/toast";
import { useDisplayError, useToastIfQueryParam } from "ui/src/hooks";
import { formatErrorMessage } from "ui/src/hooks/useDisplayError";
import { formatDate, formatTime, parseUIDate, isValidDate, formatApiDate } from "ui/src/modules/date-utils";
import {
  capitalize,
  createNodeId,
  filterNonNullable,
  getLocalizationLang,
  getTranslation,
  ignoreMaybeArray,
  toNumber,
} from "ui/src/modules/helpers";
import { Flex, H4 } from "ui/src/styled";
import {
  CreateReservationDocument,
  ReservationUnitPageDocument,
  useCreateReservationMutation,
  useReservationQuotaReachedQuery,
} from "@gql/gql-types";
import type {
  CreateReservationMutation,
  CreateReservationMutationVariables,
  ReservationCreateMutationInput,
  ReservationUnitPageQuery,
  ReservationUnitPageQueryVariables,
} from "@gql/gql-types";
import { AddressSection } from "@/components/AddressSection";
import { Breadcrumb } from "@/components/Breadcrumb";
import { InfoDialog } from "@/components/InfoDialog";
import { LoginFragment } from "@/components/LoginFragment";
import { QuickReservation } from "@/components/QuickReservation";
import {
  useAvailableTimes,
  useBlockingReservations,
  useRemoveStoredReservation,
  useReservableTimes,
  useReservationPrice,
} from "@/hooks";
import {
  EquipmentList,
  Head,
  RelatedUnits,
  ReservationUnitCalendarSection,
  ReservationUnitMoreDetails,
  SubventionSuffix,
} from "@/lib/reservation-unit/[id]/";
import { isReservationQuotaReached } from "@/lib/reservation-unit/[id]/ReservationUnitCalendarSection";
import { createApolloClient } from "@/modules/apolloClient";
import { getPostLoginUrl } from "@/modules/helpers";
import { getMaterialPriceDescription } from "@/modules/price";
import { clampDuration, getMaxReservationDuration, getMinReservationDuration } from "@/modules/reservable";
import { convertFormToFocustimeSlot, createDateTime, getDurationOptions } from "@/modules/reservation";
import type { FocusTimeSlot } from "@/modules/reservation";
import { isReservationUnitPublished, getReservationUnitReservableState } from "@/modules/reservationUnit";
import { PendingReservationFormSchema } from "@/modules/schemas/reservationUnit";
import type { PendingReservationFormType } from "@/modules/schemas/reservationUnit";
import { JustForDesktop } from "@/modules/style/layout";
import { getReservationInProgressPath, getSingleSearchPath } from "@/modules/urls";
import { ReservationUnitPageWrapper } from "@/styled/reservation";
import { SubmitButton } from "@/styled/utils";

function SubmitFragment({
  reservationUnitPk,
  focusSlot,
  buttonText,
  loadingText,
  reservationForm,
  isQuotaReached,
}: Readonly<{
  reservationUnitPk: number | null | undefined;
  focusSlot: FocusTimeSlot;
  reservationForm: UseFormReturn<PendingReservationFormType>;
  loadingText: string;
  buttonText: string;
  isQuotaReached: boolean;
}>): React.ReactElement {
  const returnToUrl = useMemo(() => {
    if (!focusSlot.isReservable) {
      return;
    }
    const { start: begin, end } = focusSlot ?? {};

    const params = new URLSearchParams();
    params.set("begin", begin.toISOString());
    params.set("end", end.toISOString());
    return getPostLoginUrl(params);
  }, [focusSlot]);

  const { isReservable } = focusSlot;
  const { isSubmitting } = reservationForm.formState;
  // The shown price can be of the previous time while the price of this time loads, or missing after an error.
  // The same query as the shown price, so it comes from the cache.
  const { reservationPrice, isLoading: isPriceLoading } = useReservationPrice(
    reservationUnitPk,
    isReservable ? focusSlot : null
  );
  const hasPrice = reservationPrice != null && !isPriceLoading;

  return (
    <LoginFragment
      isActionDisabled={!isReservable}
      type="reservation"
      componentIfAuthenticated={
        <SubmitButton
          type="submit"
          variant={isSubmitting ? ButtonVariant.Clear : ButtonVariant.Primary}
          iconStart={isSubmitting ? <LoadingSpinner small /> : undefined}
          disabled={!isReservable || !hasPrice || isSubmitting || isQuotaReached}
          data-testid="quick-reservation__button--submit"
        >
          {isSubmitting ? loadingText : buttonText}
        </SubmitButton>
      }
      returnUrl={returnToUrl}
    />
  );
}

const PageContentWrapper = styled(Flex).attrs({
  $gap: "s",
})`
  grid-column: 1 / -2;

  @media (min-width: ${breakpoints.l}) {
    grid-row: 2 / -1;
    grid-column: 1;
  }
`;

const StyledRelatedUnits = styled(RelatedUnits)`
  grid-row: -1;
  grid-column: 1 / -1;
  max-width: calc(var(--tilavaraus-page-max-width) - var(--spacing-layout-s) * 2);
`;

function ReservationUnit({
  reservationUnit,
  queryParams: { searchDuration, searchDate, searchTime },
  mutationErrors: mutationErrorList,
}: ReservationUnitWrappedProps): React.ReactElement | null {
  const { t, i18n } = useTranslation();
  const lang = getLocalizationLang(i18n.language);
  const router = useRouter();
  useRemoveStoredReservation();
  const [isPricingTermsDialogOpen, setIsPricingTermsDialogOpen] = useState(false);

  const durationOptionList = getDurationOptions(reservationUnit, t);

  const minReservationDurationMinutes = getMinReservationDuration(reservationUnit);
  const maxReservationDurationMinutes = getMaxReservationDuration(reservationUnit);

  const searchUIDate = parseUIDate(searchDate ?? "");
  const defaultDate = new Date();
  const defaultDateString = formatDate(defaultDate);
  const defaultValues = {
    date: searchUIDate != null && isValidDate(searchUIDate) ? (searchDate ?? "") : defaultDateString,
    duration: clampDuration(
      searchDuration ?? 0,
      minReservationDurationMinutes,
      maxReservationDurationMinutes,
      durationOptionList
    ),
    time: searchTime ?? formatTime(defaultDate),
    isControlsVisible: false,
  };

  const reservationForm = useForm<PendingReservationFormType>({
    defaultValues,
    mode: "onChange",
    resolver: zodResolver(PendingReservationFormSchema),
  });
  const { control } = reservationForm;

  const durationValue = useWatch({ control, name: "duration" });
  const dateValue = useWatch({ control, name: "date" });
  const timeValue = useWatch({ control, name: "time" });

  const displayError = useDisplayError();

  useEffect(() => {
    if (mutationErrorList == null) {
      return;
    }
    if (mutationErrorList.length === 0) {
      // The create failed without a GraphQL error, for example a network error on the server.
      // A client query can fail for the same reason and show a network error toast.
      // Use the same toast id, so the user sees only one toast.
      errorToast({
        text: t("errors:general_error"),
        options: { toastId: NETWORK_ERROR_TOAST_ID },
      });
      return;
    }
    const messageList = mutationErrorList.map((e) => formatErrorMessage(t, e));
    for (const text of messageList) {
      errorToast({
        text,
      });
    }
  }, [mutationErrorList, t]);

  // The post login create failed. Remove its query params, so a reload does not try to create it again.
  useEffect(() => {
    // An empty list is still a failed create. The error was not a GraphQL error, for example a network error.
    if (mutationErrorList == null || router.query.isPostLogin == null) {
      return;
    }
    const { isPostLogin: _isPostLogin, begin: _begin, end: _end, ...query } = router.query;
    void router.replace({ pathname: router.pathname, query }, undefined, { shallow: true, scroll: false });
  }, [mutationErrorList, router]);

  const focusDate = useMemo(() => {
    return createDateTime(dateValue, timeValue);
  }, [dateValue, timeValue]);

  const activeApplicationRoundList = reservationUnit.applicationRounds;
  const { blockingReservations: blockingReservationList } = useBlockingReservations(reservationUnit.pk);

  const submitReservation = async (data: PendingReservationFormType) => {
    if (reservationUnit.pk == null) {
      throw new Error("Reservation unit pk is missing");
    }
    const slot = convertFormToFocustimeSlot({
      data,
      reservationUnit,
      reservableTimes: reservableTimeMap,
      activeApplicationRounds: activeApplicationRoundList,
      blockingReservations: blockingReservationList,
    });
    if (!slot.isReservable) {
      throw new Error("Reservation slot is not reservable");
    }
    const { start, end } = slot;
    const input: ReservationCreateMutationInput = {
      beginsAt: start.toISOString(),
      endsAt: end.toISOString(),
      reservationUnit: reservationUnit.pk,
    };
    const awaitedMutation = await createReservation(input);
    return awaitedMutation;
  };

  const reservableTimeMap = useReservableTimes(reservationUnit);

  const focusSlot: FocusTimeSlot | { isReservable: false } = useMemo(() => {
    const data = {
      date: dateValue,
      time: timeValue,
      duration: durationValue,
      isControlsVisible: true,
    };
    return convertFormToFocustimeSlot({
      data,
      reservationUnit,
      reservableTimes: reservableTimeMap,
      activeApplicationRounds: activeApplicationRoundList,
      blockingReservations: blockingReservationList,
    });
  }, [
    dateValue,
    durationValue,
    timeValue,
    reservationUnit,
    reservableTimeMap,
    activeApplicationRoundList,
    blockingReservationList,
  ]);

  const [createReservationMutation] = useCreateReservationMutation();

  const createReservation = async (input: ReservationCreateMutationInput): Promise<void> => {
    try {
      if (reservationUnit.pk == null) {
        throw new Error("Reservation unit pk is missing");
      }
      const result = await createReservationMutation({
        variables: {
          input,
        },
      });
      const { pk } = result.data?.createReservation ?? {};
      if (pk == null) {
        throw new Error("Reservation creation failed");
      }
      await router.push(getReservationInProgressPath(reservationUnit.pk, pk));
    } catch (err) {
      displayError(err);
    }
  };

  const { isReservable: isReservationUnitReservable } = getReservationUnitReservableState(reservationUnit);

  const equipment = filterNonNullable(reservationUnit.equipments);

  const { data } = useReservationQuotaReachedQuery({
    variables: {
      id: reservationUnit.id,
    },
  });

  const refreshedQuotaReservationUnit = data?.reservationUnit ?? reservationUnit;
  const isQuotaReached = isReservationQuotaReached(refreshedQuotaReservationUnit);

  const LoginAndSubmit = useMemo(
    () => (
      <SubmitFragment
        reservationUnitPk={reservationUnit.pk}
        focusSlot={focusSlot}
        reservationForm={reservationForm}
        loadingText={t("reservationCalendar:makeReservationLoading")}
        buttonText={t("reservationCalendar:makeReservation")}
        isQuotaReached={isQuotaReached}
      />
    ),
    [reservationUnit.pk, focusSlot, reservationForm, isQuotaReached, t]
  );

  useToastIfQueryParam({
    key: "invalidReservation",
    type: "error",
    message: t("reservationCalendar:errors.invalidReservationRedirect"),
  });

  const { startingTimeOptions: startingTimeOptionList, nextAvailableTime } = useAvailableTimes({
    date: focusDate,
    duration: durationValue,
    reservableTimes: reservableTimeMap,
    reservationUnit,
    activeApplicationRounds: activeApplicationRoundList,
    blockingReservations: blockingReservationList,
  });

  const subventionSuffix = useMemo(
    () =>
      reservationUnit.priceSummary?.canApplyForDiscount ? (
        <SubventionSuffix setIsDialogOpen={setIsPricingTermsDialogOpen} />
      ) : undefined,
    [reservationUnit.priceSummary?.canApplyForDiscount]
  );

  const pricingTermsContent = reservationUnit.pricingTerms
    ? getTranslation(reservationUnit.pricingTerms, "text", lang)
    : undefined;
  const materialPriceDescription = getMaterialPriceDescription(reservationUnit.priceSummary, lang);

  return (
    <>
      <TimeZoneNotification />
      <ReservationUnitPageWrapper>
        <Head
          reservationUnit={reservationUnit}
          isReservationUnitReservable={isReservationUnitReservable}
          subventionSuffix={subventionSuffix}
        />
        <div>
          {isReservationUnitReservable && (
            <QuickReservation
              reservationUnit={reservationUnit}
              reservationForm={reservationForm}
              durationOptions={durationOptionList}
              startingTimeOptions={startingTimeOptionList}
              nextAvailableTime={nextAvailableTime}
              focusSlot={focusSlot}
              submitReservation={submitReservation}
              LoginAndSubmit={LoginAndSubmit}
              subventionSuffix={subventionSuffix}
            />
          )}
          <JustForDesktop customBreakpoint={breakpoints.l}>
            <AddressSection unit={reservationUnit.unit} title={getTranslation(reservationUnit, "name", lang)} />
          </JustForDesktop>
        </div>
        <PageContentWrapper>
          <div data-testid="reservation-unit__description">
            <H4 as="h2">{t("reservationUnit:description")}</H4>
            <Sanitize html={getTranslation(reservationUnit, "description", lang)} />
          </div>
          {materialPriceDescription !== "" && (
            <div>
              <H4 as="h2">{capitalize(t("prices:materialPrice"))}</H4>
              <Sanitize html={materialPriceDescription} />
            </div>
          )}
          {equipment.length > 0 && (
            <div data-testid="reservation-unit__equipment">
              <H4 as="h2">{t("reservationUnit:equipment")}</H4>
              <EquipmentList equipment={equipment} />
            </div>
          )}
          {isReservationUnitReservable && (
            <ReservationUnitCalendarSection
              reservationUnit={reservationUnit}
              reservationForm={reservationForm}
              startingTimeOptions={startingTimeOptionList}
              blockingReservations={blockingReservationList}
              loginAndSubmitButton={LoginAndSubmit}
              submitReservation={submitReservation}
              isQuotaReached={isQuotaReached}
              refreshedQuotaReservationUnit={refreshedQuotaReservationUnit}
            />
          )}
          <ReservationUnitMoreDetails reservationUnit={reservationUnit} isReservable={isReservationUnitReservable} />
        </PageContentWrapper>
        <InfoDialog
          id="pricing-terms"
          heading={t("reservationUnit:pricingTerms")}
          text={pricingTermsContent ?? ""}
          isOpen={isPricingTermsDialogOpen}
          onClose={() => setIsPricingTermsDialogOpen(false)}
        />
        <StyledRelatedUnits thisReservationUnitPk={reservationUnit.pk} unitPk={reservationUnit.unit.pk} />
      </ReservationUnitPageWrapper>
    </>
  );
}

function ReservationUnitWrapped(props: ReservationUnitWrappedProps) {
  const { t, i18n } = useTranslation();
  const { reservationUnit } = props;
  const lang = getLocalizationLang(i18n.language);
  const reservationUnitName = getTranslation(reservationUnit, "name", lang);
  const routeList = [
    { slug: getSingleSearchPath(), title: t("breadcrumb:searchSingle") },
    { title: reservationUnitName ?? "-" },
  ] as const;

  return (
    <>
      <Breadcrumb routes={routeList} />
      <ReservationUnit {...props} />
    </>
  );
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type ReservationUnitWrappedProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;

export async function getServerSideProps(ctx: GetServerSidePropsContext) {
  const { params, query, locale, req } = ctx;
  const pk = toNumber(ignoreMaybeArray(params?.id));
  const uuid = query.ru;
  const apolloClient = createApolloClient(ctx);

  if (pk == null || pk < 1) {
    return NOT_FOUND_SSR_VALUE;
  }

  const startTime = performance.now();

  let mutationErrorList: ApiError[] | null = null;

  const beginsAt = ignoreMaybeArray(query.begin);
  const endsAt = ignoreMaybeArray(query.end);
  const isPostLogin = query.isPostLogin === "true";

  if (isPostLogin && beginsAt != null && endsAt != null) {
    const input: ReservationCreateMutationInput = {
      beginsAt,
      endsAt,
      reservationUnit: pk,
    };

    try {
      const result = await apolloClient.mutate<CreateReservationMutation, CreateReservationMutationVariables>({
        mutation: CreateReservationDocument,
        variables: {
          input,
        },
      });
      const { pk: reservationPk } = result.data?.createReservation ?? {};
      return {
        redirect: {
          destination: getReservationInProgressPath(pk, reservationPk),
          permanent: false,
        },
        props: {
          notFound: true, // required for type narrowing
        },
      };
    } catch (err) {
      // Format errors so we can JSON.stringify them and toast them on client
      mutationErrorList = getApiErrors(err);
    }
  }

  const today = new Date();
  const startDate = today;
  const endDate = addYears(today, 2);

  const { data: reservationUnitData } = await apolloClient.query<
    ReservationUnitPageQuery,
    ReservationUnitPageQueryVariables
  >({
    query: ReservationUnitPageDocument,
    variables: {
      id: createNodeId("ReservationUnitNode", pk),
      beginDate: formatApiDate(startDate) ?? "",
      endDate: formatApiDate(endDate) ?? "",
    },
  });

  logGraphQLQuery(performance.now() - startTime, req.url, ReservationUnitPageDocument);

  const { reservationUnit } = reservationUnitData;

  if (reservationUnit == null) {
    return NOT_FOUND_SSR_VALUE;
  }

  const previewPass = uuid === reservationUnitData.reservationUnit?.extUuid;
  if (!isReservationUnitPublished(reservationUnit) && !previewPass) {
    return NOT_FOUND_SSR_VALUE;
  }

  const isDraft = reservationUnit?.isDraft;

  if (isDraft && !previewPass) {
    return NOT_FOUND_SSR_VALUE;
  }

  const queryParams = new URLSearchParams(query as Record<string, string>);
  const searchDate = queryParams.get("date") ?? null;
  const searchTime = queryParams.get("time") ?? null;
  const searchDuration = toNumber(ignoreMaybeArray(queryParams.get("duration")));

  return {
    props: {
      ...(await serverSideTranslations(locale ?? "fi")),
      reservationUnit,
      queryParams: {
        searchDuration,
        searchDate,
        searchTime,
      },
      mutationErrors: mutationErrorList,
    },
  };
}

export default ReservationUnitWrapped;

export const RESERVATION_UNIT_PAGE_QUERY = gql`
  query ReservationUnitPage($id: ID!, $beginDate: Date!, $endDate: Date!) {
    reservationUnit(id: $id) {
      id
      pk
      nameFi
      nameEn
      nameSv
      reservationForm
      ...AvailableTimesReservationUnitFields
      ...NotReservableFields
      ...ReservationTimePickerFields
      ...ReservationUnitCalendarSection
      ...ReservationUnitHead
      ...ReservationUnitMoreDetails
      extUuid
      isDraft
      descriptionFi
      descriptionEn
      descriptionSv
      ...PriceSummaryFields
      ...ReservationInfoSection
      ...ReservationQuotaReached
      publishingState
      equipments {
        id
        ...EquipmentFields
      }
    }
  }
`;

export const RELATED_RESERVATION_UNITS_QUERY = gql`
  query RelatedReservationUnits($unit: [Int]!) {
    reservationUnits(unit: $unit, isVisible: true) {
      edges {
        node {
          ...RelatedUnitCardFields
        }
      }
    }
  }
`;

export const CREATE_RESERVATION = gql`
  mutation CreateReservation($input: ReservationCreateMutationInput!) {
    createReservation(input: $input) {
      pk
    }
  }
`;
