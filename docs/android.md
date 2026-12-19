# Running Freedom Claude on Android

This is a developer-oriented setup using Termux. It does not require a PC, but the gateway must remain running while you use the dashboard.

1. Install Termux only from its official F-Droid or GitHub project distribution. Avoid unofficial repackaged APKs.
2. Open Termux and update packages:
   ```sh
   pkg update && pkg upgrade -y
   pkg install python git -y
   ```
3. Clone the repository (run this only once):
   ```sh
   git clone https://github.com/emaideemrgencia90-ux/Freedom-Claude.git
   cd Freedom-Claude
   ```
   If the folder already exists, use `cd Freedom-Claude` instead of cloning again.
4. Install dependencies:
   ```sh
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt --extra-index-url https://termux-user-repository.github.io/pypi/
   ```
   Termux's ARM Android environment may need native wheels that are not published on the standard Python package index. The extra index above is the Termux User Repository (TUR) package index; it provides prebuilt Android packages, including `pydantic-core`. This avoids trying to compile that Rust extension on the phone. If pip still attempts a source build or reports that no matching distribution exists, stop and share the final error rather than repeatedly retrying. Termux wheels must match both the installed Python ABI (for example, `cp314`) and the Android ABI (`armeabi_v7a` or `arm64_v8a`). A generic `linux_aarch64` wheel is not an Android wheel; do not force-install it. The TUR index may not contain every Python/architecture combination.
5. Create a private gateway key in Termux. This command generates and displays a random key locally:
   ```sh
   export FREEDOM_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
   echo "$FREEDOM_API_KEY"
   ```
   Copy it into a private note temporarily, then enter the same value in the dashboard field **Chave do gateway**. Never put it in GitHub or send it in chat.
6. Start the local gateway:
   ```sh
   python -m uvicorn freedom_claude.main:app --host 127.0.0.1 --port 8000
   ```
7. While Termux is running, open Chrome on the same phone and visit `http://127.0.0.1:8000/`. Press **Testar servidor** first; then configure one provider and use **Testar provedor**.
8. Open the **TITAN AI** section, enter a task and choose Quick, Standard or Deep. Enable memory only if you want this session stored locally on the server; use **Apagar memória** to clear it.

Keep Termux open while using the dashboard. Android may stop background processes to save battery; battery-optimization settings can affect reliability.

## Security notes

- The default bind address is localhost, so the dashboard is intended for use on the same phone.
- Do not change the bind address to `0.0.0.0` or expose the port publicly without authentication, HTTPS, rate limiting and a security review.
- The dashboard stores provider keys in the browser's local storage on that phone. Anyone with access to the unlocked browser profile may be able to use them. Remove saved keys before sharing the device.
- Hosted providers may charge money or change free-tier rules. Check current terms and pricing before sending requests.
- Ollama is disabled by default and requires a separate local Ollama installation/runtime; it is not automatically installed by these steps. Android compatibility and performance depend on device capabilities.

## Enable a provider from the dashboard

Providers are disabled by default. After setting `FREEDOM_API_KEY` and starting the gateway, enter that same gateway key in the dashboard. The **Provedores disponíveis no servidor** section lets you activate or deactivate providers already listed in `config/providers.yaml`; no YAML editing or restart is required. The endpoint changes only the provider `enabled` flag and refuses unknown provider IDs. Then select the provider and enter its provider API key. Use **Buscar modelos disponíveis** to retrieve model IDs when the provider supports the OpenAI-compatible `/models` endpoint; otherwise enter the exact model ID from the provider's official documentation. Save/test the configuration. The gateway key and provider API key are different.

The dashboard sends the provider key only to the local gateway in a request header. It stores the key in the browser's local storage on that phone; do not use this on a shared device. Provider keys and gateway keys are different: the provider key authorizes model usage, while `FREEDOM_API_KEY` protects access to your local gateway.
