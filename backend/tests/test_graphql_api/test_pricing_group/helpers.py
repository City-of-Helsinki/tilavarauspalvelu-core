from functools import partial

from graphene_django_extensions.testing import build_mutation, build_query

pricing_group_query = partial(build_query, "pricingGroup")

UPDATE_COMPONENTS_MUTATION = build_mutation("updatePricingGroupComponents", "PricingGroupComponentsUpdateMutation")
CREATE_MUTATION = build_mutation("createPricingGroup", "PricingGroupCreateMutation")
UPDATE_MUTATION = build_mutation("updatePricingGroup", "PricingGroupUpdateMutation")
pricing_groups_query = partial(build_query, "pricingGroups", connection=True)
