"""
This file contains utility functions that makes API calls to extract
entities to user responses and verifies whether a provided address
is a valid U.S. mailing address.
"""
from dotenv import load_dotenv
import json
from mistralai import Mistral
import os
import requests


def validate_name(name: str) -> bool:
    """This function checks for whether the caller has provided their
    first and last names."""
    return bool(name and len(name.strip().split()) >= 2)


def verify_address(street: str, city: str, state: str, zipcode: str=None):
    """Verify a US address using Smarty API."""
    load_dotenv("development.env")
    AUTH_ID = os.getenv("SMARTY_AUTH_ID")
    AUTH_TOKEN = os.getenv("SMARTY_AUTH_TOKEN")
    
    url = f'https://us-street.api.smarty.com/street-address'
    params = {
        "auth-id": AUTH_ID,
        "auth-token": AUTH_TOKEN,
        "street": street,
        "city": city,
        "state": state,
        "zipcode": zipcode,
    }

    response = requests.get(url, params=params)

    if response.status_code != 200:
        raise Exception(f"Error from API: {response.status_code}, {response.text}")
    
    data = response.json()
    if not data:
        return {"valid": False, "reason": "Address not found"}
    
    candidate = data[0]  # best match
    return {
        "valid": True,
        "delivery_line_1": candidate["delivery_line_1"],
        "last_line": candidate["last_line"],
        # "components": candidate.get("components", {}),
    }


def extract_entity(raw_text: str, entity_type: str):
    """
    Given raw user input, extracts the given entity type from the input.
    """
    load_dotenv("development.env")
    api_key = os.environ["MISTRAL_API_KEY"]
    model = "mistral-small-latest"

    prompt = f"""
        You are an information extractor.
        The user said: "{raw_text}".
        Extract the {entity_type} and return it in JSON format exactly like this:

        {{
            "{entity_type}": "...",
        }}

        Convert spelled-out numbers and ordinals into digits.
        If the entity type is a date, return it in the form of "July 01, 2001".
        If it doesn't seem like a valid {entity_type}, return empty string.
        Respond with a JSON object.
    """

    client = Mistral(api_key=api_key)
    messages = [
        {
            "role": "user",
            "content": prompt,
        }
    ]
    chat_response = client.chat.complete(
        model = model,
        messages = messages,
        response_format = {
            "type": "json_object",
        }
    )

    try:
        data = json.loads(chat_response.choices[0].message.content)
        entity = data.get(f'{entity_type}')
    except json.JSONDecodeError:
        entity = None
    
    return entity


def extract_binary(raw_text: str, entity_type: str):
    """
    Given raw user input, extracts a binary answer (yes/no).
    """
    load_dotenv("development.env")
    api_key = os.environ["MISTRAL_API_KEY"]
    model = "mistral-small-latest"

    prompt = f"""
        You are an information extractor.
        The user said: "{raw_text}".
        Extract whether they answered "Yes" or "No" and return it in JSON format exactly like this:

        {{
            "{entity_type}": "Yes",
        }}

        If it doesn't seem like a valid Yes/No answer, return empty string.
        Respond with a JSON object.
    """

    client = Mistral(api_key=api_key)
    messages = [
        {
            "role": "user",
            "content": prompt,
        }
    ]
    chat_response = client.chat.complete(
        model = model,
        messages = messages,
        response_format = {
            "type": "json_object",
        }
    )

    try:
        data = json.loads(chat_response.choices[0].message.content)
        entity = data.get(f'{entity_type}')
    except json.JSONDecodeError:
        entity = None
    
    return entity


def extract_physician(raw_text: str, entity_type: str="doctor"):
    """
    Given raw user input, extracts the physician mentioned.
    """
    load_dotenv("development.env")
    api_key = os.environ["MISTRAL_API_KEY"]
    model = "mistral-small-latest"

    prompt = f"""
        You are a doctor-name extractor.
        The user said: "{raw_text}".
        Extract the last name of the doctor they mentioned and return it in JSON format exactly like this:

        {{
            "{entity_type}": "Gordon",
        }}

        Leave out honorifics like "Doctor." If no doctor was mentioned, return "None.
        Respond with a JSON object.
    """

    client = Mistral(api_key=api_key)
    messages = [
        {
            "role": "user",
            "content": prompt,
        }
    ]
    chat_response = client.chat.complete(
        model = model,
        messages = messages,
        response_format = {
            "type": "json_object",
        }
    )

    try:
        data = json.loads(chat_response.choices[0].message.content)
        entity = data.get(f'{entity_type}')
    except json.JSONDecodeError:
        entity = None
    
    return entity