import React, { useEffect } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { gql } from "@apollo/client";
import { zodResolver } from "@hookform/resolvers/zod";
import { Button, ButtonVariant, LoadingSpinner } from "hds-react";
import { useTranslation } from "next-i18next/pages";
import { useRouter } from "next/router";
import styled from "styled-components";
import { errorToast, successToast } from "ui/src/components/toast";
import { useDisplayError } from "ui/src/hooks";
import { createNodeId } from "ui/src/modules/helpers";
import { ButtonContainer, CenterSpinner, H2, H3 } from "ui/src/styled";
import { useUpdateSpaceMutation, useSpaceQuery } from "@gql/gql-types";
import type { SpaceUpdateMutationInput } from "@gql/gql-types";
import { FormErrorSummary } from "@/components/FormErrorSummary";
import { LinkPrevious } from "@/components/LinkPrevious";
import { getUnitUrl } from "@/modules/urls";
import { SpaceUpdateSchema } from "@/schemas";
import type { SpaceUpdateForm } from "@/schemas";
import { ParentSelector, SpaceForm } from "@lib/units/[id]";
import { SpaceHead } from "./SpaceHead";
import { SpaceHierarchy } from "./SpaceHierarchy";

const Form = styled.form`
  display: flex;
  gap: var(--spacing-m);
  flex-direction: column;
  max-width: var(--prose-width);
`;

type SpaceEditorProps = Readonly<{
  space: number;
  unit: number;
}>;

export function SpaceEditor({ space, unit }: SpaceEditorProps): React.ReactElement {
  const router = useRouter();
  const { t } = useTranslation();
  const [mutation, { loading: isMutationLoading }] = useUpdateSpaceMutation();
  const displayError = useDisplayError();

  const {
    data,
    refetch,
    loading: isQueryLoading,
    error,
  } = useSpaceQuery({
    variables: { id: createNodeId("SpaceNode", space) },
  });

  useEffect(() => {
    if (error == null) return;
    errorToast({ text: t("errors:errorFetchingData") });
  }, [error, t]);

  const form = useForm<SpaceUpdateForm>({
    resolver: zodResolver(SpaceUpdateSchema),
    mode: "onChange",
  });
  const { control, handleSubmit, reset, formState } = form;
  const { errors, isDirty } = formState;

  const maxPersons = useWatch({ control, name: "maxPersons" });
  const surfaceArea = useWatch({ control, name: "surfaceArea" });

  useEffect(() => {
    if (data?.space != null) {
      const { space: s } = data;
      reset({
        nameFi: s.nameFi ?? "",
        nameSv: s.nameSv ?? "",
        nameEn: s.nameEn ?? "",
        surfaceArea: s.surfaceArea ?? undefined,
        maxPersons: s.maxPersons ?? undefined,
        unit,
        pk: s.pk ?? 0,
        parent: s.parent?.pk ?? null,
        code: s.code,
      });
    }
  }, [data, reset, unit]);

  const isLoading = isQueryLoading;

  if (isLoading) {
    return <CenterSpinner />;
  }

  const updateSpace = (input: SpaceUpdateMutationInput) => mutation({ variables: { input } });
  const onSubmit = async (values: SpaceUpdateForm) => {
    try {
      const { parent, surfaceArea, pk, ...rest } = values;
      if (pk == null || pk === 0) {
        throw new Error("Space pk is not defined");
      }
      await updateSpace({
        ...rest,
        pk,
        parent: parent != null && parent > 0 ? parent : null,
        surfaceArea: Math.ceil(surfaceArea ?? 0),
      });
      successToast({
        text: t("spaces:SpaceEditor.spaceUpdatedNotification"),
      });
      await refetch();
      await router.replace(getUnitUrl(unit, "spaces-resources"));
    } catch (err) {
      displayError(err);
    }
  };

  return (
    <>
      <LinkPrevious route={getUnitUrl(unit, "spaces-resources")} />
      <SpaceHead
        title={data?.space?.parent?.nameFi || t("spaces:noParent")}
        space={data?.space}
        maxPersons={maxPersons}
        surfaceArea={surfaceArea}
      />
      <H2 $hasNoMargin>{t("spaces:SpaceEditor.details")}</H2>
      <Form noValidate onSubmit={handleSubmit(onSubmit)}>
        <FormErrorSummary errors={errors} />
        <section>
          <H3>{t("spaces:SpaceEditor.hierarchy")}</H3>
          <SpaceHierarchy space={data?.space} />
          <Controller
            control={control}
            name="parent"
            render={({ field: { onChange, value } }) => (
              <ParentSelector
                helperText={t("spaces:SpaceModal.page1.parentHelperText")}
                label={t("spaces:SpaceModal.page1.parentLabel")}
                onChange={(parentPk) => onChange(parentPk)}
                value={value}
                placeholder={t("spaces:SpaceModal.page1.parentPlaceholder")}
                unitPk={unit}
                selfPk={space}
              />
            )}
          />
        </section>
        <section>
          <H3>{t("spaces:SpaceEditor.other")}</H3>
          <SpaceForm form={form} />
        </section>
        <ButtonContainer>
          <Button
            variant={ButtonVariant.Secondary}
            onClick={() => router.replace(getUnitUrl(unit, "spaces-resources"))}
            disabled={isMutationLoading}
          >
            {t("common:cancel")}
          </Button>
          <Button
            variant={isMutationLoading ? ButtonVariant.Clear : ButtonVariant.Primary}
            iconStart={isMutationLoading ? <LoadingSpinner small /> : undefined}
            disabled={!isDirty || isMutationLoading}
            type="submit"
          >
            {t("common:save")}
          </Button>
        </ButtonContainer>
      </Form>
    </>
  );
}

export const UPDATE_SPACE = gql`
  mutation UpdateSpace($input: SpaceUpdateMutationInput!) {
    updateSpace(input: $input) {
      pk
    }
  }
`;

export const SPACE_QUERY = gql`
  query Space($id: ID!) {
    space(id: $id) {
      ...SpaceHeadFields
      ...SpaceHierarchyFields
      id
      pk
      nameFi
      nameSv
      nameEn
      code
      surfaceArea
      maxPersons
      unit {
        id
        ...UnitSubpageHead
        descriptionFi
        spaces {
          id
          pk
          nameFi
        }
      }
      parent {
        id
        pk
        nameFi
        parent {
          id
          nameFi
          parent {
            id
            nameFi
          }
        }
      }
    }
  }
`;
