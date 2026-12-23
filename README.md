# Tapo Playback

Mit Tapo Playback lassen sich Aufzeichnungen von der microSD-Karte einer Tapo-Kamera direkt im Home-Assistant-Dashboard ansehen. Ein Tippen auf **Aufzeichnungen** öffnet die Tagesliste mit Startzeit, Endzeit und Dauer. Der Player startet den ausgewählten Clip im selben Dialog.

Die Integration verwendet die bestehende Verbindung von [Tapo Camera Control](https://github.com/JurajNyiri/HomeAssistant-Tapo-Control). Sie leitet die Videodaten über FFmpeg an den Browser weiter und legt selbst keine Videodateien auf dem Server ab. Eine bereits eingerichtete Mediensynchronisierung arbeitet davon unabhängig.

## Voraussetzungen

- Home Assistant ab 2026.9 mit FFmpeg im Suchpfad
- Eingerichtete Kamera aus Tapo Camera Control mit lesbaren SD-Aufzeichnungen. Die Integration verwendet interne Schnittstellen von Tapo Camera Control 7.3.13 und pytapo 3.4.43. Andere Versionen können abweichen.
- Browser oder WebView mit MediaSource und H.264

**Zugriff** – Wer in Home Assistant die Kamera lesen darf, kann auch ihre Aufzeichnungen ansehen. Das gilt auch für ältere Aufnahmen, wenn der Livebetrieb gerade pausiert. Prüfe die Benutzerrechte vor der Einrichtung.

## Installation als benutzerdefiniertes HACS-Repository

1. In HACS das Menü **Benutzerdefinierte Repositories** öffnen.
2. `https://github.com/BeZide93/Tapo-Playback` als **Integration** hinzufügen.
3. **Tapo Playback** herunterladen und Home Assistant neu starten.
4. Über **Einstellungen → Geräte & Dienste → Integration hinzufügen** einmal **Tapo Playback** einrichten. Zusätzliche Kamerapasswörter sind nicht erforderlich.
5. Unter **Einstellungen → Dashboards → Ressourcen** die Adresse `/tapo_playback/tapo-playback.js` als **JavaScript-Modul** hinzufügen. Bei Bedarf im Benutzerprofil den erweiterten Modus aktivieren.
6. Das Dashboard neu laden und eine manuelle Karte hinzufügen.

```yaml
type: custom:tapo-playback
entity: camera.example
name: Kamera
```

Ersetze `camera.example` durch eine Kameraentität von Tapo Camera Control. Die Karte kann auch direkt unter einer Liveansicht stehen.

### Manuelle Installation

Kopiere den kompletten Ordner `custom_components/tapo_playback` einschließlich `frontend` und `translations` nach `/config/custom_components/tapo_playback`. Starte Home Assistant neu und fahre mit Schritt 4 fort.

### Umstieg von der lokalen Version 0.1.0

Sichere vor dem Wechsel den alten Integrationsordner und die JavaScript-Datei in `/config/www`. Installiere die neue Version und starte Home Assistant neu. Behalte den vorhandenen Integrationseintrag und alle Karten. Ersetze in den Dashboard-Ressourcen die bisherige URL `/local/tapo-playback.js?v=0.1.0` durch `/tapo_playback/tapo-playback.js`. Lade die Seite anschließend vollständig neu. Registriere die Karte nur einmal.

## Wiedergabe und Grenzen

- Über die Pfeile oder das Datumsfeld einen Aufnahmetag wählen. Die neuesten Clips stehen oben. Nach 30 Minuten die Liste neu laden, um die zeitlich begrenzten Wiedergaberechte zu erneuern.
- Die Wiedergabe ist stumm. Sprünge sind im gepufferten Abschnitt möglich. Pro Kamera ist eine gleichzeitige Wiedergabe vorgesehen. Beim Schließen oder Ausblenden des Tabs endet die Wiedergabe.
- Standardmäßig wird H.264 ohne Neukodierung übertragen. Für inkompatible Streams kann die Karte mit `transcode: true` die Umwandlung über libx264 anfordern. Das erhöht die CPU-Last.
- Bei einer leeren Liste einen anderen Tag prüfen und die Aufzeichnungen in der Tapo-App vergleichen. Bei belegter Kamera andere Wiedergaben schließen.
- Die Integration öffnet keinen zusätzlichen Netzwerkport. Die Videowiedergabe läuft über die authentifizierte Home-Assistant-Verbindung. Für Fehlerberichte keine Tokens, privaten Kameraadressen oder Aufnahmen veröffentlichen.

## Entwicklung

Für die lokalen Tests werden Python 3.12+, FFmpeg mit libx264, FFprobe, Playwright für Python und Chromium benötigt.

```sh
SYNTHETIC_MEDIA=1 python smoke.py
CHROMIUM=/usr/bin/chromium python browser_test.py
```

Der erste Test prüft Videokopie, Neukodierung und Abbruch. Er erzeugt für den zweiten Test einen synthetischen Clip unter `/tmp/test-fragment.mp4`. Der Browsertest verwendet eine simulierte Home-Assistant-Verbindung. Die Tests greifen auf keine echte Kamera zu.

Unabhängiges Community-Projekt für Home Assistant. Keine offizielle Software von TP-Link.
