# CA TB21 Smart Audio Manager

A Windows desktop companion for a CA TB21 amplifier connected over Bluetooth.

## What it does
- Switch between Movie, Music, and Custom sound profiles.
- Adjust bass, treble, and dialogue clarity.
- Optional app-based auto switching for common media players.
- Generates an Equalizer APO configuration for Windows system audio.

## Important Bluetooth / audio note
The app does not pair with or send proprietary commands to the amplifier. Windows continues to send audio to the CA TB21 over Bluetooth. Equalizer APO applies equalization on the PC before the audio reaches the Bluetooth output.

Equalizer APO support depends on the Windows audio endpoint and driver. During setup, select the CA TB21 Bluetooth playback device in the Equalizer APO Configurator, enable its audio enhancements, and restart Windows if requested. If the APO cannot attach to that Bluetooth endpoint, this app cannot apply DSP to it; use a compatible Windows audio processing driver instead.

## Requirements
- Windows 10/11
- Python 3.10+
- Equalizer APO (installed separately)
- Python package: `psutil`

## Run
```powershell
py -m pip install -r requirements.txt
py app.py
```

## One-time Equalizer APO setup
1. Install Equalizer APO from its official SourceForge project.
2. Open **Configurator** and select the **CA TB21** Bluetooth playback device.
3. Restart Windows if the installer asks.
4. In the Equalizer APO `config.txt` file, add an Include command pointing to:
   `%USERPROFILE%\\Documents\\CA-TB21-Smart-Audio\\active.txt`
   Replace the environment variable with your actual Windows user path if your Equalizer APO version does not expand it.
5. Keep this app running and select Movie, Music, or Auto.

The app writes `active.txt` whenever the profile changes. The Include command should be added only once.

## Auto mode limitations
Auto mode recognizes common desktop player processes (VLC, MPC, Kodi, Plex, Spotify, MusicBee, foobar2000, and Windows Media Player). A browser may use the same process for both movies and music, so browser playback is not reliably classified. Use the manual profile buttons in that case.

## Safety
Start with modest bass levels. Excessive low-frequency boost can cause distortion, overload speakers, or make the amplifier clip. Keep Windows and amplifier volume at a safe level.

## Project status
Initial MVP. It generates Equalizer APO GraphicEQ profiles and offers manual plus process-based switching. It does not yet inspect media content or control undocumented amplifier firmware features.
