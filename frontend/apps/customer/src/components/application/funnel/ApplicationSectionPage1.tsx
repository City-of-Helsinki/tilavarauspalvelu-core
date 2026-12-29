import React, { useState } from "react";
import { useFormContext } from "react-hook-form";
import { gql } from "@apollo/client";
import { startOfDay } from "date-fns/startOfDay";
import { Button, ButtonSize, ButtonVariant, Checkbox, DateInput, TextInput } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { ConfirmationDialog } from "ui/src/components/ConfirmationDialog";
import { ControlledNumberInput, ControlledSelect } from "ui/src/components/form";
import { formatDate, formatDateRange, parseApiDate } from "ui/src/modules/date-utils";
import { getLocalizationLang, getTranslation } from "ui/src/modules/helpers";
import type { OptionsListT, OptionT } from "ui/src/modules/search";
import { AutoGrid, Flex, H4, H5 } from "ui/src/styled";
import { ApplicationFormType } from "@gql/gql-types";
import type { ApplicationRoundForApplicationFragment } from "@gql/gql-types";
import { Accordion } from "@/components/Accordion";
import { ApplicationSectionSummary } from "@/components/application/funnel/ApplicationSectionSummary";
import { ReservationUnitList } from "@/components/application/funnel/ReservationUnitList";
import { getDurationOptions } from "@/modules/const";
import { SPORT_OTHER_OPTION_VALUE } from "@/modules/schemas/application";
import type { ApplicationPage1FormValues } from "@/modules/schemas/application";

/** The select options of the sports form. The sports include the "other sport" option. */
export type SportsFormOptions = Readonly<{
  sports: ReadonlyArray<OptionT>;
  participantGenders: ReadonlyArray<OptionT>;
  // Selected in a new application section. It is null when the round does not use the sports form.
  defaultParticipantGender: number | null;
}>;

type ApplicationSectionPage1Props = Readonly<{
  index: number;
  applicationRound: ApplicationRoundForApplicationFragment;
  options: Readonly<OptionsListT>;
  priceOptionList: Readonly<OptionT[]>;
  sportsFormOptions: SportsFormOptions;
  onDeleteEvent: () => void;
}>;

function ApplicationSectionInner({
  index,
  applicationRound,
  options,
  priceOptionList,
  sportsFormOptions,
  onDeleteEvent,
}: ApplicationSectionPage1Props): React.ReactElement {
  const { t, i18n } = useTranslation();
  const form = useFormContext<ApplicationPage1FormValues>();
  const {
    control,
    register,
    formState: { errors },
    getValues,
    setValue,
    clearErrors,
    watch,
  } = form;

  const [isWaitingForDelete, setIsWaitingForDelete] = useState(false);

  const periodStartDate = parseApiDate(applicationRound.reservationPeriodBeginDate) ?? new Date();
  const periodEndDate = parseApiDate(applicationRound.reservationPeriodEndDate) ?? new Date();

  const selectDefaultPeriod = (): void => {
    clearErrors([`applicationSections.${index}.begin`, `applicationSections.${index}.end`]);
    const begin = formatDate(periodStartDate, {});
    const end = formatDate(periodEndDate, {});
    setValue(`applicationSections.${index}.begin`, begin);
    setValue(`applicationSections.${index}.end`, end);
  };

  const applicationPeriodBeginsAt = watch(`applicationSections.${index}.begin`);
  const applicationPeriodEndsAt = watch(`applicationSections.${index}.end`);
  const numPersons = watch(`applicationSections.${index}.numPersons`);
  const isSportsForm = applicationRound.applicationForm === ApplicationFormType.SportsForm;
  const isOtherSport = watch(`applicationSections.${index}.sport`) === SPORT_OTHER_OPTION_VALUE;

  const selectionIsDefaultPeriod =
    applicationPeriodEndsAt != null &&
    applicationPeriodBeginsAt != null &&
    applicationPeriodBeginsAt === formatDate(periodStartDate, {}) &&
    applicationPeriodEndsAt === formatDate(periodEndDate, {});

  type FieldName =
    | "begin"
    | "end"
    | "purpose"
    | "ageGroup"
    | "numPersons"
    | "minDuration"
    | "maxDuration"
    | "name"
    | "appliedReservationsPerWeek"
    | "reservationUnits"
    | "priceOption"
    | "sport"
    | "sportOther"
    | "leagueLevel";
  const getTranslatedError = (field: FieldName): string | undefined => {
    const error = errors.applicationSections?.[index]?.[field];
    if (error?.message != null) {
      if (field === "reservationUnits" && error.type === "too_small") {
        return t("application:validation.noReservationUnits");
      }
      return t(`application:validation.${error.message}`);
    }

    return undefined;
  };

  // The search page uses minutes, this form uses seconds
  const durationOptionList = getDurationOptions(t).map((x) => ({
    label: x.label,
    value: x.value * 60,
  }));

  const lang = getLocalizationLang(i18n.language);
  const purposesOptionList = applicationRound.purposes.map((x) => ({
    value: x.pk ?? 0,
    label: getTranslation(x, "name", lang),
  }));

  return (
    <Flex $gap="s" $marginTop="s" data-testid={`application__applicationSection_${index}`}>
      <H4 as="h3">{t("application:Page1.basicInformationSubHeading")}</H4>
      <AutoGrid>
        <TextInput
          {...register(`applicationSections.${index}.name`)}
          label={t("application:Page1.name")}
          id={`applicationSections.${index}.name`}
          required
          invalid={errors.applicationSections?.[index]?.name != null}
          errorText={getTranslatedError("name")}
        />
        <ControlledNumberInput
          name={`applicationSections.${index}.numPersons`}
          label={t("application:Page1.groupSize")}
          required
          min={1}
          isInteger
          errorText={getTranslatedError("numPersons")}
        />
        <ControlledSelect
          control={control}
          required
          name={`applicationSections.${index}.ageGroup`}
          label={t("application:Page1.ageGroup")}
          options={options.ageGroups}
          error={getTranslatedError("ageGroup")}
        />
        <ControlledSelect
          control={control}
          options={purposesOptionList}
          name={`applicationSections.${index}.purpose`}
          label={t("application:Page1.purpose")}
          required
          error={getTranslatedError("purpose")}
        />
        {priceOptionList.length > 0 && (
          <ControlledSelect
            control={control}
            options={priceOptionList}
            name={`applicationSections.${index}.priceOption`}
            label={t("application:Page1.priceOption")}
            required
            error={getTranslatedError("priceOption")}
          />
        )}
        {isSportsForm && (
          <ControlledSelect
            control={control}
            options={sportsFormOptions.participantGenders}
            name={`applicationSections.${index}.participantGender`}
            label={t("application:Page1.participantGender")}
            isClearable
          />
        )}
      </AutoGrid>
      {isSportsForm && (
        <>
          <H5 as="h4">{t("application:Page1.sportSubHeading")}</H5>
          <AutoGrid>
            <ControlledSelect
              control={control}
              options={sportsFormOptions.sports}
              name={`applicationSections.${index}.sport`}
              label={t("application:Page1.sport")}
              required
              isSearchEnabled
              error={getTranslatedError("sport")}
            />
            {isOtherSport && (
              <TextInput
                {...register(`applicationSections.${index}.sportOther`)}
                label={t("application:Page1.sportOther")}
                id={`applicationSections.${index}.sportOther`}
                required
                invalid={errors.applicationSections?.[index]?.sportOther != null}
                errorText={getTranslatedError("sportOther")}
              />
            )}
          </AutoGrid>
          <AutoGrid>
            <TextInput
              {...register(`applicationSections.${index}.leagueLevel`)}
              label={t("application:Page1.leagueLevel")}
              id={`applicationSections.${index}.leagueLevel`}
              helperText={t("application:Page1.leagueLevelHelper")}
              invalid={errors.applicationSections?.[index]?.leagueLevel != null}
              errorText={getTranslatedError("leagueLevel")}
            />
          </AutoGrid>
        </>
      )}
      <H4 as="h3"> {t("application:Page1.spacesSubHeading")}</H4>
      <ReservationUnitList
        name={`applicationSections.${index}.reservationUnits`}
        control={control}
        applicationRound={applicationRound}
        minSize={numPersons}
        options={options}
        error={getTranslatedError("reservationUnits")}
      />
      <H4 as="h3">{t("application:Page1.applicationRoundSubHeading")}</H4>
      <Checkbox
        id={`applicationSections.${index}.defaultPeriod`}
        checked={selectionIsDefaultPeriod}
        label={`${t("application:Page1.defaultPeriodPrefix")} ${formatDateRange(periodStartDate, periodEndDate, {})}`}
        onChange={selectDefaultPeriod}
        disabled={selectionIsDefaultPeriod}
      />
      <AutoGrid>
        <ApplicationDateRangePicker index={index} minDate={periodStartDate} maxDate={periodEndDate} />
        <ControlledSelect
          control={control}
          name={`applicationSections.${index}.minDuration`}
          options={durationOptionList}
          label={t("application:Page1.minDuration")}
          required
          error={getTranslatedError("minDuration")}
        />
        <ControlledSelect
          control={control}
          name={`applicationSections.${index}.maxDuration`}
          options={durationOptionList}
          label={t("application:Page1.maxDuration")}
          required
          error={getTranslatedError("maxDuration")}
        />
        <ControlledNumberInput
          name={`applicationSections.${index}.appliedReservationsPerWeek`}
          label={t("application:Page1.eventsPerWeek")}
          min={1}
          isInteger
          required
          errorText={getTranslatedError("appliedReservationsPerWeek")}
        />
      </AutoGrid>
      <ApplicationSectionSummary
        applicationSection={getValues(`applicationSections.${index}`)}
        name={watch(`applicationSections.${index}.name`) ?? "-"}
      />
      <Button
        variant={ButtonVariant.Secondary}
        size={ButtonSize.Small}
        id={`applicationSections.${index}.delete`}
        onClick={() => setIsWaitingForDelete(true)}
      >
        {t("common:remove")}
      </Button>
      {isWaitingForDelete && (
        <ConfirmationDialog
          id="application-event-confirmation"
          isOpen
          acceptLabel={t("common:remove")}
          cancelLabel={t("common:cancel")}
          heading={t("application:Page1.deleteDialog.heading")}
          content={t("application:Page1.deleteDialog.content")}
          onAccept={onDeleteEvent}
          onCancel={() => setIsWaitingForDelete(false)}
          variant="danger"
        />
      )}
    </Flex>
  );
}

function ApplicationDateRangePicker({
  index,
  minDate,
  maxDate,
}: Readonly<{
  index: number;
  minDate: Date;
  maxDate: Date;
}>): React.ReactElement {
  const { t, i18n } = useTranslation();
  const form = useFormContext<ApplicationPage1FormValues>();
  const { register, getValues, setValue, clearErrors, trigger, getFieldState } = form;

  const lang = getLocalizationLang(i18n.language);

  const getTranslatedError = (msg?: string): string | undefined => {
    if (msg != null) {
      return t(`application:validation.${msg}`);
    }
    return undefined;
  };

  const beginField = `applicationSections.${index}.begin` as const;
  const endField = `applicationSections.${index}.end` as const;
  const beginState = getFieldState(beginField);
  const endState = getFieldState(endField);

  return (
    <>
      <DateInput
        {...register(beginField)}
        language={lang}
        id={beginField}
        label={t("application:Page1.periodStartDate")}
        onChange={async (v) => {
          clearErrors([beginField, endField]);
          setValue(beginField, v);
          await trigger([beginField, endField]);
        }}
        value={getValues(beginField)}
        required
        minDate={startOfDay(minDate)}
        maxDate={maxDate}
        invalid={beginState.error?.message != null}
        errorText={getTranslatedError(beginState.error?.message)}
      />
      <DateInput
        {...register(endField)}
        language={lang}
        id={endField}
        label={t("application:Page1.periodEndDate")}
        onChange={async (v) => {
          clearErrors([beginField, endField]);
          setValue(endField, v);
          await trigger([beginField, endField]);
        }}
        value={getValues(endField)}
        required
        minDate={startOfDay(minDate)}
        maxDate={maxDate}
        invalid={endState.error?.message != null}
        errorText={getTranslatedError(endState.error?.message)}
      />
    </>
  );
}

export function ApplicationSectionPage1(props: ApplicationSectionPage1Props): React.ReactElement {
  const { index } = props;

  const { t } = useTranslation();

  const form = useFormContext<ApplicationPage1FormValues>();
  const {
    watch,
    setValue,
    formState: { errors },
  } = form;

  const eventName = watch(`applicationSections.${index}.name`);
  watch(`applicationSections.${index}.appliedReservationsPerWeek`);
  const openByDefault = watch(`applicationSections`)?.length === 1;
  const isVisible = openByDefault || watch(`applicationSections.${index}.isAccordionOpen`);

  const hasErrors = errors.applicationSections?.[index] != null;

  const shouldRenderInner = isVisible || hasErrors;
  const onToggleAccordion = () => {
    const value = watch(`applicationSections.${index}.isAccordionOpen`);
    setValue(`applicationSections.${index}.isAccordionOpen`, !value, {
      shouldDirty: true,
      shouldTouch: true,
    });
  };

  return (
    <Accordion
      onToggle={onToggleAccordion}
      open={shouldRenderInner}
      heading={eventName || t("application:Page1.defaultSectionName")}
    >
      {/* Accordion keeps hidden content in the DOM. This content is slow, so render it only when open. */}
      {shouldRenderInner && <ApplicationSectionInner {...props} />}
    </Accordion>
  );
}

export const APPLICATION_ROUND_FRAGMENT = gql`
  fragment ApplicationRoundForApplication on ApplicationRoundNode {
    ...ApplicationReservationUnitList
    purposes {
      id
      pk
      nameFi
      nameEn
      nameSv
    }
    reservationPeriodBeginDate
    reservationPeriodEndDate
    applicationForm
  }
`;
