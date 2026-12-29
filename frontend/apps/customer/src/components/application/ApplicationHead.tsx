import { ApplicationStatusLabel } from "ui/src/components/statuses";
import { Flex, H1 } from "ui/src/styled";
import type { ApplicationStatusChoice, Maybe } from "@gql/gql-types";

export function ApplicationHead({
  status,
  title,
}: Readonly<{
  status: Maybe<ApplicationStatusChoice> | undefined;
  title: string;
}>): React.ReactElement {
  return (
    <Flex $direction="row" $alignItems="flex-start" $justifyContent="space-between" $wrap="wrap">
      <H1 $hasNoMargin>{title}</H1>
      <ApplicationStatusLabel status={status} user="customer" />
    </Flex>
  );
}
