import React from "react";
import { useFieldArray, useFormContext } from "react-hook-form";
import { Button, ButtonSize, ButtonVariant, IconArrowRight, IconPlus } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { filterNonNullable } from "ui/src/modules/helpers";
import type { OptionsListT, OptionT } from "ui/src/modules/search";
import { ButtonContainer } from "ui/src/styled";
import type { ApplicationRoundForApplicationFragment } from "@gql/gql-types";
import { ApplicationSectionPage1 } from "@/components/application/funnel/ApplicationSectionPage1";
import { useReservationUnitList } from "@/hooks";
import type { ApplicationPage1FormValues } from "@/modules/schemas/application";
import type { SportsFormOptions } from "./ApplicationSectionPage1";
import { createDefaultPage1Section } from "./form";

type Page1Props = Readonly<{
  applicationRound: Readonly<ApplicationRoundForApplicationFragment>;
  isSaving: boolean;
  options: Readonly<OptionsListT>;
  priceOptionList: Readonly<OptionT[]>;
  sportsFormOptions: SportsFormOptions;
}>;

export function Page1({
  applicationRound,
  isSaving,
  options,
  priceOptionList,
  sportsFormOptions,
}: Page1Props): React.ReactElement | null {
  const { t } = useTranslation();

  // get the user selected defaults for reservationUnits field
  const { getReservationUnits } = useReservationUnitList(applicationRound);

  const form = useFormContext<ApplicationPage1FormValues>();
  const { control } = form;
  const { fields, append, remove } = useFieldArray({
    control,
    name: "applicationSections",
  });

  const handleDeleteEvent = (index: number) => {
    remove(index);
  };

  const handleAddNewApplicationEvent = () => {
    append(createDefaultPage1Section(getReservationUnits(), sportsFormOptions.defaultParticipantGender));
  };

  const submitDisabled = filterNonNullable(fields).length === 0;

  return (
    <>
      {fields.map((event, index) => (
        <ApplicationSectionPage1
          key={event.id}
          index={index}
          applicationRound={applicationRound}
          options={options}
          priceOptionList={priceOptionList}
          sportsFormOptions={sportsFormOptions}
          onDeleteEvent={() => handleDeleteEvent(index)}
        />
      ))}
      <ButtonContainer $justifyContent="space-between">
        <Button
          id="addApplicationEvent"
          variant={ButtonVariant.Secondary}
          iconStart={<IconPlus />}
          disabled={isSaving}
          onClick={handleAddNewApplicationEvent}
          size={ButtonSize.Small}
        >
          {t("application:Page1.createNew")}
        </Button>
        <Button
          id="button__application--next"
          iconEnd={<IconArrowRight />}
          size={ButtonSize.Small}
          disabled={submitDisabled || isSaving}
          type="submit"
        >
          {t("application:navigation.continue")}
        </Button>
      </ButtonContainer>
    </>
  );
}
