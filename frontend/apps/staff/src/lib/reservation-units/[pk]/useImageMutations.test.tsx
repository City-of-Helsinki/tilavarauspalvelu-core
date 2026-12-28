import React from "react";
import type { ReactNode } from "react";
import { MockedProvider } from "@apollo/client/testing";
import { renderHook } from "@testing-library/react";
import { GraphQLError } from "graphql";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { MockedResponse } from "@apollo/client/testing";
import { DeleteImageDocument, ReservationUnitImageType, UpdateImageDocument } from "@gql/gql-types";
import type { ImageFormType } from "@/schemas";
import { useImageMutations } from "./useImageMutations";

const mockErrorToast = vi.fn();
vi.mock("ui/src/components/toast", () => ({
  errorToast: (...args: unknown[]) => mockErrorToast(...args),
}));

function renderImageMutations(mocks: MockedResponse[]) {
  const wrapper = ({ children }: Readonly<{ children: ReactNode }>) => (
    <MockedProvider mocks={mocks}>{children}</MockedProvider>
  );
  return renderHook(() => useImageMutations(), { wrapper });
}

const deletedImage: ImageFormType = { pk: 3, deleted: true };
const retypedImage: ImageFormType = {
  pk: 4,
  imageType: ReservationUnitImageType.Main,
  originalImageType: ReservationUnitImageType.Other,
};

beforeEach(() => {
  mockErrorToast.mockReset();
});

describe("useImageMutations", () => {
  it("saves the image changes and shows no error", async () => {
    const view = renderImageMutations([
      {
        request: { query: DeleteImageDocument, variables: { pk: "3" } },
        result: { data: { deleteReservationUnitImage: { deleted: true } } },
      },
      {
        request: { query: UpdateImageDocument, variables: { pk: 4, imageType: ReservationUnitImageType.Main } },
        result: { data: { updateReservationUnitImage: { pk: 4 } } },
      },
    ]);
    const [reconcileImageChanges] = view.result.current;

    await expect(reconcileImageChanges(5, [deletedImage, retypedImage])).resolves.toBe(true);
    expect(mockErrorToast).not.toHaveBeenCalled();
  });

  it("shows the image save error when an image change fails", async () => {
    const view = renderImageMutations([
      {
        request: { query: DeleteImageDocument, variables: { pk: "3" } },
        result: { errors: [new GraphQLError("Error")] },
      },
    ]);
    const [reconcileImageChanges] = view.result.current;

    await expect(reconcileImageChanges(5, [deletedImage])).resolves.toBe(false);
    expect(mockErrorToast).toHaveBeenCalledWith({ text: "reservationUnitEditor:imageSaveFailed" });
  });
});
