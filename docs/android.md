# Running Freedom Claude on Android

This is a developer-oriented setup using Termux. It does not require a PC, but the gateway must remain running while you use the dashboard.

1. Install Termux from its official F-Droid or GitHub distribution. Avoid unofficial repackaged APKs.
2. Open Termux and update packages:
   ```sh
   pkg update && pkg upgrade
   pkg install python git
   ```
3. Clone the repository:
   ```sh
   git clone https://github.com/emaideemrgencia90-ux/Freedom-Claude.git
   cd Freedom-Claude
   ```
4. Install dependencies:
   ```sh
   pip install -r requirements.txt
   ```
5. Start the local gateway:
   ```sh
   uvicorn freedom_claude.main:app --host 127.0.0.1 --port 8000
   ```
6. Open Chrome or another browser on the same phone and visit `http://127.0.0.1:8000/`.

Keep Termux open while using the dashboard. Android may stop background processes to save battery; battery-optimization settings can affect reliability.

## Security notes

- The default bind address is localhost, so the dashboard is intended for use on the same phone.
- Do not change the bind address to `0.0.0.0` or expose the port publicly without authentication, HTTPS, rate limiting and a security review.
- The dashboard stores provider keys in the browser's local storage on that phone. Anyone with access to the unlocked browser profile may be able to use them. Remove saved keys before sharing the device.
- Hosted providers may charge money or change free-tier rules. Check current terms and pricing before sending requests.
- Ollama requires a separate local Ollama installation/runtime and is not automatically installed by these steps. Android compatibility and performance depend on device capabilities.
