# Tuk Mic

Tuk Mic is a desktop frontend for using a phone as a PC microphone. The current build contains the interface; phone pairing and audio streaming still need to be implemented.

## Download the desktop app

The GitHub Actions workflow builds a portable app for Windows and Linux whenever `main` is updated. Open the repository's **Actions** tab, select the latest **Build desktop app** run, and download the `TukMic-Windows` or `TukMic-Linux` artifact. Extract the Linux `.tar.gz` before launching `TukMic`.

Version tags (`v1.0.0`, for example) publish downloadable files in **Releases**.

## Run from source

Requires Python 3.10 or newer.

```sh
python -m pip install -r requirements.txt
python frontend.py
```
