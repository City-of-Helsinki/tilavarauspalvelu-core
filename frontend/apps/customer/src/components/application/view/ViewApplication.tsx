import React from "react";
import { gql } from "@apollo/client";
import { useTranslation } from "next-i18next/pages";
import { ApplicationFormType, ApplicationStatusChoice } from "@gql/gql-types";
import type { ApplicationViewFragment } from "@gql/gql-types";
import { ApplicationSection, ApplicationSectionHeader, StyledNotification } from "@/styled/application";
import { ApplicantInfoPreview } from "./ApplicantInfoPreview";
import { ApplicationSectionList } from "./ApplicationSectionList";

type ViewApplicationProps = Readonly<{
  application: ApplicationViewFragment;
  children: React.ReactElement;
}>;

export function ViewApplication({ application, children }: ViewApplicationProps): React.ReactElement {
  const { t } = useTranslation();
  const shouldShowNotification = application.status !== ApplicationStatusChoice.ResultsSent;
  const isSportsForm = application.applicationRound.applicationForm === ApplicationFormType.SportsForm;
  return (
    <>
      <div>
        <ApplicationSection>
          <ApplicationSectionHeader>{t("application:preview.basicInfoSubHeading")}</ApplicationSectionHeader>
          <ApplicantInfoPreview application={application} isSportsForm={isSportsForm} />
        </ApplicationSection>
        <ApplicationSectionList application={application} />
      </div>
      {children}
      {shouldShowNotification && (
        <div>
          {/* Wrap the notification in a div, since HDS-notification has <section> as the root element and we need section:last-of-type to hit the last ApplicationSection */}
          <StyledNotification label={t("application:preview.notification.processing")}>
            {t("application:preview.notification.body")}
          </StyledNotification>
        </div>
      )}
    </>
  );
}

export const APPLICATION_VIEW_FRAGMENT = gql`
  fragment ApplicationView on ApplicationNode {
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
        }
      }
    }
    applicationRound {
      id
      sentAt
      status
      termsOfUse {
        id
        ...TermsOfUseFields
      }
    }
  }
`;
