import asyncio
from dotenv import load_dotenv
import json
import time
from livekit import agents
from livekit.agents import AgentSession, Agent, JobContext, RoomInputOptions, UserInputTranscribedEvent
from livekit.plugins import cartesia, deepgram, noise_cancellation, silero

from send_email import send_email, DEFAULT_RECIPIENT_EMAILS
from utils import extract_entity, extract_binary, extract_physician, verify_address

"""
This is the main script for Harriet AI agent, which takes patient calls, schedule an appointment
for them, and send a confirmation email.

To build the agent, we use LiveKit API, combined with Cartesia for synthetic speech and
Deepgram for text-to-speech. We hardcode everything the agent says instead of using an
LLM to allow more predictability and control. We also use manual turn control and a hardcoded
approach to receive inputs of user speech.
"""

patient_info = {}
transcript_buffer = []  # Store multiple transcripts
transcript_event = asyncio.Event()  # notifier
last_transcript_time = None


class Assistant(Agent):
    def __init__(self):
        super().__init__(instructions="You are a helpful voice AI assistant.")


async def wait_for_transcripts(max_transcripts=3, timeout_seconds=2):
    """
    Wait for either max_transcripts to be received or timeout_seconds to pass
    since the last transcript was received.
    """
    global transcript_buffer, transcript_event, last_transcript_time
    
    transcript_buffer.clear()
    transcript_event.clear()
    await transcript_event.wait()
    transcript_event.clear()
    
    while len(transcript_buffer) < max_transcripts:
        try:
            await asyncio.wait_for(transcript_event.wait(), timeout=timeout_seconds)
            transcript_event.clear()
        except asyncio.TimeoutError:
            break
    
    last_transcript_time = None
    
    combined_transcript = " ".join(transcript_buffer)
    return combined_transcript.strip()


async def ask_for_info(session: AgentSession, prompt: str, info: str, extraction_func=None) -> str:
    """
    Prompts the user for their info, waits for valid input (multiple transcripts or timeout), 
    and stores it in the patient_info dictionary.
    """
    global transcript_buffer, last_transcript_time

    while True:
        await session.say(prompt, allow_interruptions=False)

        session.clear_user_turn()
        session.input.set_audio_enabled(True)
        session.commit_user_turn()  # start processing turn

        combined_transcript = await wait_for_transcripts()
        session.input.set_audio_enabled(False)

        if combined_transcript:
            if extraction_func:
                response = extraction_func(combined_transcript, info)
                if response: # tests whether the response is valid
                    patient_info[info] = response
                    break
            else:
                patient_info[info] = combined_transcript.strip('.')
                break

        await session.say(f"Sorry, I didn't catch a full {info}. Let's try again.", allow_interruptions=False)


async def ask_for_address(session: AgentSession) -> str:
    """
    Prompts the user for their address information, waits for valid input, and stores it in the
    patient_info dictionary.
    """
    global transcript_buffer, last_transcript_time

    addr_attributes = ["street address", "city", "state", "zipcode"]
    recordedInfo = dict()

    await session.say("Now, I'm going to ask for your U.S. address information. I will prompt you to say your street address, city, state, and zipcode one-by-one.", allow_interruptions=False)

    # Keep prompting the user until we have gathered full address info and 
    # confirmed that it is a valid mailing address
    while True:

        for info in addr_attributes:

            while True:
                await session.say(f'Please tell me your {info}.', allow_interruptions=False)

                session.clear_user_turn()
                session.input.set_audio_enabled(True)
                session.commit_user_turn()  # start processing turn

                combined_transcript = await wait_for_transcripts()
                session.input.set_audio_enabled(False)

                if combined_transcript:
                    extracted_addr = extract_entity(combined_transcript, info)
                    if extracted_addr:
                        recordedInfo[info] = extracted_addr
                        break

                await session.say(f"Sorry, I didn't catch a full {info}. Let's try again.", allow_interruptions=False)
        
        # Use hepler to call Smarty API to test if the address provided is valid
        verif_json = verify_address(recordedInfo["street address"], recordedInfo["city"], recordedInfo["state"], recordedInfo["zipcode"])
        if verif_json["valid"]:
            patient_info['address'] = verif_json['delivery_line_1'] + ', ' + verif_json['last_line']
            break

        else: 
            await session.say(f"Sorry, the address you provided is not a valid U.S. mailing address. Let's try again.", allow_interruptions=False)


async def entrypoint(ctx: JobContext):
    """
    The main infrastructure for the LiveKit agent. Calls other helper functions to
    gather needed information from the user.
    """
    global transcript_buffer, transcript_event, patient_info, last_transcript_time

    session = AgentSession(
        stt=deepgram.STT(model="nova-3", language="en"),
        tts=cartesia.TTS(model="sonic-2", voice="f786b574-daa5-4673-aa0c-cbe3e8534c02"),
        vad=silero.VAD.load(),
        # We use manual turn detection and hardcoded responses to allow more control
        # of what the agent says.
        turn_detection="manual",
    )

    @session.on("user_input_transcribed")
    def on_user_input_transcribed(event: UserInputTranscribedEvent):
        """
        This function is triggered every time the user speech is transcribed.
        It appends the latest transcript onto a buffer.
        """
        global transcript_buffer, transcript_event, last_transcript_time
        if event.is_final:
            transcript_text = event.transcript.strip('.')
            if transcript_text:
                transcript_buffer.append(transcript_text.strip())
                last_transcript_time = time.time()
                transcript_event.set()  # notify the waiting function

    await session.start(
        room=ctx.room,
        agent=Assistant(),
        room_input_options=RoomInputOptions(
            noise_cancellation=noise_cancellation.BVC(),
        ),
    )

    await session.say(
        "Hello. Thank you for calling Harriet Health. I am the Harriet AI agent, and I will help you make an appointment.", 
        allow_interruptions=False
    )

    # Ask for the patient's first and last name
    await ask_for_info(session, "Please tell me your first and last name.", "name", extraction_func=extract_entity)

    # Ask for the patient's date-of-birth
    await ask_for_info(session, 
                       "Now, please tell me your date-of-birth. Please say it in the form of month, date, year. For example, you can say: July 1st, 1980.", "date of birth", 
                       extraction_func=extract_entity)
    
    # Ask for the patient's insurance information
    await session.say(
        f"Thank you for your help. I just need some more pieces of information to get you started, starting with your insurance information.", 
        allow_interruptions=False
    )

    await ask_for_info(session, "Could I please have your insurance payer name?", "insurance payer name", 
                       extraction_func=extract_entity)
    
    await ask_for_info(session, "Could I please have your insurance ID number?", "insurance id", 
                       extraction_func=extract_entity)
    
    # Ask for the patient's referral information
    await ask_for_info(session, "Do you have a referral to a physician?", "has referral", 
                       extraction_func=extract_binary)
    
    if "has referral" in patient_info and patient_info["has referral"].lower() == "yes":
        await ask_for_info(session, "Which physician were you referred to?", "referral physician", 
                       extraction_func=extract_physician)
        
    await session.say(
        "Got it.", 
        allow_interruptions=False
    )
    
    # Ask for medical reason
    await ask_for_info(session, "What is the reason you are calling today?", "medical reason", 
                       extraction_func=extract_entity)

    # Ask for the patient's address
    await ask_for_address(session)
    
    # Ask for phone number
    await ask_for_info(session, "What is the best phone number to reach you?", "phone number", 
                       extraction_func=extract_entity)
    
    # provide available times
    await session.say(
        "Thank you for your patience.", 
        allow_interruptions=False
    )

    await ask_for_info(session, """Here are three available providers and times based on your medical needs.
                       Doctor Anna Smith is available on Monday, September 8 at 2 p.m., 
                       Doctor Ben Gordon is available on Tuesday, September 9 at 10 a.m., 
                       and Doctor Mary Cooper is available on Thursday, September 11 at 4 p.m..
                       Which provider would you like to see?
                       Please say Doctor Smith, Doctor Gordon, Doctor Cooper, or none.""", "appointment doctor",
                       extraction_func=extract_physician)

    if "appointment doctor" in patient_info and patient_info["appointment doctor"].lower() in ("smith", "gordon", "cooper"):
        await session.say(
            "We will send an appointment confirmation to you via email. We look forward to seeing you soon. You may hang up now.", 
        allow_interruptions=False
        )
        # send confirmation email
        doc = patient_info["appointment doctor"].lower()
        if doc == "smith":
            doc_full_name = "Anna Smith"
            appt_time = "Monday, September 8 at 2 p.m."
        elif doc == "gordon":
            doc_full_name = "Ben Gordon"
            appt_time = "Tuesday, September 9 at 10 a.m."
        else:
            doc_full_name = "Mary Cooper"
            appt_time = "Thursday, September 11 at 4 p.m."

        # # Uncomment the line below to test the email sending functionality
        # send_email(doc_full_name, appt_time, recipient_emails=['lindaliu0718@yahoo.com'])
        send_email(doc_full_name, appt_time, recipient_emails=DEFAULT_RECIPIENT_EMAILS)
    else:
        await session.say(
            "Thank you so much for calling today, and have a great day. You may hang up now.", 
            allow_interruptions=False
        )

    # # Uncomment the lines below to debug in console
    # print("Collected patient info:", patient_info)

    # with open("patient_info.json", "w") as f:
    #     json.dump(patient_info, f, indent=4)

    ctx.shutdown(reason="Session ended")


if __name__ == "__main__":
    load_dotenv("development.env")
    agents.cli.run_app(agents.WorkerOptions(entrypoint_fnc=entrypoint))