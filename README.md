# Tuk Mic

Tuk Mic is a native Android phone app plus a native Linux desktop receiver. The Android app discovers the PC on the same Wi-Fi and sends live 48 kHz mono PCM packets over UDP. The Linux app routes them into a PipeWire/PulseAudio virtual microphone and temporarily selects it as the default input. It restores the previous default input when stopped.

The live path has no browser, HTTP service, audio recorder, or cloud connection. Audio is uncompressed and sent in 10 ms frames. This keeps the app path simple and low overhead; using a phone as a mic does not guarantee higher game FPS.

## Get the apps

The GitHub Actions workflow builds a Linux desktop app and Android APK on every push to `main`. Open **Actions**, select **Build desktop app**, then download `TukMic-Linux` and `TukMic-Android`. A pushed version tag such as `v1.0.0` publishes both under **Releases**.

## Use Tuk Mic

1. Start Tuk Mic on the Linux PC and press **Start microphone**.
2. Install and open **Tuk Mic Phone** on Android. Allow microphone and nearby Wi-Fi access.
3. Tap **Find PC and start mic**. Keep both devices on the same Wi-Fi.
4. Select **Tuk Mic Phone** as the microphone in your game or voice app.

If the phone cannot find the PC, allow incoming UDP on port `47832` in the PC firewall. Discovery uses UDP port `47831`.

The PC uses PipeWire/PulseAudio with `pactl` and `libpulse-simple`. If the app cannot start its virtual input, install those Linux audio client tools first.

## Run the Linux app from source

```sh
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python frontend.py
```

The Android companion source is in `android/`. GitHub Actions packages it as `app-debug.apk`.
