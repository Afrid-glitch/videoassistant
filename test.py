from utils.audio_processor import process_input
from core.transcriber import transcribe_all
from dotenv import load_dotenv
import os 

load_dotenv()

source = "https://youtube.com/shorts/LtNZC4Z6HA8"

chunks = process_input(source)

print(transcribe_all(chunks))