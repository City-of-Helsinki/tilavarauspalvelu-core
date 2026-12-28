import React, { useEffect, useState } from "react";
import { useForm, useFormContext, useWatch } from "react-hook-form";
import { Button, ButtonSize, ButtonVariant } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import type { TFunction } from "next-i18next/pages";
import { visuallyHidden } from "@ui/components/CalendarGrid/styles";
import {
  primaryFill,
  primaryIndicator,
  secondaryFill,
  secondaryIndicator,
} from "@ui/components/WeeklyPatternCalendar/styles";
import { convertWeekday } from "@ui/modules/conversion";
import { Flex, fontBold, H5, truncatedText } from "@ui/styled";
import { ControlledSelect } from "ui/src/components/form";
import { breakpoints, WEEKDAYS_SORTED } from "ui/src/modules/const";
import type { ReservableTimeSlots } from "ui/src/modules/suitableTimes";
import { priorityKey, toAvailability } from "ui/src/modules/suitableTimes";
import { formatClock, formatClockRange } from "ui/src/modules/time-helpers";
import type { Weekday } from "@gql/gql-types";
import type { ApplicationPage2FormValues, SuitableTimeRangeFormValues } from "@/modules/schemas/application";
import {
  addTimeRange,
  findOutsideListed,
  findTooShortListed,
  listEndOptions,
  listOpenWeekdays,
  listStartOptions,
  listTimeRanges,
  removeTimeRange,
} from "./timeSelectorModule";

const StyledFieldset = styled.fieldset`
  min-inline-size: 0; /* fieldsets default to min-content, which would overflow the grid column */
  margin: 0;
  padding: var(--spacing-s) 0;
  border: none;
`;

const FormControls = styled.div`
  display: flex;
  width: 100%;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: var(--spacing-3-xs);
  > button {
    margin-top: var(--spacing-s);
  }
`;

const Fields = styled.div`
  display: flex;
  margin-right: var(--spacing-xs);
  flex-wrap: wrap;
  align-items: flex-end;
  gap: var(--spacing-3-xs);
`;

const TimeList = styled.ul<{ $columnCount: number }>`
  display: grid;
  gap: var(--spacing-3-xs);
  margin: var(--spacing-xs) 0 0;
  padding: 0;
  list-style: none;
  grid-template-columns: 1fr;
  grid-auto-flow: column;
  @media (min-width: ${breakpoints.s}) {
    grid-template-columns: repeat(${({ $columnCount }) => $columnCount}, minmax(var(--spacing-2-xl), auto));
  }
`;

const EmptyList = styled.div`
  margin-top: var(--spacing-m);
`;

const TimeListItem = styled.li<{ $priority?: "primary" | "secondary"; $weekday?: number }>`
  position: relative;
  display: flex;
  flex-flow: row;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  width: stretch;
  gap: var(--spacing-3-xs);
  font-size: var(--fontsize-body-m);
  line-height: var(--lineheight-m);
  padding: var(--spacing-3-xs) 0 var(--spacing-3-xs) var(--spacing-m);
  border-radius: var(--spacing-3-xs);
  grid-column: 1;
  ${({ $priority }) => $priority === "primary" && primaryFill}
  ${({ $priority }) => $priority === "primary" && primaryIndicator}
  ${({ $priority }) => $priority === "secondary" && secondaryFill}
  ${({ $priority }) => $priority === "secondary" && secondaryIndicator}
  ${({ $priority }) => $priority === "secondary" && "border: 1px solid var(--color-black-50);"}
  /* A too short time, drawn as in the calendar: primary in solid error red with white text, secondary in light error
     red with an error red outline and black text. */
  &[data-invalid] {
    background: ${({ $priority }) => ($priority === "secondary" ? "var(--color-error-light)" : "var(--color-error)")};
    color: ${({ $priority }) => ($priority === "secondary" ? "var(--color-black)" : "var(--color-white)")};
    ${({ $priority }) => $priority === "secondary" && "box-shadow: inset 0 0 0 1px var(--color-error);"}
  }
  @media (min-width: ${breakpoints.s}) {
    grid-column: ${({ $weekday }) => $weekday};
  }
`;

const Ellipsis = styled.span`
  display: inline-block;
  width: 100%;
  max-width: 100%;
  ${truncatedText}
  @media (min-width: ${breakpoints.s}) {
    max-width: calc(100% - var(--spacing-s));
  }
`;

const RemoveButton = styled.button`
  position: absolute;
  top: 0;
  right: var(--spacing-3-xs);
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 0;
  line-height: var(--lineheight-s);
  padding: 0 0 var(--spacing-4-xs);
  --min-size: calc(var(--spacing-s) + var(--spacing-3-xs));
  font-size: var(--fontsize-heading-s);
  font-family: var(--font-bold), sans-serif;
  background-color: transparent;
  border: 0;
  color: inherit;
  transition:
    scale 0.2s ease-in-out,
    background-color 0.2s ease-in-out;
  ${fontBold}
  &:hover {
    color: inherit;
    scale: 1.5;
    background-color: transparent;
  }
`;

const HiddenText = styled.span`
  ${visuallyHidden}
`;

const Status = styled.output`
  ${visuallyHidden}
`;

/** A time as the list (and the calendar's error message) names it, e.g. "Tuesday 14:00–15:00". */
export function describeTime(
  t: TFunction,
  day: Weekday,
  begin: number,
  end: number,
  variant?: "short" | "long"
): string {
  const dayName = t(`common:weekday${variant === "short" ? "Short" : "Long"}Enum.${day}`);
  return `${dayName} ${formatClockRange(begin, end)}`;
}

/** Why a listed time can't be applied for, or null when it can. */
function describeProblem(
  t: TFunction,
  { isOutside, isTooShort }: Readonly<{ isOutside: boolean; isTooShort: boolean }>
): string | null {
  // Outside the opening hours is the more basic problem: such a time can't be applied for at all, whatever its length.
  if (isOutside) {
    return t("application:TimeSelector.form.outsideOpeningHours");
  }
  if (isTooShort) {
    return t("application:TimeSelector.form.tooShort");
  }
  return null;
}

function toClockOption(minutes: number): { value: number; label: string } {
  return { value: minutes, label: formatClock(minutes) };
}

type TimePickerValues = { weekday: Weekday | null; from: number | null; to: number | null };

// An hour, the length a new time gets by default, when the opening hours allow it.
const DEFAULT_LENGTH_MINUTES = 60;

/**
 * The picked time, moved onto the opening hours: a closed day becomes the first open day, a start that day doesn't
 * open becomes its first open start, and an end the start can't reach becomes an hour after the start (or as far as
 * the opening hours reach). Picks that are still open are kept.
 */
function toOpenPick(openingHourList: ReservableTimeSlots, { weekday, from, to }: TimePickerValues): TimePickerValues {
  const openWeekdayList = listOpenWeekdays(openingHourList);
  const day = weekday != null && openWeekdayList.includes(weekday) ? weekday : (openWeekdayList[0] ?? null);
  if (day == null) {
    return { weekday: null, from: null, to: null };
  }
  const startList = listStartOptions(openingHourList, day);
  const start = from != null && startList.includes(from) ? from : (startList[0] ?? null);
  if (start == null) {
    return { weekday: day, from: null, to: null };
  }
  const endList = listEndOptions(openingHourList, day, start);
  const preferredEnd = start + DEFAULT_LENGTH_MINUTES;
  const fallbackEnd = endList.includes(preferredEnd) ? preferredEnd : (endList.at(-1) ?? null);
  const end = to != null && endList.includes(to) ? to : fallbackEnd;
  return { weekday: day, from: start, to: end };
}

type SuitableTimeRangeFormProps = Readonly<{
  id: string;
  index: number;
  openingHours: ReservableTimeSlots;
}>;

/** The same task as the calendar, done with form fields. It is an equal alternative to the calendar. */
export function SuitableTimeRangeForm({
  id,
  index,
  openingHours: openingHourList,
}: SuitableTimeRangeFormProps): React.ReactElement {
  const { t } = useTranslation();
  const { control, getValues, setValue } = useFormContext<ApplicationPage2FormValues>();

  // The pickers only build the next time to add, so they keep their own form, apart from the application's.
  const picker = useForm<TimePickerValues>({
    defaultValues: toOpenPick(openingHourList, { weekday: null, from: null, to: null }),
  });
  const { control: pickerControl } = picker;
  const weekday = useWatch({ control: pickerControl, name: "weekday" });
  const from = useWatch({ control: pickerControl, name: "from" });
  const to = useWatch({ control: pickerControl, name: "to" });
  // After a pick, or when the opening hours change, move the picks that are no longer open onto the open times.
  const syncPicker = () => {
    const next = toOpenPick(openingHourList, picker.getValues());
    picker.setValue("weekday", next.weekday);
    picker.setValue("from", next.from);
    picker.setValue("to", next.to);
  };
  // The parent builds the opening hours anew on each render, so compare them by content, not by reference.
  const openingHoursKey = JSON.stringify(toAvailability(openingHourList));
  // eslint-disable-next-line react-hooks/exhaustive-deps -- runs only when the opening hours change, not on each pick
  useEffect(syncPicker, [openingHoursKey]);

  // Every day is listed, so that none seems to be missing, but the days without open times can't be picked.
  const openWeekdayList = listOpenWeekdays(openingHourList);
  const dayOptionList = WEEKDAYS_SORTED.map((day) => ({
    value: day,
    label: t(`common:weekdayLongEnum.${day}`),
    disabled: !openWeekdayList.includes(day),
  }));
  const fromOptionList =
    weekday == null ? [] : listStartOptions(openingHourList, weekday).map((minutes) => toClockOption(minutes));
  const toOptionList =
    weekday == null || from == null
      ? []
      : listEndOptions(openingHourList, weekday, from).map((minutes) => toClockOption(minutes));

  const [status, setStatus] = useState("");

  const fieldName = `applicationSections.${index}.suitableTimeRanges` as const;
  const timeRangeList = useWatch({ control, name: fieldName });
  const priority = useWatch({ control, name: `applicationSections.${index}.priority` });
  const listed = listTimeRanges(timeRangeList);
  const minDuration = useWatch({ control, name: `applicationSections.${index}.minDuration` });
  // Unique weekdays in the listed user selections, used to place the times in columns in the list.
  const selectedWeekdayList = [...new Set(listed.map(({ weekday }) => convertWeekday(weekday)))];

  const isOutsideList = findOutsideListed(listed, openingHourList);
  const isTooShortList = findTooShortListed(listed, minDuration);

  const getTimeRangeContent = (day: Weekday, begin: number, end: number, variant?: "short" | "long") => {
    const timeString = describeTime(t, day, begin, end, variant);
    const [weekDay, timeRange] = timeString.split(" ");
    return (
      <>
        <Ellipsis aria-hidden>{weekDay}</Ellipsis>
        <span aria-hidden>{timeRange}</span>
      </>
    );
  };

  const save = (next: SuitableTimeRangeFormValues[]) => {
    setValue(fieldName, next, { shouldDirty: true, shouldValidate: true, shouldTouch: true });
  };

  const handleAdd = () => {
    if (weekday == null || from == null || to == null) {
      return;
    }
    const next = addTimeRange(
      getValues(fieldName),
      { weekday, beginMinutes: from, endMinutes: to, priority },
      openingHourList
    );
    if (!next) {
      return;
    }
    save(next);
    setStatus(`${t("application:TimeSelector.announcements.painted")}: ${describeTime(t, weekday, from, to)}`);
  };

  const handleRemove = (position: number) => {
    const removed = listed[position];
    if (!removed) {
      return;
    }
    save(removeTimeRange(getValues(fieldName), position));
    setStatus(
      `${t("application:TimeSelector.announcements.erased")}: ${describeTime(t, removed.weekday, removed.beginMinutes, removed.endMinutes)}`
    );
  };

  return (
    <StyledFieldset id={id} data-testid={`time-selector__form-${index}`}>
      <FormControls>
        <ControlledSelect
          id={`${id}-day`}
          name="weekday"
          control={picker.control}
          label={t("application:TimeSelector.form.day")}
          options={dayOptionList}
          disabled={openWeekdayList.length === 0}
          afterChange={syncPicker}
        />
        <Fields>
          <ControlledSelect
            id={`${id}-from`}
            name="from"
            control={picker.control}
            label={t("application:TimeSelector.form.from")}
            options={fromOptionList}
            afterChange={syncPicker}
          />
          <ControlledSelect
            id={`${id}-to`}
            name="to"
            control={picker.control}
            label={t("application:TimeSelector.form.to")}
            options={toOptionList}
          />
        </Fields>
        <Button
          type="button"
          size={ButtonSize.Medium}
          variant={ButtonVariant.Secondary}
          onClick={handleAdd}
          disabled={weekday == null || from == null || to == null}
        >
          {t("application:TimeSelector.form.add")}
        </Button>
      </FormControls>
      <Flex $gap="3-xs" $direction="column">
        {listed.length === 0 ? (
          <EmptyList>{t("application:TimeSelector.form.empty")}</EmptyList>
        ) : (
          <>
            <H5 as="h4" id={`${id}-list-label`}>
              {t("application:TimeSelector.form.listLabel")}
            </H5>
            <TimeList aria-labelledby={`${id}-list-label`} $columnCount={selectedWeekdayList.length}>
              {listed.map(({ weekday: day, beginMinutes, endMinutes, data }, position) => {
                const priority = priorityKey(data.priority);
                const priorityLabel = t(`application:TimeSelector.form.priority.${priority}`);
                const problem = describeProblem(t, {
                  isOutside: isOutsideList[position] ?? false,
                  isTooShort: isTooShortList[position] ?? false,
                });
                const time = describeTime(t, day, beginMinutes, endMinutes);
                return (
                  <TimeListItem
                    key={`${day}-${beginMinutes}`}
                    $priority={priority}
                    $weekday={selectedWeekdayList.indexOf(convertWeekday(day)) + 1}
                    data-invalid={problem ? "" : undefined}
                  >
                    {getTimeRangeContent(day, beginMinutes, endMinutes, listed.length > 5 ? "short" : undefined)}
                    {/* The visible text can use a short weekday name, and the fill and the triangle show the
                        priority and the problem only to the eye. Screen readers get all of it from this text. */}
                    <HiddenText>
                      {time}, {priorityLabel}
                      {problem && `, ${problem}`}
                    </HiddenText>
                    <RemoveButton
                      onClick={() => handleRemove(position)}
                      aria-label={t("application:TimeSelector.form.removeTime", {
                        time: `${time}, ${priorityLabel}`,
                      })}
                    >
                      ×
                    </RemoveButton>
                  </TimeListItem>
                );
              })}
            </TimeList>
          </>
        )}
      </Flex>
      <Status aria-live="polite">{status}</Status>
    </StyledFieldset>
  );
}
