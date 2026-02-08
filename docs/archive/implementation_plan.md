# Call Classification System Implementation Plan

## Goal Description
Create a Python-based system to classify audio calls into categories like "Muda" (Silent), "Beep" (Busy/Voicemail tone), "Alô Gravado" (Robocall), and "Humano" (Human). The system will use a hybrid approach combining signal processing (Energy, FFT) and AI transcription (Whisper).

## User Review Required
- **Dependencies**: The system requires `librosa`, `numpy`, `faster-whisper`, `scipy`. Ensure these can be installed.
- **Model Size**: We will use the `small` or `base` model of Whisper to balance speed and accuracy.
- **Regex Rules**: We will implement a set of standard Brazilian Portuguese regex rules for voicemail detection.

## Proposed Changes

### Project Root
#### [NEW] [requirements.txt](file:///home/rafael/Analise%20de%20liga%C3%A7%C3%B5es%20barradas/requirements.txt)
- Add dependencies: `librosa`, `numpy`, `faster-whisper`, `scipy`.

#### [NEW] [classifier.py](file:///home/rafael/Analise%20de%20liga%C3%A7%C3%B5es%20barradas/classifier.py)
- Main script containing the `CallClassifier` class.
- Methods:
    - `load_audio()`: Load audio using librosa.
    - `detect_silence()`: Check RMS energy.
    - `detect_beep()`: Check frequency spectrum for dominant tones.
    - `transcribe()`: Use Faster Whisper to get text.
    - `classify()`: Main pipeline combining the above.

## Verification Plan

### Automated Tests
- Since we don't have a dataset of calls provided yet, we will create a `test_classifier.py` (or just run the main script) that can accept an audio file path as an argument.
- We will verify that the script runs without errors and produces a classification output.

### Manual Verification
- The user should provide sample audio files (Muda, Beep, Human) to test the classifier.
- We will run `python classifier.py path/to/audio.wav` and verify the output matches the expected category.
