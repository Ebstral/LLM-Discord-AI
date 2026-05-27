import os
import asyncio
import httpx

download_locks = {}

LOADED_MODELS = {}

async def download_file(url, dest):
    lock = download_locks.setdefault(dest, asyncio.Lock())

    async with lock:
        if os.path.exists(dest):
            return True
    
    print(f"[*] Downloading required file: {os.path.basename(dest)}...")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    
    try:
        async with httpx.AsyncClient(follow_redirects=True) as client:
            with open(dest, 'wb') as f:
                async with client.stream('GET', url) as response:
                    response.raise_for_status()

                    async for chunk in response.aiter_bytes(8192):
                        f.write(chunk)
        print(f"[+] Successfully downloaded: {dest}")
        return True
    except Exception as e:
        print(f"[-] Error occurred while downloading {url}: {e}")
        if os.path.exists(dest):
            os.remove(dest)
        return False

class EdgeTTSProvider:
    def __init__(self, voice):
        import edge_tts
        self.edge_tts = edge_tts
        self.voice = voice

    async def setup(self):
        pass

    async def generate(self, text, output_file):
        try:
            communicate = self.edge_tts.Communicate(text, self.voice)
            await communicate.save(output_file)
            return True
        except Exception as e:
            print(f"[Edge-TTS Error]: {e}")
            return False

class PiperTTSProvider:
    def __init__(self, voice_model):
        self.voice_model = voice_model
        self.model_dir = "models/piper"
        self.model_path = os.path.join(self.model_dir, f"{self.voice_model}.onnx")
        self.config_path = f"{self.model_path}.json"
        self.voice = None

    async def setup(self):
        import piper
        
        base_url = "https://huggingface.co/rhasspy/piper-voices/resolve/main/ru/ru_RU/dmitri/medium"
        model_url = f"{base_url}/{self.voice_model}.onnx"
        config_url = f"{model_url}.json"

        success = await download_file(model_url, self.model_path)

        if not success:
            raise RuntimeError("Failed to download Piper TTS model")
        await download_file(config_url, self.config_path)

        if not success:
            raise RuntimeError("Failed to download Piper TTS configuration")

        model_name = self.voice_model

        if model_name not in LOADED_MODELS:
                LOADED_MODELS[model_name] = await asyncio.to_thread(piper.PiperVoice.load, self.model_path, self.config_path)

        self.voice = LOADED_MODELS[model_name]
        print(f"[*] Piper TTS successfully loaded (Model: {self.voice_model})")

    async def generate(self, text, output_file):
        if not self.voice:
            return False
            
        import wave

        def _synthesize():
            try:
                with wave.open(output_file, 'w') as wav:
                    self.voice.synthesize(text, wav)
                return True
            except Exception as e:
                print(f"[Piper Error]: {e}")
                return False

        return await asyncio.to_thread(_synthesize)

class KokoroTTSProvider:
    def __init__(self, voice_profile):
        self.voice_profile = voice_profile or "af_bella" 
        self.model_dir = "models/kokoro"
        self.model_path = os.path.join(self.model_dir, "kokoro-v0_19.onnx")
        self.voices_path = os.path.join(self.model_dir, "voices.json")
        self.kokoro = None

    async def setup(self):
        from kokoro_onnx import Kokoro
        
        model_url = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files/kokoro-v0_19.onnx"
        voices_url = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files/voices.json"

        success = await download_file(model_url, self.model_path)

        if not success:
            raise RuntimeError("Failed to download Kokoro ONNX model")
        await download_file(voices_url, self.voices_path)

        if not success:
            raise RuntimeError("Failed to download Kokoro ONNX voices list")

        if os.path.exists(self.model_path):
            self.kokoro = await asyncio.to_thread(Kokoro, self.model_path, self.voices_path)
            print(f"[*] Kokoro ONNX successfully loaded (Voice: {self.voice_profile})")

    async def generate(self, text, output_file):
        if not self.kokoro:
            return False
            
        import soundfile as sf

        def _synthesize():
            try:
                audio, sample_rate = self.kokoro.create(
                    text, 
                    voice=self.voice_profile, 
                    speed=1.0, 
                    lang=self.lang
                )
                sf.write(output_file, audio, sample_rate)
                return True
            except Exception as e:
                print(f"[Kokoro Error]: {e}")
                return False

        return await asyncio.to_thread(_synthesize)