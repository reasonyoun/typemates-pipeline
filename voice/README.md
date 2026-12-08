# Cloned-voice reference

The reference clip (`ref_final.wav`, 24 kHz mono, unprocessed) is private and never committed.

- Local: copy it to `voice/ref_final.wav`.
- GitHub Actions: commit only the encrypted `voice/ref_final.wav.gpg`
  (`gpg -c --cipher-algo AES256 voice/ref_final.wav`) and add the passphrase as the
  repository secret `VOICE_PASSPHRASE`.
