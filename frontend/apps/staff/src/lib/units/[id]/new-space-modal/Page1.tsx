import React from "react";
import { Controller } from "react-hook-form";
import type { UseFormReturn } from "react-hook-form";
import { gql } from "@apollo/client";
import { Button, ButtonVariant, Dialog, IconArrowRight } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { H4 } from "ui/src/styled";
import type { NewSpacePage1FieldsFragment } from "@gql/gql-types";
import type { SpaceUpdateForm } from "@/schemas";
import { DialogActionsButtons } from "@/styled";
import { ParentSelector } from "../ParentSelector";
import { StyledTag } from "./modules/newSpaceModal";

type Page1Props = Readonly<{
  unit: NewSpacePage1FieldsFragment;
  closeModal: () => void;
  hasFixedParent: boolean;
  form: UseFormReturn<SpaceUpdateForm>;
  onNextPage: () => void;
  children: React.ReactNode;
}>;
export function Page1({
  unit,
  closeModal,
  hasFixedParent,
  form,
  onNextPage,
  children,
}: Page1Props): React.ReactElement {
  const { t } = useTranslation();
  const { control } = form;

  const modalTitle = t(
    hasFixedParent ? "spaces:SpaceModal.page1.subSpaceModalTitle" : "spaces:SpaceModal.page1.modalTitle"
  );
  const modalContent = t("spaces:SpaceModal.page1.info");
  return (
    <>
      <Dialog.Header title={modalTitle} id="modal-header" />
      <Dialog.Content>
        <StyledTag>{`${t("spaces:SpaceModal.phase")} 1/2`}</StyledTag>
        <p className="text-body" id="custom-dialog-content">
          {modalContent}
        </p>
        {children}
        {!hasFixedParent ? <H4>{t("spaces:SpaceModal.page1.title")}</H4> : null}
        {!hasFixedParent ? (
          <Controller
            control={control}
            name="parent"
            render={({ field: { onChange, value } }) => (
              <ParentSelector
                label={t("spaces:SpaceModal.page1.parentLabel")}
                unitPk={unit?.pk ?? 0}
                value={value}
                onChange={(parent) => onChange(parent)}
              />
            )}
          />
        ) : null}
      </Dialog.Content>
      <DialogActionsButtons>
        <Button onClick={closeModal} variant={ButtonVariant.Secondary}>
          {t("common:cancel")}
        </Button>
        <Button variant={ButtonVariant.Supplementary} iconEnd={<IconArrowRight />} onClick={onNextPage}>
          {t("common:next")}
        </Button>
      </DialogActionsButtons>
    </>
  );
}

export const NEW_SPACE_PAGE_1_FRAGMENT = gql`
  fragment NewSpacePage1Fields on UnitNode {
    id
    pk
  }
`;
