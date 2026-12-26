#!/bin/bash
set -e
python3 -m pip install --quiet "yt-dlp[curl-cffi]==2026.12.6" "faster-whisper==1.2.1" numpy
python3 -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')" || echo "Whisper model download skipped"
