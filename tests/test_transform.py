import pandas as pd
import pytest

from transform import validate_data, transform_data


@pytest.fixture
def sample_data():
    return pd.DataFrame({
        "LicenceNumber": [
            "OH001", "OH001", "OH002", "PH003", "OH004"
        ],
        "LicenceType": ["Standard National"] * 5,
        "LicenceStatus": [
            "lsts_valid",
            "lsts_valid",
            "lsts_valid",
            "lsts_valid",
            "lsts_suspended"
        ],
        "NumberOfVehiclesAuthorised": [15, 15, 10, 30, 8],
        "VehiclesSpecified": [10, 10, 5, 20, 6]
    })


def test_valid_data(sample_data):
    validate_data(sample_data)


def test_empty_dataset(sample_data):
    with pytest.raises(RuntimeError, match="empty"):
        validate_data(sample_data.iloc[:0])


def test_missing_column(sample_data):
    data = sample_data.drop(columns=["LicenceNumber"])

    with pytest.raises(RuntimeError, match="Missing required columns"):
        validate_data(data)


def test_missing_required_value(sample_data):
    sample_data.loc[0, "LicenceNumber"] = None

    with pytest.raises(RuntimeError, match="Missing values"):
        validate_data(sample_data)


def test_negative_vehicle_count(sample_data):
    sample_data.loc[0, "VehiclesSpecified"] = -5

    with pytest.raises(RuntimeError, match="Invalid vehicle counts"):
        validate_data(sample_data)


def test_conflicting_vehicle_counts(sample_data):
    sample_data.loc[0, "VehiclesSpecified"] = 12

    with pytest.raises(RuntimeError, match="Conflicting"):
        validate_data(sample_data)


def test_deduplicate_licences(sample_data):
    validate_data(sample_data)

    licences = transform_data(sample_data)

    assert len(licences) == 4
    assert licences["LicenceNumber"].is_unique


def test_valid_goods_vehicle_total(sample_data):
    validate_data(sample_data)

    licences = transform_data(sample_data)

    valid_goods = licences[
        licences["IsGoodsLicence"]
        & (licences["LicenceStatus"] == "lsts_valid")
    ]

    assert len(valid_goods) == 2
    assert valid_goods["VehiclesSpecified"].sum() == 15