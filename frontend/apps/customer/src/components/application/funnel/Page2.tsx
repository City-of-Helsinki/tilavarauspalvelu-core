import React, { useState } from "react";
import { useFormContext } from "react-hook-form";
import { gql } from "@apollo/client";
import {
  Button,
  ButtonSize,
  ButtonVariant,
  IconArrowLeft,
  IconArrowRight,
  Notification,
  NotificationSize,
  TextArea,
} from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useRouter } from "next/router";
import { filterNonNullable, getLocalizationLang, getTranslation } from "ui/src/modules/helpers";
import { ButtonContainer } from "ui/src/styled";
import { ApplicationFormType } from "@gql/gql-types";
import type { ApplicationPage2FieldsFragment, TimeSelectorFragment } from "@gql/gql-types";
import { Accordion } from "@/components/Accordion";
import { TimeSelectorForm } from "@/components/application/funnel/TimeSelector";
import type { ApplicationPage2FormValues } from "@/modules/schemas/application";
import { getApplicationPath } from "@/modules/urls";
import { ApplicationSectionSummary } from "./ApplicationSectionSummary";
import { convertApplicationSectionPage1, getSectionsOpeningHours } from "./form";
import { TimesErrorSummary } from "./TimesErrorSummary";

const getSectionId = (index: number) => `timeSelector-${index}`;

type Page2Props = Readonly<{
  application: ApplicationPage2FieldsFragment;
  onNext: (applicationToSave: ApplicationPage2FormValues) => void;
}>;

export function Page2({ application, onNext }: Page2Props): React.ReactElement {
  const { t } = useTranslation();
  const router = useRouter();
  const { watch, handleSubmit, formState } = useFormContext<ApplicationPage2FormValues>();

  const applicationSectionList = filterNonNullable(watch("applicationSections"));

  const onBack = () => router.push(getApplicationPath(application.pk, "page1"));

  // A time can be applied for in a section when any of its reservation units is open then.
  const allSectionsOpeningHourList = getSectionsOpeningHours(application.applicationSections ?? []);

  const isSportsForm = application.applicationRound.applicationForm === ApplicationFormType.SportsForm;

  const { isSubmitting, isValid } = formState;
  const enableSubmit = !isSubmitting && isValid;

  // Kept here rather than in each accordion, so that the error summary can open the section it links to.
  const [openSectionIndexSet, setOpenSectionIndexSet] = useState<ReadonlySet<number>>(() => new Set([0]));
  const toggleSection = (index: number) =>
    setOpenSectionIndexSet((prev) => {
      const next = new Set(prev);
      if (!next.delete(index)) {
        next.add(index);
      }
      return next;
    });
  const showSection = (index: number) => {
    setOpenSectionIndexSet((prev) => new Set(prev).add(index));
    // The heading is shown whether the section is open or not, so it can take the focus right away.
    const heading = document.querySelector<HTMLButtonElement>(`#${getSectionId(index)} button`);
    heading?.scrollIntoView({ behavior: "smooth", block: "start" });
    heading?.focus({ preventScroll: true });
  };

  return (
    <form noValidate onSubmit={handleSubmit(onNext)}>
      <Notification label={t("application:Page2.info")} size={NotificationSize.Small} type="info">
        {t("application:Page2.info")}
      </Notification>
      {applicationSectionList.map((section, index) =>
        application?.applicationSections?.[index] != null ? (
          <ApplicationSectionTimePicker
            key={section.pk}
            index={index}
            section={application?.applicationSections[index]}
            allSectionsOpeningHours={allSectionsOpeningHourList}
            isSportsForm={isSportsForm}
            isOpen={openSectionIndexSet.has(index)}
            onToggle={() => toggleSection(index)}
          />
        ) : null
      )}
      <TimesErrorSummary
        allSectionsOpeningHours={allSectionsOpeningHourList}
        onShowSection={showSection}
        getSectionId={getSectionId}
      />
      <ButtonContainer>
        <Button
          variant={ButtonVariant.Secondary}
          size={ButtonSize.Small}
          onClick={onBack}
          iconStart={<IconArrowLeft />}
        >
          {t("common:prev")}
        </Button>
        <Button
          id="button__application--next"
          iconEnd={<IconArrowRight />}
          size={ButtonSize.Small}
          disabled={!enableSubmit}
          type="submit"
        >
          {t("application:navigation.continue")}
        </Button>
      </ButtonContainer>
    </form>
  );
}

function ApplicationSectionTimePicker({
  index: sectionIndex,
  section,
  allSectionsOpeningHours: allSectionsOpeningHourList,
  isSportsForm,
  isOpen,
  onToggle,
}: Readonly<{
  index: number;
  section: NonNullable<ApplicationPage2FieldsFragment["applicationSections"]>[0] | undefined;
  allSectionsOpeningHours: ReadonlyArray<ReadonlyArray<Readonly<TimeSelectorFragment>>>;
  isSportsForm: boolean;
  isOpen: boolean;
  onToggle: () => void;
}>): React.ReactElement {
  const { watch, register } = useFormContext<ApplicationPage2FormValues>();

  const { t, i18n } = useTranslation();
  const language = getLocalizationLang(i18n.language);

  const allOpeningHourList = section?.reservationUnitOptions.map((ruo) => ({
    pk: ruo.reservationUnit.pk ?? 0,
    openingHours: ruo.reservationUnit.applicationRoundTimeSlots,
  }));

  const selectedReservationUnitPk = watch(`applicationSections.${sectionIndex}.reservationUnitPk`);
  const reservationUnitOpeningHourList =
    allOpeningHourList?.find((n) => n.pk === selectedReservationUnitPk)?.openingHours ?? [];
  const sectionOpeningHourList = allSectionsOpeningHourList[sectionIndex] ?? [];

  const reservationUnitOptionList = filterNonNullable(section?.reservationUnitOptions)
    .map((n) => n.reservationUnit)
    .map((n) => ({
      value: n?.pk ?? 0,
      label: `${n.unit && getTranslation(n.unit, "name", language) + ": "}${getTranslation(n, "name", language)}`,
    }));

  const applicationSection = watch(`applicationSections.${sectionIndex}`);

  return (
    <Accordion
      open={isOpen}
      onToggle={onToggle}
      key={applicationSection.pk}
      id={getSectionId(sectionIndex)}
      heading={applicationSection.name}
      // The page subtitle above the sections is an h2.
      headingLevel={3}
    >
      {/* Show the page 1 answers so the user does not need to go back to check them */}
      {section != null && (
        <ApplicationSectionSummary
          applicationSection={convertApplicationSectionPage1(section)}
          name={section.name}
          headingLevel={4}
        />
      )}
      <TimeSelectorForm
        index={sectionIndex}
        reservationUnitOptions={reservationUnitOptionList}
        reservationUnitOpeningHours={reservationUnitOpeningHourList}
        sectionOpeningHours={sectionOpeningHourList}
        allSectionsOpeningHours={allSectionsOpeningHourList}
      />
      {isSportsForm && (
        <TextArea
          {...register(`applicationSections.${sectionIndex}.multipleReservationsPerDayWish`)}
          id={`applicationSections.${sectionIndex}.multipleReservationsPerDayWish`}
          label={t("application:Page2.multipleReservationsPerDayWish")}
          helperText={t("application:Page2.multipleReservationsPerDayWishHelper")}
        />
      )}
    </Accordion>
  );
}

export const APPLICATION_PAGE2_FIELDS_FRAGMENT = gql`
  fragment ApplicationPage2Fields on ApplicationNode {
    ...ApplicationForm
    applicationSections {
      id
      reservationUnitOptions {
        id
        reservationUnit {
          id
          pk
          nameFi
          nameEn
          nameSv
          unit {
            id
            nameFi
            nameEn
            nameSv
          }
          applicationRoundTimeSlots {
            ...TimeSelector
          }
        }
      }
    }
  }
`;
