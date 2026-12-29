import React, { useEffect, useState } from "react";
import { Controller, FormProvider, useForm, useWatch } from "react-hook-form";
import type { GetServerSidePropsContext } from "next";
import { ApolloError, gql, useApolloClient } from "@apollo/client";
import { zodResolver } from "@hookform/resolvers/zod";
import { isSameDay } from "date-fns";
import { Button, ButtonSize, Notification } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { serverSideTranslations } from "next-i18next/pages/serverSideTranslations";
import { useRouter } from "next/router";
import { getSeriesOverlapErrors } from "@ui/modules/apollo/helpers";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { ControlledDateInput, TimeInput } from "ui/src/components/form";
import { errorToast, successToast } from "ui/src/components/toast";
import { useDisplayError } from "ui/src/hooks";
import {
  parseApiDate,
  fromApiDateTime,
  parseUIDate,
  formatDate,
  parseUIDateUnsafe,
  formatApiDateUnsafe,
  formatApiDate,
  formatApiDateInHelsinki,
  formatTime,
} from "ui/src/modules/date-utils";
import { calculateMedian, createNodeId, filterNonNullable, ignoreMaybeArray, toNumber } from "ui/src/modules/helpers";
import { AutoGrid, ButtonContainer, CenterSpinner, H1, Strong } from "ui/src/styled";
import {
  ReservationPermissionsDocument,
  ReservationSeriesDocument,
  ReservationStartInterval,
  ReservationTypeChoice,
  useRescheduleReservationSeriesMutation,
  UserPermissionChoice,
  useSeriesPageQuery,
} from "@gql/gql-types";
import type {
  ReservationPermissionsQuery,
  ReservationPermissionsQueryVariables,
  ReservationSeriesQuery,
  ReservationSeriesQueryVariables,
  SeriesPageQuery,
  ReservationSeriesRescheduleMutationInput,
} from "@gql/gql-types";
import { BufferToggles } from "@/components/BufferToggles";
import { Error403 } from "@/components/Error403";
import { Error404 } from "@/components/Error404";
import { LinkPrevious } from "@/components/LinkPrevious";
import { ReservationListEditor } from "@/components/ReservationListEditor";
import type { NewReservationListItem } from "@/components/ReservationsList";
import { WeekdaysSelector } from "@/components/WeekdaysSelector";
import { useFilteredReservationList, useMultipleReservation, useSession } from "@/hooks";
import { createClient } from "@/modules/apolloClient";
import { NOT_FOUND_SSR_VALUE } from "@/modules/const";
import { generateReservations } from "@/modules/generateReservations";
import { getBufferTime } from "@/modules/helpers";
import { hasPermission } from "@/modules/permissionHelper";
import { getReservationUrl } from "@/modules/urls";
import { getRescheduleReservationSeriesSchema } from "@/schemas";
import type { RescheduleReservationSeriesForm } from "@/schemas";
import { Element } from "@/styled";

type NodeT = NonNullable<SeriesPageQuery["reservation"]>["reservationSeries"];

function convertToForm(value: NodeT): RescheduleReservationSeriesForm {
  // Each reservation can have its own buffer times and the series does not save a base value.
  // So use the median of the future reservations.
  const reservationList = filterNonNullable(value?.reservations).filter((x) => new Date(x.beginsAt) >= new Date());
  const bufferTimeBefore = calculateMedian(reservationList.map((x) => x.bufferTimeBefore));
  const bufferTimeAfter = calculateMedian(reservationList.map((x) => x.bufferTimeAfter));
  const begin = fromApiDateTime(value?.beginDate, value?.beginTime);
  const end = fromApiDateTime(value?.endDate, value?.endTime);

  return {
    startingDate: value?.beginDate != null ? formatDate(parseApiDate(value.beginDate)) : "",
    endingDate: value?.endDate != null ? formatDate(parseApiDate(value.endDate)) : "",
    startTime: begin ? formatTime(begin) : "",
    endTime: end ? formatTime(end) : "",
    repeatOnDays: filterNonNullable(value?.weekdays),
    enableBufferTimeBefore: bufferTimeBefore > 0,
    enableBufferTimeAfter: bufferTimeAfter > 0,
    type: reservationList[0]?.type ?? ReservationTypeChoice.Staff,
    repeatPattern: value?.recurrenceInDays === 14 ? "biweekly" : "weekly",
  };
}

type ServerSideProps = Awaited<ReturnType<typeof getServerSideProps>>["props"];
type SeriesPageProps = Readonly<Exclude<ServerSideProps, { notFound: boolean }>>;
export default function SeriesPage({ pk, unitPk }: SeriesPageProps): React.ReactElement {
  const { user } = useSession();
  const hasAccess = hasPermission(user, UserPermissionChoice.CanCreateStaffReservations, unitPk);
  if (!hasAccess) {
    return <Error403 />;
  }
  return <SeriesPageInner pk={pk} />;
}

export async function getServerSideProps({ locale, query, req }: GetServerSidePropsContext) {
  const pk = toNumber(ignoreMaybeArray(query.id));

  if (pk == null || pk <= 0) {
    return NOT_FOUND_SSR_VALUE;
  }

  const apolloClient = createClient(req);
  const { data } = await apolloClient.query<ReservationPermissionsQuery, ReservationPermissionsQueryVariables>({
    query: ReservationPermissionsDocument,
    variables: { id: createNodeId("ReservationNode", pk) },
  });
  const unitPk = data?.reservation?.reservationUnit?.unit?.pk;
  if (unitPk == null) {
    return NOT_FOUND_SSR_VALUE;
  }

  return {
    props: {
      pk,
      unitPk,
      ...(await serverSideTranslations(locale ?? "fi")),
    },
  };
}

function SeriesPageInner({ pk }: Readonly<{ pk: number }>) {
  const { t } = useTranslation();
  const { data, error, loading } = useSeriesPageQuery({
    variables: { id: createNodeId("ReservationNode", pk) },
  });
  const { reservation } = data ?? {};
  const reservationSeries = reservation?.reservationSeries ?? null;

  const [mutate] = useRescheduleReservationSeriesMutation();

  const [localError, setLocalError] = useState<string | null>(null);

  const interval = reservation?.reservationUnit.reservationStartInterval ?? ReservationStartInterval.Interval_15Minutes;

  const form = useForm<RescheduleReservationSeriesForm>({
    resolver: zodResolver(getRescheduleReservationSeriesSchema(interval)),
    values: convertToForm(reservationSeries),
  });

  const { control, formState, reset, handleSubmit } = form;
  const { errors } = formState;
  useEffect(() => {
    if (reservationSeries) {
      reset(convertToForm(reservationSeries));
    }
  }, [reservationSeries, reset]);
  const reservationUnit = reservation?.reservationUnit ?? null;
  const values = useWatch({ control });

  const [removedReservationList, setRemovedReservationList] = useState<NewReservationListItem[]>([]);
  const newReservationList = useMultipleReservation({
    values,
    reservationUnit,
  });

  // Find the dates that are not in the series, such as denied reservations. The query does not return them.
  // Run only when the query data changes. A run on form changes overwrites the user selection.
  useEffect(() => {
    // Compare calendar days in Helsinki. In another zone, an early reservation falls on the day before.
    const existingDaySet = new Set(
      (reservationSeries?.reservations ?? []).map((x) => formatApiDateInHelsinki(new Date(x.beginsAt)))
    );
    const values = convertToForm(reservationSeries);
    const timeValues = {
      startingDate: values.startingDate,
      endingDate: values.endingDate,
      startTime: values.startTime,
      endTime: values.endTime,
      repeatPattern: values.repeatPattern,
      repeatOnDays: values.repeatOnDays,
    };
    const result = generateReservations(timeValues);
    const removed = result.filter((x) => !existingDaySet.has(formatApiDate(x.date)));
    // oxlint-disable-next-line react/set-state-in-effect -- should be refactored
    setRemovedReservationList(removed);
  }, [reservationSeries]);

  const checkedReservations = useFilteredReservationList({
    items: newReservationList,
    reservationUnitPk: reservationUnit?.pk ?? 0,
    begin: parseUIDate(values.startingDate ?? "") ?? new Date(),
    end: parseUIDate(values.endingDate ?? "") ?? new Date(),
    startTime: values.startTime ?? "",
    endTime: values.endTime ?? "",
    reservationType: reservation?.type ?? ReservationTypeChoice.Staff,
    existingReservationSeriesPk: reservationSeries?.pk,
  });

  const client = useApolloClient();
  const router = useRouter();
  const displayError = useDisplayError();

  const onSubmit = async (values: RescheduleReservationSeriesForm) => {
    setLocalError(null);
    const skipDateList: Date[] = [];
    for (const date of [
      ...removedReservationList,
      ...checkedReservations.reservations.filter((x) => x.isOverlapping),
    ].map((x) => x.date)) {
      if (!skipDateList.some((y) => isSameDay(y, date))) {
        skipDateList.push(date);
      }
    }

    if (checkedReservations.reservations.length - skipDateList.length === 0) {
      errorToast({ text: t("reservationForm:errors.noReservations") });
      return;
    }
    if (reservationUnit?.pk == null) {
      errorToast({ text: t("reservationForm:errors.formNotValid") });
      return;
    }
    if (reservationSeries?.pk == null) {
      errorToast({ text: t("reservationForm:errors.formNotValid") });
      return;
    }

    const bufferTimeBefore = getBufferTime(reservationUnit.bufferTimeBefore, values.type, {
      enabled: values.enableBufferTimeBefore,
    });
    const bufferTimeAfter = getBufferTime(reservationUnit.bufferTimeAfter, values.type, {
      enabled: values.enableBufferTimeAfter,
    });

    try {
      const input: ReservationSeriesRescheduleMutationInput = {
        pk: reservationSeries.pk,
        beginDate: formatApiDateUnsafe(parseUIDateUnsafe(values.startingDate)),
        beginTime: values.startTime,
        endDate: formatApiDateUnsafe(parseUIDateUnsafe(values.endingDate)),
        endTime: values.endTime,
        weekdays: values.repeatOnDays,
        bufferTimeBefore: bufferTimeBefore.toString(),
        bufferTimeAfter: bufferTimeAfter.toString(),
        skipDates: skipDateList.map((x) => formatApiDateUnsafe(x)),
      };
      const mutationResult = await mutate({ variables: { input } });
      if (mutationResult.data?.rescheduleReservationSeries?.pk == null) {
        throw new Error("Mutation failed");
      }
      // The move can delete the reservation of this page. So get a reservation of the series to redirect to.
      const seriesPk = mutationResult.data.rescheduleReservationSeries.pk;
      const result = await client.query<ReservationSeriesQuery, ReservationSeriesQueryVariables>({
        query: ReservationSeriesDocument,
        variables: { id: createNodeId("ReservationSeriesNode", seriesPk) },
        // The move makes all cached data of the series invalid.
        fetchPolicy: "no-cache",
      });
      const seriesData = result.data?.reservationSeries;
      const createdReservationList = filterNonNullable(seriesData?.reservations);
      const first = createdReservationList.find((x) => new Date(x.beginsAt) >= new Date()) ?? createdReservationList[0];
      if (first == null) {
        throw new Error("No reservations found");
      }
      successToast({
        text: t("myUnits:ReservationDialog.saveSuccess", {
          reservationUnit: reservationUnit.nameFi,
        }),
      });
      await router.push(getReservationUrl(first.pk));
    } catch (err) {
      if (err instanceof ApolloError) {
        const errorList = getSeriesOverlapErrors(err);
        const overlapList = errorList.flatMap((x) => x.overlapping);
        const count = overlapList.length;
        if (count > 0) {
          await checkedReservations.refetch();
          setLocalError(t("myUnits:ReservationSeriesForm.newOverlapError", { count }));
          document.querySelector("#edit-recurring__reservations-list")?.scrollIntoView();
        } else {
          displayError(err);
        }
      } else {
        displayError(err);
      }
    }
  };

  const translateError = (e?: string) => (e ? t(`reservationForm:errors.${e}`) : "");

  const reservationsCount =
    checkedReservations.reservations.filter((x) => !x.isRemoved).length - removedReservationList.length;

  if (loading && !reservationSeries) {
    return <CenterSpinner />;
  }
  if (error || !reservationSeries) {
    return <Error404 />;
  }

  const isDisabled = Object.keys(errors).length > 0 || reservationsCount < 1;

  return (
    <>
      <LinkPrevious route={getReservationUrl(reservation?.pk)} />
      <H1 $hasNoMargin>{t("myUnits:ReservationSeriesForm.edit.heading")}</H1>
      <FormProvider {...form}>
        <form onSubmit={handleSubmit(onSubmit)} noValidate>
          <AutoGrid $minWidth="12rem" $gap="xl">
            <ControlledDateInput
              name="startingDate"
              control={control}
              error={translateError(errors.startingDate?.message)}
              required
              // The start date of a series cannot change.
              disabled
            />

            <ControlledDateInput
              name="endingDate"
              control={control}
              error={translateError(errors.endingDate?.message)}
              required
            />

            <Controller
              control={control}
              name="startTime"
              render={({ field: { ...field } }) => (
                // Our own TimeInput, because the HDS one cannot reset.
                <TimeInput {...field} label={t(`common:startTime`)} error={translateError(errors.startTime?.message)} />
              )}
            />

            <Controller
              control={control}
              name="endTime"
              render={({ field: { ...field } }) => (
                <TimeInput {...field} label={t(`common:endTime`)} error={translateError(errors.endTime?.message)} />
              )}
            />
            <Element $isAtStart>
              <BufferToggles
                before={reservationUnit?.bufferTimeBefore ?? 0}
                after={reservationUnit?.bufferTimeAfter ?? 0}
              />
            </Element>

            <Element $isAtStart>
              <Controller
                name="repeatOnDays"
                control={control}
                render={({ field: { value, onChange } }) => (
                  <WeekdaysSelector
                    label={t("myUnits:ReservationSeriesForm.repeatOnDays")}
                    value={value}
                    onChange={onChange}
                    errorText={translateError(errors.repeatOnDays?.message)}
                  />
                )}
              />
            </Element>

            <Element $isWide id="edit-recurring__reservations-list" $hasUnlimitedMaxWidth>
              <Strong>
                {t(`myUnits:ReservationSeriesForm.reservationsList`, {
                  count: reservationsCount,
                })}
              </Strong>
              {localError && <Notification type="alert">{localError}</Notification>}
              <ReservationListEditor
                setRemovedReservations={setRemovedReservationList}
                removedReservations={removedReservationList}
                items={checkedReservations}
                isTall
              />
            </Element>
            <ButtonContainer
              style={{
                gridColumn: "1 / -1",
                justifyContent: "flex-end",
              }}
            >
              <ButtonLikeLink href={getReservationUrl(reservation?.pk)}>{t("common:cancel")}</ButtonLikeLink>
              <Button size={ButtonSize.Small} type="submit" disabled={isDisabled}>
                {t("myUnits:ReservationSeriesForm.edit.submit")}
              </Button>
            </ButtonContainer>
          </AutoGrid>
        </form>
      </FormProvider>
    </>
  );
}

export const SERIES_PAGE_QUERY = gql`
  query SeriesPage($id: ID!) {
    reservation(id: $id) {
      id
      pk
      type
      reservationSeries {
        id
        pk
        weekdays
        beginDate
        endDate
        recurrenceInDays
        endTime
        beginTime
        rejectedOccurrences {
          id
          beginDatetime
          endDatetime
          rejectionReason
        }
        reservations {
          ...ChangeReservationTime
          state
          paymentOrder {
            id
            status
          }
          reservationUnit {
            id
            unit {
              id
              pk
            }
          }
        }
      }
      reservationUnit {
        id
        pk
        nameFi
        bufferTimeBefore
        bufferTimeAfter
        reservationStartInterval
      }
    }
  }
`;

export const RescheduleReservationSeries = gql`
  mutation RescheduleReservationSeries($input: ReservationSeriesRescheduleMutationInput!) {
    rescheduleReservationSeries(input: $input) {
      pk
    }
  }
`;
