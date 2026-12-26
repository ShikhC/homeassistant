# Farm Control Android App (`farm-control.apk`)

Lightweight native Android wrapper for the **Farm Irrigation & Fertigation App** (`addons/farm_app/`) with **automatic Local Farm Wi-Fi + Tailscale failover**.

## How Auto-Fallback Works
1. On launch (or tap **Retry**), the app checks `<Local URL>/api/health` with a fast **1.5 s** timeout.
   - If you are on farm Wi-Fi (even if farm internet is completely down!), it connects directly over LAN and shows a green **`● LOCAL Wi-Fi`** badge.
2. If Local Wi-Fi isn't reachable (e.g. you're on 4G/5G or in the Netherlands), it automatically tries `<Tailscale URL>/api/health` (**3.5 s** timeout) and connects over Tailscale with a blue **`● TAILSCALE`** badge.
3. Tap **Servers** in the top bar anytime to change either URL (for example, switching from your Netherlands test HA `http://192.168.68.82:8099` to your Moradabad HP ProDesk IP) — no rebuild needed!

## Installing on Android Phones
1. Copy `farm-control.apk` to the phone (USB, WhatsApp, or GitHub Actions artifact download).
2. Tap the `.apk` file → allow **Install unknown apps** if prompted → **Install**.
3. For remote access outside farm Wi-Fi, install the **Tailscale** app from Google Play and sign in once.
