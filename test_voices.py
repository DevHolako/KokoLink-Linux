from kokoro import KPipeline
import soundfile as sf

# Initialize pipeline for English ('a' covers both American and British codes, but we can set up 'a' or 'b')
pipeline = KPipeline(lang_code='a')

text = "The ancient library was filled with dusty scrolls, and the old wizard whispered a spell to reveal the hidden pathway."

voices = [
    'af_heart',      # Warm American female
    'af_bella',      # Another American female
    'af_nicole',     # Clear American female
    'af_sarah',      # American female
    'af_sky',        # American female
    'am_adam',       # American male
    'am_michael',    # Deep American male (good narrator)
    'bf_emma',       # British female (expressive storyteller)
    'bf_isabella',   # British female
    'bm_george',     # British male (classic audiobook vibe)
    'bm_lewis'       # British male
]

for voice in voices:
    print(f"Generating audio for voice: {voice}...")
    try:
        generator = pipeline(text, voice=voice)
        # We take the first chunk or concatenate chunks
        audio_data = []
        for gs, ps, audio in generator:
            audio_data.append(audio)
        
        if audio_data:
            import numpy as np
            full_audio = np.concatenate(audio_data)
            output_name = f"sample_{voice}.wav"
            sf.write(output_name, full_audio, 24000)
            print(f"Saved {output_name}")
    except Exception as e:
        print(f"Failed to generate for voice {voice}: {e}")
