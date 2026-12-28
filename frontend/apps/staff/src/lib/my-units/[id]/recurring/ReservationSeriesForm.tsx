import React, { useEffect, useState } from "react";
import { Controller, FormProvider, useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Button, ButtonVariant, LoadingSpinner, Notification, TextInput } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useSearchParams } from "next/navigation";
import { useRouter } from "next/router";
import styled from "styled-components";
import { getSeriesOverlapErrors } from "@ui/modules/apollo/helpers";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { ControlledDateInput } from "ui/src/components/form";
import { ControlledSelect } from "ui/src/components/form/ControlledSelect";
import { errorToast } from "ui/src/components/toast";
import { useDisplayError } from "ui/src/hooks";
import { breakpoints } from "ui/src/modules/const";
import { parseUIDate } from "ui/src/modules/date-utils";
import { createNodeId, toNumber } from "ui/src/modules/helpers";
import type { OptionT } from "ui/src/modules/search";
import { AutoGrid, Flex, Strong } from "ui/src/styled";
import { useReservationUnitQuery } from "@gql/gql-types";
import type { CreateStaffReservationFragment, Maybe } from "@gql/gql-types";
import { ControlledTimeInput } from "@/components/ControlledTimeInput";
import { SelectFilter } from "@/components/QueryParamFilters";
import { isReservationEq, ReservationListEditor } from "@/components/ReservationListEditor";
import type { NewReservationListItem } from "@/components/ReservationsList";
import { ReservationTypeForm } from "@/components/ReservationTypeForm";
import { WeekdaysSelector } from "@/components/WeekdaysSelector";
import { useCreateReservationSeries, useFilteredReservationList, useMultipleReservation } from "@/hooks";
import { getBufferTime, getNormalizedInterval } from "@/modules/helpers";
import { getMyUnitUrl, getReservationSeriesUrl } from "@/modules/urls";
import { getReservationSeriesSchema } from "@/schemas";
import type { ReservationSeriesFormValues } from "@/schemas";
import { Element } from "@/styled";

const InnerTextInput = styled(TextInput)`
  grid-column: 1 / -1;
  max-width: var(--prose-width);
`;

const TRANS_PREFIX = "myUnits:ReservationSeriesForm";

function filterOutRemovedReservations(items: NewReservationListItem[], removedReservations: NewReservationListItem[]) {
  return items.filter((x) => !removedReservations.some((y) => isReservationEq(x, y)));
}

type ReservationSeriesFormWrapperProps = Readonly<{
  reservationUnitOptions: OptionT[];
  unitPk: number;
}>;

/// Wrap the form with a separate reservationUnit selector
/// the schema validator requires us to know the start interval from reservationUnit
function ReservationSeriesFormWrapper({ reservationUnitOptions, unitPk }: ReservationSeriesFormWrapperProps) {
  const { t } = useTranslation();
  const params = useSearchParams();
  const reservationUnitPk = toNumber(params.get("reservationUnit"));
  const isValid = reservationUnitPk != null && reservationUnitPk > 0;
  const { data: queryData } = useReservationUnitQuery({
    variables: { id: createNodeId("ReservationUnitNode", reservationUnitPk ?? 0) },
    skip: !isValid,
  });

  if (reservationUnitOptions.length === 0) {
    return <Notification type="alert">{t("unit:noReservationUnits")}</Notification>;
  }

  const reservationUnit = queryData?.reservationUnit ?? null;
  // NOTE requires a second auto grid so that the select scales similar to others
  return (
    <>
      <AutoGrid>
        <Element $start>
          <SelectFilter name="reservationUnit" sort options={reservationUnitOptions} />
        </Element>
      </AutoGrid>
      <ReservationSeriesForm reservationUnit={reservationUnit} unitPk={unitPk} />
    </>
  );
}

export { ReservationSeriesFormWrapper as ReservationSeriesForm };

const ButtonContainer = styled(Flex).attrs({
  $direction: "row",
  $justifyContent: "flex-end",
})`
  grid-column: 1 / -1;

  > * {
    flex: 1;
  }
  @media (min-width: ${breakpoints.s}) {
    > * {
      flex: unset;
    }
  }
`;

type ReservationSeriesFormProps = Readonly<{
  reservationUnit: Maybe<CreateStaffReservationFragment>;
  unitPk: number;
}>;
function ReservationSeriesForm({ reservationUnit, unitPk }: ReservationSeriesFormProps) {
  const { t } = useTranslation();

  const interval = getNormalizedInterval(reservationUnit?.reservationStartInterval);

  const form = useForm<ReservationSeriesFormValues>({
    mode: "onBlur",
    defaultValues: {
      enableBufferTimeAfter: false,
      enableBufferTimeBefore: false,
      repeatPattern: "weekly",
    },
    resolver: zodResolver(getReservationSeriesSchema(interval)),
  });

  const {
    handleSubmit,
    control,
    register,
    formState: { errors, isSubmitting },
  } = form;

  const repeatPatternOptions = [
    { value: "weekly", label: t("common:weekly") },
    { value: "biweekly", label: t("common:biweekly") },
  ] as const;

  const mutate = useCreateReservationSeries();

  const [removedReservations, setRemovedReservations] = useState<NewReservationListItem[]>([]);
  const [localError, setLocalError] = useState<string | null>(null);

  // Reset removed when time change (infi loop if array is unwrapped)

  const values = useWatch({ control });
  const startTime = useWatch({ control, name: "startTime" });
  const endTime = useWatch({ control, name: "endTime" });
  const startDate = useWatch({ control, name: "startingDate" });
  const endDate = useWatch({ control, name: "endingDate" });
  const repeatOnDays = useWatch({ control, name: "repeatOnDays" });
  const repeatPattern = useWatch({ control, name: "repeatPattern" });
  const startingDate = useWatch({ control, name: "startingDate" });
  const endingDate = useWatch({ control, name: "endingDate" });
  const reservationType = useWatch({ control, name: "type" });

  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- should be refactored
    setRemovedReservations([]);
    // oxlint-disable-next-line react/set-state-in-effect -- should be refactored
    setLocalError(null);
  }, [startTime, endTime, reservationUnit]);
  useEffect(() => {
    // oxlint-disable-next-line react/set-state-in-effect -- should be refactored
    setLocalError(null);
  }, [startDate, endDate, repeatOnDays, repeatPattern]);

  const translateError = (errorMsg?: string) => (errorMsg ? t(`reservationForm:errors.${errorMsg}`) : "");

  const newReservations = useMultipleReservation({
    values,
    reservationUnit,
  });

  const checkedReservations = useFilteredReservationList({
    items: newReservations,
    reservationUnitPk: reservationUnit?.pk ?? 0,
    begin: parseUIDate(startingDate) ?? new Date(),
    end: parseUIDate(endingDate) ?? new Date(),
    startTime,
    endTime,
    reservationType,
  });

  const router = useRouter();
  const displayError = useDisplayError();

  const onSubmit = async ({ enableBufferTimeBefore, enableBufferTimeAfter, ...data }: ReservationSeriesFormValues) => {
    setLocalError(null);

    const skipDates = [...removedReservations, ...checkedReservations.reservations.filter((x) => x.isOverlapping)].map(
      (x) => x.date
    );

    if (checkedReservations.reservations.length - skipDates.length === 0) {
      errorToast({ text: t(translateError("noReservations")) });
      return;
    }

    if (reservationUnit?.pk == null) {
      errorToast({ text: t(translateError("formNotValid")) });
      return;
    }

    const buffers = {
      before: getBufferTime(reservationUnit.bufferTimeBefore, data.type, { enabled: enableBufferTimeBefore }),
      after: getBufferTime(reservationUnit.bufferTimeAfter, data.type, { enabled: enableBufferTimeAfter }),
    };

    try {
      const recurringPk = await mutate({
        data,
        skipDates,
        reservationUnitPk: reservationUnit.pk,
        buffers,
      });

      await router.push(getReservationSeriesUrl(unitPk, recurringPk, "completed"));
    } catch (err) {
      const errs = getSeriesOverlapErrors(err);
      if (errs.length > 0) {
        const overlaps = errs.flatMap((x) => x.overlapping);
        const count = overlaps.length;
        setLocalError(t("myUnits:ReservationSeriesForm.newOverlapError", { count }));
        document.querySelector("#create-recurring__reservations-list")?.scrollIntoView();
      } else {
        displayError(err);
        // We don't need to cleanup the ReservationSeries that has zero connections backend will do this.
      }
      await checkedReservations.refetch();
    }
  };

  const { isDirty } = form.formState;

  const newReservationsToMake = filterOutRemovedReservations(
    checkedReservations.reservations,
    removedReservations
  ).filter((x) => !x.isOverlapping);

  const isDisabled = !isDirty || newReservationsToMake.length === 0;

  return (
    <FormProvider {...form}>
      <form onSubmit={handleSubmit(onSubmit)} noValidate>
        <AutoGrid $gap="xl">
          <Element $start>
            <ControlledDateInput
              name="startingDate"
              control={form.control}
              error={translateError(errors.startingDate?.message)}
              disabled={reservationUnit == null}
              required
              disableConfirmation
            />
          </Element>

          <Element>
            <ControlledDateInput
              name="endingDate"
              control={form.control}
              error={translateError(errors.endingDate?.message)}
              disabled={reservationUnit == null}
              required
              disableConfirmation
            />
          </Element>
          <Element>
            <ControlledSelect
              name="repeatPattern"
              control={control}
              defaultValue={repeatPatternOptions[0].value}
              disabled={reservationUnit == null}
              label={t(`${TRANS_PREFIX}.repeatPattern`)}
              placeholder={t("common:select")}
              options={[...repeatPatternOptions]}
              required
              error={translateError(errors.repeatPattern?.message)}
            />
          </Element>

          <Element $start>
            <ControlledTimeInput
              name="startTime"
              control={form.control}
              error={translateError(errors.startTime?.message)}
              disabled={reservationUnit == null}
              required
              testId="recurring-reservation-start-time"
            />
          </Element>
          <Element>
            <ControlledTimeInput
              name="endTime"
              control={form.control}
              error={translateError(errors.endTime?.message)}
              disabled={reservationUnit == null}
              required
              testId="recurring-reservation-end-time"
            />
          </Element>

          <Element $start>
            <Controller
              name="repeatOnDays"
              control={control}
              render={({ field: { value, onChange } }) => (
                <WeekdaysSelector
                  label={t(`${TRANS_PREFIX}.repeatOnDays`)}
                  disabled={reservationUnit == null}
                  value={value}
                  onChange={onChange}
                  errorText={translateError(errors.repeatOnDays?.message)}
                />
              )}
            />
          </Element>

          {reservationUnit?.pk != null && (
            <Element $wide id="create-recurring__reservations-list">
              <Strong>
                {t(`${TRANS_PREFIX}.reservationsList`, {
                  count: newReservationsToMake.length,
                })}
              </Strong>
              {localError && <Notification type="alert">{localError}</Notification>}
              <ReservationListEditor
                setRemovedReservations={setRemovedReservations}
                removedReservations={removedReservations}
                items={checkedReservations}
              />
            </Element>
          )}

          {reservationUnit != null && (
            <ReservationTypeForm reservationUnit={reservationUnit}>
              <InnerTextInput
                id="seriesName"
                label={t(`${TRANS_PREFIX}.name`)}
                {...register("seriesName")}
                invalid={errors.seriesName != null}
                errorText={
                  errors.seriesName?.message != null ? t(`forms:errors.${errors.seriesName.message}`) : undefined
                }
              />
            </ReservationTypeForm>
          )}

          <ButtonContainer>
            <ButtonLikeLink
              href={getMyUnitUrl(unitPk)}
              disabled={isSubmitting}
              data-testid="recurring-reservation-form__cancel-button"
            >
              {t("common:cancel")}
            </ButtonLikeLink>
            <Button
              type="submit"
              data-testid="recurring-reservation-form__submit-button"
              variant={isSubmitting ? ButtonVariant.Clear : ButtonVariant.Primary}
              iconStart={isSubmitting ? <LoadingSpinner small /> : undefined}
              disabled={isDisabled || isSubmitting}
            >
              {t("common:reserve")}
            </Button>
          </ButtonContainer>
        </AutoGrid>
      </form>
    </FormProvider>
  );
}
