import React from "react";
import { useForm, useWatch } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { Button, ButtonVariant, IconCross, LoadingSpinner } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import styled from "styled-components";
import { ButtonLikeLink } from "ui/src/components/ButtonLikeLink";
import { ControlledSelect } from "ui/src/components/form";
import { Sanitize } from "ui/src/components/Sanitize";
import { TermsBox } from "ui/src/components/TermsBox";
import { breakpoints } from "ui/src/modules/const";
import { AutoGrid, ButtonContainer, Flex, fontMedium } from "ui/src/styled";
import { ReservationCancelReasonChoice } from "@gql/gql-types";
import { CancelFormSchema } from "@/modules/schemas/cancellation";
import type { CancelFormValues } from "@/modules/schemas/cancellation";
import { AccordionWithState } from "./Accordion";

const Actions = styled(ButtonContainer).attrs({
  $justifyContent: "space-between",
})`
  grid-column: 1 / -1;
`;

const Form = styled.form`
  label {
    ${fontMedium};
  }
`;

const FormWrapper = styled(Flex)`
  @media (min-width: ${breakpoints.m}) {
    grid-row: 2 / -1;
    grid-column: 1;
  }
`;

export function CancellationForm(
  props: Readonly<{
    onNext: (values: CancelFormValues) => void;
    cancellationTerms: string | null;
    backLink: string;
    isLoading?: boolean;
    isDisabled?: boolean;
  }>
): React.ReactElement {
  const { onNext, isLoading, isDisabled, cancellationTerms, backLink } = props;
  const { t } = useTranslation();

  const reasonList = Object.values(ReservationCancelReasonChoice)
    .map((r) => ({
      label: t(`reservation:cancel.reasons.${r}`),
      value: r,
    }))
    .filter(
      (r) => r.value !== ReservationCancelReasonChoice.NotPaid && r.value !== ReservationCancelReasonChoice.NotConfirmed
    );

  const form = useForm<CancelFormValues>({
    resolver: zodResolver(CancelFormSchema),
  });
  const {
    handleSubmit,
    control,
    formState: { errors },
  } = form;
  const userReason = useWatch({ control, name: "reason" });

  return (
    <FormWrapper>
      {cancellationTerms != null && (
        <AccordionWithState heading={t("reservationUnit:cancellationTerms")} hasNoBottomMargin>
          <TermsBox body={<Sanitize html={cancellationTerms} />} />
        </AccordionWithState>
      )}
      <Form onSubmit={handleSubmit(onNext)}>
        <AutoGrid>
          <ControlledSelect
            id="reservation-cancel__reason"
            name="reason"
            control={control}
            label={t("reservation:cancel.reason")}
            options={reasonList}
            required
            disabled={isDisabled}
            error={
              errors.reason?.message != null
                ? t(errors.reason.message, { fieldName: t("reservation:cancel.reason") })
                : undefined
            }
          />
          <Actions>
            <ButtonLikeLink data-testid="reservation-cancel__button--back" href={backLink} size="large">
              <IconCross aria-hidden="true" />
              {t("common:stop")}
            </ButtonLikeLink>
            <Button
              type="submit"
              variant={isLoading ? ButtonVariant.Clear : ButtonVariant.Primary}
              iconStart={isLoading ? <LoadingSpinner small /> : undefined}
              disabled={isDisabled || isLoading || !userReason}
              data-testid="reservation-cancel__button--cancel"
            >
              {t("reservation:cancel.reservation")}
            </Button>
          </Actions>
        </AutoGrid>
      </Form>
    </FormWrapper>
  );
}
