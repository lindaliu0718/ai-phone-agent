"""This file contain pytests to verify that utility functions produce expected outputs."""
import utils


"""
The pytests below tests whether the utility functions that make Mistral AI API calls
correctly extracts entities.
"""
def test_extract_entity_date_simple():
    result = utils.extract_entity("My birthday is July 1st, 2001.", "date of birth")
    assert result in ("July 1, 2001", "July 01, 2001")


def test_extract_entity_date_complex():
    result = utils.extract_entity("My birthday is October twenty fifth, nineteen ninety six.", "date of birth")
    assert result == "October 25, 1996"


def test_extract_entity_number():
    result = utils.extract_entity("My insurance policy number is one two oh oh three.", "number")
    assert result == "12003"


def test_extract_entity_format_address():
    result = utils.extract_entity("Sixty five hundred saint stephen's drive.", "street address")
    assert result == "6500 Saint Stephen's Drive"


def test_extract_binary_positive():
    result = utils.extract_binary("I have a referral to a physician.", "has referral")
    assert result == "Yes"


def test_extract_binary_negative():
    result = utils.extract_binary("I do not have a referral to a physician.", "has referral")
    assert result == "No"


def test_extract_physician_none():
    result = utils.extract_physician("None", "appointment doctor.")
    assert result == "None"


def test_extract_physician_last_name():
    result = utils.extract_physician("I want an appointment with Dr. Smith.", "appointment doctor")
    assert result == "Smith"


def test_extract_physician_full_name():
    result = utils.extract_physician("I want an appointment with Dr. Anna Smith.", "appointment doctor")
    assert result == "Smith"


"""
The pytests below tests the address extraction-to-verification pipeline.
"""
def test_address_end_to_end_invalid():
    street_address = utils.extract_entity("sixty four west twenty fifth street.", "street address")
    city = utils.extract_entity("I live in New York.", "city")
    state = utils.extract_entity("I live in New York.", "state")
    zipcode = utils.extract_entity("one oh oh oh one.", "zipcode")

    verif_result = utils.verify_address(street_address, city, state, zipcode)
    assert not verif_result["valid"]


def test_address_end_to_end_valid():
    street_address = utils.extract_entity("sixty five hundred saint stephens drive.", "street address")
    city = utils.extract_entity("I live in Austin, Texas.", "city")
    state = utils.extract_entity("I live in Austin, Texas.", "state")
    zipcode = utils.extract_entity("seven eight seven four six.", "zipcode")

    verif_result = utils.verify_address(street_address, city, state, zipcode)
    assert verif_result["valid"]