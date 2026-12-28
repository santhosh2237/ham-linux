# Ham Desktop Assistant

Ham is a desktop assistant for Linux and Windows. It takes typed or spoken requests and performs a limited set of approved actions; it does not run arbitrary AI-generated shell commands.

## Download Ham

- **Windows:** [Download Ham.exe](https://github.com/santhosh2237/ham-linux/releases/latest/download/Ham.exe), then open the downloaded file.
- **Linux:** [Download Ham-Linux.tar.gz](https://github.com/santhosh2237/ham-linux/releases/latest/download/Ham-Linux.tar.gz), extract it, open a terminal in the extracted folder, and run:

```bash
./install.sh
```

The Linux installer needs Python 3.10+ and Tk support. It installs Ham for the current user and adds it to the applications menu. To uninstall, run `./uninstall.sh`; saved provider settings are kept.

## Connect an AI provider

## Windows

Download the latest `Ham.exe` from the repository's **Releases** page and run it. It is a standalone, windowed application and does not require a separate Python installation. The Windows build is produced by GitHub Actions on version tags (`v*`); builds from the Actions tab are also available as downloadable artifacts.

Windows supports launching apps available on `PATH` (including common Chrome, Edge, and Firefox installs), opening files and folders, and speech output through Windows Speech. Linux-specific system actions such as volume control and screenshots are not currently supported on Windows.

## Connect an AI provider

In the app's **AI setup** area, configure either:

- **Ollama:** API address `http://localhost:11434`, model `llama3.2`, and no API key. Install Ollama and download the model first: `ollama pull llama3.2`.
- **OpenAI-compatible API:** enter the provider's API address, model name, and API key.

Choose **Save settings**. Settings are stored for the current user (`~/.config/ham` on Linux or `%APPDATA%\\ham` on Windows). Requests go to the provider address you configure; local Ollama keeps requests on your machine.

## Voice input

Voice recognition uses Vosk locally. Linux users can install the optional voice packages into Ham's environment:

```bash
~/.local/share/ham/venv/bin/pip install -e '.[voice]'
```

The Windows standalone build includes the voice-recognition runtime. Both platforms also need a Vosk speech model, downloaded from [Vosk models](https://alphacephei.com/vosk/models). Set `HAM_VOSK_MODEL` to the extracted model folder before launching Ham. Without a configured model, use the app's text box.

## Supported actions and safety

Ham can launch applications, open file or folder paths, and speak text. It has a small allowlist of Linux system actions; these are unavailable on Windows. The planner cannot ask Ham to execute arbitrary shell commands.
