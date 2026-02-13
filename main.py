"""
Voice Assistant for Currency Exchange Rates
Variant 4: Currency API from jsdelivr

Don't forget:
    pip install vosk sounddevice pyttsx3 requests
"""

import json
import queue
import re
import sys
import time
import random
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, Dict, List
import requests
import sounddevice as sd
import pyttsx3
from vosk import Model, KaldiRecognizer


# -----------------------------
# Config
# -----------------------------
MODEL_PATH = "vosk-model-small-ru-0.22"  # or vosk-model-small-en-us-0.15
SAMPLE_RATE = 16000                      # 16 kH - standard for vosk

# Currency API + Dict for Russian and English 
CURRENCY_API_URL = "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/rub.json"
CURRENCIES = {
    "usd": "доллар",
    "eur": "евро", 
    "cny": "юань",
    "gbp": "фунт",
    "jpy": "иена",
    "try": "лира",
    "kzt": "тенге",
    "uah": "гривна",
    "chf": "франк",
    "cad": "доллар канада",
    "aud": "доллар австралия",
    "inr": "рупия"
}

# Wake phrases in Russian/English
WAKE_PATTERNS = [
    r"\bпривет\b",
    r"\bздравств(уй|уйте)\b", 
    r"\bассистент\b",
    r"\bhello\b",
    r"\bassistant\b"
]

# Command patterns
COMMANDS = [
    (r"\b(доллар|usd|доллара|долларов)\b", "dollar"),
    (r"\b(евро|euro|eur)\b", "euro"), 
    (r"\b(юань|cny|юаня|юаней)\b", "yuan"),
    (r"\b(фунт|gbp|фунта|фунтов)\b", "pound"),
    (r"\b(иена|jpy|иены|иен)\b", "yen"),
    (r"\b(лира|try|лиры|лир)\b", "lira"),
    (r"\b(тенге|kzt|тенге)\b", "tenge"),
    (r"\b(сохрани|save|запиши)\b", "save"),
    (r"\b(список|list|все|count)\b", "count"),
    (r"\b(случайный|random|любую)\b", "random"),
    (r"\b(помощь|help|что ты умеешь|команды)\b", "help"),
    (r"\b(выход|стоп|пока|stop|exit)\b", "exit"),
]


@dataclass
class CommandResult:
    handled: bool
    response: str
    should_exit: bool = False
    command_type: str = ""


# -----------------------------
# TTS Engine - "the roboter voice"
# -----------------------------
class Speaker:
    def __init__(self) -> None:
        self.rate = 175             #rate of the voice (speed speak)
        self.volume = 1.0           #max volume

    def _init_engine(self):
        if sys.platform.startswith("win"):              #Windows 
            engine = pyttsx3.init(driverName="sapi5")   
        elif sys.platform == "darwin":                  #Mac
            engine = pyttsx3.init(driverName="nsss")
        else:
            engine = pyttsx3.init(driverName="espeak")  #Linux
        
        engine.setProperty("rate", self.rate)
        engine.setProperty("volume", self.volume)
        return engine

    def say(self, text: str) -> None:
        print(f"[ASSISTANT] {text}")                    #write what you say
        engine = self._init_engine()                    #get your engine
        try:
            engine.say(text)
            engine.runAndWait()
        finally:
            try:
                engine.stop()
            except Exception:
                pass                                    #don't worry if it don't work


# -----------------------------
# STT with Vosk
# -----------------------------
class Listener:
    def __init__(self, model_path: str, sample_rate: int = 16000) -> None:
        self.q: "queue.Queue[bytes]" = queue.Queue()
        self.sample_rate = sample_rate
        
        try:
            self.model = Model(model_path)
        except Exception as e:
            raise RuntimeError(
                f"Vosk model not found: '{model_path}'\n"
                f"Download from: https://alphacephei.com/vosk/models\n"
                f"Original error: {e}"
            ) from e
        
        self.rec = KaldiRecognizer(self.model, self.sample_rate)
        self.rec.SetWords(False)

    def _callback(self, indata, frames, time_info, status) -> None:
        if status:
            print("[AUDIO STATUS]", status, file=sys.stderr)
        self.q.put(bytes(indata))

    def listen_text(self, timeout_s: float = 8.0) -> Optional[str]:
        """
        Listen to microphone and return one recognized phrase (best effort).
        Returns None on timeout.
        """
        start = time.time()
        
        with sd.RawInputStream(
            samplerate=self.sample_rate,
            blocksize=8000,
            dtype="int16",
            channels=1,
            callback=self._callback,
        ):
            while True:
                if time.time() - start > timeout_s:
                    return None
                
                try:
                    data = self.q.get(timeout=0.2)
                except queue.Empty:
                    continue
                
                if self.rec.AcceptWaveform(data):
                    res = json.loads(self.rec.Result())
                    text = (res.get("text") or "").strip()
                    if text:
                        return text


# -----------------------------
# Currency API Handler
# -----------------------------
class CurrencyHandler:
    def __init__(self):
        self.rates_cache = None                 #"dict safe" None in the beginning
        
    def fetch_rates(self) -> Optional[Dict]:    #this function gives dict or none
        """Fetch current exchange rates for RUB"""
        try:
            response = requests.get(CURRENCY_API_URL, timeout=10)
            response.raise_for_status()
            data = response.json()
            self.rates_cache = data.get("rub", {})
            return self.rates_cache
        except requests.exceptions.RequestException as e:
            print(f"[ERROR] API request failed: {e}")
            return None
        except json.JSONDecodeError as e:
            print(f"[ERROR] Failed to parse API response: {e}")
            return None
    
    def get_rate(self, currency: str) -> Optional[float]:
        """Get exchange rate for specific currency"""
        if not self.rates_cache:
            self.fetch_rates()
        
        if self.rates_cache and currency in self.rates_cache:
            return self.rates_cache[currency]
        return None
    
    def save_rates_to_file(self) -> bool:
        """Save all exchange rates to a file"""
        try:
            if not self.rates_cache:
                self.fetch_rates()
            
            if self.rates_cache:
                filename = f"exchange_rates_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(f"Exchange Rates for RUB ({datetime.now().strftime('%Y-%m-%d %H:%M')})\n")
                    f.write("-" * 50 + "\n\n")
                    for currency, rate in sorted(self.rates_cache.items()):         #intem - dict in list . sorted() - alphabetisch 
                        currency_name = CURRENCIES.get(currency, currency.upper())  #upper() macht GROß
                        f.write(f"{currency_name} ({currency.upper()}): {rate}\n")
                return True
        except Exception as e:
            print(f"[ERROR] Failed to save file: {e}")
        return False
    
    def get_random_currency(self) -> tuple:
        """Get random currency and its rate"""
        if not self.rates_cache:
            self.fetch_rates()
        
        if self.rates_cache:
            #available_currencies = [c for c in self.rates_cache.keys() if c in CURRENCIES]
            available_currencies = []
            for currency in self.rates_cache.keys():       # ["usd", "eur", "cny", ...]
                if currency in CURRENCIES:                 # do we have a russian translation?
                    available_currencies.append(currency)  # yes - take it
            if available_currencies:
                currency = random.choice(available_currencies)
                rate = self.rates_cache[currency]
                return currency, rate
        return None, None
    
    def format_rate_message(self, currency: str, rate: float) -> str:
        """Format rate message for TTS"""
        currency_name = CURRENCIES.get(currency, currency.upper())
        if rate < 1:
            rate_text = f"{rate:.4f}"
        else:
            rate_text = f"{rate:.2f}"
        return f"Курс рубля к {currency_name}: {rate_text}"


# -----------------------------
# Assistant Logic
# -----------------------------
class CurrencyAssistant:
    def __init__(self):
        self.speaker = Speaker()
        self.listener = Listener(MODEL_PATH, SAMPLE_RATE)
        self.currency_handler = CurrencyHandler()
        self.awake = False
        
    def is_wake_phrase(self, text: str) -> bool:
        t = text.lower()
        return any(re.search(p, t) for p in WAKE_PATTERNS)
    
    def route_command(self, text: str) -> CommandResult:
        t = text.lower()
        
        # Check for exit command first
        if re.search(r"\b(выход|стоп|пока|stop|exit)\b", t):
            return CommandResult(
                handled=True,
                response="До свидания!",
                should_exit=True,
                command_type="exit"
            )
        
        # Check for help
        if re.search(r"\b(помощь|help|что ты умеешь|команды)\b", t):
            help_text = "Я могу показать курсы валют. Скажите: доллар, евро, юань, фунт, " \
                       "сохрани - чтобы сохранить все курсы в файл, " \
                       "список - чтобы узнать сколько валют доступно, " \
                       "случайный - чтобы узнать курс случайной валюты."
            return CommandResult(handled=True, response=help_text, command_type="help")
        
        # Check currency commands
        for pattern, cmd_type in COMMANDS:
            if re.search(pattern, t):
                if cmd_type in ["dollar", "euro", "yuan", "pound", "yen", "lira", "tenge"]:
                    currency_map = {
                        "dollar": "usd",
                        "euro": "eur",
                        "yuan": "cny",
                        "pound": "gbp",
                        "yen": "jpy",
                        "lira": "try",
                        "tenge": "kzt"
                    }
                    currency_code = currency_map.get(cmd_type)
                    rate = self.currency_handler.get_rate(currency_code)
                    
                    if rate:
                        response = self.currency_handler.format_rate_message(currency_code, rate)
                    else:
                        response = f"Извините, не удалось получить курс для {cmd_type}"
                    return CommandResult(handled=True, response=response, command_type=cmd_type)
                
                elif cmd_type == "save":
                    if self.currency_handler.save_rates_to_file():
                        response = "Курсы валют сохранены в файл"
                    else:
                        response = "Не удалось сохранить курсы валют"
                    return CommandResult(handled=True, response=response, command_type="save")
                
                elif cmd_type == "count":
                    if self.currency_handler.rates_cache:
                        count = len(self.currency_handler.rates_cache)
                        response = f"Доступно {count} различных валют"
                    else:
                        response = "Не удалось получить информацию о валютах"
                    return CommandResult(handled=True, response=response, command_type="count")
                
                elif cmd_type == "random":
                    currency, rate = self.currency_handler.get_random_currency()
                    if currency and rate:
                        response = self.currency_handler.format_rate_message(currency, rate)
                    else:
                        response = "Не удалось получить курс случайной валюты"
                    return CommandResult(handled=True, response=response, command_type="random")
        
        return CommandResult(
            handled=False,
            response="Извините, я не понял команду. Скажите 'помощь' для списка команд.",
            command_type="unknown"
        )
    
    def run(self):
        """Main assistant loop"""
        print("Currency Exchange Voice Assistant")
        print("Wake phrase: 'привет' / 'ассистент' / 'hello'")
        print("Commands: доллар, евро, юань, фунт, сохрани, список, случайный, помощь, выход")
        print("-" * 50)
        
        self.speaker.say("Здравствуйте! Я валютный ассистент. Скажите 'привет' чтобы начать.")
        
        while True:
            if not self.awake:
                print("\n[SYSTEM] Ожидание фразы пробуждения...")
                text = self.listener.listen_text(timeout_s=20.0)
                
                if not text:
                    continue
                
                print(f"[YOU] {text}")
                if self.is_wake_phrase(text):
                    self.awake = True
                    self.speaker.say("Слушаю вас. Какую валюту показать?")
                else:
                    print("[SYSTEM] Не распознано. Скажите 'привет' или 'ассистент'")
                continue
            
            # Awake - listen for commands
            print("\n[SYSTEM] Ожидание команды...")
            text = self.listener.listen_text(timeout_s=10.0)
            
            if not text:
                self.speaker.say("Я вас не слышу. Повторите команду.")
                continue
            
            print(f"[YOU] {text}")
            
            # Process command
            result = self.route_command(text)
            
            if result.handled:
                self.speaker.say(result.response)
            else:
                self.speaker.say(result.response)
            
            if result.should_exit:
                break
            
            # Option: require wake phrase for next command
            # self.awake = False
        
        print("\n=== Assistant stopped ===")


def main():
    try:
        assistant = CurrencyAssistant()
        assistant.run()
    except KeyboardInterrupt:
        print("\n[SYSTEM] Программа прервана пользователем")
    except Exception as e:
        print(f"[ERROR] {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()




