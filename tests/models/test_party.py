from docuflow.models.party import Party


def test_party_with_all_fields():
    party = Party(
        name="TechVision",
        address="Mumbai, India",
        tax_id="GST123456",
        email="info@techvision.com",
        phone="+911234567890",
    )

    assert party.name == "TechVision"
    assert party.address == "Mumbai, India"
    assert party.tax_id == "GST123456"
    assert party.email == "info@techvision.com"
    assert party.phone == "+911234567890"


def test_party_with_missing_fields():
    party = Party(name="TechVision")

    assert party.name == "TechVision"
    assert party.address is None
    assert party.tax_id is None
    assert party.email is None
    assert party.phone is None


def test_party_with_no_information():
    party = Party()

    assert party.name is None
