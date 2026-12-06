import os
import sys
import socket
import numpy as np
import soundfile as sf
import subprocess
from kokoro import KPipeline

# Set up UNIX socket path in XDG_RUNTIME_DIR (standard user runtime directory)
# to avoid potential PrivateTmp isolation issues in systemd services.
runtime_dir = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
SOCKET_PATH = os.path.join(runtime_dir, "kokoro.socket")
if os.path.exists(SOCKET_PATH):
    try:
        os.remove(SOCKET_PATH)
    except OSError:
        pass

REPO_CONFIG = os.path.expanduser("~/kokoro/model_repo.txt")
def get_model_repo():
    if os.path.exists(REPO_CONFIG):
        try:
            with open(REPO_CONFIG, "r") as f:
                val = f.read().strip()
                if val:
                    return val
        except Exception:
            pass
    return "hexgrad/Kokoro-82M"

def get_available_voices(repo_id):
    if repo_id == "hexgrad/Kokoro-82M":
        return [
            "bm_george", "bm_lewis", "bm_fable", "bm_daniel",
            "bf_emma", "bf_isabella", "bf_lily",
            "am_michael", "am_adam", "af_heart",
            "af_bella", "af_sarah", "af_nicole", "af_sky"
        ]
    
    cache_dir = os.path.expanduser("~/.cache/huggingface/hub/")
    repo_folder = "models--" + repo_id.replace("/", "--")
    repo_path = os.path.join(cache_dir, repo_folder, "snapshots")
    voices = []
    if os.path.exists(repo_path):
        try:
            snapshots = os.listdir(repo_path)
            if snapshots:
                snapshot_dir = os.path.join(repo_path, snapshots[0])
                voices_dir = os.path.join(snapshot_dir, "voices")
                if os.path.exists(voices_dir):
                    voices = [f[:-3] for f in os.listdir(voices_dir) if f.endswith(".pt")]
                else:
                    for root, dirs, files in os.walk(snapshot_dir):
                        for file in files:
                            if file.endswith(".pt") and "voice" in root:
                                voices.append(file[:-3])
        except Exception:
            pass
    return voices

repo_id = get_model_repo()
available_voices = get_available_voices(repo_id)

# Set the default fallback voice for this model
if "bm_george" in available_voices:
    fallback_voice = "bm_george"
elif "am_michael" in available_voices:
    fallback_voice = "am_michael"
elif available_voices:
    fallback_voice = available_voices[0]
else:
    fallback_voice = "bm_george"

print(f"Loading Kokoro pipeline with repo_id='{repo_id}'...")
pipeline = KPipeline(lang_code='a', repo_id=repo_id)
print(f"Pipeline loaded! Available voices: {len(available_voices)}. Default fallback: '{fallback_voice}'.")

# Create UNIX domain socket
server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
server.bind(SOCKET_PATH)
server.listen(5)

try:
    while True:
        conn, _ = server.accept()
        try:
            # Read all incoming data
            data = conn.recv(8192).decode('utf-8')
            if not data:
                continue
            
            # Protocol: "voice:text"
            if ":" in data:
                voice, text = data.split(":", 1)
            else:
                voice, text = fallback_voice, data
            
            voice = voice.strip()
            text = text.strip()
            if not text:
                continue
            
            # Check if it is a custom voice file, load tensor if so
            custom_path = os.path.expanduser(f"~/kokoro/custom_voices/{voice}.pt")
            if os.path.exists(custom_path):
                import torch
                print(f"Loading custom blended voice tensor from: {custom_path}")
                voice_tensor = torch.load(custom_path, map_location='cpu')
            else:
                if available_voices and voice not in available_voices:
                    print(f"Requested voice '{voice}' not found in active model. Falling back to '{fallback_voice}'.")
                    voice = fallback_voice
                voice_tensor = voice
                
            print(f"Generating voice='{voice}' for text: {text}")
            
            generator = pipeline(text, voice=voice_tensor)
            audio_data = []
            for gs, ps, audio in generator:
                audio_data.append(audio)
            
            if audio_data:
                full_audio = np.concatenate(audio_data)
                temp_wav = "/tmp/kokoro_out.wav"
                sf.write(temp_wav, full_audio, 24000)
                subprocess.run(['paplay', temp_wav])
                
        except Exception as e:
            print(f"Error processing speech request: {e}", file=sys.stderr)
        finally:
            conn.close()
finally:
    server.close()
    if os.path.exists(SOCKET_PATH):
        try:
            os.remove(SOCKET_PATH)
        except OSError:
            pass
