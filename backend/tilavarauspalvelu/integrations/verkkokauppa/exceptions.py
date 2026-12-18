class VerkkokauppaError(Exception):
    def __init__(self, *args: object, response_text: str | None = None) -> None:
        self.response_text = response_text
        super().__init__(*args)


class VerkkokauppaConfigurationError(VerkkokauppaError):
    def __init__(self) -> None:
        super().__init__(
            "One or more Verkkokauppa setting is missing. Check environment variables with VERKKOKAUPPA_* prefix"
        )


class UnsupportedMetaKeyError(VerkkokauppaError):
    pass
