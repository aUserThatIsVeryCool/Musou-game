# Trailer audio – credits and licenses

All files in this folder were downloaded from the sources below. The only processing was decoding, trimming, fading, resampling/conversion and peak normalization. Nothing was generated or synthesized. Every licence was checked on the source page of the file itself.

**Final format of all files:** FLAC (lossless), 48 kHz, stereo, 16-bit, sample peak normalized to −1.0 dBFS.
Resampling used ffmpeg soxr (precision 28). Mono sources were copied to both channels. Fades are raised-cosine.

## Music

| File | Title | Author | License | Source URL | What was done |
|---|---|---|---|---|---|
| music_3.flac | Five Armies | Kevin MacLeod (incompetech.com) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100875 (MP3: https://incompetech.com/music/royalty-free/mp3-royaltyfree/Five%20Armies.mp3) | Source MP3 320 kbps, 44.1 kHz. Resampled to 48 kHz, peak normalized (−1.72 dB gain). No trim, no other edits. Length 2:35.8. |
| music_4.flac | Nerves | Kevin MacLeod (incompetech.com) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | https://incompetech.com/music/royalty-free/index.html?isrc=USUAN1100698 (MP3: https://incompetech.com/music/royalty-free/mp3-royaltyfree/Nerves.mp3) | Source MP3 320 kbps, 48 kHz stereo. Decoded and peak normalized (−1.12 dB gain); no resampling needed. No trim, no other edits. Length 2:52.2. |
| music_5.flac | Vanguard | Scott Buckley (scottbuckley.com.au) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) | https://www.scottbuckley.com.au/library/vanguard/ (MP3: https://www.scottbuckley.com.au/library/wp-content/uploads/2023/07/Vanguard.mp3) | Source MP3 320 kbps, 44.1 kHz. Resampled to 48 kHz, peak normalized (+0.60 dB gain). No other edits to the file (the trailer's edit leaves out two passages). Length 3:54.5. |

## Sound effects

| File | Title (source file) | Author | License | Source URL | What was done |
|---|---|---|---|---|---|
| impact_1.flac | Concert bass drum (gran cassa), fff hit – `VSCO 1 Percussion/drums/bass/bdrum_fff_2.wav` | Versilian Studios (Sam Gossner, Simon Dalzell) – VSCO 2: Community Edition | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | https://github.com/sgossner/VSCO-2-CE (commit 4403009) | WAV 24-bit 44.1 kHz stereo. Started 1 ms before the hit, cut to 4.5 s, 1.5 s fade-out, resampled, normalized. |
| impact_2.flac | Timpani, ff hit – `Percussion/Timpani/Timpani2_Hit_v4_rr2_Sum.wav` | Versilian Studios – VSCO 2 CE | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | https://github.com/sgossner/VSCO-2-CE | WAV 16-bit 44.1 kHz stereo. Hit starts at 0 ms, cut to 4.0 s, 1.2 s fade-out, resampled, normalized. |
| impact_3.flac | taiko1.aif (Nagado taiko, single hit) | whatsanickname4u | [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/) | https://freesound.org/people/whatsanickname4u/sounds/95624/ | Freesound HQ OGG preview (about 160 kbps, 44.1 kHz). Used the 4th (loudest) hit at 6.86 s, cut to 2.6 s, 1.0 s fade-out, resampled, normalized. |
| boom_1.flac | Thunder Clap OWB KY 441x16.flac | Dave Welsh | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | https://freesound.org/people/Dave%20Welsh/sounds/194364/ | Freesound HQ OGG preview (about 150 kbps, 44.1 kHz). Used 14.31–20.31 s (starts at the main crack), 2.0 s fade-out, resampled, normalized. |
| riser_1.flac | Suspended cymbal, soft-mallet roll crescendo – `VSCO 1 Percussion/varMetal/Cymbals/susp/susp_hit_softmall_roll4_fff_long.wav` | Versilian Studios – VSCO 2 CE | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | https://github.com/sgossner/VSCO-2-CE | WAV 24-bit 44.1 kHz. Used 1.42–9.42 s (8.0 s), ending exactly at the loudest point (50 ms RMS maximum). 0.3 s fade-in, 8 ms anti-click fade at the end. Resampled, normalized. |
| riser_2.flac | Gong (tam-tam) roll swell – `VSCO 1 Percussion/varMetal/Gong/gong_roll_long_ff.wav` | Versilian Studios – VSCO 2 CE | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | https://github.com/sgossner/VSCO-2-CE | WAV 24-bit 44.1 kHz. Used 0.18–8.11 s (7.9 s), ending at the loudest point. 0.3 s fade-in, 8 ms anti-click fade at the end. Resampled, normalized. |
| whoosh_1.flac | Whoosh - Long Bamboo stick - OS ST 13 | Sadiquecat | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | https://freesound.org/people/Sadiquecat/sounds/855844/ | Freesound HQ OGG preview (48 kHz). Trimmed to the sound (0.44 s), 3 ms fade-in, 60 ms fade-out, normalized. |
| whoosh_2.flac | Woosh (stick swung in the air) | Dalesome | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | https://freesound.org/people/Dalesome/sounds/352719/ | Freesound HQ OGG preview (48 kHz). Trimmed to the sound (0.47 s), 3 ms fade-in, 60 ms fade-out, normalized. |
| whoosh_3.flac | Clean fast Swoosh.aiff (cable swung past the mic) | Danjocross | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | https://freesound.org/people/Danjocross/sounds/507466/ | Freesound HQ OGG preview (48 kHz). Trimmed to the sound (0.68 s), 3 ms fade-in, 100 ms fade-out, normalized. |
| metal_hit_1.flac | Hammer and anvil (single strike at 5.23 s) | Duasun | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | https://freesound.org/people/Duasun/sounds/321889/ | Freesound HQ OGG preview (96 kHz). One clean strike with its natural ring, cut to 2.5 s, 0.8 s fade-out, resampled, normalized. |
| crowd_roar.flac | CRWDReac-SOCCER_Millerntor Stadium Crowd Reaction Excited 01 (Sound Of Sankt Pauli) | itmightgetloud | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | https://freesound.org/people/itmightgetloud/sounds/829453/ | Freesound HQ OGG preview (48 kHz). Used 34.0–41.0 s (sustained roar), 0.5 s fade-in, 1.5 s fade-out, normalized. |
| heartbeat.flac | heartbeat field recording | Garuda1982 | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) | https://freesound.org/people/Garuda1982/sounds/428874/ | Freesound HQ OGG preview (96 kHz, mono). Used 3.41–8.41 s (starts on a beat, about 74 BPM), 0.3 s fade-out, mono copied to stereo, resampled, normalized. |

Note on the Freesound files: the original uploads can only be downloaded after logging in, so the public high-quality previews (OGG Vorbis, about 95–220 kbps) were used.

## Required attribution lines (CC BY)

Put these in the trailer description or end credits:

- **music_3.flac** (the exact attribution code from incompetech):
  "Five Armies" Kevin MacLeod (incompetech.com)
  Licensed under Creative Commons: By Attribution 4.0 License
  http://creativecommons.org/licenses/by/4.0/
- **music_4.flac** (the exact attribution code from incompetech):
  "Nerves" Kevin MacLeod (incompetech.com)
  Licensed under Creative Commons: By Attribution 4.0 License
  http://creativecommons.org/licenses/by/4.0/
- **music_5.flac** (the exact attribution from the composer's page; on YouTube it has to stand in the video's description):
  'Vanguard' by Scott Buckley - released under CC-BY 4.0. www.scottbuckley.com.au
- **impact_3.flac:** "taiko1.aif" by whatsanickname4u (https://freesound.org/s/95624/), licensed under CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/). Trimmed and normalized.

Each file that a trailer cut uses must be credited on its end card: music_3 and impact_3 in the first trailer (`edit_first.py`), music_4 in the second (`edit_second.py`) and music_5 in the current one (`edit.py`); the last two use no other CC BY file.

Optional courtesy credits (CC0, not required): Versilian Studios / Sam Gossner & Simon Dalzell – VSCO 2: Community Edition (http://vis.versilstudios.net/vsco-community.html), as their README asks. Also Dave Welsh, Sadiquecat, Dalesome, Danjocross, Duasun, itmightgetloud and Garuda1982 (freesound.org).

## Real recordings only

Every sound effect here is a microphone recording of a real thing or a real instrument:

- the VSCO orchestral percussion (bass drum, timpani, suspended cymbal, gong) is sampled from real instruments;
- the taiko was recorded with a Zoom H2 in a hall;
- the thunder was recorded with a Sony PCM-D50;
- the whooshes are a bamboo stick, a thin stick and a cable swung past the microphone;
- the anvil is a hammer on an anvil;
- the crowd is a live stadium recording at the Millerntor stadium;
- the heartbeat is a field recording (Tascam DR-70d and Rode NTG4+).

No sound was synthesized or generated, and nothing in this folder was created by us. The music was composed by human composers.
