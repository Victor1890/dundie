# Third-Party Licenses

This project bundles third-party code under several licenses. Each dependency's license and copyright holder are listed below, grouped by stack. Licenses were verified by reading the `LICENSE` files installed in `backend/.venv/` and `frontend/node_modules/`.

---

## Backend (Python)

### MIT License

| Package                    | Version   | Copyright Holder                  |
| -------------------------- | --------- | --------------------------------- |
| `faster-qwen3-tts`         | 0.3.0     | © 2026 Andres Marafioti           |
| `faster-whisper`           | 1.2.1     | © 2023 SYSTRAN                   |
| `fastapi`                  | 0.139.0   | © 2018 Sebastián Ramírez         |
| `pydantic-core`            | 2.46.4    | © 2022 Samuel Colvin             |
| `onnxruntime`              | 1.23.2    | © Microsoft Corporation           |

### BSD 3-Clause License

| Package                    | Version   | Copyright Holder                  |
| -------------------------- | --------- | --------------------------------- |
| `torch`                    | 2.11.0    | © 2016 Soumith Chintala           |
| `torchaudio`               | 2.11.0    | © 2016 Soumith Chintala           |
| `numpy`                    | (latest)  | © 2005-2023 NumPy Developers      |
| `soundfile`                | (latest)  | © 2013 Bastian Bechtold           |
| `uvicorn`                  | 0.51.0    | © 2017-present Encode OSS Ltd     |
| `httpx`                    | 0.28.1    | © 2019 Encode OSS Ltd             |

### Apache License 2.0

| Package                    | Version   | Copyright Holder                  |
| -------------------------- | --------- | --------------------------------- |
| `transformers`             | 4.57.3    | © 2018-present The Hugging Face team |

---

## Frontend (npm)

### MIT License

| Package                    | Version   | Copyright Holder                          |
| -------------------------- | --------- | ----------------------------------------- |
| `react`                    | 19.2.6    | © Meta Platforms, Inc. and affiliates      |
| `react-dom`                | 19.2.6    | © Meta Platforms, Inc. and affiliates      |
| `@tanstack/react-router`   | 1.170.7   | © 2021-present Tanner Linsley              |
| `@tanstack/react-query`    | 5.100.14  | © 2021-present Tanner Linsley              |
| `@tanstack/store`          | 0.9.3     | © 2021 Tanner Linsley                     |
| `zustand`                  | 5.0.13    | © 2019 Paul Henschel                      |
| `radix-ui`                 | 1.4.3     | © 2022 WorkOS                             |
| `clsx`                     | 2.1.1     | © Luke Edwards                            |
| `tailwind-merge`           | 3.6.0     | © 2021 Dany Castillo                      |
| `tailwindcss`              | 4.3.0     | © Tailwind Labs, Inc.                     |
| `vite`                     | 8.0.14    | © 2021-present Nuxt Contrib               |

### Apache License 2.0

| Package                    | Version   | Copyright Holder          |
| -------------------------- | --------- | ------------------------- |
| `class-variance-authority` | 0.7.1     | © Joe Bell                |

### ISC License

| Package                    | Version   | Copyright Holder                          |
| -------------------------- | --------- | ----------------------------------------- |
| `lucide-react`             | 1.16.0    | © 2026 Lucide Icons and Contributors      |

> Some Lucide icons are derived from the Feather project (© 2013-present Cole Bemis), licensed under MIT.

### GNU Lesser General Public License v2.1 (LGPL-2.1)

| Package                    | Version   | Copyright Holder                          |
| -------------------------- | --------- | ----------------------------------------- |
| `p5`                       | 2.3.0     | © Free Software Foundation, Inc.           |

> **p5.js LGPL note:** This project imports p5.js unmodified via `import` and bundles it into the build output. We do not modify the p5.js source. End users can replace the bundled p5.js copy in the built `dist/` output. The LGPL-2.1 license text is available at <https://www.gnu.org/licenses/old-licenses/lgpl-2.1.txt>.

---

## Model Weights (downloaded, not bundled)

This project does **not** redistribute model weights. Models are downloaded from upstream sources at install time by `backend/setup.sh`. The license for the weights is whatever the upstream model card states — verify before redistributing any packaged bundle.

| Model                                | Source                                    | How it's loaded               |
| ------------------------------------ | ----------------------------------------- | ----------------------------- |
| Silero VAD                           | [`snakers4/silero-vad`](https://github.com/snakers4/silero-vad) | `torch.hub.load()` at runtime |
| Qwen3-TTS-12Hz-0.6B-CustomVoice      | [HuggingFace](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice) | `snapshot_download()` during setup |

---

## Compatibility Notes

- **MIT** (project license) is compatible with all bundled licenses above.
- **Apache-2.0** deps (transformers, class-variance-authority) carry their own patent grant — compatible with MIT applications.
- **BSD-3-Clause** deps (torch, numpy, uvicorn, httpx, soundfile) — compatible with MIT.
- **ISC** dep (lucide-react) — functionally equivalent to MIT, compatible.
- **LGPL-2.1** dep (p5.js) — weak copyleft; compatible with MIT applications as long as p5.js itself is not modified and the license notice is preserved. We use p5.js unmodified.