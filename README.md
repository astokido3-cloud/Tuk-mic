# Tuk Mic

Tuk Mic is a native desktop app connected to the FastAPI recording backend. The app starts the backend locally, checks its health, and can upload, list, save, and delete audio recordings.

The uploaded backend currently stores recordings; it does not provide live phone-to-PC microphone streaming. A phone client and streaming endpoint are still needed for that feature.

## Download a desktop build

The GitHub Actions workflow builds portable apps for Windows and Linux whenever `main` is updated. Open the repository's **Actions** tab, select the latest **Build desktop app** run, and download the `TukMic-Windows` or `TukMic-Linux` artifact. Extract the Linux `.tar.gz`, then launch `TukMic`.

Pushing a version tag such as `v1.0.0` publishes both builds under **Releases**.

## Run from source

Requires Python 3.10 or newer.

Linux:

```sh
python -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python frontend.py
```

Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe frontend.py
```
