# VOICE_CONTROLLED_ASSISTAND_FOR_EXCHANGE_RATE
A voice-controlled assistant that fetches current exchange rates (based on Russian Ruble) and speaks them out loud.

This is a documentation of my code: 
(for future understanding) 

# 1. Initialisation and Setup

# 1.1 implementation of all nessasay libraries 

# 1.2 define configurations 
- MODEL_PATH = path for vosk model 
- SAMPLE_RATE = 16000 Hz
- CURRENCY_API_URL = API for rubel exchange rate
- CURRENCIES = dictionary for russian-englisch translation 
- WAKE_PATTERNS = regex for WAKE phrase
- COMMANDS = regex pattern for commands 

# 2. Define Classes 

# 2.1 CommandResult (@dataclass)
saves: handled (bool), response (str), should_exit (bool), command_type (str)

# 2.2 Speaker Klasse (TTS)
# 2.2.1 __init__()
- set speaking speed on (175) and volume (1.0)
# 2.2.2 _init_engine()
- choses driver based on the operating system:
  Windows → sapi5
  Mac → nsss
  Linux → espeak
- sets speed & volume
# 2.2.3 say(text)
- gives text in the console 
- initializing engine
- says text
- stops engine 

# 2.3 Listener Class (STT - Speech To Text)
# 2.3.1 __init__(model_path, sample_rate)
- Creates queue for audio data
- Loads Vosk model
- Initializes KaldiRecognizer

# 2.3.2 _callback(indata, frames, time_info, status)
- Gets called when audio input is received
- Adds audio data to queue

# 2.3.3 listen_text(timeout_s=8.0)
- Starts microphone stream
- Collects audio data from queue
- Returns recognized text (or None on timeout)

# 2.4 CurrencyHandler Class

# 2.4.1 __init__()
- rates_cache = None

# 2.4.2 fetch_rates()
- API call to jsdelivr
- Stores response in rates_cache
- Returns Dict or None

# 2.4.3 get_rate(currency)
- Gets rate for specific currency
- Uses cache or fetches new data

# 2.4.4 save_rates_to_file()
- Creates file: exchange_rates_YYYYMMDD_HHMMSS.txt
- Writes all rates with names
- Returns True/False

# 2.4.5 get_random_currency()
- Filters available currencies
- Selects random one
- Returns (currency, rate) or (None, None)

# 2.4.6 format_rate_message(currency, rate)
- Formats rate message for TTS
- Small rates: 4 decimal places
- Large rates: 2 decimal places

# 2.5 CurrencyAssistant Class

# 2.5.1 __init__()
- Creates Speaker, Listener, CurrencyHandler
- awake = False (starts in sleeping mode)

# 2.5.2 is_wake_phrase(text)
- Checks text against WAKE_PATTERNS
- Returns True/False

# 2.5.3 route_command(text)
- Main logic for command processing
- Priority: exit → help → currency commands → unknown
- Calls appropriate CurrencyHandler methods
- Returns CommandResult


# 3. PROGRAM FLOW (run() method)

# 3.1 START
1. Shows welcome message in console
2. Speaker says: "Hello! I'm a currency assistant..."
3. Begins main loop

# 3.2 SLEEP MODE (awake = false)
4. Listener waits 20 seconds for speech
5. If no input → back to step 4
6. If input received:
   - Shows "[YOU] {text}" 
   - Checks for wake phrase
   - If recognized: 
     * awake = True
     * Speaker: "I'm listening..."
   - If not recognized:
     * "[SYSTEM] Not recognized..."
     * back to step 4

# 3.3 ACTIVE MODE (awake = True)
7. Listener waits 10 seconds for command
8. If no input:
   - Speaker: "I can't hear you..."
   - back to step 7

9. If command recognized:
   - Shows "[YOU] {text}"
   - route_command() processes command

10. COMMAND PROCESSING:

    A) EXIT:
       - Speaker: "Goodbye!"
       - should_exit = True
       - Loop ends

    B) HELP:
       - Speaker: Shows all commands
       - Stays awake

    C) CURRENCY (usd, eur, etc.):
       - Gets rate from API/Cache
       - Formats response
       - Speaker says rate

    D) SAVE:
       - Saves all rates to file
       - Confirmation/Error message

    E) COUNT:
       - Counts available currencies
       - Speaker: "X currencies available"

    F) RANDOM:
       - Chooses random currency
       - Gets and speaks rate

    G) UNKNOWN:
       - Speaker: "Sorry, I didn't understand..."

11. If should_exit = True:
    - Exits main loop
    - Program ends

12. Otherwise:
    - Optional: self.awake = False (commented out)
    - back to step 7 (next command)

4. PROGRAM END
# Normal termination:
- print("Assistant stopped")

# KeyboardInterrupt (Ctrl+C):
- "[SYSTEM] Program interrupted by user"

# Other errors:
- Shows error message
- sys.exit(1)

5. DATA FLOW SUMMARY

1. MICROPHONE → sounddevice → Queue → Vosk → Text
2. TEXT → re.search → Command recognition
3. COMMAND → requests → API → JSON → Rates
4. RATES → pyttsx3 → Speech output
   OR → File.write → Text file


