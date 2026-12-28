import React from "react";
import { gql } from "@apollo/client";
import { Flex, H2 } from "ui/src/styled";
import type { ApplicationsGroupFragment } from "@gql/gql-types";
import { ApplicationCard } from "./ApplicationCard";

type ApplicationsGroupProps = Readonly<{
  name: string;
  applications: ApplicationsGroupFragment[];
  onCancelled: () => Promise<void>;
}>;

export function ApplicationsGroup({
  name,
  applications: applicationList,
  onCancelled,
}: ApplicationsGroupProps): React.ReactElement | null {
  if (applicationList.length === 0) {
    return null;
  }
  applicationList.sort((a, b) => {
    return new Date(a.sentAt ?? 0).getTime() - new Date(b.sentAt ?? 0).getTime();
  });

  return (
    <Flex data-testid="applications__group--wrapper">
      <H2 $marginTop="l" $marginBottom="none">
        {name}
      </H2>
      {applicationList.map((application) => (
        <ApplicationCard key={application.pk} application={application} onCancelled={onCancelled} />
      ))}
    </Flex>
  );
}

export const APPLICATIONS_GROUP_FRAGMENT = gql`
  fragment ApplicationsGroup on ApplicationNode {
    ...ApplicationCard
    sentAt
  }
`;
