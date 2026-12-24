from graphene_django_extensions.testing import build_mutation

CREATE_MUTATION = build_mutation("createPriceOption", "PriceOptionCreateMutation")
UPDATE_MUTATION = build_mutation("updatePriceOption", "PriceOptionUpdateMutation")
