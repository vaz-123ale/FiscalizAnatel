import pytest

from fiscalizanatel.observability.config import ObservabilitySettings
from fiscalizanatel.observability.experiments import ExperimentImpact, experiment_enabled


def test_experiments_are_off_by_default():
    settings = ObservabilitySettings()
    assert all(
        not experiment_enabled(source, settings)
        for source in ("stations", "peeringdb", "caida", "simet")
    )


def test_experiment_only_qualifies_when_it_proves_gain():
    assert not ExperimentImpact(source="peeringdb").eligible_for_prize
    assert ExperimentImpact(source="peeringdb", confirmed_identities=1).eligible_for_prize
    assert ExperimentImpact(source="simet", reduced_inconclusives=1).eligible_for_prize


def test_unknown_experiment_is_rejected():
    with pytest.raises(ValueError, match="desconhecida"):
        experiment_enabled("social-media", ObservabilitySettings())
