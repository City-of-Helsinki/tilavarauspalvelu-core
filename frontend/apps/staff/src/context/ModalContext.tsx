import React, { createContext, useContext, useMemo, useState } from "react";

type ModalContextProps = {
  modalContent: { content: React.ReactElement | null };
  setModalContent: (content: React.ReactElement | null) => void;
  isOpen: boolean;
};

const ModalContext = createContext<ModalContextProps>({
  modalContent: { content: null },
  setModalContent: () => undefined,
  isOpen: false,
});

export const useModal = (): ModalContextProps => useContext(ModalContext);

type ModalContextProviderProps = Readonly<{
  children: React.ReactNode;
}>;

export const ModalContextProvider: React.FC<ModalContextProviderProps> = ({ children }: ModalContextProviderProps) => {
  const [modalContent, setModalContent] = useState<{
    content: React.ReactElement | null;
  }>({ content: null });

  const toggleModal = (content: React.ReactElement | null): void => {
    setModalContent({ content });
  };

  const modalContextValues = useMemo(
    () => ({
      modalContent,
      setModalContent: toggleModal,
      isOpen: modalContent != null,
    }),
    [modalContent]
  );

  return <ModalContext.Provider value={modalContextValues}>{children}</ModalContext.Provider>;
};
