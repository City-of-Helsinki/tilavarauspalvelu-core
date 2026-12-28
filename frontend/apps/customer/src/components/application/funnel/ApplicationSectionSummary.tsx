import React from "react";
import { IconCalendar, IconClock, IconGroup } from "hds-react";
import { Trans, useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { formatDuration } from "ui/src/modules/date-utils";
import { Flex, H4 } from "ui/src/styled";
import { IconWithText } from "@/components/IconWithText";
import type { ApplicationSectionPage1FormValues } from "@/modules/schemas/application";

const Message = styled.p`
  margin: 0;
`;

const Box = styled(Flex).attrs({
  $gap: "xs",
})`
  border: 2px solid var(--color-black);
  padding: var(--spacing-l) var(--spacing-m);
`;

type ApplicationSectionSummaryProps = Readonly<{
  applicationSection: SectionFormValues | undefined;
  name: string;
  /** The level of the title. It is one level below the heading of the part that shows the summary. */
  headingLevel?: 3 | 4;
}>;
type SectionFormValues = Pick<
  ApplicationSectionPage1FormValues,
  "begin" | "end" | "appliedReservationsPerWeek" | "minDuration" | "maxDuration" | "numPersons"
>;

export function ApplicationSectionSummary({
  applicationSection,
  name,
  headingLevel = 3,
}: ApplicationSectionSummaryProps): React.ReactElement | null {
  const { t } = useTranslation();

  if (!applicationSection) {
    return null;
  }

  const { begin, end, appliedReservationsPerWeek, minDuration, maxDuration, numPersons } = applicationSection;

  if (!begin || !end || !minDuration || !maxDuration) {
    return null;
  }

  const weeklyDuration = formatDuration(
    t,
    { seconds: (appliedReservationsPerWeek ?? 1) * minDuration },
    { abbreviated: false }
  );

  const iconList = [
    {
      icon: <IconGroup style={{ flexShrink: 0 }} />,
      text: t("applicationSectionSummary:numPersons", {
        count: numPersons ?? 0,
      }),
    },
    {
      icon: <IconClock style={{ flexShrink: 0 }} />,
      text: t(`applicationSectionSummary:${minDuration === maxDuration ? "minDuration" : "durations"}`, {
        minDuration: formatDuration(t, { seconds: minDuration }, { abbreviated: false }),
        maxDuration: formatDuration(t, { seconds: maxDuration }, { abbreviated: false }),
      }),
    },
    {
      icon: <IconCalendar style={{ flexShrink: 0 }} />,
      text: t("applicationSectionSummary:eventsPerWeek", {
        count: appliedReservationsPerWeek ?? 1,
      }),
    },
  ];

  return (
    <>
      <H4 as={`h${headingLevel}`}>{t("applicationSectionSummary:title")}</H4>
      <Box>
        <Message>
          <Trans
            i18nKey="applicationSectionSummary:message"
            defaults="Olet tekemässä varausta {{ name }} kaudeksi <bold>{{startDate}}–{{endDate}}</bold>."
            values={{ name, startDate: begin, endDate: end }}
            components={{ bold: <strong /> }}
          />
        </Message>
        <Message>
          <Trans
            i18nKey="applicationSectionSummary:weeklyDurationSummary"
            defaults="Varausten yhteenlaskettu kesto on vähintään <bold>{{duration}} viikossa</bold>."
            values={{ duration: weeklyDuration }}
            components={{ bold: <strong /> }}
          />
        </Message>
        {iconList.map(({ icon, text }) => (
          <IconWithText key={text} icon={icon} text={text} />
        ))}
      </Box>
    </>
  );
}
