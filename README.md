# WLEDOTA2 — Health & Mana LED Bar

Real-time Dota 2 integration that drives a physical WLED LED strip as a health and mana bar using Dota 2's Game State Integration (GSI) and WLED's UDP realtime protocol.

# !!! THIS APP IS PARTALLY VIBECODED !!!

I have chosen Python because feel confident in this language and will allow me to easily add new features in the future. It also lets me to review and understand generated slop.

More features and polishing coming in case project gets any attention.

---

## How to Use

1. Run the service:
   ```
   python3 service.py
   ```
2. Go to `http://localhost:53000/` in your browser and configure the settings.
3. Add `-gamestateintegration` to Dota 2 launch options in Steam (**right-click Dota 2 → Properties → Launch Options**).
4. Run Dota 2 and play — the strip will light up automatically.

---

## Planned Features

- [ ] **Game found animation** — blink / flash the strip when a match is found (waiting screen)
- [ ] **Death animation** — play a red sweep or full-strip pulse when the hero dies
- [ ] **Respawn countdown** — dim bar that fills back up during the respawn timer
- [ ] **BKB animation** — golden flicker across the full strip while Black King Bar is active
- [ ] **Level-up animation** — quick full-strip white flash on each level gained
- [ ] **Roshan kill animation** — distinctive strip effect when Roshan dies
- [ ] **Ulti ready indicator** — subtle pulse on the mana bar when ultimate is off cooldown
- [ ] **Low health warning** — optional slow red pulse on health LEDs below a configurable threshold
- [ ] **Kill streak animation** — escalating flicker pattern on multi-kills (double, triple, rampage)
- [ ] **Autostart on login** — systemd user service unit for hands-free startup

