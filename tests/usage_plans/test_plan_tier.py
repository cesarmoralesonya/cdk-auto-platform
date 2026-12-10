import pytest

from cdk_auto_platform.models.auth import PlanTier, QuotaPeriod

COMPLETE = dict(name="gold", rate_limit=50, burst_limit=100, quota_limit=100000, quota_period=QuotaPeriod.MONTH)


# Requirement: A plan needs its numbers
@pytest.mark.parametrize("missing", ["name", "rate_limit", "burst_limit", "quota_limit", "quota_period"])
def test_a_tier_built_without_one_of_its_numbers_raises_and_names_the_argument(missing):
    args = {k: v for k, v in COMPLETE.items() if k != missing}
    with pytest.raises(ValueError, match=missing):
        PlanTier(**args)


def test_a_complete_tier_is_built_and_keeps_its_numbers():
    tier = PlanTier(**COMPLETE)
    assert (tier.rate_limit, tier.burst_limit, tier.quota_limit, tier.quota_period) == (50, 100, 100000, QuotaPeriod.MONTH)


@pytest.mark.parametrize("argument", ["rate_limit", "burst_limit", "quota_limit"])
@pytest.mark.parametrize("bad", [0, -1, 1.5, "10", True, None])
def test_a_number_that_is_not_a_positive_integer_raises(argument, bad):
    with pytest.raises(ValueError, match=argument):
        PlanTier(**{**COMPLETE, argument: bad})


def test_the_period_is_a_known_period_and_text_is_accepted_when_it_names_one():
    assert PlanTier(**{**COMPLETE, "quota_period": "DAY"}).quota_period is QuotaPeriod.DAY
    with pytest.raises(ValueError, match="quota_period"):
        PlanTier(**{**COMPLETE, "quota_period": "YEAR"})


@pytest.mark.parametrize("name", ["", " ", "a b", "x/y", "a" * 65, "-lead", 7, None])
def test_a_name_that_cannot_be_a_construct_id_raises(name):
    with pytest.raises(ValueError, match="name"):
        PlanTier(**{**COMPLETE, "name": name})


def test_a_tier_has_no_field_for_a_key_value():
    assert not any("key" in field for field in PlanTier.__dataclass_fields__)
