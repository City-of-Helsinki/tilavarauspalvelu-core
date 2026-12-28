import React, { Fragment } from "react";
import { Controller, useFieldArray } from "react-hook-form";
import type { UseFormReturn } from "react-hook-form";
import { Button, ButtonVariant, Checkbox, IconMinus, IconPlus } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { logError } from "@ui/modules/errors";
import { IconButton } from "ui/src/components";
import { TimeInput } from "ui/src/components/form/TimeInput";
import { breakpoints, WEEKDAYS_SORTED } from "ui/src/modules/const";
import { fontBold } from "ui/src/styled";
import { Accordion } from "@/components/Accordion";
import { getTranslatedError } from "@/modules/helpers";
import type { ReservationUnitEditFormValues } from "@/schemas";

/*
 * The labels, inputs and error messages of the time inputs are items of this grid (display: contents).
 * So the inputs, the day label and the controls line up in the same grid row.
 * Each time input has its own grid areas: l = label, i = input, e = error, then the slot (0 or 1)
 * and b = begin or e = end. For example "i1e" is the input of the end time of the second slot.
 */
const SeasonRowWrapper = styled.div`
  display: grid;
  gap: 0;

  /* mobile layout is row heavy */
  grid-template-areas:
    "day day"
    "l0b l0e"
    "i0b i0e"
    "e0b e0e"
    "l1b l1e"
    "i1b i1e"
    "e1b e1e"
    "c0 c1";
  grid-template-columns: repeat(2, auto);

  /* difference between xl and l is huge, but l is not enough here
   * container query or responsive grid would fix the responsiveness */
  @media (min-width: ${breakpoints.xl}) {
    /* three rows: label + input + error */
    grid-template:
      ".   l0b l0e .   l1b l1e .        .       " auto
      "day i0b i0e and i1b i1e c0  c1      " auto
      ".   e0b e0e .   e1b e1e .        .       " 1fr
      / 11ch min-content min-content min-content min-content min-content max-content max-content;
  }
`;

type TimeSlotProps = { $slot: number; $side: "b" | "e" };

const StyledTimeInput = styled(TimeInput)<TimeSlotProps>`
  && {
    display: contents;

    /* the space between the begin and end inputs, and on xl around each slot */
    --margin-left: 0px;
    --margin-right: ${({ $side }) => ($side === "b" ? "var(--spacing-2-xs)" : "0px")};
    @media (min-width: ${breakpoints.xl}) {
      --margin-left: ${({ $side }) => ($side === "b" ? "var(--spacing-m)" : "0px")};
      --margin-right: ${({ $side }) => ($side === "b" ? "var(--spacing-2-xs)" : "var(--spacing-m)")};
    }
  }

  && > * {
    margin-left: var(--margin-left);
    margin-right: var(--margin-right);
  }

  & > label {
    grid-area: ${({ $slot, $side }) => `l${$slot}${$side}`};
  }

  /* "&&" beats the TimeInput styles. A percentage width keeps the column as narrow as the min-width. */
  && > input {
    grid-area: ${({ $slot, $side }) => `i${$slot}${$side}`};
    width: calc(100% - var(--margin-left) - var(--margin-right));

    /* increase min-width for error message */
    min-width: 11ch;
  }

  & > :nth-child(3) {
    grid-area: ${({ $slot, $side }) => `e${$slot}${$side}`};
  }

  /* the space before the second slot on mobile */
  ${({ $slot }) => ($slot === 1 ? "& > label { margin-top: var(--spacing-s); }" : "")}

  @media (min-width: ${breakpoints.xl}) {
    & > label {
      margin-top: 0;
    }
  }
`;

const AndSpan = styled.span`
  grid-area: and;
  align-self: center;
  display: none;
  @media (min-width: ${breakpoints.xl}) {
    display: inline-block;
  }
`;

const DayLabel = styled.span`
  ${fontBold}
  grid-area: day;
  align-self: center;
  font-size: var(--fontsize-body-xl);
  margin-bottom: var(--spacing-xs);
  @media (min-width: ${breakpoints.xl}) {
    margin-bottom: 0;
  }
`;

// The checkbox and the button are items of the row grid, in the areas c0 and c1.
const Controls = styled.div`
  display: contents;

  & > * {
    align-self: center;
    margin-top: var(--spacing-s);
    margin-bottom: var(--spacing-s);
    padding-bottom: 0.25rem;
  }

  & > :first-child {
    grid-area: c0;
    margin-right: var(--spacing-m);
  }

  & > :last-child {
    grid-area: c1;
  }

  @media (min-width: ${breakpoints.xl}) {
    & > * {
      margin-top: 0;
      margin-bottom: 0;
    }
  }

  /* hack to get the IconButton to bottom align */

  & > button > div {
    margin: 0;
    padding: 0;

    > div {
      margin: 0;
      padding: 0;
    }
  }
`;

function SeasonRow({
  form,
  index,
}: Readonly<{
  form: UseFormReturn<ReservationUnitEditFormValues>;
  index: number;
}>): React.ReactElement {
  const { t } = useTranslation();
  const { control, trigger, watch, formState } = form;
  const { errors } = formState;
  const {
    fields: reservableTimes,
    append,
    remove,
  } = useFieldArray({
    control,
    name: `seasons.${index}.reservableTimes`,
  });
  const day = watch(`seasons.${index}`);

  const handleAddTime = () => {
    append({
      begin: "",
      end: "",
    });
  };

  const handleRemoveTime = () => {
    // Remove always deletes the last item
    remove(reservableTimes.length - 1);
  };

  const isClosed = watch(`seasons.${index}.closed`);

  return (
    <SeasonRowWrapper>
      <DayLabel>{t(`translation:dayLong.${day.weekday}`)}</DayLabel>
      {reservableTimes.map((time, i) => {
        if (time.begin == null || time.end == null) {
          return null;
        }
        return (
          <Fragment key={time.id}>
            {i > 0 && <AndSpan>{t("common:and")}</AndSpan>}
            <Controller
              control={control}
              name={`seasons.${index}.reservableTimes.${i}.begin`}
              render={({ field: { onBlur, ...field } }) => (
                <StyledTimeInput
                  $slot={i}
                  $side="b"
                  {...field}
                  onBlur={async () => {
                    onBlur();
                    await trigger();
                  }}
                  disabled={isClosed}
                  label={t("reservationUnitEditor:label.openingTime")}
                  error={getTranslatedError(t, errors.seasons?.[index]?.reservableTimes?.[i]?.begin?.message)}
                />
              )}
            />
            <Controller
              control={control}
              name={`seasons.${index}.reservableTimes.${i}.end`}
              render={({ field: { onBlur, ...field } }) => (
                <StyledTimeInput
                  $slot={i}
                  $side="e"
                  {...field}
                  onBlur={async () => {
                    onBlur();
                    await trigger();
                  }}
                  disabled={isClosed}
                  label={t("reservationUnitEditor:label.closingTime")}
                  error={getTranslatedError(t, errors.seasons?.[index]?.reservableTimes?.[i]?.end?.message)}
                />
              )}
            />
          </Fragment>
        );
      })}

      <Controls>
        <Controller
          control={control}
          name={`seasons.${index}.closed`}
          render={({ field: { value, onChange, onBlur } }) => (
            <Checkbox
              id={`seasons.${index}.closed`}
              label={t("reservationUnitEditor:closed")}
              checked={value}
              onChange={async (e) => {
                onChange(e.target.checked);
                // need to trigger validation manually because this affects the whole day row
                await trigger();
              }}
              onBlur={onBlur}
            />
          )}
        />
        {reservableTimes.length < 2 ? (
          <IconButton
            onClick={handleAddTime}
            disabled={isClosed}
            label={t("reservationUnitEditor:addSeasonalTime")}
            icon={<IconPlus />}
          />
        ) : (
          <IconButton
            onClick={handleRemoveTime}
            disabled={isClosed}
            label={t("reservationUnitEditor:removeSeasonalTime")}
            icon={<IconMinus />}
          />
        )}
      </Controls>
    </SeasonRowWrapper>
  );
}

const SeasonalInnerWrapper = styled.div`
  display: flex;
  flex-direction: column;
  gap: var(--spacing-m);
  @media (min-width: ${breakpoints.xl}) {
    gap: var(--spacing-2-xl);
  }
`;

export function SeasonalSection({
  form,
}: Readonly<{ form: UseFormReturn<ReservationUnitEditFormValues> }>): React.ReactElement {
  const { t } = useTranslation();
  const {
    control,
    formState: { errors },
  } = form;
  const { fields: days, replace } = useFieldArray({ control, name: "seasons" });

  if (days.length !== 7) {
    logError("Seasons should always have 7 days");
  }

  const handleClear = () => {
    // Generate 7 empty days and replace the current seasons
    const val = WEEKDAYS_SORTED.map((weekday) => ({
      pk: 0,
      weekday: weekday,
      closed: false,
      reservableTimes: [{ begin: "", end: "" }],
    }));

    replace(val);
  };

  return (
    <Accordion forceOpen={errors.seasons != null} heading={t("reservationUnitEditor:seasonalTimesTitle")}>
      <SeasonalInnerWrapper>
        <p>{t("reservationUnitEditor:seasonalTimesDescription")}</p>

        {days.map((day, index) => (
          <SeasonRow key={day.id} form={form} index={index} />
        ))}

        <div>
          <Button variant={ButtonVariant.Secondary} onClick={handleClear}>
            {t("reservationUnitEditor:clearSeasonalTimes")}
          </Button>
        </div>
      </SeasonalInnerWrapper>
    </Accordion>
  );
}
